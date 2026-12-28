from datetime import datetime, timedelta, timezone
from threading import Lock

from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse, MonitorState


class InMemoryMonitorRepository(MonitorRepository):
    def __init__(self):
        self._monitors: dict[int, MonitorResponse] = {}
        self._checks: list[MonitorCheckResponse] = []
        self._next_id = 1
        self._lock = Lock()

    def create(self, monitor: MonitorCreate) -> MonitorResponse:
        with self._lock:
            item = MonitorResponse(id=self._next_id, **monitor.model_dump())
            now = datetime.now(timezone.utc)
            if item.enabled:
                item.next_due_at = now + timedelta(seconds=item.interval_seconds)
                item.paused_at = None
            else:
                item.next_due_at = None
                item.paused_at = now
            self._monitors[item.id] = item
            self._next_id += 1
            return item.model_copy()

    def get_all(self) -> list[MonitorResponse]:
        with self._lock:
            return [m.model_copy() for m in self._monitors.values()]

    def get_by_id(self, monitor_id: int) -> MonitorResponse | None:
        with self._lock:
            item = self._monitors.get(monitor_id)
            return item.model_copy() if item else None

    def update(self, monitor_id: int, monitor: MonitorCreate | MonitorState, *,
               require_same_target: bool = False) -> MonitorResponse | None:
        with self._lock:
            old = self._monitors.get(monitor_id)
            if old is None:
                return None
            item = old.model_copy(update=monitor.model_dump())
            if require_same_target and item.url != old.url:
                return None
            now = datetime.now(timezone.utc)
            if not item.enabled:
                item.next_due_at = None
                item.paused_at = now if old.enabled else old.paused_at
            elif not old.enabled:
                item.paused_at = None
                item.next_due_at = now + timedelta(seconds=item.interval_seconds)
            elif old.interval_seconds == item.interval_seconds and old.url == item.url:
                item.next_due_at = old.next_due_at
            else:
                item.next_due_at = now + timedelta(seconds=item.interval_seconds)
            if old.url != item.url:
                item.status, item.last_checked_at, item.last_elapsed_ms = "pending", None, None
            self._monitors[monitor_id] = item
            return item.model_copy()

    def delete(self, monitor_id: int) -> bool:
        with self._lock:
            if self._monitors.pop(monitor_id, None) is None:
                return False
            self._checks = [c for c in self._checks if c.monitor_id != monitor_id]
            return True

    def record(self, result: MonitorCheckResponse) -> bool:
        with self._lock:
            item = self._monitors.get(result.monitor_id)
            if item is None:
                return False
            if any(c.execution_id == result.execution_id for c in self._checks):
                raise ValueError("Duplicate execution")
            self._checks.append(result.model_copy())
            if str(item.url) == result.url and (
                item.last_checked_at is None or item.last_checked_at <= result.checked_at
            ):
                item.status = "up" if result.healthy else "down"
                item.last_checked_at = result.checked_at
                item.last_elapsed_ms = result.elapsed_ms
                item.consecutive_failures = 0 if result.healthy else item.consecutive_failures + 1
            return True

    def history(self, monitor_id: int, limit: int) -> list[MonitorCheckResponse]:
        with self._lock:
            rows = [c for c in reversed(self._checks) if c.monitor_id == monitor_id]
            rows.sort(key=lambda c: c.checked_at, reverse=True)
            return [c.model_copy() for c in rows[:limit]]
