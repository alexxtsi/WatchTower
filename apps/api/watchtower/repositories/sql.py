from datetime import timedelta

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.engine import Connection, Engine

from watchtower.models import checks, monitors, scheduled_executions
from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse


class SqlMonitorRepository(MonitorRepository):
    def __init__(self, engine: Engine):
        self.engine = engine

    def create(self, monitor: MonitorCreate) -> MonitorResponse:
        values = monitor.model_dump(mode="json")
        if monitor.enabled:
            values["next_due_at"] = func.now() + timedelta(seconds=monitor.interval_seconds)
        stmt = insert(monitors).values(**values).returning(monitors)
        with self.engine.begin() as db:
            return MonitorResponse(**db.execute(stmt).mappings().one())

    def get_all(self) -> list[MonitorResponse]:
        with self.engine.connect() as db:
            rows = db.execute(select(monitors).order_by(monitors.c.id))
            return [MonitorResponse(**row) for row in rows.mappings()]

    def get_by_id(self, monitor_id: int) -> MonitorResponse | None:
        with self.engine.connect() as db:
            row = db.execute(select(monitors).where(monitors.c.id == monitor_id)).mappings().first()
            return MonitorResponse(**row) if row else None

    def update(self, monitor_id: int, monitor: MonitorCreate) -> MonitorResponse | None:
        match = monitors.c.id == monitor_id
        with self.engine.begin() as db:
            old = db.execute(select(monitors).where(match).with_for_update()).mappings().first()
            if old is None:
                return None
            values = monitor.model_dump(mode="json")
            if old["url"] != values["url"]:
                values.update(status="pending", last_checked_at=None)
            if not monitor.enabled:
                if old["enabled"]:
                    values["paused_at"] = func.now()
                values["next_due_at"] = None
            else:
                if not old["enabled"]:
                    values["paused_at"] = None
                    values["next_due_at"] = func.now() + timedelta(seconds=monitor.interval_seconds)
                elif any(old[key] != values[key] for key in ("interval_seconds", "url")):
                    values["next_due_at"] = func.now() + timedelta(seconds=monitor.interval_seconds)
            if not monitor.enabled:
                db.execute(update(scheduled_executions).where(
                    scheduled_executions.c.monitor_id == monitor_id,
                    scheduled_executions.c.state == "running",
                ).values(state="cancelled", finished_at=func.now()))
            stmt = update(monitors).where(match).values(**values).returning(monitors)
            return MonitorResponse(**db.execute(stmt).mappings().one())

    def delete(self, monitor_id: int) -> bool:
        with self.engine.begin() as db:
            return db.execute(delete(monitors).where(monitors.c.id == monitor_id)).rowcount == 1

    def record(self, result: MonitorCheckResponse) -> bool:
        match = monitors.c.id == result.monitor_id
        with self.engine.begin() as db:
            url = db.scalar(select(monitors.c.url).where(match).with_for_update())
            if url is None:
                return False
            record_observation(db, url, result)
            return True

    def history(self, monitor_id: int, limit: int) -> list[MonitorCheckResponse]:
        stmt = select(checks, scheduled_executions.c.scheduled_at).select_from(
            checks.outerjoin(scheduled_executions, checks.c.execution_id == scheduled_executions.c.execution_id)
        ).where(checks.c.monitor_id == monitor_id).order_by(
            checks.c.checked_at.desc(), checks.c.id.desc()
        ).limit(limit)
        with self.engine.connect() as db:
            return [MonitorCheckResponse(**row) for row in db.execute(stmt).mappings()]


def record_observation(db: Connection, current_url: str, result: MonitorCheckResponse) -> None:
    """Caller holds the monitor row lock for this transaction."""
    db.execute(insert(checks).values(**result.model_dump(exclude={"scheduled_at"})))
    latest = monitors.c.last_checked_at
    if current_url == result.url:
        db.execute(update(monitors).where(
            monitors.c.id == result.monitor_id, latest.is_(None) | (latest <= result.checked_at)
        ).values(status="up" if result.healthy else "down", last_checked_at=result.checked_at))
