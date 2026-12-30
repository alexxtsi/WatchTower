import httpx
import pytest

from watchtower.checkers.http import check_http


@pytest.mark.parametrize(
    "status_code, expected_healthy, expected_error",
    [
        (200, True, None),
        (204, True, None),
        (301, False, "http_status"),
        (404, False, "http_status"),
        (500, False, "http_status"),
        (503, False, "http_status"),
    ]
)
def test_http_status_codes(
    status_code,
    expected_healthy,
    expected_error
):
    # Arrange
    def handler(request):
        return httpx.Response(status_code)

    transport = httpx.MockTransport(handler)

    # Act
    result = check_http(
        "https://example.com",
        address="93.184.216.34", transport=transport
    )

    # Assert
    assert result.healthy is expected_healthy
    assert result.status_code == status_code
    assert result.error == expected_error
    assert result.elapsed_ms >= 0

@pytest.mark.parametrize(
    "exception_type, expected_error",
    [
        (httpx.ReadTimeout, "timeout"),
        (httpx.ConnectTimeout, "timeout"),
        (httpx.ConnectError, "connection_error"),
        (httpx.ReadError, "request_error"),
    ]
)
def test_http_network_errors(
    exception_type,
    expected_error
):
    # Arrange
    def handler(request):
        raise exception_type(
            "Simulated network failure",
            request=request
        )

    transport = httpx.MockTransport(handler)

    # Act
    result = check_http(
        "https://example.com",
        address="93.184.216.34", transport=transport
    )

    # Assert
    assert result.healthy is False
    assert result.error == expected_error
    assert result.status_code is None
    assert result.elapsed_ms >= 0


@pytest.mark.parametrize("status,healthy", [(204, False), (404, True)])
def test_head_exact_status_and_timeout(status, healthy):
    def respond(request):
        assert request.method == "HEAD"
        assert request.extensions["timeout"]["read"] == 7
        return httpx.Response(status)

    result = check_http("https://example.com", timeout=7, method="HEAD",
                        address="93.184.216.34", expected_status_code=404, transport=httpx.MockTransport(respond))
    assert result.healthy is healthy
    assert result.status_code == status
