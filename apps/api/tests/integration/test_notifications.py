import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import delete, insert

from watchtower.database import engine
from watchtower.models import incidents, monitors, notification_deliveries
from watchtower.repositories.notifications import SqlNotificationRepository
from watchtower.repositories.sql import SqlMonitorRepository
from watchtower.schemas import MonitorCreate


pytestmark = pytest.mark.skipif(
    os.getenv("WT_TEST_POSTGRES") != "1", reason="needs test PostgreSQL"
)


@pytest.fixture
def fixture():
    repo = SqlMonitorRepository(engine)
    monitor = repo.create(MonitorCreate(name=f"notification-{uuid4().hex}", url="tcp://127.0.0.1:8081"))
    now = datetime.now(timezone.utc)
    with engine.begin() as db:
        result = db.execute(insert(incidents).values(
            monitor_id=monitor.id,
            status="active",
            opened_at=now,
            threshold=3,
            failure_reason="timeout",
        ).returning(incidents.c.id))
        incident_id = result.scalar_one()
    yield monitor, incident_id
    with engine.begin() as db:
        db.execute(delete(monitors).where(monitors.c.id == monitor.id))


def test_duplicate_transition_is_prevented(fixture):
    monitor, incident_id = fixture
    repository = SqlNotificationRepository(engine)

    assert repository.create_transition(incident_id, monitor.id, "incident_opened", "opened") is True
    assert repository.create_transition(incident_id, monitor.id, "incident_opened", "opened") is False


def test_attempt_records_sent_and_failed_state(fixture):
    monitor, incident_id = fixture
    repository = SqlNotificationRepository(engine)
    repository.create_transition(incident_id, monitor.id, "incident_resolved", "resolved")
    row = next(row for row in repository.due_attempts() if row["incident_id"] == incident_id)

    repository.record_attempt(row["id"], success=True)
    delivered = next(row for row in repository.list() if row.incident_id == incident_id)
    assert delivered.status == "sent"


def test_failed_attempt_remains_pending_until_limit(fixture):
    monitor, incident_id = fixture
    repository = SqlNotificationRepository(engine)
    repository.create_transition(incident_id, monitor.id, "incident_resolved", "resolved")
    row = next(row for row in repository.due_attempts() if row["incident_id"] == incident_id)

    repository.record_attempt(row["id"], success=False, error="Telegram HTTP 503")
    notification = next(row for row in repository.list() if row.incident_id == incident_id)
    assert notification.status == "pending"
    assert notification.attempt_count == 1


def test_recovery_transition_is_duplicate_prevented(fixture):
    monitor, incident_id = fixture
    repository = SqlNotificationRepository(engine)

    assert repository.create_transition(incident_id, monitor.id, "incident_resolved", "resolved") is True
    assert repository.create_transition(incident_id, monitor.id, "incident_resolved", "resolved") is False


def test_failed_attempt_reaches_bounded_limit(fixture):
    monitor, incident_id = fixture
    repository = SqlNotificationRepository(engine)
    repository.create_transition(incident_id, monitor.id, "incident_opened", "opened")
    row = next(row for row in repository.due_attempts() if row["incident_id"] == incident_id)

    for _ in range(3):
        repository.record_attempt(row["id"], success=False, error="Telegram HTTP 503")

    notification = next(row for row in repository.list() if row.incident_id == incident_id)
    assert notification.status == "failed"
    assert notification.attempt_count == 3
    assert notification.sanitized_error == "Telegram HTTP 503"
