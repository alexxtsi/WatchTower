import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateSchema, DropSchema

from watchtower.checkers.http import HttpCheckResult
from watchtower.database import engine
from watchtower.models import checks, incidents, metadata, monitors, scheduled_executions as runs
from watchtower.repositories.schedule import LEASE, SqlScheduleRepository
from watchtower.repositories.sql import SqlMonitorRepository
from watchtower.repositories.approved_targets import ApprovedTargetRepository
from watchtower.security.targets import TargetAuthorizationService, TargetNotAllowedError
from watchtower.scheduler import run_one
from watchtower.schemas import MonitorCheckResponse, MonitorCreate
from watchtower.services import monitor_service
from watchtower.services.monitor_service import MonitorService, check_target


pytestmark = pytest.mark.skipif(os.getenv("WT_TEST_POSTGRES") != "1", reason="needs test PostgreSQL")
URL = "http://93.184.216.34:8000/healthy"


@pytest.fixture
def database():
    # Workers use independent committed transactions; isolate their entire due queue.
    schema = "scheduler_test_" + uuid4().hex
    isolated = engine.execution_options(schema_translate_map={None: schema})
    with isolated.begin() as db:
        db.execute(CreateSchema(schema))
    try:
        with isolated.begin() as db:
            metadata.create_all(db)
        yield isolated
    finally:
        with isolated.begin() as db:
            db.execute(DropSchema(schema, cascade=True, if_exists=True))


@pytest.fixture
def due(database):
    monitor = SqlMonitorRepository(database).create(MonitorCreate(name="Lab", url=URL))
    with database.begin() as db:
        # Five missed intervals and 55 seconds into the latest slot.
        first = db.scalar(update(monitors).where(monitors.c.id == monitor.id).values(
            next_due_at=func.now() - timedelta(seconds=355)
        ).returning(monitors.c.next_due_at))
    return monitor.id, first


def expire_claim(database):
    with database.begin() as db:
        db.execute(update(runs).where(runs.c.state == "running").values(
            started_at=func.now() - LEASE
        ))


def test_concurrent_claims_coalesce_and_slot_is_unique(database, due):
    monitor_id, first = due
    barrier = Barrier(2)

    def claim():
        barrier.wait(timeout=5)
        return SqlScheduleRepository(database).claim()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(claim) for _ in range(2)]
        assert sum(f.result() is not None for f in futures) == 1

    with database.connect() as db:
        run = db.execute(select(runs)).mappings().one()
        assert run.scheduled_at == first + timedelta(minutes=5)
        assert db.scalar(select(monitors.c.next_due_at)) == run.scheduled_at + timedelta(minutes=1)
    # Terminal state avoids the separate one-running-execution constraint.
    with pytest.raises(IntegrityError), database.begin() as db:
        db.execute(insert(runs).values(monitor_id=monitor_id, execution_id=uuid4(),
                   scheduled_at=run.scheduled_at, started_at=run.started_at,
                   finished_at=run.started_at, attempt=1, state="completed"))


def test_restart_reuses_identity_and_fences_stale_and_duplicate_results(database, due, monkeypatch):
    repo = SqlScheduleRepository(database)
    original = repo.claim()
    expire_claim(database)
    restarted = SqlScheduleRepository(database)
    retry = restarted.claim()
    assert retry.execution_id == original.execution_id
    assert retry.attempt == 2
    monkeypatch.setattr(monitor_service, "check_http", Mock(return_value=HttpCheckResult(
        url=URL, healthy=True, status_code=200, elapsed_ms=2, error=None
    )))
    result = check_target(retry.monitor, retry.execution_id)
    repo.finish(original, result)
    assert SqlMonitorRepository(database).history(due[0], 10) == []
    restarted.finish(retry, result)
    restarted.finish(retry, result)
    history = SqlMonitorRepository(database).history(due[0], 10)
    assert [row.execution_id for row in history] == [retry.execution_id]
    assert history[0].scheduled_at == due[1] + timedelta(minutes=5)


