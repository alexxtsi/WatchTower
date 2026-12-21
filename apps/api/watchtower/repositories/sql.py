from sqlalchemy import delete, insert, select, update
from sqlalchemy.engine import Engine

from watchtower.models import checks, monitors
from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse


class SqlMonitorRepository(MonitorRepository):
    def __init__(self, engine: Engine):
        self.engine = engine

    def create(self, monitor: MonitorCreate) -> MonitorResponse:
        stmt = insert(monitors).values(**monitor.model_dump(mode="json")).returning(monitors)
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
            url = db.scalar(select(monitors.c.url).where(match).with_for_update())
            if url is None:
                return None
            values = monitor.model_dump(mode="json")
            if url != values["url"]:
                values.update(status="pending", last_checked_at=None)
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
            db.execute(insert(checks).values(**result.model_dump()))
            # An older or retargeted check must not replace the current status.
            latest = monitors.c.last_checked_at
            if url == result.url:
                db.execute(update(monitors).where(
                    match, latest.is_(None) | (latest <= result.checked_at)
                ).values(status="up" if result.healthy else "down", last_checked_at=result.checked_at))
            return True

    def history(self, monitor_id: int, limit: int) -> list[MonitorCheckResponse]:
        stmt = select(checks).where(checks.c.monitor_id == monitor_id).order_by(
            checks.c.checked_at.desc(), checks.c.id.desc()
        ).limit(limit)
        with self.engine.connect() as db:
            return [MonitorCheckResponse(**row) for row in db.execute(stmt).mappings()]
