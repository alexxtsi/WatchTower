from abc import ABC, abstractmethod

from watchtower.schemas import MonitorCreate, MonitorResponse


class MonitorRepository(ABC):

    @abstractmethod
    def create(self, monitor: MonitorCreate) -> MonitorResponse:
        pass

    @abstractmethod
    def get_all(self) -> list[MonitorResponse]:
        pass
    @abstractmethod
    def get_by_id() -> MonitorResponse | None:
        pass