def test_second_interruption_is_terminal(database, due):
    repo = SqlScheduleRepository(database)
    repo.claim()
    expire_claim(database)
    repo.claim()
    expire_claim(database)
    assert repo.claim() is None
    with database.connect() as db:
        row = db.execute(select(runs)).mappings().one()
        assert (row.state, row.attempt) == ("interrupted", 2)
        assert row.finished_at is not None


def test_locked_monitor_does_not_block_other_due_work(database, due):
    other = SqlMonitorRepository(database).create(MonitorCreate(name="Other", url=URL))
    with database.begin() as db:
        db.execute(update(monitors).where(monitors.c.id == other.id).values(next_due_at=func.now()))
    with database.begin() as db:
        db.execute(select(monitors.c.id).where(monitors.c.id == due[0]).with_for_update())
        assert SqlScheduleRepository(database).claim().monitor.id == other.id


@pytest.mark.parametrize("healthy,status,error", [(True, 200, None), (False, 503, "http_status")])
def test_scheduled_and_manual_share_history_not_cadence(database, due, monkeypatch, healthy, status, error):
    monkeypatch.setattr(monitor_service, "check_http", Mock(return_value=HttpCheckResult(
        url=URL, healthy=healthy, status_code=status, elapsed_ms=1, error=error
    )))
    repo = SqlMonitorRepository(database)
    assert run_one(SqlScheduleRepository(database))
    monitor = repo.get_by_id(due[0])
    assert monitor.status == ("up" if healthy else "down")
    MonitorService(repo).run_check(monitor.id)
    assert repo.get_by_id(monitor.id).next_due_at == monitor.next_due_at
    manual, automatic = repo.history(monitor.id, 10)
    assert manual.scheduled_at is None
    assert automatic.scheduled_at is not None and automatic.status_code == status
    with database.connect() as db:
        execution = db.execute(select(runs).where(runs.c.execution_id == automatic.execution_id)).mappings().one()
        assert execution.state == "completed"
        assert execution.finished_at is not None


def test_pause_persists_and_resume_starts_only_future_cadence(database, due):
    repo = SqlMonitorRepository(database)
    paused = repo.update(due[0], MonitorCreate(name="Lab", url=URL, enabled=False))

    assert paused.paused_at is not None
    assert paused.next_due_at is None
    assert SqlScheduleRepository(database).claim() is None

    persisted = repo.get_by_id(due[0])
    assert persisted.enabled is False
    assert persisted.status == "pending"

    resumed = repo.update(due[0], MonitorCreate(name="Lab", url=URL, enabled=True))
    assert resumed.paused_at is None
    assert resumed.next_due_at is not None


def test_pause_skips_due_work_after_restart(database, due):
    repo = SqlMonitorRepository(database)
    paused = repo.update(due[0], MonitorCreate(name="Lab", url=URL, enabled=False))

    assert paused.paused_at is not None
    assert paused.next_due_at is None
    assert SqlScheduleRepository(database).claim() is None
    assert repo.get_by_id(due[0]).status == "pending"


def test_pause_cancels_running_claim_and_resume_starts_fresh(database, due):
    repo = SqlMonitorRepository(database)
    scheduler = SqlScheduleRepository(database)
    claim = scheduler.claim()
    assert claim is not None

    paused = repo.update(due[0], MonitorCreate(name="Lab", url=URL, enabled=False))
    assert paused.next_due_at is None
    result = MonitorCheckResponse(
        execution_id=claim.execution_id,
        monitor_id=claim.monitor.id,
        url=str(claim.monitor.url),
        checked_at=datetime.now(timezone.utc),
        healthy=True,
        status_code=200,
        elapsed_ms=1,
        error=None,
    )
    scheduler.finish(claim, result)

    with database.connect() as db:
        assert db.scalar(select(runs.c.state)) == "cancelled"
        assert db.scalar(select(checks.c.id)) is None

    resumed = repo.update(due[0], MonitorCreate(name="Lab", url=URL, enabled=True))
    assert resumed.paused_at is None
    assert resumed.next_due_at is not None
    assert resumed.next_due_at > claim.scheduled_at
    assert scheduler.claim() is None

    with database.begin() as db:
        due_at = db.scalar(update(monitors).where(monitors.c.id == resumed.id).values(
            next_due_at=func.now(),
        ).returning(monitors.c.next_due_at))

    next_claim = scheduler.claim()
    assert next_claim is not None
    assert next_claim.scheduled_at == due_at
    assert next_claim.execution_id != claim.execution_id
    assert next_claim.attempt == 1


