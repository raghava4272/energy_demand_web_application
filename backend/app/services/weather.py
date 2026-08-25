import requests
from datetime import datetime, timedelta, timezone
from math import sin, cos, pi, radians, degrees, sqrt, exp
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import calendar

from ..core.errors import WeatherHistoryError


CLIMATE_NORMALS = {
    "equatorial": {
        1: (27, 85, 1.5), 2: (27, 85, 1.5), 3: (27, 85, 2.0),
        4: (28, 83, 2.0), 5: (28, 82, 1.8), 6: (27, 83, 1.5),
        7: (27, 83, 1.5), 8: (27, 83, 1.5), 9: (27, 84, 1.8),
        10: (27, 85, 2.0), 11: (27, 85, 2.0), 12: (27, 85, 1.8),
    },
    "tropical": {
        1: (24, 70, 0.5), 2: (25, 68, 0.3), 3: (27, 65, 0.5),
        4: (30, 60, 1.0), 5: (31, 65, 2.0), 6: (30, 78, 4.0),
        7: (29, 82, 5.0), 8: (29, 82, 5.0), 9: (29, 80, 4.0),
        10: (28, 75, 3.0), 11: (26, 72, 1.5), 12: (24, 70, 0.8),
    },
    "subtropical": {
        1: (10, 65, 1.0), 2: (12, 62, 0.8), 3: (15, 60, 1.0),
        4: (19, 55, 0.8), 5: (24, 50, 0.5), 6: (28, 45, 0.2),
        7: (31, 42, 0.1), 8: (30, 43, 0.2), 9: (26, 48, 0.4),
        10: (20, 55, 0.6), 11: (14, 62, 1.0), 12: (11, 66, 1.2),
    },
    "temperate": {
        1: (2, 78, 1.5), 2: (3, 75, 1.2), 3: (7, 70, 1.5),
        4: (11, 65, 1.2), 5: (15, 62, 1.5), 6: (19, 65, 1.8),
        7: (21, 67, 2.0), 8: (21, 67, 1.8), 9: (17, 70, 1.5),
        10: (12, 75, 1.8), 11: (6, 80, 2.0), 12: (3, 82, 2.0),
    },
    "polar": {
        1: (-15, 80, 0.5), 2: (-13, 78, 0.5), 3: (-7, 75, 0.8),
        4: (0, 72, 1.0), 5: (7, 68, 1.2), 6: (14, 65, 1.5),
        7: (17, 67, 1.8), 8: (15, 68, 1.5), 9: (8, 72, 1.2),
        10: (0, 78, 1.0), 11: (-8, 82, 0.8), 12: (-13, 82, 0.5),
    },
}

# Clearness index by climate zone (fraction of extra-terrestrial radiation reaching surface)
ZONE_CLEARNESS = {
    "equatorial": 0.45, "tropical": 0.55, "subtropical": 0.62,
    "temperate": 0.48, "polar": 0.38,
}

