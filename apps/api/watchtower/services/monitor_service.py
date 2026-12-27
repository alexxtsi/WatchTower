from datetime import datetime, timezone
from uuid import UUID, uuid4

from watchtower.checkers.http import check_http
from watchtower.checkers.tcp import check_tcp
from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse


class TargetNotAllowedError(Exception):
    pass


class MonitorPausedError(Exception):
    pass


ALLOWED_TARGETS = {
    "http://127.0.0.1:8081/healthy",
    "http://127.0.0.1:8081/unavailable",
    "http://127.0.0.1:8081/slow",
    "http://127.0.0.1:8081/unknown",
    "tcp://127.0.0.1:8081",
}


class MonitorService:
    def __init__(self, repository: MonitorRepository):
        self._repository = repository

    def create_monitor(self, monitor: MonitorCreate) -> MonitorResponse:
        return self._repository.create(monitor)

    def get_monitors(self) -> list[MonitorResponse]:
        return self._repository.get_all()

    def get_monitor(self, monitor_id: int) -> MonitorResponse | None:
        return self._repository.get_by_id(monitor_id)

    def update_monitor(self, monitor_id: int, monitor: MonitorCreate) -> MonitorResponse | None:
        return self._repository.update(monitor_id, monitor)

    def delete_monitor(self, monitor_id: int) -> bool:
        return self._repository.delete(monitor_id)

    def history(self, monitor_id: int, limit: int) -> list[MonitorCheckResponse] | None:
        if self.get_monitor(monitor_id) is None:
            return None
        return self._repository.history(monitor_id, limit)

    def run_check(self, monitor_id: int) -> MonitorCheckResponse | None:
        monitor = self.get_monitor(monitor_id)
        if monitor is None:
            return None
        if not monitor.enabled:
            raise MonitorPausedError()

        observation = check_target(monitor, uuid4())
        return observation if self._repository.record(observation) else None


def check_target(monitor: MonitorResponse, execution_id: UUID) -> MonitorCheckResponse:
    url = str(monitor.url)
    if url not in ALLOWED_TARGETS:
        raise TargetNotAllowedError()

    if monitor.url.scheme == "tcp":
        result = check_tcp(monitor.url.host, monitor.url.port)
        status_code = None
    else:
        result = check_http(url)
        status_code = result.status_code

    return MonitorCheckResponse(
        execution_id=execution_id, monitor_id=monitor.id, url=url,
        checked_at=datetime.now(timezone.utc), healthy=result.healthy,
        status_code=status_code, elapsed_ms=result.elapsed_ms, error=result.error,
    )
