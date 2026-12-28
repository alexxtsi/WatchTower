import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, update

from watchtower.database import engine
from watchtower.models import checks, incidents, incident_failures, monitors
from watchtower.repositories.sql import SqlMonitorRepository, record_observation
from watchtower.schemas import MonitorCheckResponse, MonitorCreate


pytestmark = pytest.mark.skipif(
    os.getenv("WT_TEST_POSTGRES") != "1", reason="needs test PostgreSQL"
)


def utc():
    return datetime.now(timezone.utc)


@pytest.fixture
def monitor():
    repo = SqlMonitorRepository(engine)
    item = repo.create(MonitorCreate(
        name=f"incident-test-{uuid4().hex}",
        url="tcp://127.0.0.1:8081",
        failure_threshold=3,
    ))
    yield item
    with engine.begin() as db:
        db.execute(delete(monitors).where(monitors.c.id == item.id))


def failed_result(monitor, when, value=None):
    return MonitorCheckResponse(
        execution_id=uuid4(), monitor_id=monitor.id,
        url=str(monitor.url), checked_at=when, healthy=False,
        status_code=None, elapsed_ms=1,
        error=value or "timeout",
    )


def successful_result(monitor, when):
    return MonitorCheckResponse(
        execution_id=uuid4(), monitor_id=monitor.id,
        url=str(monitor.url), checked_at=when, healthy=True,
        status_code=200, elapsed_ms=1, error=None,
    )


def record(repo, result):
    monitor = repo.get_by_id(result.monitor_id)
    if not monitor:
        return
    repo.record(result)


def test_below_at_and_above_threshold_opens_one(monitor):
    repo = SqlMonitorRepository(engine)
    first = utc()

    record(repo, failed_result(monitor, first))
    assert repo.get_by_id(monitor.id).consecutive_failures == 1
    record(repo, failed_result(monitor, first + timedelta(seconds=1)))
    assert repo.get_by_id(monitor.id).consecutive_failures == 2
    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(incidents).where(incidents.c.status == "active")) == 0

    record(repo, failed_result(monitor, first + timedelta(seconds=2)))
    record(repo, failed_result(monitor, first + timedelta(seconds=3)))
    with engine.connect() as db:
        active = db.execute(select(incidents).where(incidents.c.status == "active")).mappings().all()
        assert len(active) == 1
        assert active[0]["threshold"] == 3


def test_success_resolves_and_next_cycle_opens(monitor):
    repo = SqlMonitorRepository(engine)
    now = utc()
    for offset in range(3):
        record(repo, failed_result(monitor, now + timedelta(seconds=offset)))

    recovered = successful_result(monitor, now + timedelta(seconds=4))
    record(repo, recovered)
    with engine.connect() as db:
        active = db.scalar(select(func.count()).select_from(incidents).where(incidents.c.status == "active"))
        resolved = db.execute(select(incidents).where(incidents.c.status == "resolved")).mappings().one()
        assert active == 0
        assert resolved["recovery_execution_id"] == recovered.execution_id

    for offset in range(5, 8):
        record(repo, failed_result(monitor, now + timedelta(seconds=offset)))
    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(incidents).where(incidents.c.status == "active")) == 1
        assert db.scalar(select(func.count()).select_from(incidents)) == 2


def test_repeated_processing_is_idempotent(monitor):
    repo = SqlMonitorRepository(engine)
    result = failed_result(monitor, utc())
    record(repo, result)
    record(repo, result)

    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(checks).where(checks.c.execution_id == result.execution_id)) == 1


def test_concurrent_incident_creation_is_unique(monitor):
    repo = SqlMonitorRepository(engine)
    now = utc()
    barrier = Barrier(2)

    def persist(offset):
        barrier.wait(timeout=5)
        record(repo, failed_result(monitor, now + timedelta(seconds=offset)))

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(persist, (0, 1)))

    with engine.begin() as db:
        db.execute(update(monitors).where(monitors.c.id == monitor.id).values(consecutive_failures=3))

    def open_incident(offset):
        barrier.wait(timeout=5)
        record(repo, failed_result(monitor, now + timedelta(seconds=offset + 2)))

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(open_incident, (0, 1)))

    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(incidents).where(incidents.c.status == "active")) == 1


def test_out_of_order_success_does_not_resolve_active_incident(monitor):
    repo = SqlMonitorRepository(engine)
    now = utc()
    failures = [failed_result(monitor, now + timedelta(seconds=i)) for i in range(3)]
    for result in failures:
        record(repo, result)

    old_success = successful_result(monitor, now - timedelta(seconds=1))
    record(repo, old_success)
    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(incidents).where(incidents.c.status == "active")) == 1
        assert db.scalar(select(func.count()).select_from(incidents).where(incidents.c.status == "resolved")) == 0


def test_paused_monitor_does_not_open_incident(monitor):
    repo = SqlMonitorRepository(engine)
    repo.update(monitor.id, MonitorCreate(
        name=monitor.name,
        url=monitor.url,
        interval_seconds=monitor.interval_seconds,
        enabled=False,
        failure_threshold=3,
    ))
    now = utc()
    record(repo, failed_result(monitor, now))
    record(repo, failed_result(monitor, now + timedelta(seconds=1)))
    record(repo, failed_result(monitor, now + timedelta(seconds=2)))

    with engine.connect() as db:
        assert db.scalar(select(func.count()).select_from(incidents)) == 0
