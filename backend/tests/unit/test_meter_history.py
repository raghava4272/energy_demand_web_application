"""Unit tests for the 336-hour BTX meter-history boundary."""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.errors import MeterHistoryError, MeterHistoryNotFoundError
from app.services.meter_history import (
    PATCHTST_HISTORY_HOURS,
    InMemoryMeterHistoryStore,
    MeterReading,
)


START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def readings(count: int, start: datetime = START) -> list[MeterReading]:
    return [
        MeterReading(timestamp=start + timedelta(hours=index), kwh=100.0 + index)
        for index in range(count)
    ]


def test_336_continuous_hours_are_patchtst_ready():
    store = InMemoryMeterHistoryStore()

    status = store.replace("building-01", "Asia/Kolkata", readings(336))

    assert status.reading_count == PATCHTST_HISTORY_HOURS
    assert status.continuous_hours == PATCHTST_HISTORY_HOURS
    assert status.patchtst_ready is True
    assert status.fallback_model is None
    assert status.unit == "kWh"


def test_short_valid_history_is_accepted_with_xgboost_fallback():
    store = InMemoryMeterHistoryStore()

    status = store.replace("building-01", "UTC", readings(24))

    assert status.patchtst_ready is False
    assert status.fallback_model == "xgboost"
    assert status.required_hours == 336


def test_duplicate_timestamp_is_rejected():
    store = InMemoryMeterHistoryStore()
    duplicated = readings(3)
    duplicated.append(duplicated[-1])

    with pytest.raises(MeterHistoryError, match="Duplicate meter timestamp"):
        store.replace("building-01", "UTC", duplicated)


def test_gap_is_rejected():
    store = InMemoryMeterHistoryStore()
    with_gap = readings(3) + readings(2, START + timedelta(hours=4))

    with pytest.raises(MeterHistoryError, match="exact one-hour cadence"):
        store.replace("building-01", "UTC", with_gap)


def test_sub_hourly_cadence_is_rejected():
    store = InMemoryMeterHistoryStore()
    half_hourly = [
        MeterReading(timestamp=START + timedelta(minutes=30 * index), kwh=10)
        for index in range(3)
    ]

    with pytest.raises(MeterHistoryError, match="exact one-hour cadence"):
        store.replace("building-01", "UTC", half_hourly)


def test_naive_timestamp_is_rejected():
    store = InMemoryMeterHistoryStore()

    with pytest.raises(MeterHistoryError, match="must include a UTC offset"):
        store.replace(
            "building-01",
            "UTC",
            [MeterReading(timestamp=datetime(2026, 1, 1), kwh=10)],
        )


def test_history_window_is_aligned_to_forecast_target():
    store = InMemoryMeterHistoryStore()
    store.replace("building-01", "UTC", readings(400))
    target = START + timedelta(hours=400)

    window = store.history_for_target("building-01", target)

    assert len(window) == 336
    assert window[0].timestamp == target - timedelta(hours=336)
    assert window[-1].timestamp == target - timedelta(hours=1)


def test_stale_history_is_rejected_for_target():
    store = InMemoryMeterHistoryStore()
    store.replace("building-01", "UTC", readings(336))

    with pytest.raises(MeterHistoryError, match="not aligned to the forecast target"):
        store.history_for_target("building-01", START + timedelta(hours=337))


def test_invalid_timezone_and_building_id_are_rejected():
    store = InMemoryMeterHistoryStore()

    with pytest.raises(MeterHistoryError, match="Unknown IANA"):
        store.replace("building-01", "Not/A_Zone", readings(1))
    with pytest.raises(MeterHistoryError, match="building_id"):
        store.replace("bad building/id", "UTC", readings(1))


def test_missing_building_is_explicit():
    store = InMemoryMeterHistoryStore()

    with pytest.raises(MeterHistoryNotFoundError, match="No meter history"):
        store.status("missing")
