"""Open-Meteo history mapping must preserve BTX units and hourly timestamps."""

from datetime import datetime, timezone

import pytest

from app.core.errors import WeatherHistoryError
from app.services.weather import fetch_patchtst_weather_history


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def weather_payload(null_cloud=False):
    return {
        "hourly": {
            "time": ["2026-01-01T00:00", "2026-01-01T01:00"],
            "temperature_2m": [20.0, 21.0],
            "dew_point_2m": [10.0, 11.0],
            "cloud_cover": [50.0, None if null_cloud else 100.0],
            "precipitation": [0.0, 0.2],
            "pressure_msl": [1012.0, 1013.0],
            "wind_speed_10m": [3.0, 4.0],
            "wind_direction_10m": [180.0, 190.0],
        }
    }


def test_weather_history_maps_percent_to_oktas_and_requests_metres_per_second(monkeypatch):
    captured = {}

    def fake_get(url, params, timeout):
        captured.update({"url": url, "params": params, "timeout": timeout})
        return FakeResponse(weather_payload())

    monkeypatch.setattr("app.services.weather.requests.get", fake_get)
    rows = fetch_patchtst_weather_history(
        51.5,
        -0.12,
        datetime(2026, 1, 1, 0, tzinfo=timezone.utc),
        datetime(2026, 1, 1, 1, tzinfo=timezone.utc),
    )

    assert captured["params"]["timezone"] == "GMT"
    assert captured["params"]["wind_speed_unit"] == "ms"
    assert "pressure_msl" in captured["params"]["hourly"]
    assert rows[0]["cloudCoverage"] == 4.0
    assert rows[1]["cloudCoverage"] == 8.0
    assert rows[0]["timestamp"] == datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert rows[1]["windSpeed"] == 4.0


def test_weather_history_rejects_null_values(monkeypatch):
    monkeypatch.setattr(
        "app.services.weather.requests.get",
        lambda *_args, **_kwargs: FakeResponse(weather_payload(null_cloud=True)),
    )

    with pytest.raises(WeatherHistoryError, match="null values"):
        fetch_patchtst_weather_history(
            51.5,
            -0.12,
            datetime(2026, 1, 1, 0, tzinfo=timezone.utc),
            datetime(2026, 1, 1, 1, tzinfo=timezone.utc),
        )
