
import pytest

from pydantic import ValidationError
from watchtower.schemas import MonitorCreate


@pytest.mark.parametrize(
    "interval",
    [10, 11, 60, 3599, 3600]
)
def test_valid_monitor_intervals(interval):
    monitor = MonitorCreate(
        name="Google",
        url="https://google.com",
        interval_seconds=interval
    )

    assert monitor.interval_seconds == interval


@pytest.mark.parametrize(
    "interval, expected_error",
    [
        (-1, "greater_than_equal"),
        (0, "greater_than_equal"),
        (9, "greater_than_equal"),
        (3601, "less_than_equal")
    ]
)
def test_invalid_monitor_intervals(interval, expected_error):
    with pytest.raises(ValidationError) as exc_info:
        MonitorCreate(
            name="Google",
            url="https://google.com",
            interval_seconds=interval
        )

    errors = exc_info.value.errors()

    assert errors[0]["loc"] == ("interval_seconds",)
    assert errors[0]["type"] == expected_error


@pytest.mark.parametrize(
    "url",
    ["", "invalid-address", "ftp://example.com"]
)
def test_invalid_monitor_urls(url):
    with pytest.raises(ValidationError) as exc_info:
        MonitorCreate(
            name="Google",
            url=url
        )

    errors = exc_info.value.errors()

    assert errors[0]["loc"] == ("url",)


@pytest.mark.parametrize(
    "name",
    ["", "a" * 101]
)
def test_invalid_monitor_names(name):
    with pytest.raises(ValidationError) as exc_info:
        MonitorCreate(
            name=name,
            url="https://google.com"
        )

    errors = exc_info.value.errors()

    assert errors[0]["loc"] == ("name",)


@pytest.mark.parametrize(
    "data, missing_field",
    [
        (
            {"url": "https://google.com"},
            "name"
        ),
        (
            {"name": "Google"},
            "url"
        )
    ]
)
def test_missing_required_fields(data, missing_field):
    with pytest.raises(ValidationError) as exc_info:
        MonitorCreate(**data)

    errors = exc_info.value.errors()

    assert errors[0]["loc"] == (missing_field,)
    assert errors[0]["type"] == "missing"


def test_interval_type_conversion():
    monitor = MonitorCreate(
        name="Google",
        url="https://google.com",
        interval_seconds="120"
    )

    assert monitor.interval_seconds == 120
    assert isinstance(monitor.interval_seconds, int)


def test_default_schema_values():
    monitor = MonitorCreate(
        name="Google",
        url="https://google.com"
    )

    assert monitor.interval_seconds == 60
    assert monitor.enabled is True
