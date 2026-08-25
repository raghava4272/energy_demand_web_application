"""Feature primitives shared by inference pipelines."""

from math import cos, pi, sin


def cyclical_time_features(hour: int, dayofweek: int, month: int) -> dict[str, float]:
    """Encode hour, weekday, and month as continuous cyclical features."""
    return {
        "hour_sin": sin(2 * pi * hour / 24),
        "hour_cos": cos(2 * pi * hour / 24),
        "dayofweek_sin": sin(2 * pi * dayofweek / 7),
        "dayofweek_cos": cos(2 * pi * dayofweek / 7),
        "month_sin": sin(2 * pi * month / 12),
        "month_cos": cos(2 * pi * month / 12),
    }


def weather_derived_features(air_temperature: float, dew_temperature: float,
                             precipitation: float, cloud_coverage: float) -> dict[str, float]:
    """Return derived weather values shared by the XGBoost pipelines."""
    return {
        "temp_diff": air_temperature - dew_temperature,
        "cooling_degree": max(air_temperature - 18, 0),
        "heating_degree": max(18 - air_temperature, 0),
        "is_raining": int(precipitation > 0),
        "high_cloud": int(cloud_coverage >= 6),
    }
