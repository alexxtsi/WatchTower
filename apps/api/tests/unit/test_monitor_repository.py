
from watchtower.repositories.in_memory import (
    InMemoryMonitorRepository
)
from watchtower.schemas import MonitorCreate


def test_new_repository_is_empty(repository):
    # Act
    result = repository.get_all()

    # Assert
    assert result == []


def test_create_monitor(repository):
    # Arrange
    monitor = MonitorCreate(
        name="Google",
        url="https://google.com",
        interval_seconds=120,
        enabled=False
    )

    # Act
    result = repository.create(monitor)

    # Assert
    assert result.id == 1
    assert result.name == "Google"
    assert str(result.url) == "https://google.com/"
    assert result.status == "pending"
    assert result.enabled is False
    assert result.interval_seconds == 120


def test_created_monitor_is_stored(repository, monitor):
    # Arrange
    created_monitor = repository.create(monitor)

    # Act
    result = repository.get_all()

    # Assert
    assert len(result) == 1
    assert result[0] == created_monitor


def test_monitor_ids_are_unique(repository, monitor):
    # Arrange
    second_monitor = MonitorCreate(
        name="Facebook",
        url="https://facebook.com"
    )

    # Act
    repository.create(monitor)
    repository.create(second_monitor)

    monitors = repository.get_all()

    # Assert
    assert len(monitors) == 2
    assert len({m.id for m in monitors}) == len(monitors)


def test_repository_instances_are_isolated(
    repository, monitor
):
    # Arrange
    second_repository = InMemoryMonitorRepository()

    # Act
    first_monitor = repository.create(monitor)

    # Assert
    assert second_repository.get_all() == []

    second_monitor = second_repository.create(monitor)

    assert first_monitor.id == second_monitor.id == 1
    assert repository.get_all() == [first_monitor]
    assert second_repository.get_all() == [second_monitor]


def test_default_monitor_values(repository, monitor):
    # Act
    result = repository.create(monitor)

    # Assert
    assert result.interval_seconds == 60
    assert result.enabled is True
    assert result.status == "pending"


def test_get_all_returns_independent_list(
    repository, monitor
):
    # Arrange
    created_monitor = repository.create(monitor)

    # Act
    monitors = repository.get_all()
    monitors.clear()

    # Assert
    assert repository.get_all() == [created_monitor]


def test_returned_monitor_is_independent(
    repository, monitor
):
    # Arrange
    created_monitor = repository.create(monitor)

    # Act
    created_monitor.name = "Changed after create"
    fetched_monitor = repository.get_all()[0]

    # Assert
    assert fetched_monitor.name == "Google"

    # Act
    fetched_monitor.name = "Changed after get_all"

    # Assert
    assert repository.get_all()[0].name == "Google"

def test_get_existing_monitor_by_id(repository, monitor):
    # Arrange
    created_monitor = repository.create(monitor)

    # Act
    result = repository.get_by_id(created_monitor.id)

    # Assert
    assert result == created_monitor


def test_get_nonexistent_monitor_by_id(repository):
    result = repository.get_by_id(999)

    assert result is None