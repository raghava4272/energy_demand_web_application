"""End-to-end live XGBoost fallback and validated fusion checks."""

from datetime import timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ml.btx import loader
from app.services.meter_history import MeterReading, meter_history_store


PROJECT_ROOT = Path(__file__).resolve().parents[3]
PACKAGE = PROJECT_ROOT / "models" / "btx-v3"
client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate_meter_history():
    meter_history_store.clear()
    yield
    meter_history_store.clear()


def base_request(timestamp: str) -> dict:
    return {
        "building_id": "test-building",
        "sqm": 4500,
        "numberoffloors": 6,
        "yearbuilt": 1990,
        "primaryspaceusage": "Office",
        "sub_primaryspaceusage": "Administrative",
        "timestamp": timestamp,
        "airTemperature": 20,
        "dewTemperature": 10,
        "cloudCoverage": 3,
        "precipDepth1HR": 0,
        "seaLvlPressure": 1013,
        "windDirection": 180,
        "windSpeed": 3,
        "cons_lag1": 135,
        "cons_lag24": 138,
        "cons_lag168": 132,
        "tariff_per_kwh": 0.23,
    }


def test_live_endpoint_returns_real_xgboost_when_history_is_missing():
    request = base_request("2026-01-15T12:00:00+00:00")

    response = client.post("/api/forecast/live", json=request)

    assert response.status_code == 200
    payload = response.json()
    assert payload["predicted_kwh"] >= 0
    assert payload["model"] == "XGBoost only (Transformer unavailable)"
    assert payload["patchtst_used"] is False
    assert payload["patchtst_pred_log"] is None
    assert "No meter history" in payload["patchtst_fallback_reason"]
    assert payload["fusion_weights_used"] == {"w_xgb": 1.0, "w_patchtst": 0.0}


def test_live_endpoint_runs_recovered_patchtst_and_size_fusion():
    if loader.patchtst_model is None:
        pytest.skip("PatchTST runtime is disabled")

    raw = pd.read_parquet(
        PACKAGE / "golden" / "patchtst_raw_336h_example.parquet"
    ).sort_values("timestamp").reset_index(drop=True)
    timestamps = [
        timestamp.to_pydatetime().replace(tzinfo=timezone.utc)
        for timestamp in raw["timestamp"]
    ]
    meter_history_store.replace(
        "test-building",
        "UTC",
        [
            MeterReading(timestamp=timestamp, kwh=float(consumption))
            for timestamp, consumption in zip(
                timestamps,
                raw["electricity_consumption"],
            )
        ],
    )
    target = timestamps[-1] + timedelta(hours=1)
    request = base_request(target.isoformat())
    request.update(
        {
            "sqm": float(raw.iloc[-1]["sqm"]),
            "numberoffloors": float(raw.iloc[-1]["numberoffloors"]),
            "yearbuilt": float(raw.iloc[-1]["yearbuilt"]),
            # Deliberately wrong manual lags: stored history must be authoritative.
            "cons_lag1": 999,
            "cons_lag24": 999,
            "cons_lag168": 999,
            "historical_weather": [
                {
                    "timestamp": timestamp.isoformat(),
                    "airTemperature": float(row.airTemperature),
                    "cloudCoverage": float(row.cloudCoverage),
                    "dewTemperature": float(row.dewTemperature),
                    "precipDepth1HR": float(row.precipDepth1HR),
                    "seaLvlPressure": float(row.seaLvlPressure),
                    "windDirection": float(row.windDirection),
                    "windSpeed": float(row.windSpeed),
                }
                for timestamp, row in zip(timestamps, raw.itertuples(index=False))
            ],
        }
    )

    response = client.post("/api/forecast/live", json=request)

    assert response.status_code == 200, response.text
    payload = response.json()
    with np.load(PACKAGE / "golden" / "patchtst_golden_example.npz") as golden:
        expected_patchtst = float(golden["expected_log_prediction"][0])
    assert payload["patchtst_used"] is True
    assert payload["patchtst_pred_log"] == pytest.approx(expected_patchtst, abs=1e-7)
    assert payload["patchtst_fallback_reason"] is None
    assert payload["model"] == "Bayesian Fusion (XGBoost + PatchTST v3)"
    assert payload["fusion_weights_used"] == {
        "w_xgb": 0.4941,
        "w_patchtst": 0.5059,
    }
    assert payload["building_id"] == "test-building"
