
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
    address: str,
    method: str = "GET",
    expected_status_code: int | None = None,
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

            original = httpx.URL(url)
            with client.stream(method, original.copy_with(host=address),
                               headers={"Host": original.netloc.decode("ascii")},
                               extensions={"sni_hostname": original.raw_host.decode("ascii").removesuffix(".")}) as response:
                status_code = response.status_code

                matches = (200 <= status_code < 300 if expected_status_code is None
                           else status_code == expected_status_code)
                if not matches:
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
