from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from watchtower.models import incidents, monitors
from watchtower.schemas import IncidentResponse


class SqlIncidentRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def list(self, status: str | None = None) -> list[IncidentResponse]:
        stmt = select(incidents, monitors.c.name).join(
            monitors, incidents.c.monitor_id == monitors.c.id
        )
        if status:
            stmt = stmt.where(incidents.c.status == status)
        stmt = stmt.order_by(incidents.c.opened_at.desc(), incidents.c.id.desc())
        with self.engine.connect() as db:
            rows = db.execute(stmt).mappings()
            return [to_incident_response(row) for row in rows]

    def active_count(self) -> int:
        with self.engine.connect() as db:
            return db.scalar(
                select(func.count()).select_from(incidents).where(
                    incidents.c.status == "active"
                )
            ) or 0


def to_incident_response(row) -> IncidentResponse:
    duration = None
    if row["recovered_at"]:
        duration = (row["recovered_at"] - row["opened_at"]).total_seconds()
    return IncidentResponse(
        id=row["id"],
        monitor_id=row["monitor_id"],
        monitor_name=row["name"],
        status=row["status"],
        opened_at=row["opened_at"],
        recovered_at=row["recovered_at"],
        threshold=row["threshold"],
        failure_reason=row["failure_reason"],
        opening_execution_id=row["opening_execution_id"],
        recovery_execution_id=row["recovery_execution_id"],
        duration_seconds=duration,
    )
