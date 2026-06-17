import requests
from datetime import datetime, timedelta
from math import sin, cos, pi, radians, degrees, sqrt, exp
from typing import Dict, List, Optional
import calendar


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
        "cloudCoverage": 50.0,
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
    }


def fetch_weather(lat: float, lng: float, start_date: str, end_date: str) -> Optional[List[Dict]]:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lng,
        "hourly": (
            "temperature_2m,cloudcover,dewpoint_2m,precipitation,"
            "surface_pressure,windspeed_10m,winddirection_10m,"
            "shortwave_radiation,direct_normal_irradiance,diffuse_radiation"
        ),
        "start_date": start_date,
        "end_date": end_date,
        "timezone": "auto",
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception:
        return None

    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        return None

    rows = []
    for i, t in enumerate(times):
        dt = datetime.fromisoformat(t)
        rows.append({
            "airTemperature": hourly["temperature_2m"][i] or 15.0,
            "cloudCoverage": (hourly["cloudcover"][i] or 0) / 10.0,
            "dewTemperature": hourly["dewpoint_2m"][i] or 10.0,
            "precipDepth1HR": hourly["precipitation"][i] or 0.0,
            "seaLvlPressure": hourly["surface_pressure"][i] or 1013.25,
            "windSpeed": hourly["windspeed_10m"][i] or 0.0,
            "windDirection": hourly["winddirection_10m"][i] or 0.0,
            "hour": dt.hour,
            "dayofweek": dt.weekday(),
            "month": dt.month,
            "ghi_wm2": float(hourly.get("shortwave_radiation", [None])[i] or 0),
            "dni_wm2": float(hourly.get("direct_normal_irradiance", [None])[i] or 0),
            "dhi_wm2": float(hourly.get("diffuse_radiation", [None])[i] or 0),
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
        "cloud_avg": round(sum(clouds) / len(clouds) * 10, 0),  # back to %
        "precip_total": round(sum(precips), 2),
    }
