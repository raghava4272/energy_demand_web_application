"""Meter-history ingestion and readiness schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class MeterReadingInput(BaseModel):
    timestamp: datetime
    electricity_consumption_kwh: float = Field(ge=0, allow_inf_nan=False)


class MeterHistoryReplaceRequest(BaseModel):
    site_timezone: str = Field(min_length=1, max_length=128)
    unit: Literal["kWh"] = "kWh"
    readings: list[MeterReadingInput] = Field(min_length=1, max_length=10_000)


class MeterHistoryStatusResponse(BaseModel):
    building_id: str
    site_timezone: str
    unit: Literal["kWh"]
    reading_count: int
    continuous_hours: int
    required_hours: int
    first_timestamp: datetime
    last_timestamp: datetime
    patchtst_ready: bool
    fallback_model: Literal["xgboost"] | None
