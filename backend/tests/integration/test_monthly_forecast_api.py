from fastapi.testclient import TestClient

from app.main import app
from app.services.meter_history import meter_history_store


client = TestClient(app)


def test_monthly_route_runs_real_shared_xgboost_rollout_without_history():
    meter_history_store.clear()
    payload = {
        "building_id": "location:51.50740:-0.12780",
        "lat": 51.5074,
        "lng": -0.1278,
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
        "weather_source": "contract_test_climatology",
        "live_weather_hours": 0,
    }

    response = client.post("/api/forecast/monthly", json=payload)

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["hourly_predictions"]) == 720
    assert len(body["hourly_timestamps"]) == 720
    assert len(body["daily_kwh"]) == 30
    assert body["total_monthly_kwh"] != 75000
    assert body["model_mode"] == "xgboost_fallback"
    assert body["history_source"] == "three_lag_seeded_profile"
    assert body["patchtst_hours_used"] == 0
    assert body["weather_source"] == "contract_test_climatology"
    assert body["building_id"] == payload["building_id"]
    assert body["calibration_method"] == "none"
    assert body["history_anchor_total_kwh"] is None