SOLAR_CONSTANT = 1361.0  # W/m²
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def _open_meteo(params: dict, *, timeout: int = 15) -> dict:
    try:
        response = requests.get(OPEN_METEO_URL, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        raise WeatherHistoryError(f"Open-Meteo request failed: {exc}") from exc
    if not isinstance(payload.get("hourly"), dict):
        raise WeatherHistoryError("Open-Meteo response has no hourly weather object")
    return payload


def _required_hourly(payload: dict, names: list[str]) -> tuple[list[str], dict[str, list]]:
    hourly = payload["hourly"]
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise WeatherHistoryError("Open-Meteo response contains no hourly timestamps")
    fields = {}
    for name in names:
        values = hourly.get(name)
        if not isinstance(values, list) or len(values) != len(times):
            raise WeatherHistoryError(
                f"Open-Meteo field {name} is missing or has the wrong length"
            )
        if any(value is None for value in values):
            raise WeatherHistoryError(f"Open-Meteo field {name} contains null values")
        fields[name] = values
    return times, fields


def _available_hourly_prefix(
    payload: dict,
    names: list[str],
) -> tuple[list[str], dict[str, list]]:
    """Return the longest common non-null prefix from an Open-Meteo forecast."""

    hourly = payload["hourly"]
    times = hourly.get("time")
    if not isinstance(times, list) or not times:
        raise WeatherHistoryError("Open-Meteo response contains no hourly timestamps")
    raw_fields = {}
    available = len(times)
    for name in names:
        values = hourly.get(name)
        if not isinstance(values, list) or len(values) != len(times):
            raise WeatherHistoryError(
                f"Open-Meteo field {name} is missing or has the wrong length"
            )
        raw_fields[name] = values
        first_null = next(
            (index for index, value in enumerate(values) if value is None),
            len(values),
        )
        available = min(available, first_null)
    if available < 24:
        raise WeatherHistoryError(
            f"Open-Meteo returned only {available} complete hourly rows"
        )
    return (
        times[:available],
        {name: values[:available] for name, values in raw_fields.items()},
    )


def _utc_timestamp(value: str, site_timezone: str | None = None) -> datetime:
    timestamp = datetime.fromisoformat(value)
    if timestamp.tzinfo is None:
        if site_timezone:
            try:
                return timestamp.replace(tzinfo=ZoneInfo(site_timezone)).astimezone(timezone.utc)
            except (ZoneInfoNotFoundError, ValueError) as exc:
                raise WeatherHistoryError(
                    f"Open-Meteo returned an invalid timezone: {site_timezone!r}"
                ) from exc
        return timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc)


def _extend_hourly_climatology(values: list[float], target: int) -> list[float]:
    if not values:
        raise WeatherHistoryError("Cannot extend an empty hourly weather series")
    clean = [float(value) for value in values]
    buckets = [clean[index::24] for index in range(24)]
    global_mean = sum(clean) / len(clean)
    normals = [sum(bucket) / len(bucket) if bucket else global_mean for bucket in buckets]
    output = clean[:target]
    while len(output) < target:
        output.append(normals[len(output) % 24])
    return output


def fetch_current_weather(lat: float, lng: float) -> dict:
    """Return target-hour model weather with explicit display/model wind units."""

    payload = _open_meteo({
        "latitude": lat,
        "longitude": lng,
        "hourly": (
            "temperature_2m,dew_point_2m,cloud_cover,precipitation,"
            "pressure_msl,wind_speed_10m,wind_direction_10m"
        ),
        "forecast_hours": 2,
        "timezone": "auto",
        "wind_speed_unit": "ms",
    })
    times, fields = _required_hourly(payload, [
        "temperature_2m", "dew_point_2m", "cloud_cover", "precipitation",
        "pressure_msl", "wind_speed_10m", "wind_direction_10m",
    ])
    index = 1 if len(times) > 1 else 0
    wind_mps = float(fields["wind_speed_10m"][index])
    return {
        "airTemperature": float(fields["temperature_2m"][index]),
        "dewTemperature": float(fields["dew_point_2m"][index]),
        "cloudCoverage": float(fields["cloud_cover"][index]) * 8.0 / 100.0,
        "precipDepth1HR": float(fields["precipitation"][index]),
        "seaLvlPressure": float(fields["pressure_msl"][index]),
        "windSpeed": wind_mps * 3.6,
        "windSpeedMps": wind_mps,
        "windDirection": float(fields["wind_direction_10m"][index]),
        "timestamp": _utc_timestamp(times[index], payload.get("timezone")).isoformat(),
        "site_timezone": payload.get("timezone", "UTC"),
        "weather_source": "open_meteo_forecast",
        "display_wind_unit": "km/h",
        "model_wind_unit": "m/s",
        "pressure_unit": "hPa_msl",
        "cloud_unit": "oktas",
    }


