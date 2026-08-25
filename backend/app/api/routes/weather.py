"""Weather support routes."""

from fastapi import APIRouter, HTTPException, Query

from ...core.errors import WeatherHistoryError
from ...services.weather import (
    fetch_current_weather,
    fetch_monthly_weather,
    fetch_solar_weather,
    get_weather_summary,
)


router = APIRouter(tags=["weather"])


def _weather_call(function, lat: float, lng: float):
    try:
        return function(lat, lng)
    except WeatherHistoryError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/api/weather/current")
def current_weather_endpoint(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
):
    return _weather_call(fetch_current_weather, lat, lng)


@router.get("/api/weather/monthly")
def monthly_weather_endpoint(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
):
    return _weather_call(fetch_monthly_weather, lat, lng)


@router.get("/api/weather/solar")
def solar_weather_endpoint(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
):
    return _weather_call(fetch_solar_weather, lat, lng)


@router.get("/weather")
def weather_endpoint(
    lat: float = Query(...),
    lng: float = Query(...),
    date: str = Query(...),
):
    try:
        summary = get_weather_summary(lat, lng, date)
        if not summary:
            raise HTTPException(status_code=503, detail="Weather data unavailable")
        return summary
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
