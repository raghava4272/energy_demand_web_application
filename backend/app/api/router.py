"""Application router composition."""

from fastapi import APIRouter

from .routes import forecast, health, meter_history, planning, solar, tariff, weather


api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(weather.router)
api_router.include_router(tariff.router)
api_router.include_router(planning.router)
api_router.include_router(meter_history.router)
api_router.include_router(forecast.router)
api_router.include_router(solar.router)
