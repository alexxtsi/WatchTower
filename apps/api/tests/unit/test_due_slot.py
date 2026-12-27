from datetime import datetime, timedelta, timezone

import pytest

from watchtower.repositories.schedule import latest_due_slot


@pytest.mark.parametrize(("seconds_overdue", "slot_offset"), [(0, 0), (59, 0), (60, 60), (181, 180)])
def test_latest_due_slot_preserves_cadence(seconds_overdue, slot_offset):
    due = datetime(2026, 1, 1, microsecond=123456, tzinfo=timezone.utc)
    slot = latest_due_slot(due, due + timedelta(seconds=seconds_overdue), 60)
    assert slot == due + timedelta(seconds=slot_offset)
