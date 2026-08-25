"""Live and monthly demand forecast API schemas."""

import math
from datetime import datetime
from typing import List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator


class PatchTSTWeatherInput(BaseModel):
    timestamp: datetime
    airTemperature: float = Field(allow_inf_nan=False)
    dewTemperature: float = Field(allow_inf_nan=False)
    cloudCoverage: float = Field(ge=0, le=8, allow_inf_nan=False)
    precipDepth1HR: float = Field(ge=0, allow_inf_nan=False)
    seaLvlPressure: float = Field(allow_inf_nan=False)
    windDirection: float = Field(ge=0, le=360, allow_inf_nan=False)
    windSpeed: float = Field(ge=0, allow_inf_nan=False)

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_hourly_and_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("weather timestamp must include a UTC offset")
        if any((value.minute, value.second, value.microsecond)):
            raise ValueError("weather timestamp must be aligned to the hour")
        return value


class LiveForecastRequest(BaseModel):
    building_id: Optional[str] = Field(
        default=None,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$",
    )
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    sqm: float = Field(..., gt=0)
    numberoffloors: float = Field(1, ge=1)
    yearbuilt: float = Field(1990, ge=1800, le=2100)
    primaryspaceusage: str = "Office"
    sub_primaryspaceusage: str = "Unknown"
    steam: float = 0
    chilledwater: float = 0
    timestamp: datetime
    airTemperature: float
    dewTemperature: float
    cloudCoverage: float = 3
    precipDepth1HR: float = 0
    seaLvlPressure: float = 1013
    windDirection: float = 180
    windSpeed: float = 3
    cons_lag1: float
    cons_lag24: float
    cons_lag168: float
    tariff_per_kwh: float = 0.12
    site_timezone: Optional[str] = Field(default=None, min_length=1, max_length=128)
    historical_weather: Optional[List[PatchTSTWeatherInput]] = Field(
        default=None,
        min_length=336,
        max_length=336,
    )

    @field_validator("timestamp")
    @classmethod
    def target_must_be_hourly_and_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a UTC offset")
        if any((value.minute, value.second, value.microsecond)):
            raise ValueError("timestamp must be aligned to the hour")
        return value

    @model_validator(mode="after")
    def coordinates_must_be_a_pair(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be provided together")
        return self

    @field_validator("site_timezone")
    @classmethod
    def timezone_must_be_iana(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("site_timezone must be a valid IANA timezone") from exc
        return value


class LiveForecastResponse(BaseModel):
    predicted_kwh: float
    predicted_kwh_per_sqm: float
    estimated_cost: float
    confidence_label: str
    lag_quality: dict
    timestamp_forecasted: datetime
    model: str = "Model B — Bayesian Fusion (XGBoost + PatchTST v3)"
    fusion_weights_used: Optional[dict] = None
    size_band: Optional[str] = None
    xgb_pred_log: Optional[float] = None
    patchtst_pred_log: Optional[float] = None
    building_id: Optional[str] = None
    patchtst_used: bool = False
    patchtst_fallback_reason: Optional[str] = None


class MonthlyForecastRequest(BaseModel):
    building_id: Optional[str] = Field(
        default=None,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$",
    )
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    sqm: float = Field(..., gt=0)
    numberoffloors: float = Field(1, ge=1)
    yearbuilt: float = Field(1990, ge=1800, le=2100)
    primaryspaceusage: str = "Office"
    sub_primaryspaceusage: str = "Unknown"
    steam: float = 0
    chilledwater: float = 0
    cons_lag1: float
    cons_lag24: float
    cons_lag168: float
    start_timestamp: datetime
    hourly_air_temperature: List[float] = Field(min_length=720, max_length=720)
    hourly_dew_temperature: List[float] = Field(min_length=720, max_length=720)
    hourly_cloud_coverage: List[float] = Field(min_length=720, max_length=720)
    hourly_precip: List[float] = Field(min_length=720, max_length=720)
    hourly_sea_level_pressure: List[float] = Field(min_length=720, max_length=720)
    hourly_wind_direction: List[float] = Field(min_length=720, max_length=720)
    hourly_wind_speed: List[float] = Field(min_length=720, max_length=720)
    tariff_per_kwh: float = 0.12
    weather_source: str = Field(default="unspecified", min_length=1, max_length=96)
    live_weather_hours: int = Field(default=0, ge=0, le=720)
    site_timezone: Optional[str] = Field(default=None, min_length=1, max_length=128)
    historical_weather: Optional[List[PatchTSTWeatherInput]] = Field(
        default=None,
        min_length=336,
        max_length=336,
    )

    @field_validator("start_timestamp")
    @classmethod
    def start_must_be_hourly_and_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("start_timestamp must include a UTC offset")
        if any((value.minute, value.second, value.microsecond)):
            raise ValueError("start_timestamp must be aligned to the hour")
        return value

    @model_validator(mode="after")
    def validate_monthly_weather(self):
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be provided together")
        arrays = {
            "hourly_air_temperature": self.hourly_air_temperature,
            "hourly_dew_temperature": self.hourly_dew_temperature,
            "hourly_cloud_coverage": self.hourly_cloud_coverage,
            "hourly_precip": self.hourly_precip,
            "hourly_sea_level_pressure": self.hourly_sea_level_pressure,
            "hourly_wind_direction": self.hourly_wind_direction,
            "hourly_wind_speed": self.hourly_wind_speed,
        }
        for name, values in arrays.items():
            if not all(math.isfinite(value) for value in values):
                raise ValueError(f"{name} must contain only finite values")
        if not all(0 <= value <= 8 for value in self.hourly_cloud_coverage):
            raise ValueError("hourly_cloud_coverage values must be within 0-8 oktas")
        if not all(value >= 0 for value in self.hourly_precip):
            raise ValueError("hourly_precip values cannot be negative")
        if not all(0 <= value <= 360 for value in self.hourly_wind_direction):
            raise ValueError("hourly_wind_direction values must be within 0-360 degrees")
        if not all(value >= 0 for value in self.hourly_wind_speed):
            raise ValueError("hourly_wind_speed values cannot be negative")
        return self

    @field_validator("site_timezone")
    @classmethod
    def timezone_must_be_iana(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("site_timezone must be a valid IANA timezone") from exc
        return value


class MonthlyForecastResponse(BaseModel):
    total_monthly_kwh: float
    avg_daily_kwh: float
    peak_hour_kwh: float
    peak_hour_timestamp: str
    min_hour_kwh: float
    estimated_monthly_cost: float
    estimated_daily_avg_cost: float
    hourly_predictions: List[float]
    hourly_timestamps: List[str]
    daily_kwh: List[float]
    daily_dates: List[str]
    daily_cost: List[float]
    model: str = "Model B — XGBoost autoregressive rollout (BDG-2, R²=0.9829)"
    lag_quality: dict
    peak_day_kwh: float
    building_id: Optional[str] = None
    model_mode: str
    history_source: str
    patchtst_hours_used: int = 0
    patchtst_fallback_reason: Optional[str] = None
    fusion_weights_used: Optional[dict] = None
    size_band: Optional[str] = None
    weather_source: str
    live_weather_hours: int
    calibration_method: str = "none"
    raw_model_total_kwh: Optional[float] = None
    history_anchor_total_kwh: Optional[float] = None
