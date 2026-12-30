import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update
from sqlalchemy.schema import CreateSchema, DropSchema

from watchtower.config import OPERATOR_USERNAME
from watchtower.database import engine
from watchtower.main import create_app
from watchtower.models import auth_login_window, auth_sessions, metadata, notification_deliveries, users
from watchtower.repositories.auth import SqlAuthRepository
from watchtower.security.passwords import hash_password
from watchtower.services.auth_service import LOGIN_ATTEMPT_LIMIT, LOGIN_WINDOW, AuthService


pytestmark = pytest.mark.skipif(
    os.getenv("WT_TEST_POSTGRES") != "1", reason="needs migrated test database"
)

USERNAME = OPERATOR_USERNAME
PASSWORD = "synthetic-auth-api-password"
TRUSTED_ORIGIN = "http://127.0.0.1:4200"


@pytest.fixture(scope="module")
def password_hash():
    return hash_password(PASSWORD)


@pytest.fixture
def auth_repository(password_hash):
    schema = f"auth_test_{uuid4().hex}"
    isolated_engine = engine.execution_options(schema_translate_map={None: schema})
    with isolated_engine.begin() as db:
        db.execute(CreateSchema(schema))
    try:
        with isolated_engine.begin() as db:
            metadata.create_all(db, tables=[users, auth_sessions, auth_login_window])
        repository = SqlAuthRepository(isolated_engine)
        repository.create_user(USERNAME, password_hash)
        yield repository
    finally:
        with isolated_engine.begin() as db:
            db.execute(DropSchema(schema, cascade=True))


@pytest.fixture
def client(monkeypatch, auth_repository):
    monkeypatch.setenv("WT_SESSION_SECURE", "false")
    monkeypatch.setenv("WT_SESSION_COOKIE_NAME", "wt_session")
    monkeypatch.setenv("WT_TRUSTED_ORIGINS", TRUSTED_ORIGIN)
    app = create_app()
    app.state.auth_service = AuthService(auth_repository)
    with TestClient(app) as test_client:
        yield test_client


def sign_in(client, username=USERNAME, password=PASSWORD, origin=TRUSTED_ORIGIN):
    return client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
        headers={"Origin": origin},
    )


def test_login_and_session(client):
    login = sign_in(client)
    assert login.status_code == 200
    data = login.json()
    assert data["username"] == USERNAME
    assert data["csrf_token"]
    assert set(data) == {"username", "csrf_token"}
    name_and_value, *attributes = login.headers["set-cookie"].split("; ")
    cookie_name = name_and_value.split("=", 1)[0]
    assert cookie_name == "wt_session"
    assert {"HttpOnly", "SameSite=lax", "Max-Age=86400"} <= set(attributes)
    assert "Secure" not in attributes
    assert login.headers["cache-control"] == "no-store"

    session = client.get("/api/v1/auth/session")
    assert session.status_code == 200
    assert session.json()["username"] == USERNAME
    assert session.json()["csrf_token"]


def test_https_uses_host_only_secure_cookie(client, monkeypatch):
    monkeypatch.setenv("WT_SESSION_SECURE", "true")
    monkeypatch.setenv("WT_TRUSTED_ORIGINS", "https://testserver")
    client.base_url = "https://testserver"
    login = sign_in(client, origin="https://testserver")
    assert login.status_code == 200
    name_and_value, *attributes = login.headers["set-cookie"].split("; ")
    cookie_name = name_and_value.split("=", 1)[0]
    assert cookie_name == "__Host-wt_session"
    assert {"HttpOnly", "Secure", "SameSite=lax", "Path=/"} <= set(attributes)
    assert all(not attribute.lower().startswith("domain=") for attribute in attributes)
    assert client.get("/api/v1/auth/session").status_code == 200


def test_expired_cookie_no_longer_authorizes_api(client, auth_repository):
    assert sign_in(client).status_code == 200
    with auth_repository.engine.begin() as db:
        db.execute(update(auth_sessions).values(
            last_activity_at=datetime.now(timezone.utc) - timedelta(hours=2),
        ))
    assert client.get("/api/v1/auth/session").status_code == 401
    assert client.get("/api/v1/monitors").status_code == 401


def test_password_reset_revokes_sessions_and_rejects_old_password(client, auth_repository):
    assert sign_in(client).status_code == 200
    assert sign_in(client).status_code == 200
    new_password = "synthetic-new-operator-password"
    assert auth_repository.reset_password(USERNAME, hash_password(new_password))
    with auth_repository.engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(auth_sessions)) == 0
    assert client.get("/api/v1/auth/session").status_code == 401
    assert sign_in(client).status_code == 401
    assert sign_in(client, password=new_password).status_code == 200


def test_legacy_non_operator_account_cannot_log_in(client, auth_repository, password_hash):
    auth_repository.create_user("other-user", password_hash)
    assert sign_in(client, username="other-user").status_code == 401


