"""Exact recovered 27+3 preprocessing for PatchTST v3 inference."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import numpy as np

from ...core.errors import PatchTSTInputError
from ...services.meter_history import (
    PATCHTST_HISTORY_HOURS,
    MeterHistoryProvider,
    MeterReading,
    meter_history_store,
)
from ..common.features import cyclical_time_features, weather_derived_features
from .contract import (
    BUILDING_TOKEN_FIELDS,
    PATCHTST_CHANNEL_ORDER,
    PATCHTST_SCALED_INPUT_ORDER,
)


MODEL_LOOKBACK_HOURS = 168
LAG_HOURS = (1, 24, 168)
EXPECTED_SEQUENCE_SHAPE = (1, MODEL_LOOKBACK_HOURS, 30)
EXPECTED_BUILDING_TOKEN_SHAPE = (1, 5)


@dataclass(frozen=True)
class PatchTSTWeatherReading:
    timestamp: datetime
    air_temperature_c: float
    cloud_coverage_oktas: float
    dew_temperature_c: float
    precipitation_mm: float
    sea_level_pressure_hpa: float
    wind_direction_degrees: float
    wind_speed_mps: float


@dataclass(frozen=True)
class PatchTSTBuildingMetadata:
    sqm: float
    number_of_floors: float
    year_built: float


@dataclass(frozen=True)
class PatchTSTInputs:
    sequence: np.ndarray
    building_token: np.ndarray


def _as_utc(timestamp: datetime, label: str) -> datetime:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise PatchTSTInputError(f"{label} must include a UTC offset")
    return timestamp.astimezone(timezone.utc)


def _validate_hour(timestamp: datetime, label: str) -> datetime:
    timestamp_utc = _as_utc(timestamp, label)
    if any((timestamp_utc.minute, timestamp_utc.second, timestamp_utc.microsecond)):
        raise PatchTSTInputError(f"{label} must be aligned to the hour")
    return timestamp_utc


def _finite(value: float, label: str) -> float:
    numeric = float(value)
    if not math.isfinite(numeric):
        raise PatchTSTInputError(f"{label} must be finite")
    return numeric


def _validate_building(building: PatchTSTBuildingMetadata) -> None:
    sqm = _finite(building.sqm, "sqm")
    floors = _finite(building.number_of_floors, "number_of_floors")
    year_built = _finite(building.year_built, "year_built")
    if sqm <= 0:
        raise PatchTSTInputError("sqm must be positive")
    if floors < 1:
        raise PatchTSTInputError("number_of_floors must be at least 1")
    if not 1800 <= year_built <= 2100:
        raise PatchTSTInputError("year_built must be between 1800 and 2100")


def _validate_weather(reading: PatchTSTWeatherReading) -> None:
    cloud = _finite(reading.cloud_coverage_oktas, "cloud_coverage_oktas")
    precipitation = _finite(reading.precipitation_mm, "precipitation_mm")
    wind_direction = _finite(reading.wind_direction_degrees, "wind_direction_degrees")
    wind_speed = _finite(reading.wind_speed_mps, "wind_speed_mps")
    _finite(reading.air_temperature_c, "air_temperature_c")
    _finite(reading.dew_temperature_c, "dew_temperature_c")
    _finite(reading.sea_level_pressure_hpa, "sea_level_pressure_hpa")
    if not 0 <= cloud <= 8:
        raise PatchTSTInputError("cloud_coverage_oktas must be within 0-8")
    if precipitation < 0:
        raise PatchTSTInputError("precipitation_mm cannot be negative")
    if not 0 <= wind_direction <= 360:
        raise PatchTSTInputError("wind_direction_degrees must be within 0-360")
    if wind_speed < 0:
        raise PatchTSTInputError("wind_speed_mps cannot be negative")


def _validate_alignment(
    meter_history: Sequence[MeterReading],
    weather_history: Sequence[PatchTSTWeatherReading],
    target_timestamp: datetime,
) -> tuple[list[MeterReading], list[PatchTSTWeatherReading]]:
    if len(meter_history) != PATCHTST_HISTORY_HOURS:
        raise PatchTSTInputError(
            f"PatchTST requires exactly {PATCHTST_HISTORY_HOURS} aligned meter readings; "
            f"got {len(meter_history)}"
        )
    if len(weather_history) != PATCHTST_HISTORY_HOURS:
        raise PatchTSTInputError(
            f"PatchTST requires exactly {PATCHTST_HISTORY_HOURS} aligned weather readings; "
            f"got {len(weather_history)}"
        )

    target_utc = _validate_hour(target_timestamp, "target_timestamp")
    meters = sorted(meter_history, key=lambda row: _as_utc(row.timestamp, "meter timestamp"))
    weather = sorted(weather_history, key=lambda row: _as_utc(row.timestamp, "weather timestamp"))
    expected_start = target_utc - timedelta(hours=PATCHTST_HISTORY_HOURS)

    for index, (meter, weather_row) in enumerate(zip(meters, weather)):
        expected = expected_start + timedelta(hours=index)
        meter_timestamp = _validate_hour(meter.timestamp, "meter timestamp")
        weather_timestamp = _validate_hour(weather_row.timestamp, "weather timestamp")
        if meter_timestamp != expected:
            raise PatchTSTInputError(
                f"Meter row {index} is not aligned: expected {expected.isoformat()}, "
                f"got {meter_timestamp.isoformat()}"
            )
        if weather_timestamp != expected:
            raise PatchTSTInputError(
                f"Weather row {index} is not aligned: expected {expected.isoformat()}, "
                f"got {weather_timestamp.isoformat()}"
            )
        consumption = _finite(meter.kwh, "electricity_consumption")
        if consumption < 0:
            raise PatchTSTInputError("electricity_consumption cannot be negative")
        _validate_weather(weather_row)
    return meters, weather


def build_patchtst_inputs(
    meter_history: Sequence[MeterReading],
    weather_history: Sequence[PatchTSTWeatherReading],
    target_timestamp: datetime,
    site_timezone: str,
    building: PatchTSTBuildingMetadata,
    scaler,
) -> PatchTSTInputs:
    """Build the exact ``[1, 168, 30]`` sequence and standardized building token."""

    _validate_building(building)
    try:
        local_timezone = ZoneInfo(site_timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise PatchTSTInputError(f"Unknown IANA site timezone: {site_timezone!r}") from exc
    if getattr(scaler, "n_features_in_", None) != len(PATCHTST_SCALED_INPUT_ORDER):
        raise PatchTSTInputError("PatchTST scaler must accept exactly 27 inputs")

    meters, weather = _validate_alignment(
        meter_history,
        weather_history,
        target_timestamp,
    )
    log_sqm = math.log1p(float(building.sqm))
    sqm_per_floor = float(building.sqm) / float(building.number_of_floors)
    rows: list[list[float]] = []

    for meter, weather_row in zip(meters, weather):
        local_timestamp = meter.timestamp.astimezone(local_timezone)
        air = float(weather_row.air_temperature_c)
        cloud = float(weather_row.cloud_coverage_oktas)
        dew = float(weather_row.dew_temperature_c)
        precip = float(weather_row.precipitation_mm)
        time_features = cyclical_time_features(
            local_timestamp.hour,
            local_timestamp.weekday(),
            local_timestamp.month,
        )
        derived = weather_derived_features(air, dew, precip, cloud)
        feature_values = {
            "airTemperature": air,
            "cloudCoverage": cloud,
            "dewTemperature": dew,
            "precipDepth1HR": precip,
            "seaLvlPressure": float(weather_row.sea_level_pressure_hpa),
            "windDirection": float(weather_row.wind_direction_degrees),
            "windSpeed": float(weather_row.wind_speed_mps),
            "sqm": float(building.sqm),
            "numberoffloors": float(building.number_of_floors),
            "yearbuilt": float(building.year_built),
            "log_sqm": log_sqm,
            "building_age": float(local_timestamp.year) - float(building.year_built),
            "sqm_per_floor": sqm_per_floor,
            **time_features,
            "is_weekend": float(local_timestamp.weekday() >= 5),
            "is_business_hour": float(8 <= local_timestamp.hour <= 18),
            **derived,
            "electricity_consumption": float(meter.kwh),
        }
        rows.append([feature_values[name] for name in PATCHTST_SCALED_INPUT_ORDER])

    raw_values = np.asarray(rows, dtype=np.float32)
    try:
        scaled = np.asarray(scaler.transform(raw_values), dtype=np.float32)
    except Exception as exc:
        raise PatchTSTInputError(f"PatchTST scaler transformation failed: {exc}") from exc
    if scaled.shape != (PATCHTST_HISTORY_HOURS, 27) or not np.isfinite(scaled).all():
        raise PatchTSTInputError(
            f"PatchTST scaler returned invalid shape or values: {scaled.shape}"
        )

    consumption_index = PATCHTST_SCALED_INPUT_ORDER.index("electricity_consumption")
    standardized_consumption = scaled[:, consumption_index]
    lags = np.full((PATCHTST_HISTORY_HOURS, len(LAG_HOURS)), np.nan, dtype=np.float32)
    for column, shift in enumerate(LAG_HOURS):
        lags[shift:, column] = standardized_consumption[:-shift]

    transformed = np.concatenate([scaled, lags], axis=1)
    sequence = transformed[-MODEL_LOOKBACK_HOURS:].astype(np.float32, copy=False)[None, :, :]
    building_indices = [
        PATCHTST_SCALED_INPUT_ORDER.index(name) for name in BUILDING_TOKEN_FIELDS
    ]
    building_token = scaled[-1, building_indices].astype(np.float32, copy=False)[None, :]

    if sequence.shape != EXPECTED_SEQUENCE_SHAPE or not np.isfinite(sequence).all():
        raise PatchTSTInputError(f"Invalid PatchTST sequence shape or values: {sequence.shape}")
    if building_token.shape != EXPECTED_BUILDING_TOKEN_SHAPE or not np.isfinite(building_token).all():
        raise PatchTSTInputError(
            f"Invalid PatchTST building-token shape or values: {building_token.shape}"
        )
    return PatchTSTInputs(sequence=sequence, building_token=building_token)


def build_patchtst_inputs_for_target(
    building_id: str,
    target_timestamp: datetime,
    weather_history: Sequence[PatchTSTWeatherReading],
    building: PatchTSTBuildingMetadata,
    scaler,
    meter_provider: MeterHistoryProvider = meter_history_store,
) -> PatchTSTInputs:
    """Retrieve the real meter window and assemble model inputs for one target."""

    status = meter_provider.status(building_id)
    meter_history = meter_provider.history_for_target(
        building_id,
        target_timestamp,
        PATCHTST_HISTORY_HOURS,
    )
    return build_patchtst_inputs(
        meter_history=meter_history,
        weather_history=weather_history,
        target_timestamp=target_timestamp,
        site_timezone=status.site_timezone,
        building=building,
        scaler=scaler,
    )


assert len(PATCHTST_CHANNEL_ORDER) == EXPECTED_SEQUENCE_SHAPE[-1]
