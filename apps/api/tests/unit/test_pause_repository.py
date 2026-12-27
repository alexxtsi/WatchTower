from watchtower.repositories.in_memory import InMemoryMonitorRepository
from watchtower.schemas import MonitorCreate


def test_pause_persistence_and_resume_fresh_cadence():
    repository = InMemoryMonitorRepository()
    created = repository.create(MonitorCreate(name="Lab", url="http://127.0.0.1:8081/healthy"))

    paused = repository.update(created.id, MonitorCreate(name="Lab", url="http://127.0.0.1:8081/healthy", enabled=False))
    assert paused.enabled is False
    assert paused.paused_at is not None
    assert paused.next_due_at is None

    resumed = repository.update(created.id, MonitorCreate(name="Lab", url="http://127.0.0.1:8081/healthy", enabled=True))
    assert resumed.enabled is True
    assert resumed.paused_at is None
    assert resumed.next_due_at is not None


def test_paused_monitor_rejects_manual_check():
    from watchtower.services.monitor_service import MonitorPausedError, MonitorService

    repository = InMemoryMonitorRepository()
    created = repository.create(MonitorCreate(name="Lab", url="http://127.0.0.1:8081/healthy", enabled=False))

    try:
        MonitorService(repository).run_check(created.id)
    except MonitorPausedError:
        pass
    else:
        raise AssertionError("paused monitor accepted a manual check")


def test_name_edit_preserves_due_time():
    repository = InMemoryMonitorRepository()
    created = repository.create(MonitorCreate(name="Old", url="http://127.0.0.1:8081/healthy"))

    renamed = repository.update(created.id, MonitorCreate(name="New", url="http://127.0.0.1:8081/healthy"))

    assert renamed.next_due_at == created.next_due_at
