from abc import ABC, abstractmethod

from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse, MonitorState


class MonitorRepository(ABC):
    @abstractmethod
    def create(self, monitor: MonitorCreate) -> MonitorResponse: ...

    @abstractmethod
    def get_all(self) -> list[MonitorResponse]: ...

    @abstractmethod
    def get_by_id(self, monitor_id: int) -> MonitorResponse | None: ...

    @abstractmethod
    def update(self, monitor_id: int, monitor: MonitorCreate | MonitorState, *,
               require_same_target: bool = False) -> MonitorResponse | None: ...

    @abstractmethod
    def delete(self, monitor_id: int) -> bool: ...

    @abstractmethod
    def record(self, result: MonitorCheckResponse) -> bool: ...

    @abstractmethod
    def history(self, monitor_id: int, limit: int) -> list[MonitorCheckResponse]: ...
