import pytest

from watchtower.services.incident_policy import should_open_incident


@pytest.mark.parametrize(
    ("failures", "threshold", "opens"),
    [(2, 3, False), (3, 3, True), (4, 3, True), (0, 1, False), (1, 1, True)],
)
def test_incident_policy_threshold(failures, threshold, opens):
    assert should_open_incident(failures, threshold) is opens
