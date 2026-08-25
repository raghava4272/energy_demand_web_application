from datetime import datetime, timedelta, timezone

import pytest
import joblib
from pydantic import ValidationError

from app.core.config import MODEL_ROOT
from app.ml.btx import loader, monthly
from app.schemas.forecast import MonthlyForecastRequest
from app.services.meter_history import MeterReading


def monthly_request(**overrides):
    values = {
        "building_id": "building-monthly",
        "sqm": 4500,
        "numberoffloors": 6,
        "yearbuilt": 1990,
        "primaryspaceusage": "Office",
        "sub_primaryspaceusage": "Administrative",
        "cons_lag1": 135,
        "cons_lag24": 138,
        "cons_lag168": 132,
        "start_timestamp": "2026-08-25T12:00:00Z",
        "hourly_air_temperature": [20.0] * 720,
        "hourly_dew_temperature": [10.0] * 720,
        "hourly_cloud_coverage": [3.0] * 720,
        "hourly_precip": [0.0] * 720,
        "hourly_sea_level_pressure": [1013.0] * 720,
        "hourly_wind_direction": [180.0] * 720,
        "hourly_wind_speed": [3.0] * 720,
        "tariff_per_kwh": 0.23,
        "weather_source": "test_weather",
        "live_weather_hours": 384,
        "site_timezone": "America/Los_Angeles",
    }
    values.update(overrides)
    return MonthlyForecastRequest(**values)


def test_monthly_weather_arrays_must_have_exactly_720_values():
    with pytest.raises(ValidationError, match="at least 720 items"):
        monthly_request(hourly_air_temperature=[20.0] * 719)


def test_monthly_rollout_uses_real_lags_at_24_168_and_169(monkeypatch):
    start = datetime(2026, 8, 25, 12, tzinfo=timezone.utc)
    history = [
        MeterReading(timestamp=start - timedelta(hours=336 - index), kwh=index + 1)
        for index in range(336)
    ]
    monkeypatch.setattr(
        monthly,
        "_initial_meter_history",
        lambda building_id, timestamp: (history, "UTC", None),
    )
    monkeypatch.setattr(loader, "patchtst_model", None)
    monkeypatch.setattr(loader, "patchtst_scaler", None)

    calls = []

    def fake_next_hour(payload, **kwargs):
        calls.append(dict(payload))
        return {
            "predicted_kwh": 1000.0 + len(calls) - 1,
            "patchtst_pred_log": None,
            "patchtst_fallback_reason": kwargs["patchtst_unavailable_reason"],
            "fusion_weights_used": {"w_xgb": 1.0, "w_patchtst": 0.0},
            "size_band": "small_medium",
        }

    monkeypatch.setattr(monthly, "predict_next_hour", fake_next_hour)
    result = monthly.predict_monthly(monthly_request(), building_id="building-monthly")

    assert len(calls) == 720
    assert calls[0]["cons_lag1"] == 336
    assert calls[0]["cons_lag24"] == 313
    assert calls[0]["cons_lag168"] == 169
    assert calls[0]["site_timezone"] == "America/Los_Angeles"
    assert calls[1]["cons_lag1"] == 1000
    assert calls[24]["cons_lag24"] == 1000
    assert calls[168]["cons_lag168"] == 1000
    assert calls[169]["cons_lag168"] == 1001
    assert result.history_source == "meter_history"
    assert result.model_mode == "xgboost_fallback"
    assert result.calibration_method == "recent_336h_energy_anchor_80pct"
    assert result.raw_model_total_kwh == 978840.0
    assert result.history_anchor_total_kwh == 121320.0
    assert result.total_monthly_kwh == pytest.approx(292824.0, abs=1)
    assert result.weather_source == "test_weather"


def test_monthly_rollout_builds_patchtst_input_for_every_hour(monkeypatch):
    start = datetime(2026, 8, 25, 12, tzinfo=timezone.utc)
    history = [
        MeterReading(timestamp=start - timedelta(hours=336 - index), kwh=120 + index / 10)
        for index in range(336)
    ]
    historical_weather = [
        {
            "timestamp": (start - timedelta(hours=336 - index)).isoformat(),
            "airTemperature": 20,
            "dewTemperature": 10,
            "cloudCoverage": 3,
            "precipDepth1HR": 0,
            "seaLvlPressure": 1013,
            "windDirection": 180,
            "windSpeed": 3,
        }
        for index in range(336)
    ]
    monkeypatch.setattr(
        monthly,
        "_initial_meter_history",
        lambda building_id, timestamp: (history, "UTC", None),
    )
    monkeypatch.setattr(loader, "patchtst_model", object())
    monkeypatch.setattr(
        loader,
        "patchtst_scaler",
        joblib.load(MODEL_ROOT / "btx-v3" / "scaler.pkl"),
    )

    shapes = []

    def fake_fused(payload, **kwargs):
        patch_inputs = kwargs["patchtst_inputs"]
        shapes.append((patch_inputs.sequence.shape, patch_inputs.building_token.shape))
        return {
            "predicted_kwh": 140.0,
            "patchtst_pred_log": 0.1,
            "patchtst_fallback_reason": None,
            "fusion_weights_used": {"w_xgb": 0.4941, "w_patchtst": 0.5059},
            "size_band": "small_medium",
        }

    monkeypatch.setattr(monthly, "predict_next_hour", fake_fused)
    result = monthly.predict_monthly(
        monthly_request(historical_weather=historical_weather),
        building_id="building-monthly",
    )

    assert len(shapes) == 720
    assert set(shapes) == {((1, 168, 30), (1, 5))}
    assert result.patchtst_hours_used == 720
    assert result.model_mode == "btx_size_stratified"
    assert result.patchtst_fallback_reason is None
    assert result.calibration_method == "recent_336h_energy_anchor_80pct"
    assert result.raw_model_total_kwh == 100800.0
    assert result.history_anchor_total_kwh == 98460.0
