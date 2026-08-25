"""Tariff response schemas."""

from typing import Optional

from pydantic import BaseModel


class TariffResponse(BaseModel):
    tariff_per_kwh: float
    currency: str
    zone: Optional[str] = None
    country: str
    source: str
    zone_source: Optional[str] = None
    as_of_year: int
    is_live: bool = False
