"""Production-path tests for the recovered 27+3 PatchTST input builder."""

from datetime import timedelta, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from app.core.errors import PatchTSTInputError
from app.ml.btx.sequence_builder import (
    PatchTSTBuildingMetadata,
    PatchTSTWeatherReading,
    build_patchtst_inputs_for_target,
)
from app.services.meter_history import InMemoryMeterHistoryStore, MeterReading


PROJECT_ROOT = Path(__file__).resolve().parents[3]
PACKAGE = PROJECT_ROOT / "models" / "btx-v3"


def golden_runtime_case():
    raw = pd.read_parquet(
        PACKAGE / "golden" / "patchtst_raw_336h_example.parquet"
    ).sort_values("timestamp").reset_index(drop=True)
    timestamps = [
        timestamp.to_pydatetime().replace(tzinfo=timezone.utc)
        for timestamp in raw["timestamp"]
    ]
    meter = [
        MeterReading(timestamp=timestamp, kwh=float(consumption))
        for timestamp, consumption in zip(
            timestamps,
            raw["electricity_consumption"],
        )
    ]
    weather = [
        PatchTSTWeatherReading(
            timestamp=timestamp,
            air_temperature_c=float(row.airTemperature),
            cloud_coverage_oktas=float(row.cloudCoverage),
            dew_temperature_c=float(row.dewTemperature),
            precipitation_mm=float(row.precipDepth1HR),
            sea_level_pressure_hpa=float(row.seaLvlPressure),
            wind_direction_degrees=float(row.windDirection),
            wind_speed_mps=float(row.windSpeed),
        )
        for timestamp, row in zip(timestamps, raw.itertuples(index=False))
    ]
    building = PatchTSTBuildingMetadata(
        sqm=float(raw.iloc[-1]["sqm"]),
        number_of_floors=float(raw.iloc[-1]["numberoffloors"]),
        year_built=float(raw.iloc[-1]["yearbuilt"]),
    )
    return meter, weather, building, timestamps[-1] + timedelta(hours=1)


def test_runtime_builder_reproduces_golden_sequence_and_building_token():
    meter, weather, building, target = golden_runtime_case()
    store = InMemoryMeterHistoryStore()
    store.replace("golden-building", "UTC", meter)
    scaler = joblib.load(PACKAGE / "scaler.pkl")

    inputs = build_patchtst_inputs_for_target(
        building_id="golden-building",
        target_timestamp=target,
        weather_history=weather,
        building=building,
        scaler=scaler,
        meter_provider=store,
    )

    with np.load(PACKAGE / "golden" / "patchtst_golden_example.npz") as golden:
        np.testing.assert_allclose(inputs.sequence, golden["sequence"], atol=2e-6, rtol=0)
        np.testing.assert_allclose(
            inputs.building_token,
            golden["building_token"],
            atol=2e-6,
            rtol=0,
        )


def test_builder_rejects_missing_weather_instead_of_padding():
    meter, weather, building, target = golden_runtime_case()
    store = InMemoryMeterHistoryStore()
    store.replace("golden-building", "UTC", meter)

    with pytest.raises(PatchTSTInputError, match="exactly 336 aligned weather"):
        build_patchtst_inputs_for_target(
            "golden-building",
            target,
            weather[:-1],
            building,
            joblib.load(PACKAGE / "scaler.pkl"),
            store,
        )


def test_builder_rejects_weather_timestamp_mismatch():
    meter, weather, building, target = golden_runtime_case()
    store = InMemoryMeterHistoryStore()
    store.replace("golden-building", "UTC", meter)
    weather[100] = PatchTSTWeatherReading(
        **{**weather[100].__dict__, "timestamp": weather[101].timestamp}
    )

    with pytest.raises(PatchTSTInputError, match="Weather row"):
        build_patchtst_inputs_for_target(
            "golden-building",
            target,
            weather,
            building,
            joblib.load(PACKAGE / "scaler.pkl"),
            store,
        )


def test_builder_rejects_percent_cloud_cover_as_wrong_units():
    meter, weather, building, target = golden_runtime_case()
    store = InMemoryMeterHistoryStore()
    store.replace("golden-building", "UTC", meter)
    weather[0] = PatchTSTWeatherReading(
        **{**weather[0].__dict__, "cloud_coverage_oktas": 50.0}
    )

    with pytest.raises(PatchTSTInputError, match="within 0-8"):
        build_patchtst_inputs_for_target(
            "golden-building",
            target,
            weather,
            building,
            joblib.load(PACKAGE / "scaler.pkl"),
            store,
        )
