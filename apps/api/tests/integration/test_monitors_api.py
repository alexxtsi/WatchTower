
import pytest


BASE_URL = "/api/v1/monitors"


def test_health_endpoint(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_get_empty_monitors(client):
    response = client.get(BASE_URL)

    assert response.status_code == 200
    assert response.json() == []


def test_create_monitor(client):
    payload = {
        "name": "Google",
        "url": "https://google.com",
        "interval_seconds": 120,
        "enabled": False
    }

    response = client.post(BASE_URL, json=payload)

    assert response.status_code == 201

    data = response.json()

    assert data["id"] == 1
    assert data["name"] == "Google"
    assert data["url"] == "https://google.com/"
    assert data["interval_seconds"] == 120
    assert data["enabled"] is False
    assert data["status"] == "pending"


def test_created_monitor_is_retrievable(client):
    payload = {
        "name": "Google",
        "url": "https://google.com"
    }

    create_response = client.post(
        BASE_URL, json=payload
    )

    assert create_response.status_code == 201

    response = client.get(BASE_URL)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0] == create_response.json()


def test_create_multiple_monitors(client):
    first = client.post(
        BASE_URL,
        json={
            "name": "Google",
            "url": "https://google.com"
        }
    )

    second = client.post(
        BASE_URL,
        json={
            "name": "Facebook",
            "url": "https://facebook.com"
        }
    )

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get(BASE_URL)

    assert response.status_code == 200

    monitors = response.json()

    assert len(monitors) == 2
    assert len({m["id"] for m in monitors}) == 2


@pytest.mark.parametrize(
    "payload, invalid_field",
    [
        (
            {"url": "https://google.com"},
            "name"
        ),
        (
            {"name": "Google"},
            "url"
        ),
        (
            {
                "name": "Google",
                "url": "invalid-url"
            },
            "url"
        ),
        (
            {
                "name": "Google",
                "url": "https://google.com",
                "interval_seconds": 9
            },
            "interval_seconds"
        ),
        (
            {
                "name": "Google",
                "url": "https://google.com",
                "interval_seconds": 3601
            },
            "interval_seconds"
        )
    ]
)
def test_invalid_monitor_payload(
    client, payload, invalid_field
):
    response = client.post(BASE_URL, json=payload)

    assert response.status_code == 422

    errors = response.json()["detail"]

    assert any(
        error["loc"] == ["body", invalid_field]
        for error in errors
    )

    # Invalid requests must not modify storage.
    response = client.get(BASE_URL)

    assert response.status_code == 200
    assert response.json() == []


def test_unknown_endpoint(client):
    response = client.get("/unknown")

    assert response.status_code == 404


def test_unsupported_http_method(client):
    response = client.post("/health/live")

    assert response.status_code == 405
