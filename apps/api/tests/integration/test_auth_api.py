import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from watchtower.database import engine
from watchtower.main import create_app
from watchtower.models import notification_deliveries
from watchtower.repositories.auth import SqlAuthRepository
from watchtower.security.passwords import hash_password


pytestmark = pytest.mark.skipif(
    os.getenv("WT_TEST_POSTGRES") != "1", reason="needs migrated test database"
)

USERNAME = f"wt-auth-api-{uuid4().hex}"
PASSWORD = "synthetic-auth-api-password"
TRUSTED_ORIGIN = "http://127.0.0.1:4200"


@pytest.fixture(scope="module", autouse=True)
def operator_account():
    repository = SqlAuthRepository(engine)
    user_id = repository.create_user(USERNAME, hash_password(PASSWORD))
    yield user_id


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("WT_SESSION_SECURE", "false")
    monkeypatch.setenv("WT_SESSION_COOKIE_NAME", "wt_session")
    monkeypatch.setenv("WT_TRUSTED_ORIGINS", TRUSTED_ORIGIN)
    with TestClient(create_app()) as test_client:
        yield test_client


def test_login_and_session(client):
    login = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        headers={"Origin": TRUSTED_ORIGIN},
    )
    assert login.status_code == 200
    data = login.json()
    assert data["username"] == USERNAME
    assert data["csrf_token"]

    session = client.get("/api/v1/auth/session")
    assert session.status_code == 200
    assert session.json()["username"] == USERNAME
    assert session.json()["csrf_token"]


def test_login_rejects_untrusted_origin(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        headers={"Origin": "https://attacker.example"},
    )
    assert response.status_code == 403


def test_invalid_credentials_return_401(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": "wrong-synthetic-password"},
        headers={"Origin": TRUSTED_ORIGIN},
    )
    assert response.status_code == 401


def test_incident_endpoints_require_session(client):
    assert client.get("/api/v1/incidents").status_code == 401
    assert client.get("/api/v1/incidents/active").status_code == 401
    assert client.get("/api/v1/incidents/history").status_code == 401


def test_missing_session_returns_401(client):
    assert client.get("/api/v1/auth/session").status_code == 401
    assert client.get("/api/v1/monitors").status_code == 401


def test_csrf_required_and_valid_logout(client):
    login = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        headers={"Origin": TRUSTED_ORIGIN},
    )
    csrf_token = login.json()["csrf_token"]

    missing = client.post("/api/v1/monitors", json={
        "name": "auth-test", "url": "tcp://127.0.0.1:8081"
    })
    assert missing.status_code == 403

    logout = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logout.status_code == 200
    assert client.get("/api/v1/auth/session").status_code == 401


def test_monitor_mutation_requires_csrf(client):
    login = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        headers={"Origin": TRUSTED_ORIGIN},
    )
    csrf_token = login.json()["csrf_token"]

    response = client.post(
        "/api/v1/monitors",
        json={"name": "auth-test", "url": "tcp://127.0.0.1:8081"},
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

    login = client.post(
        "/api/v1/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        headers={"Origin": TRUSTED_ORIGIN},
    )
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
