from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, insert, select, update
from sqlalchemy.engine import Engine

from watchtower.models import monitors, scheduled_executions as runs
from watchtower.repositories.sql import record_observation
from watchtower.schemas import MonitorCheckResponse, MonitorResponse


LEASE = timedelta(seconds=60)
MAX_ATTEMPTS = 2


def latest_due_slot(due: datetime, now: datetime, interval_seconds: int) -> datetime:
    """Called only for a due monitor; keep the cadence anchored to its old deadline."""
    interval = timedelta(seconds=interval_seconds)
    return due + ((now - due) // interval) * interval


@dataclass(frozen=True)
class Claim:
    monitor: MonitorResponse
    execution_id: UUID
    scheduled_at: datetime
    attempt: int


class SqlScheduleRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def claim(self) -> Claim | None:
        # All writers lock the monitor first, including edits, deletion and completion.
        active = runs.c.state == "running"
        eligible_at = func.coalesce(runs.c.started_at + LEASE, monitors.c.next_due_at)
        candidate = select(monitors).select_from(monitors.outerjoin(
            runs, (runs.c.monitor_id == monitors.c.id) & active
        )).where(
            monitors.c.enabled,
            monitors.c.next_due_at.is_not(None),
            eligible_at <= func.now(),
        ).order_by(
            eligible_at, monitors.c.id
        ).limit(1).with_for_update(of=monitors, skip_locked=True)
        with self.engine.begin() as db:
            row = db.execute(candidate).mappings().first()
            if row is None:
                return None
            monitor = MonitorResponse(**row)
            if not monitor.enabled or monitor.next_due_at is None:
                return None
            now = db.scalar(select(func.now()))
            running = db.execute(select(runs).where(
                runs.c.monitor_id == monitor.id, active
            )).mappings().first()
            if running:
                if running.started_at + LEASE > now:
                    return None
                run = update(runs).where(runs.c.execution_id == running.execution_id)
                if running.attempt >= MAX_ATTEMPTS:
                    db.execute(run.values(state="interrupted", finished_at=now))
                    return None
                attempt = running.attempt + 1
                db.execute(run.values(started_at=now, attempt=attempt))
                return Claim(monitor, running.execution_id, running.scheduled_at, attempt)

            if monitor.next_due_at is None or monitor.next_due_at > now:
                return None
            slot = latest_due_slot(monitor.next_due_at, now, monitor.interval_seconds)
            execution_id = uuid4()
            db.execute(insert(runs).values(
                monitor_id=monitor.id, execution_id=execution_id, scheduled_at=slot,
                state="running", started_at=now, attempt=1,
            ))
            db.execute(update(monitors).where(monitors.c.id == monitor.id).values(
                next_due_at=slot + timedelta(seconds=monitor.interval_seconds)
            ))
            return Claim(monitor, execution_id, slot, 1)

    def finish(self, claim: Claim, result: MonitorCheckResponse | None) -> None:
        with self.engine.begin() as db:
            monitor_row = db.execute(select(monitors).where(
                monitors.c.id == claim.monitor.id
            ).with_for_update()).mappings().first()
            if monitor_row is None:
                return
            if not monitor_row["enabled"]:
                db.execute(update(runs).where(
                    runs.c.execution_id == claim.execution_id,
                    runs.c.state == "running",
                    runs.c.attempt == claim.attempt,
                ).values(state="cancelled", finished_at=func.now()))
                return
            url = monitor_row["url"]
            # This conditional transition fences stale attempts and makes replay a no-op.
            changed = db.execute(update(runs).where(
                runs.c.execution_id == claim.execution_id, runs.c.state == "running",
                runs.c.attempt == claim.attempt,
            ).values(state="completed" if result is not None else "failed", finished_at=func.now()))
            if changed.rowcount and result is not None:
                record_observation(db, url, result)
