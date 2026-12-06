from threading import Lock

from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCreate, MonitorResponse


class InMemoryMonitorRepository(MonitorRepository):

    def __init__(self):
        self._monitors: list[MonitorResponse] = []
        self._next_id = 1
        self._lock = Lock()

    def create(self, monitor: MonitorCreate) -> MonitorResponse:

        with self._lock:
            new_monitor = MonitorResponse(
                id=self._next_id,
                **monitor.model_dump()
            )

            self._monitors.append(new_monitor)
            self._next_id += 1

            return new_monitor.model_copy(deep=True)

    def get_all(self) -> list[MonitorResponse]:

        with self._lock:
            return [
                monitor.model_copy(deep=True)
                for monitor in self._monitors
            ]