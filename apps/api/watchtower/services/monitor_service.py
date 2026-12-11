from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCreate, MonitorResponse
from watchtower.checkers.http import check_http
from watchtower.schemas import MonitorCheckResponse

class TargetNotAllowedError(Exception):
    pass


ALLOWED_TARGETS = {
    "http://127.0.0.1:8081/healthy",
    "http://127.0.0.1:8081/unavailable",
    "http://127.0.0.1:8081/slow",
    "http://127.0.0.1:8081/unknown",
}

class MonitorService:

    def __init__(self, repository: MonitorRepository):
        self._repository = repository

    def create_monitor(
        self, monitor: MonitorCreate
    ) -> MonitorResponse:

        return self._repository.create(monitor)

    def get_monitors(self) -> list[MonitorResponse]:

        return self._repository.get_all()
    
    def get_monitor(self, monitor_id: int) -> MonitorResponse | None:
        return self._repository.get_by_id(monitor_id)

    def run_check(self, monitor_id: int) -> MonitorCheckResponse | None:
        monitor = self._repository.get_by_id(monitor_id)
    
        if monitor is None:
            return None
    
        url = str(monitor.url)
    
        if url not in ALLOWED_TARGETS:
            raise TargetNotAllowedError(url)
    
        result = check_http(url)
    
        return MonitorCheckResponse(
            monitor_id=monitor.id,
            healthy=result.healthy,
            status_code=result.status_code,
            elapsed_ms=result.elapsed_ms,
            error=result.error
        )