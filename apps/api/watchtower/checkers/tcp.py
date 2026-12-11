import socket
from time import perf_counter

from pydantic import BaseModel


class TcpCheckResult(BaseModel):
    host: str
    port: int
    healthy: bool
    elapsed_ms: float
    error: str | None


def check_tcp(host: str, port: int, timeout: float = 3.0) -> TcpCheckResult:
    start = perf_counter()
    error = None

    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass  # connecting successfully is the whole check
    except ConnectionRefusedError:
        error = "connection_refused"

    except socket.timeout:
        error = "timeout"

    except OSError:
        error = "connection_error"


    return TcpCheckResult(
        host=host,
        port=port,
        healthy=error is None,
        elapsed_ms=round((perf_counter() - start) * 1000, 2),
        error=error,
    )

