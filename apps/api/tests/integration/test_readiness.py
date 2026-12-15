from unittest.mock import MagicMock

from watchtower.database import get_db
from sqlalchemy.exc import SQLAlchemyError


def test_readiness_success(client):
    # Arrange
    mock_session = MagicMock()

    client.app.dependency_overrides[get_db] = (lambda: mock_session )

    try:
        # Act
        response = client.get("/health/ready")

        # Assert
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}

        mock_session.execute.assert_called_once()

    finally:
        client.app.dependency_overrides.pop(get_db, None)


def test_readiness_database_unavailable(client):
    # Arrange
    mock_session = MagicMock()
    client.app.dependency_overrides[get_db] = (lambda: mock_session)

    try:
        # Act
        mock_session.execute.side_effect = SQLAlchemyError("Simulated database outage")
        response = client.get("/health/ready")

        # Assert
        assert response.status_code == 503
        assert response.json() == {"detail": "Database unavailable"}
        mock_session.execute.assert_called_once()

    finally:
        client.app.dependency_overrides.pop(get_db, None)