def test_invalid_login_payload_does_not_echo_password(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": {"value": "synthetic-password-must-not-echo"}},
        headers={"Origin": TRUSTED_ORIGIN},
    )
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid login request"}


def test_rate_limit_is_shared_across_usernames_and_expires(client, auth_repository):
    for attempt in range(LOGIN_ATTEMPT_LIMIT):
        assert sign_in(client, username=f"unknown-{attempt}").status_code == 401

    limited = sign_in(client)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == str(int(LOGIN_WINDOW.total_seconds()))

    with auth_repository.engine.begin() as db:
        db.execute(update(auth_login_window).values(started_at=func.now() - LOGIN_WINDOW))
    assert sign_in(client).status_code == 200


def test_concurrent_logins_share_one_budget(auth_repository):
    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(
            lambda _: auth_repository.take_login_attempt(limit=1, window=LOGIN_WINDOW),
            range(2),
        ))
    assert sorted(results) == [False, True]


def test_login_rejects_untrusted_origin(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        headers={"Origin": "https://attacker.example"},
    )
    assert response.status_code == 403


def test_invalid_credentials_return_401(client):
    response = sign_in(client, password="wrong-synthetic-password")
    assert response.status_code == 401


def test_incident_endpoints_require_session(client):
    assert client.get("/api/v1/incidents").status_code == 401
    assert client.get("/api/v1/incidents/active").status_code == 401
    assert client.get("/api/v1/incidents/history").status_code == 401


def test_missing_session_returns_401(client):
    assert client.get("/api/v1/auth/session").status_code == 401
    assert client.get("/api/v1/monitors").status_code == 401
    assert client.get("/api/v1/monitors/1/history").status_code == 401
    path = "/api/v1/monitors/1"
    payload = {"name": "Probe", "url": "http://127.0.0.1:8000/healthy"}
    assert client.get(path).status_code == 401
    assert client.post("/api/v1/monitors", json=payload).status_code == 401
    assert client.put(path, json=payload).status_code == 401
    assert client.patch(path, json={"enabled": False}).status_code == 401
    assert client.post(path + "/check").status_code == 401
    assert client.delete(path).status_code == 401
    assert client.get("/api/v1/notifications").status_code == 401
    approvals = "/api/v1/approved-targets"
    approval = {"host": "10.0.0.1", "protocol": "https", "port": 443}
    assert client.get(approvals).status_code == 401
    assert client.get(approvals + "/1/monitors").status_code == 401
    assert client.post(approvals, json=approval).status_code == 401
    assert client.put(approvals + "/1", json=approval).status_code == 401
    assert client.patch(approvals + "/1", json={"enabled": False}).status_code == 401
    assert client.delete(approvals + "/1").status_code == 401
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200


def test_csrf_required_and_valid_logout(client):
    login = sign_in(client)
    csrf_token = login.json()["csrf_token"]

    missing = client.post("/api/v1/monitors", json={
        "name": "auth-test", "url": "tcp://127.0.0.1:8081"
    })
    assert missing.status_code == 403
    assert client.delete("/api/v1/approved-targets/1").status_code == 403
    assert client.patch("/api/v1/monitors/1", json={"enabled": False}).status_code == 403
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert client.get("/api/v1/auth/session").status_code == 200

    logout = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logout.status_code == 200
    assert "Max-Age=0" in logout.headers["set-cookie"]
    assert client.get("/api/v1/auth/session").status_code == 401


def test_monitor_mutation_requires_csrf(client):
    login = sign_in(client)
    csrf_token = login.json()["csrf_token"]

    response = client.post(
        "/api/v1/monitors",
        json={"name": "auth-test", "url": "http://93.184.216.34:8000/healthy"},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert response.status_code == 201

    monitor_id = response.json()["id"]
    deleted = client.delete(
        f"/api/v1/monitors/{monitor_id}",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert deleted.status_code == 204


def test_notification_test_queues_delivery_with_csrf(client, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "synthetic-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "synthetic-chat")

    def unexpected_delivery(_engine):
        pytest.fail("Only the notification processor should attempt delivery")

    monkeypatch.setattr("watchtower.notifications.delivery.deliver_pending", unexpected_delivery)
    path = "/api/v1/notifications/test"
    assert client.post(path).status_code == 401

    login = sign_in(client)
    assert login.status_code == 200
    assert client.post(path).status_code == 403
    queued = client.post(path, headers={"X-CSRF-Token": login.json()["csrf_token"]})
    assert queued.status_code == 202

    record = queued.json()
    try:
        assert record["status"] == "pending"
        assert record["attempt_count"] == 0
        history = client.get("/api/v1/notifications").json()["notifications"]
        assert record in history
    finally:
        with engine.begin() as db:
            db.execute(delete(notification_deliveries).where(notification_deliveries.c.id == record["id"]))
