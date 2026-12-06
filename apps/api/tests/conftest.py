
import pytest

from fastapi.testclient import TestClient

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
    with TestClient(app) as test_client:
        yield test_client
