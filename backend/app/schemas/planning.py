"""Planning forecast API schemas."""

from typing import Optional

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    lat: float
    lng: float
    sqm: float = Field(..., ge=50, le=500000, description="Floor area in m²")
    numberoffloors: int = Field(..., ge=1, le=200)
    yearbuilt: int = Field(..., ge=1800, le=2024)
    primaryspaceusage: str
    sub_primaryspaceusage: str
    prediction_type: str = "day"
    date: Optional[str] = None
    hour: Optional[int] = Field(None, ge=0, le=23)
    month: Optional[int] = Field(None, ge=1, le=12)
    year: Optional[int] = Field(None, ge=2024, le=2100)
    tariff: float = Field(0.12, ge=0, le=10)
    currency: str = "$"
    solar_kw: float = Field(0.0, ge=0, le=50000)