def fetch_monthly_weather(lat: float, lng: float) -> dict:
    """Return exactly 720 model-weather hours with explicit provenance."""

    payload = _open_meteo({
        "latitude": lat,
        "longitude": lng,
        "hourly": (
            "temperature_2m,dew_point_2m,cloud_cover,precipitation,"
            "pressure_msl,wind_speed_10m,wind_direction_10m"
        ),
        "forecast_hours": 384,
        "timezone": "auto",
        "wind_speed_unit": "ms",
    })
    times, fields = _available_hourly_prefix(payload, [
        "temperature_2m", "dew_point_2m", "cloud_cover", "precipitation",
        "pressure_msl", "wind_speed_10m", "wind_direction_10m",
    ])
    available = len(times)
    return {
        "hourly_air_temperature": _extend_hourly_climatology(fields["temperature_2m"], 720),
        "hourly_dew_temperature": _extend_hourly_climatology(fields["dew_point_2m"], 720),
        "hourly_cloud_coverage": [
            min(8.0, max(0.0, value * 8.0 / 100.0))
            for value in _extend_hourly_climatology(fields["cloud_cover"], 720)
        ],
        "hourly_precip": [
            max(0.0, value)
            for value in _extend_hourly_climatology(fields["precipitation"], 720)
        ],
        "hourly_sea_level_pressure": _extend_hourly_climatology(fields["pressure_msl"], 720),
        "hourly_wind_direction": [
            min(360.0, max(0.0, value))
            for value in _extend_hourly_climatology(fields["wind_direction_10m"], 720)
        ],
        "hourly_wind_speed": [
            max(0.0, value)
            for value in _extend_hourly_climatology(fields["wind_speed_10m"], 720)
        ],
        "start_timestamp": _utc_timestamp(times[0], payload.get("timezone")).isoformat(),
        "site_timezone": payload.get("timezone", "UTC"),
        "weather_source": "open_meteo_forecast_plus_diurnal_climatology",
        "available_hours": available,
        "weather_units": {
            "temperature": "degC", "cloud": "oktas", "precipitation": "mm",
            "pressure": "hPa_msl", "wind_speed": "m/s", "wind_direction": "degrees",
        },
    }


def fetch_solar_weather(lat: float, lng: float) -> dict:
    """Return measured-model GHI/DNI/DHI for one hour and 30 planning days."""

    payload = _open_meteo({
        "latitude": lat,
        "longitude": lng,
        "hourly": (
            "temperature_2m,wind_speed_10m,shortwave_radiation,"
            "direct_normal_irradiance,diffuse_radiation"
        ),
        "forecast_hours": 384,
        "timezone": "auto",
        "wind_speed_unit": "ms",
    })
    times, fields = _available_hourly_prefix(payload, [
        "temperature_2m", "wind_speed_10m", "shortwave_radiation",
        "direct_normal_irradiance", "diffuse_radiation",
    ])
    target_index = 1 if len(times) > 1 else 0

    daily_weather = []
    for start in range(0, len(times), 24):
        end = min(start + 24, len(times))
        if end - start < 24:
            break
        count = end - start
        daily_weather.append({
            "ghi_kwh_per_m2": round(sum(fields["shortwave_radiation"][start:end]) / 1000.0, 3),
            "dni_kwh_per_m2": round(sum(fields["direct_normal_irradiance"][start:end]) / 1000.0, 3),
            "dhi_kwh_per_m2": round(sum(fields["diffuse_radiation"][start:end]) / 1000.0, 3),
            "air_temperature": round(sum(fields["temperature_2m"][start:end]) / count, 2),
            "wind_speed": round(sum(fields["wind_speed_10m"][start:end]) / count, 2),
        })
    if not daily_weather:
        raise WeatherHistoryError("Open-Meteo returned less than one solar-weather day")
    available_days = len(daily_weather)
    normal = {
        name: sum(day[name] for day in daily_weather) / available_days
        for name in daily_weather[0]
    }
    while len(daily_weather) < 30:
        daily_weather.append({name: round(value, 3) for name, value in normal.items()})

    average_daily = {
        name: round(sum(day[name] for day in daily_weather[:available_days]) / available_days, 3)
        for name in daily_weather[0]
    }
    return {
        **average_daily,
        "target_hour": {
            "timestamp": _utc_timestamp(times[target_index], payload.get("timezone")).isoformat(),
            "ghi_kwh_per_m2": round(float(fields["shortwave_radiation"][target_index]) / 1000.0, 4),
            "dni_kwh_per_m2": round(float(fields["direct_normal_irradiance"][target_index]) / 1000.0, 4),
            "dhi_kwh_per_m2": round(float(fields["diffuse_radiation"][target_index]) / 1000.0, 4),
            "air_temperature": float(fields["temperature_2m"][target_index]),
            "wind_speed": float(fields["wind_speed_10m"][target_index]),
        },
        "daily_weather": daily_weather[:30],
        "available_days": available_days,
        "irradiance_source": "open_meteo_hourly_forecast",
        "dni_dhi_estimated": False,
        "weather_source": "open_meteo_forecast_plus_daily_climatology",
        "radiation_input_unit": "W/m2",
        "radiation_output_unit": "kWh/m2_per_period",
        "wind_speed_unit": "m/s",
        "site_timezone": payload.get("timezone", "UTC"),
    }


