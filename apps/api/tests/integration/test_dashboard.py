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
from watchtower.schemas import MonitorCheckResponse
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
    edited = client.put(path, json={"name": "Socket", "url": TCP}).json()
    assert edited["status"] == "pending"
    second = client.post(path + "/check").json()
    assert second["error"] == "connection_refused"
    assert second["status_code"] is None
    checkers[1].assert_called_once_with("127.0.0.1", 8000)
    assert client.get(path).json()["status"] == "down"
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
    assert client.post(BASE, json={"name": "Invalid", "url": url}).status_code == 422


@pytest.mark.parametrize("url", [
    HTTP + "?test", "tcp://127.0.0.1:5432", "tcp://127.0.0.1:8001", "tcp://example.com:80",
])
def test_denied_target(client, checkers, url):
    item = client.post(BASE, json={"name": "Blocked", "url": url}).json()
    path = f"{BASE}/{item['id']}"
    assert client.post(path + "/check").status_code == 403
    assert client.get(path + "/history").json() == []
    for checker in checkers:
        checker.assert_not_called()


@pytest.mark.skipif(os.getenv("WT_TEST_POSTGRES") != "1", reason="needs migrated test database")
def test_postgres_persistence_and_constraints(checkers):
    repo = SqlMonitorRepository(engine)
    app = create_app()
    test_session = {"username": "test-operator", "csrf_token": "test-csrf", "session_token": "test-session"}
    app.dependency_overrides[get_current_session] = lambda: test_session
    app.dependency_overrides[require_csrf] = lambda: test_session
    with TestClient(app) as client:
        item = client.post(BASE, json={"name": "Test", "url": TCP}).json()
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
                assert fresh.put(path, json={"name": "Edit", "url": HTTP}).json()["status"] == "pending"
        finally:
            assert client.delete(path).status_code == 204
        assert repo.history(item["id"], 10) == []
