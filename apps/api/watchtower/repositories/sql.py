from datetime import timedelta

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection, Engine

from watchtower.models import (
    checks,
    incident_failures,
    incidents,
    notification_deliveries,
    monitors,
    scheduled_executions,
)
from watchtower.repositories.base import MonitorRepository
from watchtower.schemas import MonitorCheckResponse, MonitorCreate, MonitorResponse, MonitorState
from watchtower.services.incident_policy import should_open_incident


class SqlMonitorRepository(MonitorRepository):
    def __init__(self, engine: Engine):
        self.engine = engine

    def create(self, monitor: MonitorCreate) -> MonitorResponse:
        values = monitor.model_dump(mode="json")
        if monitor.enabled:
            values["next_due_at"] = func.now() + timedelta(seconds=monitor.interval_seconds)
        else:
            values["paused_at"] = func.now()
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

    def update(self, monitor_id: int, monitor: MonitorCreate | MonitorState, *,
               require_same_target: bool = False) -> MonitorResponse | None:
        match = monitors.c.id == monitor_id
        with self.engine.begin() as db:
            old = db.execute(select(monitors).where(match).with_for_update()).mappings().first()
            if old is None:
                return None
            values = monitor.model_dump(mode="json")
            if old["url"] != values.get("url", old["url"]):
                if require_same_target:
                    return None
                values.update(status="pending", last_checked_at=None, last_elapsed_ms=None)
            interval = timedelta(seconds=values.get("interval_seconds", old["interval_seconds"]))
            if not monitor.enabled:
                if old["enabled"]:
                    values["paused_at"] = func.now()
                values["next_due_at"] = None
            else:
                if not old["enabled"]:
                    values["paused_at"] = None
                    values["next_due_at"] = func.now() + interval
                elif any(key in values and old[key] != values[key] for key in ("interval_seconds", "url")):
                    values["next_due_at"] = func.now() + interval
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


def create_notification(
    db: Connection,
    incident_id: int,
    monitor_id: int,
    event: str,
    message: str,
) -> None:
    transition_key = f"{event}:{incident_id}"
    db.execute(pg_insert(notification_deliveries).values(
        transition_key=transition_key,
        incident_id=incident_id,
        monitor_id=monitor_id,
        event=event,
        message=message,
        status="pending",
        attempt_count=0,
        created_at=func.now(),
    ).on_conflict_do_nothing(index_elements=["transition_key"]))


def record_observation(db: Connection, current_url: str, result: MonitorCheckResponse) -> None:
    """Caller holds the monitor row lock for this transaction."""
    duplicate = db.scalar(select(checks.c.id).where(
        checks.c.execution_id == result.execution_id
    ))
    if duplicate is not None:
        return
    db.execute(insert(checks).values(**result.model_dump(exclude={"scheduled_at"})))
    latest = monitors.c.last_checked_at
    if current_url == result.url:
        db.execute(update(monitors).where(
            monitors.c.id == result.monitor_id, latest.is_(None) | (latest <= result.checked_at)
        ).values(status="up" if result.healthy else "down", last_checked_at=result.checked_at,
                 last_elapsed_ms=result.elapsed_ms))
    evaluate_incident(db, result)


def evaluate_incident(db: Connection, result: MonitorCheckResponse) -> None:
    monitor = db.execute(select(monitors).where(
        monitors.c.id == result.monitor_id
    ).with_for_update()).mappings().first()
    if monitor is None or not monitor["enabled"]:
        return

    # Evaluate in result-time order, not insertion order. This makes delayed duplicates harmless.
    ordered = db.execute(
        select(checks)
        .where(checks.c.monitor_id == result.monitor_id)
        .order_by(checks.c.checked_at.desc(), checks.c.id.desc())
    ).mappings().all()
    newest = ordered
    latest_result = newest[0] if newest else None
    is_latest = latest_result is not None and (
        result.checked_at > latest_result["checked_at"]
        or (
            result.checked_at == latest_result["checked_at"]
            and str(result.execution_id) == str(latest_result["execution_id"])
        )
    )
    consecutive = 0
    for row in newest:
        if row["healthy"]:
            break
        consecutive += 1

    active = db.execute(
        select(incidents).where(
            incidents.c.monitor_id == result.monitor_id,
            incidents.c.status == "active",
        ).with_for_update()
    ).mappings().first()

    if result.healthy:
        if is_latest:
            db.execute(update(monitors).where(monitors.c.id == result.monitor_id).values(
                consecutive_failures=0
            ))
        if active and is_latest:
            db.execute(update(incidents).where(incidents.c.id == active["id"]).values(
                status="resolved",
                recovered_at=result.checked_at,
                recovery_execution_id=result.execution_id,
            ))
            create_notification(
                db,
                incident_id=active["id"],
                monitor_id=result.monitor_id,
                event="incident_resolved",
                message=f"Incident resolved for monitor {monitor['name']}",
            )
        return

    if is_latest:
        db.execute(update(monitors).where(monitors.c.id == result.monitor_id).values(
            consecutive_failures=consecutive
        ))
    threshold = monitor["failure_threshold"]
    if is_latest and should_open_incident(consecutive, threshold) and active is None:
        db.execute(insert(incidents).values(
            monitor_id=result.monitor_id,
            status="active",
            opened_at=result.checked_at,
            threshold=threshold,
            opening_execution_id=result.execution_id,
            failure_reason=result.error,
        ))
        incident_id = db.scalar(
            select(incidents.c.id).where(
                incidents.c.monitor_id == result.monitor_id,
                incidents.c.status == "active",
            )
        )
        create_notification(
            db,
            incident_id=incident_id,
            monitor_id=result.monitor_id,
            event="incident_opened",
            message=f"Incident opened for monitor {monitor['name']}: {result.error or 'check failed'}",
        )
        for row in newest[:consecutive]:
            existing = db.scalar(select(incident_failures.c.execution_id).where(
                incident_failures.c.incident_id == incident_id,
                incident_failures.c.execution_id == row["execution_id"],
            ))
            if existing is None:
                db.execute(insert(incident_failures).values(
                    incident_id=incident_id,
                    execution_id=row["execution_id"],
                ))
