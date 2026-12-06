from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCreate, MonitorResponse


class MonitorService:

    def __init__(self, repository: MonitorRepository):
        self._repository = repository

    def create_monitor(
        self, monitor: MonitorCreate
    ) -> MonitorResponse:

        return self._repository.create(monitor)

    def get_monitors(self) -> list[MonitorResponse]:

        return self._repository.get_all()