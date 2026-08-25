"""Validated meter-history storage and PatchTST target alignment."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from threading import RLock
from typing import Iterable, Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..core.errors import MeterHistoryError, MeterHistoryNotFoundError


PATCHTST_HISTORY_HOURS = 336
MAX_HISTORY_READINGS = 10_000
HOURLY_CADENCE = timedelta(hours=1)
BUILDING_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


@dataclass(frozen=True)
class MeterReading:
    """One normalized electricity reading; timestamps are always UTC."""

    timestamp: datetime
    kwh: float


@dataclass(frozen=True)
class MeterHistory:
    building_id: str
    site_timezone: str
    readings: tuple[MeterReading, ...]


@dataclass(frozen=True)
class MeterHistoryStatus:
    building_id: str
    site_timezone: str
    unit: str
    reading_count: int
    continuous_hours: int
    required_hours: int
    first_timestamp: datetime
    last_timestamp: datetime
    patchtst_ready: bool
    fallback_model: str | None


class MeterHistoryProvider(Protocol):
    """Interface that persistent database or utility-meter adapters can implement."""

    def history_for_target(
        self,
        building_id: str,
        target_timestamp: datetime,
        hours: int = PATCHTST_HISTORY_HOURS,
    ) -> list[MeterReading]: ...

    def status(self, building_id: str) -> MeterHistoryStatus: ...


def _validate_building_id(building_id: str) -> str:
    normalized = building_id.strip()
    if not BUILDING_ID_PATTERN.fullmatch(normalized):
        raise MeterHistoryError(
            "building_id must be 1-128 characters and contain only letters, "
            "numbers, '.', '_', ':', or '-'"
        )
    return normalized


def _validate_site_timezone(site_timezone: str) -> str:
    try:
        ZoneInfo(site_timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise MeterHistoryError(
            f"Unknown IANA site timezone: {site_timezone!r}"
        ) from exc
    return site_timezone


def _as_utc(timestamp: datetime) -> datetime:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise MeterHistoryError(
            "Every meter timestamp must include a UTC offset; "
            "site_timezone controls local calendar features"
        )
    return timestamp.astimezone(timezone.utc)


def validate_history(readings: Iterable[MeterReading]) -> list[MeterReading]:
    """Normalize and validate a continuous hourly kWh series.

    Short histories are valid to ingest, but they remain in XGBoost fallback
    until at least ``PATCHTST_HISTORY_HOURS`` readings are available.
    """

    normalized: list[MeterReading] = []
    for reading in readings:
        if not math.isfinite(reading.kwh) or reading.kwh < 0:
            raise MeterHistoryError("Meter readings must be finite, non-negative kWh values")
        normalized.append(MeterReading(timestamp=_as_utc(reading.timestamp), kwh=reading.kwh))

    if not normalized:
        raise MeterHistoryError("At least one meter reading is required")
    if len(normalized) > MAX_HISTORY_READINGS:
        raise MeterHistoryError(
            f"At most {MAX_HISTORY_READINGS} meter readings may be uploaded at once"
        )

    ordered = sorted(normalized, key=lambda reading: reading.timestamp)
    for previous, current in zip(ordered, ordered[1:]):
        delta = current.timestamp - previous.timestamp
        if delta == timedelta(0):
            raise MeterHistoryError(
                f"Duplicate meter timestamp: {current.timestamp.isoformat()}"
            )
        if delta != HOURLY_CADENCE:
            raise MeterHistoryError(
                "Meter history must have an exact one-hour cadence; "
                f"found {delta} between {previous.timestamp.isoformat()} and "
                f"{current.timestamp.isoformat()}"
            )
    return ordered


class InMemoryMeterHistoryStore:
    """Thread-safe runtime store, replaceable by a persistent provider later."""

    def __init__(self) -> None:
        self._histories: dict[str, MeterHistory] = {}
        self._lock = RLock()

    def replace(
        self,
        building_id: str,
        site_timezone: str,
        readings: Iterable[MeterReading],
    ) -> MeterHistoryStatus:
        normalized_id = _validate_building_id(building_id)
        normalized_timezone = _validate_site_timezone(site_timezone)
        validated = tuple(validate_history(readings))
        history = MeterHistory(
            building_id=normalized_id,
            site_timezone=normalized_timezone,
            readings=validated,
        )
        with self._lock:
            self._histories[normalized_id] = history
        return self._status(history)

    def status(self, building_id: str) -> MeterHistoryStatus:
        history = self._get(building_id)
        return self._status(history)

    def history_for_target(
        self,
        building_id: str,
        target_timestamp: datetime,
        hours: int = PATCHTST_HISTORY_HOURS,
    ) -> list[MeterReading]:
        """Return the exact hourly window ending one hour before the target."""

        if hours < 1:
            raise MeterHistoryError("hours must be positive")
        target_utc = _as_utc(target_timestamp)
        if any(
            (
                target_utc.minute,
                target_utc.second,
                target_utc.microsecond,
            )
        ):
            raise MeterHistoryError("Forecast target timestamp must be aligned to the hour")

        history = self._get(building_id)
        eligible = [reading for reading in history.readings if reading.timestamp < target_utc]
        if len(eligible) < hours:
            raise MeterHistoryError(
                f"Building {history.building_id!r} has {len(eligible)} readings before "
                f"the target; {hours} are required"
            )

        window = eligible[-hours:]
        expected_first = target_utc - timedelta(hours=hours)
        expected_last = target_utc - HOURLY_CADENCE
        if window[0].timestamp != expected_first or window[-1].timestamp != expected_last:
            raise MeterHistoryError(
                "Meter history is not aligned to the forecast target: expected a window "
                f"from {expected_first.isoformat()} through {expected_last.isoformat()}"
            )
        return window

    def clear(self) -> None:
        """Clear process-local state; used by isolated tests."""

        with self._lock:
            self._histories.clear()

    def _get(self, building_id: str) -> MeterHistory:
        normalized_id = _validate_building_id(building_id)
        with self._lock:
            history = self._histories.get(normalized_id)
        if history is None:
            raise MeterHistoryNotFoundError(
                f"No meter history is registered for building {normalized_id!r}"
            )
        return history

    @staticmethod
    def _status(history: MeterHistory) -> MeterHistoryStatus:
        count = len(history.readings)
        ready = count >= PATCHTST_HISTORY_HOURS
        return MeterHistoryStatus(
            building_id=history.building_id,
            site_timezone=history.site_timezone,
            unit="kWh",
            reading_count=count,
            continuous_hours=count,
            required_hours=PATCHTST_HISTORY_HOURS,
            first_timestamp=history.readings[0].timestamp,
            last_timestamp=history.readings[-1].timestamp,
            patchtst_ready=ready,
            fallback_model=None if ready else "xgboost",
        )


meter_history_store = InMemoryMeterHistoryStore()
