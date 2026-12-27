from unittest.mock import Mock

import httpx
import pytest

from watchtower.notifications.telegram import sanitize_error, send_telegram


def test_sanitizes_bot_token(monkeypatch):
    token = "123456789:abcdefghijklmnopqrstuvwxyz123456789"
    error = f"request to https://api.telegram.org/bot{token}/sendMessage failed"
    assert token not in sanitize_error(error)
    assert "[REDACTED]" in sanitize_error(error)


def test_sanitizes_configured_secret():
    secret = "arbitrary/secret?value"
    assert secret not in sanitize_error(f"failed with {secret}", secret)


def test_telegram_success(monkeypatch):
    response = httpx.Response(200)
    client = Mock()
    client.post.return_value = response
    client_context = Mock()
    client_context.__enter__ = Mock(return_value=client)
    client_context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr("watchtower.notifications.telegram.httpx.Client", lambda **_: client_context)

    send_telegram("synthetic-token", "123", "test")
    client.post.assert_called_once()


def test_telegram_http_failure_is_transient(monkeypatch):
    response = httpx.Response(503)
    client = Mock()
    client.post.return_value = response
    client_context = Mock()
    client_context.__enter__ = Mock(return_value=client)
    client_context.__exit__ = Mock(return_value=False)
    monkeypatch.setattr("watchtower.notifications.telegram.httpx.Client", lambda **_: client_context)

    with pytest.raises(RuntimeError, match="Telegram HTTP 503"):
        send_telegram("synthetic-token", "123", "test")
