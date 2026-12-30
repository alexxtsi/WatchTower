from datetime import datetime, timezone
from uuid import UUID, uuid4

from watchtower.checkers.http import check_http
from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse, MonitorState
from watchtower.security.targets import ExecutionContext, TargetAuthorizationService, TargetNotAllowedError


class MonitorPausedError(Exception):
    pass


class MonitorService:
    def __init__(self, repository: MonitorRepository, policy: TargetAuthorizationService | None = None):
        self._repository = repository
        self.policy = policy or TargetAuthorizationService()

    def create_monitor(self, monitor: MonitorCreate, *, principal: str | None = None) -> MonitorResponse:
        self.policy.authorize(str(monitor.url), ExecutionContext(principal=principal))
        return self._repository.create(monitor)

    def get_monitors(self) -> list[MonitorResponse]:
        return [self._describe(monitor) for monitor in self._repository.get_all()]

    def _describe(self, monitor: MonitorResponse) -> MonitorResponse:
        try:
            authorize_monitor(monitor, self.policy)
        except TargetNotAllowedError as exc:
            monitor.policy_blocked = str(exc)
        return monitor

    def get_monitor(self, monitor_id: int) -> MonitorResponse | None:
        monitor = self._repository.get_by_id(monitor_id)
        return self._describe(monitor) if monitor else None

    def update_monitor(self, monitor_id: int, monitor: MonitorCreate | MonitorState, *,
                       principal: str | None = None) -> MonitorResponse | None:
        if isinstance(monitor, MonitorCreate):
            self.policy.authorize(str(monitor.url), ExecutionContext(monitor_id, principal))
        updated = self._repository.update(monitor_id, monitor)
        return self._describe(updated) if updated else None

    def delete_monitor(self, monitor_id: int) -> bool:
        return self._repository.delete(monitor_id)

    def history(self, monitor_id: int, limit: int) -> list[MonitorCheckResponse] | None:
        if self._repository.get_by_id(monitor_id) is None:
            return None
        return self._repository.history(monitor_id, limit)

    def run_check(self, monitor_id: int, *, principal: str | None = None) -> MonitorCheckResponse | None:
        monitor = self._repository.get_by_id(monitor_id)
        if monitor is None:
            return None
        if not monitor.enabled:
            raise MonitorPausedError()

        observation = check_target(monitor, uuid4(), self.policy, principal=principal)
        return observation if self._repository.record(observation) else None


def authorize_monitor(monitor: MonitorResponse, policy: TargetAuthorizationService,
                      principal: str | None = None) -> str:
    if monitor.requires_review:
        raise TargetNotAllowedError("Review this pre-WT-210 monitor and save an authorized HTTP(S) target. "
                                    "Loopback and TCP targets must be replaced.", "review_required")
    return policy.authorize(str(monitor.url), ExecutionContext(monitor.id, principal))


def check_target(monitor: MonitorResponse, execution_id: UUID,
                 policy: TargetAuthorizationService | None = None, *, principal: str | None = None) -> MonitorCheckResponse:
    url = str(monitor.url)
    address = authorize_monitor(monitor, policy or TargetAuthorizationService(), principal)
    result = check_http(url, address=address, timeout=monitor.timeout_seconds, method=monitor.method,
                        expected_status_code=monitor.expected_status_code)

    return MonitorCheckResponse(
        execution_id=execution_id, monitor_id=monitor.id, url=url,
        checked_at=datetime.now(timezone.utc), healthy=result.healthy,
        status_code=result.status_code, elapsed_ms=result.elapsed_ms, error=result.error,
    )
