from app.services.weather import (
    fetch_current_weather,
    fetch_monthly_weather,
    fetch_solar_weather,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


def hourly_payload(hours=48):
    return {
        "timezone": "Europe/London",
        "hourly": {
            "time": [f"2026-08-{25 + index // 24:02d}T{index % 24:02d}:00" for index in range(hours)],
            "temperature_2m": [20 + index % 24 for index in range(hours)],
            "dew_point_2m": [10.0] * hours,
            "cloud_cover": [100.0] * hours,
            "precipitation": [0.0] * hours,
            "pressure_msl": [1012.0] * hours,
            "wind_speed_10m": [4.0] * hours,
            "wind_direction_10m": [180.0] * hours,
            "shortwave_radiation": [500.0] * hours,
            "direct_normal_irradiance": [600.0] * hours,
            "diffuse_radiation": [100.0] * hours,
        }
    }


def test_current_weather_preserves_open_meteo_units(monkeypatch):
    captured = {}

    def fake_get(url, params, timeout):
        captured.update(params)
        return FakeResponse(hourly_payload(2))

    monkeypatch.setattr("app.services.weather.requests.get", fake_get)
    result = fetch_current_weather(51.5, -0.12)

    assert captured["wind_speed_unit"] == "ms"
    assert captured["timezone"] == "auto"
    assert "pressure_msl" in captured["hourly"]
    assert result["windSpeedMps"] == 4
    assert result["windSpeed"] == 14.4
    assert result["cloudCoverage"] == 8
    assert result["seaLvlPressure"] == 1012
    assert result["pressure_unit"] == "hPa_msl"
    assert result["site_timezone"] == "Europe/London"
    # August London is UTC+1; provider-local 01:00 becomes 00:00 UTC.
    assert result["timestamp"] == "2026-08-25T00:00:00+00:00"


def test_monthly_weather_uses_diurnal_climatology_not_cyclic_repetition(monkeypatch):
    payload = hourly_payload(48)
    monkeypatch.setattr(
        "app.services.weather.requests.get",
        lambda *_args, **_kwargs: FakeResponse(payload),
    )
    result = fetch_monthly_weather(51.5, -0.12)

    assert len(result["hourly_air_temperature"]) == 720
    assert result["available_hours"] == 48
    # Hour zero's two live values are both 20, so its climatology remains 20.
    assert result["hourly_air_temperature"][48] == 20
    assert result["hourly_cloud_coverage"][0] == 8
    assert result["weather_units"]["wind_speed"] == "m/s"
    assert result["site_timezone"] == "Europe/London"


def test_solar_weather_converts_hourly_watts_to_period_energy(monkeypatch):
    monkeypatch.setattr(
        "app.services.weather.requests.get",
        lambda *_args, **_kwargs: FakeResponse(hourly_payload(48)),
    )
    result = fetch_solar_weather(51.5, -0.12)

    assert result["target_hour"]["ghi_kwh_per_m2"] == 0.5
    assert result["daily_weather"][0]["ghi_kwh_per_m2"] == 12
    assert result["daily_weather"][0]["dni_kwh_per_m2"] == 14.4
    assert len(result["daily_weather"]) == 30
    assert result["available_days"] == 2
    assert result["dni_dhi_estimated"] is False
