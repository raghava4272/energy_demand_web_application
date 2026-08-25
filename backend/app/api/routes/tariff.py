"""Electricity tariff support routes."""

from fastapi import APIRouter, Query

from ...schemas.tariff import TariffResponse
from ...services.tariff import get_energy_price


router = APIRouter(tags=["tariff"])


@router.get("/api/energy-price", response_model=TariffResponse)
def energy_price_endpoint(
    lat: float = Query(..., ge=-90, le=90, description="Latitude of the building"),
    lng: float = Query(..., ge=-180, le=180, description="Longitude of the building"),
):
    return get_energy_price(lat, lng)
