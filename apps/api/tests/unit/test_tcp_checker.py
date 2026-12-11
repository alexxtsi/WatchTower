import socket
from unittest.mock import MagicMock

import pytest

from watchtower.checkers.tcp import check_tcp


def test_tcp_success(monkeypatch):

    # Arrange
    mock_connection = MagicMock()

    monkeypatch.setattr(
        socket,
        "create_connection",
        mock_connection
    )

    # Act
    result = check_tcp("127.0.0.1", 8081)

    # Assert
    assert result.healthy is True
    assert result.error is None
    assert result.elapsed_ms >= 0
    assert result.host == "127.0.0.1"
    assert result.port == 8081

    mock_connection.assert_called_once_with(
        ("127.0.0.1", 8081),
        timeout=3.0
    )

@pytest.mark.parametrize(
    "exception_type, expected_error",
    [
        (ConnectionRefusedError, "connection_refused"),
        (socket.timeout, "timeout"),
        (OSError, "connection_error"),
    ]
)
def test_tcp_connection_failure(
    monkeypatch,
    exception_type,
    expected_error
):
    # Arrange
    mock_connection = MagicMock(side_effect=exception_type)

    monkeypatch.setattr(
        socket,
        "create_connection",
        mock_connection
    )

    # Act
    result = check_tcp("127.0.0.1", 8081)

    # Assert
    assert result.healthy is False
    assert result.error == expected_error
    assert result.elapsed_ms >= 0
    assert result.host == "127.0.0.1"
    assert result.port == 8081

    mock_connection.assert_called_once_with(
        ("127.0.0.1", 8081),
        timeout=3.0
    )
