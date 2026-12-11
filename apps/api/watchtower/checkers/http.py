
from time import perf_counter

import httpx
from pydantic import BaseModel


class HttpCheckResult(BaseModel):
    url: str
    healthy: bool
    status_code: int | None
    elapsed_ms: float
    error: str | None


def check_http(
    url: str,
    timeout: float = 3.0,
    *,
    transport: httpx.BaseTransport | None = None
) -> HttpCheckResult:

    start = perf_counter()

    status_code = None
    error = None

    try:
        with httpx.Client(
            transport=transport,
            timeout=timeout,
            follow_redirects=False,
            trust_env=False
        ) as client:

            with client.stream("GET", url) as response:
                status_code = response.status_code

                if not 200 <= status_code < 300:
                    error = "http_status"

    except httpx.TimeoutException:
        error = "timeout"

    except httpx.ConnectError:
        error = "connection_error"

    except httpx.RequestError:
        error = "request_error"

    elapsed_ms = (perf_counter() - start) * 1000

    return HttpCheckResult(
        url=url,
        healthy=error is None,
        status_code=status_code,
        elapsed_ms=round(elapsed_ms, 2),
        error=error
    )
