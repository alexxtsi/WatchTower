
import pytest

from fastapi.testclient import TestClient

from watchtower.dependencies import get_current_session, require_csrf
from watchtower.main import create_app
from watchtower.repositories.in_memory import (
    InMemoryMonitorRepository
)
from watchtower.schemas import MonitorCreate


@pytest.fixture
def repository():
    return InMemoryMonitorRepository()


@pytest.fixture
def monitor():
    return MonitorCreate(
        name="Google",
        url="https://google.com"
    )


@pytest.fixture
def app(repository):
    return create_app(repository=repository)


@pytest.fixture
def client(app):
    test_session = {"username": "test-operator", "csrf_token": "test-csrf", "session_token": "test-session"}
    app.dependency_overrides[get_current_session] = lambda: test_session
    app.dependency_overrides[require_csrf] = lambda: test_session
    with TestClient(app) as test_client:
        yield test_client