def _get_climate_zone(lat: float) -> str:
    abs_lat = abs(lat)
    if abs_lat <= 15:
        return "equatorial"
    elif abs_lat <= 30:
        return "tropical"
    elif abs_lat <= 45:
        return "subtropical"
    elif abs_lat <= 60:
        return "temperate"
    else:
        return "polar"


def _synthetic_solar(lat: float, month: int, hour: int) -> tuple:
    """
    Estimate GHI, DNI, DHI for climate-normals fallback using simple clear-sky model.
    Uses Orgill & Hollands (1977) diffuse fraction correlation.
    Returns (ghi_Wm2, dni_Wm2, dhi_Wm2).
    """
    zone = _get_climate_zone(lat)
    Kt = ZONE_CLEARNESS[zone]

    lat_rad = radians(lat)
    # Solar declination: approximate mid-month
    dec_rad = radians(23.45 * sin(radians(360 * (284 + month * 30.4) / 365)))
    hour_angle = radians((hour - 12) * 15)

    cos_zenith = (sin(lat_rad) * sin(dec_rad) +
                  cos(lat_rad) * cos(dec_rad) * cos(hour_angle))
    cos_zenith = max(cos_zenith, 0.0)

    ghi = SOLAR_CONSTANT * cos_zenith * Kt
    if ghi <= 0:
        return 0.0, 0.0, 0.0

    # Orgill & Hollands diffuse fraction
    kt_h = Kt  # hourly clearness index approximation
    if kt_h < 0.35:
        df = 1.0 - 0.249 * kt_h
    elif kt_h < 0.75:
        df = 1.577 - 1.84 * kt_h
    else:
        df = 0.177

    dhi = ghi * df
    beam = ghi - dhi
    dni = (beam / cos_zenith) if cos_zenith > 0.05 else 0.0

    return max(ghi, 0.0), max(dni, 0.0), max(dhi, 0.0)


def _climate_hour_data(lat: float, month: int, hour: int, day_of_week: int) -> Dict:
    zone = _get_climate_zone(lat)
    temp, rh, precip = CLIMATE_NORMALS[zone][month]

    hour_variation = 3 * sin(pi * (hour - 6) / 12)
    actual_temp = temp + hour_variation
    dew = actual_temp - ((100 - rh) / 5)

    ghi, dni, dhi = _synthetic_solar(lat, month, hour)

    return {
        "airTemperature": actual_temp,
        "cloudCoverage": 4.0,
        "dewTemperature": dew,
        "precipDepth1HR": precip / 24,
        "seaLvlPressure": 1013.25,
        "windSpeed": 3.0,
        "windDirection": 180.0,
        "hour": hour,
        "dayofweek": day_of_week,
        "month": month,
        "ghi_wm2": round(ghi, 1),
        "dni_wm2": round(dni, 1),
        "dhi_wm2": round(dhi, 1),
        "weather_source": "climate_normal_fallback",
    }


