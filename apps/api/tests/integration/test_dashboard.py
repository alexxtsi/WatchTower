import os
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from watchtower.checkers.http import HttpCheckResult
from watchtower.checkers.tcp import TcpCheckResult
from watchtower.database import engine
from watchtower.dependencies import get_current_session, require_csrf
from watchtower.main import create_app
from watchtower.models import checks
from watchtower.repositories.sql import SqlMonitorRepository
from watchtower.schemas import MonitorCheckResponse, MonitorCreate
from watchtower.services import monitor_service

BASE = "/api/v1/monitors"
HTTP = "http://127.0.0.1:8000/healthy"
TCP = "tcp://127.0.0.1:8000"


@pytest.fixture
def checkers(monkeypatch):
    http = Mock(return_value=HttpCheckResult(
        url=HTTP, healthy=True, status_code=200, elapsed_ms=1, error=None
    ))
    tcp = Mock(return_value=TcpCheckResult(
        host="127.0.0.1", port=8000, healthy=False, elapsed_ms=2, error="connection_refused"
    ))
    monkeypatch.setattr(monitor_service, "check_http", http)
    monkeypatch.setattr(monitor_service, "check_tcp", tcp)
    return http, tcp


def test_dashboard(client, checkers):
    item = client.post(BASE, json={"name": "Lab", "url": HTTP}).json()
    path = f"{BASE}/{item['id']}"
    assert client.get(path + "/history").json() == []
    first = client.post(path + "/check").json()
    assert first["status_code"] == 200
    assert client.get(path).json()["status"] == "up"
    assert client.put(path, json={"name": "Socket", "url": TCP}).status_code == 403
    config = {"name": "Edited", "url": "http://127.0.0.1:8000/slow", "method": "HEAD",
              "timeout_seconds": 9, "description": "Probe headers", "expected_status_code": 204}
    edited = client.put(path, json=config).json()
    assert edited["status"] == "pending"
    assert edited["last_elapsed_ms"] is None
    paused = client.patch(path, json={"enabled": False}).json()
    assert paused["method"] == "HEAD" and paused["next_due_at"] is None
    assert client.post(path + "/check").status_code == 409
    assert client.patch(path, json={"enabled": True}).json()["next_due_at"]
    second = client.post(path + "/check").json()
    checkers[0].assert_called_with(config["url"], timeout=9, method="HEAD", expected_status_code=204)
    assert client.get(path).json()["last_elapsed_ms"] == second["elapsed_ms"]
    assert client.get(path + "/history").json() == [second, first]
    assert client.get(path + "/history?limit=1").json() == [second]
    assert client.get(path + "/history?limit=101").status_code == 422
    assert client.delete(path).status_code == 204
    assert client.get(path + "/history").status_code == 404
    assert client.put(path, json={"name": "Lab", "url": HTTP}).status_code == 404
    assert client.delete(path).status_code == 404


@pytest.mark.parametrize("url", [
    "tcp://localhost", "tcp://localhost:0", "tcp://localhost:65536",
    TCP + "/extra", TCP + "?x", "http://user:password@localhost",
])
def test_invalid_url(client, url):
    response = client.post(BASE, json={"name": "Invalid", "url": url})
    assert response.status_code == 422
    assert url not in response.text


@pytest.mark.parametrize("url", [
    HTTP + "?test", "tcp://127.0.0.1:5432", "tcp://127.0.0.1:8001", "tcp://example.com:80",
])
def test_denied_target(client, repository, checkers, url):
    assert client.post(BASE, json={"name": "Blocked", "url": url}).status_code == 403
    legacy = repository.create(MonitorCreate(name="Legacy", url=url))
    path = f"{BASE}/{legacy.id}"
    assert client.post(path + "/check").status_code == 403
    assert client.get(path + "/history").json() == []
    for checker in checkers:
        checker.assert_not_called()


def test_legacy_tcp_monitor(client, repository, checkers):
    assert client.post(BASE, json={"name": "Socket", "url": TCP}).status_code == 403
    legacy = repository.create(MonitorCreate(name="Socket", url=TCP))
    path = f"{BASE}/{legacy.id}"
    result = client.post(path + "/check").json()
    assert result["error"] == "connection_refused" and result["status_code"] is None
    checkers[1].assert_called_once_with("127.0.0.1", 8000)
    assert client.patch(path, json={"enabled": False}).json()["enabled"] is False
    assert client.delete(path).status_code == 204


def test_legacy_query_is_hidden_and_still_blocked(client, repository, checkers):
    monitor = repository.create(MonitorCreate(name="Legacy", url=HTTP + "?token=private-value"))
    path = f"{BASE}/{monitor.id}"
    assert "private-value" not in client.get(path).text
    assert "private-value" not in client.get(BASE).text
    assert client.patch(path, json={"enabled": False}).status_code == 200
    assert client.patch(path, json={"enabled": True}).status_code == 200
    assert client.post(path + "/check").status_code == 403
    checkers[0].assert_not_called()


@pytest.mark.skipif(os.getenv("WT_TEST_POSTGRES") != "1", reason="needs migrated test database")
def test_postgres_persistence_and_constraints(checkers):
    repo = SqlMonitorRepository(engine)
    app = create_app()
    test_session = {"username": "test-operator", "csrf_token": "test-csrf", "session_token": "test-session"}
    app.dependency_overrides[get_current_session] = lambda: test_session
    app.dependency_overrides[require_csrf] = lambda: test_session
    with TestClient(app) as client:
        config = {"name": "Test", "url": HTTP, "description": "Persistent probe",
                  "method": "HEAD", "timeout_seconds": 8, "expected_status_code": 200}
        item = client.post(BASE, json=config).json()
        path = f"{BASE}/{item['id']}"
        try:
            response = client.post(path + "/check")
            assert response.status_code == 200
            result = response.json()
            observation = MonitorCheckResponse(**result)
            assert repo.record(observation) is True
            with pytest.raises(IntegrityError) as duplicate, engine.begin() as db:
                db.execute(insert(checks).values(**observation.model_dump(exclude={"scheduled_at"})))
            assert duplicate.value.orig.sqlstate == "23505"
            fresh_app = create_app()
            fresh_app.dependency_overrides[get_current_session] = lambda: test_session
            fresh_app.dependency_overrides[require_csrf] = lambda: test_session
            with TestClient(fresh_app) as fresh:
                assert fresh.get(path + "/history").json() == [result]
                assert fresh.get(path).json()["last_checked_at"] == result["checked_at"]
                restored = fresh.get(path).json()
                assert all(restored[key] == value for key, value in config.items())
                assert restored["last_elapsed_ms"] == result["elapsed_ms"]
                assert fresh.put(path, json={"name": "Edit", "url": "http://127.0.0.1:8000/slow"}).json()["status"] == "pending"
        finally:
            assert client.delete(path).status_code == 204
        assert repo.history(item["id"], 10) == []
