from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine

from watchtower.models import monitors, notification_deliveries
from watchtower.schemas import NotificationResponse


class SqlNotificationRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def create_transition(
        self,
        incident_id: int,
        monitor_id: int,
        event: str,
        message: str,
    ) -> bool:
        transition_key = f"{event}:{incident_id}"
        with self.engine.begin() as db:
            inserted = db.execute(pg_insert(notification_deliveries).values(
                transition_key=transition_key,
                incident_id=incident_id,
                monitor_id=monitor_id,
                event=event,
                message=message,
                status="pending",
                attempt_count=0,
                created_at=datetime.now(timezone.utc),
            ).on_conflict_do_nothing(
                index_elements=["transition_key"]
            ).returning(notification_deliveries.c.id)).scalar_one_or_none()
            return inserted is not None

    def create_test(self, message: str) -> NotificationResponse:
        now = datetime.now(timezone.utc)
        with self.engine.begin() as db:
            result = db.execute(insert(notification_deliveries).values(
                transition_key=f"test:{uuid4()}",
                incident_id=None,
                monitor_id=None,
                event="test",
                message=message,
                status="pending",
                attempt_count=0,
                created_at=now,
            ).returning(notification_deliveries))
            row = result.mappings().one()
            return to_notification_response(row)

    def list(self) -> list[NotificationResponse]:
        stmt = select(notification_deliveries, monitors.c.name).outerjoin(
            monitors,
            notification_deliveries.c.monitor_id == monitors.c.id,
        ).order_by(notification_deliveries.c.created_at.desc(), notification_deliveries.c.id.desc())
        with self.engine.connect() as db:
            return [to_notification_response(row) for row in db.execute(stmt).mappings()]

    def due_attempts(self, max_attempts: int = 3) -> list[dict]:
        with self.engine.connect() as db:
            rows = db.execute(select(notification_deliveries).where(
                notification_deliveries.c.status == "pending",
                notification_deliveries.c.attempt_count < max_attempts,
            ).order_by(notification_deliveries.c.created_at, notification_deliveries.c.id)).mappings()
            return [dict(row) for row in rows]

    def record_attempt(
        self,
        notification_id: int,
        success: bool,
        error: str | None = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        with self.engine.begin() as db:
            row = db.execute(select(notification_deliveries).where(
                notification_deliveries.c.id == notification_id
            ).with_for_update()).mappings().first()
            if row is None:
                return
            next_attempt = row["attempt_count"] + 1
            values = {
                "attempt_count": next_attempt,
                "last_attempt_at": now,
                "sanitized_error": error,
            }
            if success:
                values.update(status="sent", sent_at=now)
            elif next_attempt >= 3:
                values.update(status="failed")
            db.execute(update(notification_deliveries).where(
                notification_deliveries.c.id == notification_id
            ).values(**values))


def to_notification_response(row) -> "NotificationResponse":
    monitor_name = row.get("name")
    return NotificationResponse(
        id=row["id"],
        incident_id=row["incident_id"],
        monitor_id=row["monitor_id"],
        monitor_name=monitor_name,
        event=row["event"],
        status=row["status"],
        attempt_count=row["attempt_count"],
        created_at=row["created_at"],
        sent_at=row["sent_at"],
        last_attempt_at=row["last_attempt_at"],
        sanitized_error=row["sanitized_error"],
    )