def fetch_weather(lat: float, lng: float, start_date: str, end_date: str) -> Optional[List[Dict]]:
    params = {
        "latitude": lat,
        "longitude": lng,
        "hourly": (
            "temperature_2m,cloud_cover,dew_point_2m,precipitation,"
            "pressure_msl,wind_speed_10m,wind_direction_10m,"
            "shortwave_radiation,direct_normal_irradiance,diffuse_radiation"
        ),
        "start_date": start_date,
        "end_date": end_date,
        "timezone": "GMT",
        "wind_speed_unit": "ms",
    }

    try:
        data = _open_meteo(params, timeout=10)
        times, fields = _required_hourly(data, [
            "temperature_2m", "cloud_cover", "dew_point_2m", "precipitation",
            "pressure_msl", "wind_speed_10m", "wind_direction_10m",
            "shortwave_radiation", "direct_normal_irradiance", "diffuse_radiation",
        ])
    except WeatherHistoryError:
        return None

    rows = []
    for i, t in enumerate(times):
        dt = datetime.fromisoformat(t)
        rows.append({
            "airTemperature": float(fields["temperature_2m"][i]),
            "cloudCoverage": float(fields["cloud_cover"][i]) * 8.0 / 100.0,
            "dewTemperature": float(fields["dew_point_2m"][i]),
            "precipDepth1HR": float(fields["precipitation"][i]),
            "seaLvlPressure": float(fields["pressure_msl"][i]),
            "windSpeed": float(fields["wind_speed_10m"][i]),
            "windDirection": float(fields["wind_direction_10m"][i]),
            "hour": dt.hour,
            "dayofweek": dt.weekday(),
            "month": dt.month,
            "ghi_wm2": float(fields["shortwave_radiation"][i]),
            "dni_wm2": float(fields["direct_normal_irradiance"][i]),
            "dhi_wm2": float(fields["diffuse_radiation"][i]),
            "weather_source": "open_meteo_forecast",
        })
    return rows


def get_weather_for_day(lat: float, lng: float, date_str: str) -> List[Dict]:
    rows = fetch_weather(lat, lng, date_str, date_str)
    if rows and len(rows) >= 24:
        return rows[:24]

    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return [_climate_hour_data(lat, dt.month, h, dt.weekday()) for h in range(24)]


def get_weather_for_month(lat: float, lng: float, month: int, year: int) -> List[Dict]:
    days_in_month = calendar.monthrange(year, month)[1]
    start = datetime(year, month, 1)
    end = datetime(year, month, days_in_month)
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")

    today = datetime.utcnow().date()
    max_forecast = today + timedelta(days=16)

    if end.date() <= max_forecast:
        rows = fetch_weather(lat, lng, start_str, end_str)
        if rows and len(rows) >= days_in_month * 24:
            return rows[:days_in_month * 24]

    elif start.date() <= max_forecast:
        forecast_end = min(end.date(), max_forecast)
        rows = fetch_weather(lat, lng, start_str, forecast_end.strftime("%Y-%m-%d"))
        if rows:
            remaining_start = forecast_end + timedelta(days=1)
            current = remaining_start
            while current <= end.date():
                dow = current.weekday()
                for h in range(24):
                    rows.append(_climate_hour_data(lat, current.month, h, dow))
                current += timedelta(days=1)
            return rows

    all_rows = []
    current = start
    while current.date() <= end.date():
        dow = current.weekday()
        for h in range(24):
            all_rows.append(_climate_hour_data(lat, current.month, h, dow))
        current += timedelta(days=1)
    return all_rows