def test_disable_cancels_claim_and_reenable_starts_new_cadence(database, due):
    repo = SqlMonitorRepository(database)
    scheduler = SqlScheduleRepository(database)
    claim = scheduler.claim()
    settings = MonitorCreate(name="Lab", url=URL, enabled=False)
    assert repo.update(due[0], settings).next_due_at is None
    scheduler.finish(claim, None)
    assert scheduler.claim() is None
    with database.connect() as db:
        assert db.scalar(select(runs.c.state)) == "cancelled"
    settings.enabled = True
    assert repo.update(due[0], settings).next_due_at is not None


def test_unexpected_checker_failure_is_persisted(database, due, monkeypatch):
    monkeypatch.setattr(monitor_service, "check_http", Mock(side_effect=RuntimeError("synthetic failure")))

    assert run_one(SqlScheduleRepository(database))

    with database.connect() as db:
        row = db.execute(select(runs)).mappings().one()
        assert row.state == "failed"
        assert row.finished_at is not None
        assert db.scalar(select(checks.c.id)) is None


def test_denied_target_never_reaches_checker(database, monkeypatch):
    monitor = SqlMonitorRepository(database).create(MonitorCreate(name="Blocked", url="https://127.0.0.1"))
    with database.begin() as db:
        db.execute(update(monitors).where(monitors.c.id == monitor.id).values(next_due_at=func.now()))
    checker = Mock()
    monkeypatch.setattr(monitor_service, "check_http", checker)
    assert run_one(SqlScheduleRepository(database))
    checker.assert_not_called()
    with database.connect() as db:
        assert db.scalar(select(runs.c.state)) == "failed"
        assert db.scalar(select(checks.c.id)) is None


def test_revocation_between_claim_and_retry(database, monkeypatch):
    approvals = ApprovedTargetRepository(database)
    origin = {"protocol": "https", "host": "10.10.1.2", "port": 443}
    approval_id = approvals.save(origin)
    service = MonitorService(SqlMonitorRepository(database), TargetAuthorizationService(approvals))
    monitor = service.create_monitor(MonitorCreate(name="Private", url="https://10.10.1.2/health", failure_threshold=1))
    checker = Mock(return_value=HttpCheckResult(url=str(monitor.url), status_code=200,
                                               healthy=True, elapsed_ms=1, error=None))
    monkeypatch.setattr(monitor_service, "check_http", checker)
    with database.begin() as db:
        db.execute(update(monitors).values(next_due_at=func.now()))
    assert SqlScheduleRepository(database).claim()
    approvals.save({"enabled": False}, approval_id)
    expire_claim(database)
    assert run_one(SqlScheduleRepository(database))
    with pytest.raises(TargetNotAllowedError):
        service.run_check(monitor.id)
    checker.assert_not_called()
    assert service.history(monitor.id, 20) == []
    with database.connect() as db:
        assert db.scalar(select(incidents.c.id)) is None
        assert db.scalar(select(monitors.c.consecutive_failures)) == 0
    assert service.get_monitor(monitor.id).policy_blocked
    approvals.save({"enabled": True}, approval_id)
    assert service.run_check(monitor.id).healthy
    assert approvals.remove(approval_id)
    assert service.get_monitor(monitor.id).policy_blocked
    assert len(service.history(monitor.id, 20)) == 1