def get_weather_summary(lat: float, lng: float, date_str: str) -> Dict:
    """Return a simple daily weather summary for the WeatherWidget."""
    rows = get_weather_for_day(lat, lng, date_str)
    if not rows:
        return {}
    temps = [r["airTemperature"] for r in rows]
    winds = [r["windSpeed"] for r in rows]
    clouds = [r["cloudCoverage"] for r in rows]
    precips = [r["precipDepth1HR"] for r in rows]
    return {
        "temp_avg": round(sum(temps) / len(temps), 1),
        "temp_min": round(min(temps), 1),
        "temp_max": round(max(temps), 1),
        "wind_avg": round(sum(winds) / len(winds), 1),
        "cloud_avg": round(sum(clouds) / len(clouds) * 12.5, 0),
        "precip_total": round(sum(precips), 2),
        "weather_source": rows[0].get("weather_source", "climate_normal_fallback"),
        "wind_speed_unit": "m/s",
        "pressure_unit": "hPa_msl",
    }


def fetch_patchtst_weather_history(
    lat: float,
    lng: float,
    start_timestamp: datetime,
    end_timestamp: datetime,
) -> list[dict]:
    """Fetch exact UTC hourly weather in the recovered PatchTST units."""

    start_utc = start_timestamp.astimezone(timezone.utc)
    end_utc = end_timestamp.astimezone(timezone.utc)
    if start_utc > end_utc:
        raise WeatherHistoryError("Weather-history start must not follow its end")

    params = {
        "latitude": lat,
        "longitude": lng,
        "hourly": (
            "temperature_2m,dew_point_2m,cloud_cover,precipitation,"
            "pressure_msl,wind_speed_10m,wind_direction_10m"
        ),
        "start_hour": start_utc.strftime("%Y-%m-%dT%H:%M"),
        "end_hour": end_utc.strftime("%Y-%m-%dT%H:%M"),
        "timezone": "GMT",
        "wind_speed_unit": "ms",
    }
    try:
        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params=params,
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        raise WeatherHistoryError(f"Open-Meteo history request failed: {exc}") from exc

    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise WeatherHistoryError("Open-Meteo response has no hourly weather object")
    times = hourly.get("time")
    fields = {
        "airTemperature": hourly.get("temperature_2m"),
        "dewTemperature": hourly.get("dew_point_2m"),
        "cloudCoverage": hourly.get("cloud_cover"),
        "precipDepth1HR": hourly.get("precipitation"),
        "seaLvlPressure": hourly.get("pressure_msl"),
        "windSpeed": hourly.get("wind_speed_10m"),
        "windDirection": hourly.get("wind_direction_10m"),
    }
    if not isinstance(times, list) or not times:
        raise WeatherHistoryError("Open-Meteo response contains no hourly timestamps")
    for name, values in fields.items():
        if not isinstance(values, list) or len(values) != len(times):
            raise WeatherHistoryError(
                f"Open-Meteo field {name} is missing or has the wrong length"
            )

    rows = []
    for index, timestamp_text in enumerate(times):
        try:
            timestamp = datetime.fromisoformat(timestamp_text)
        except (TypeError, ValueError) as exc:
            raise WeatherHistoryError(
                f"Invalid Open-Meteo timestamp at row {index}: {timestamp_text!r}"
            ) from exc
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        else:
            timestamp = timestamp.astimezone(timezone.utc)

        values = {name: series[index] for name, series in fields.items()}
        missing = [name for name, value in values.items() if value is None]
        if missing:
            raise WeatherHistoryError(
                f"Open-Meteo row {index} has null values for: {', '.join(missing)}"
            )
        rows.append(
            {
                "timestamp": timestamp,
                "airTemperature": float(values["airTemperature"]),
                "dewTemperature": float(values["dewTemperature"]),
                "cloudCoverage": float(values["cloudCoverage"]) * 8.0 / 100.0,
                "precipDepth1HR": float(values["precipDepth1HR"]),
                "seaLvlPressure": float(values["seaLvlPressure"]),
                "windSpeed": float(values["windSpeed"]),
                "windDirection": float(values["windDirection"]),
            }
        )
    return rows
