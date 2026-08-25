"""Live and recursive demand forecast routes."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, HTTPException

from ...core.errors import (
    MeterHistoryError,
    MeterHistoryNotFoundError,
    PatchTSTInputError,
    WeatherHistoryError,
)
from ...ml.btx import loader
from ...ml.btx.monthly import predict_monthly
from ...ml.btx.predictor import predict_next_hour
from ...ml.btx.sequence_builder import (
    PatchTSTBuildingMetadata,
    PatchTSTInputs,
    PatchTSTWeatherReading,
    build_patchtst_inputs,
)
from ...ml.btx.xgboost_predictor import model
from ...schemas.forecast import (
    LiveForecastRequest,
    LiveForecastResponse,
    MonthlyForecastRequest,
    MonthlyForecastResponse,
)
from ...services.meter_history import PATCHTST_HISTORY_HOURS, meter_history_store
from ...services.weather import fetch_patchtst_weather_history


router = APIRouter(prefix="/api/forecast", tags=["forecast"])


def location_building_id(lat: float, lng: float) -> str:
    """Return the stable meter-history key used by the unchanged location UI."""

    return f"location:{lat:.5f}:{lng:.5f}"


def _resolve_building_id(
    request: LiveForecastRequest | MonthlyForecastRequest,
) -> str | None:
    if request.building_id:
        return request.building_id
    if request.lat is not None and request.lng is not None:
        return location_building_id(request.lat, request.lng)
    return None


def _weather_readings(rows) -> list[PatchTSTWeatherReading]:
    readings = []
    for row in rows:
        value = row if isinstance(row, dict) else row.model_dump()
        readings.append(
            PatchTSTWeatherReading(
                timestamp=value["timestamp"],
                air_temperature_c=value["airTemperature"],
                cloud_coverage_oktas=value["cloudCoverage"],
                dew_temperature_c=value["dewTemperature"],
                precipitation_mm=value["precipDepth1HR"],
                sea_level_pressure_hpa=value["seaLvlPressure"],
                wind_direction_degrees=value["windDirection"],
                wind_speed_mps=value["windSpeed"],
            )
        )
    return readings


def _prepare_patchtst(
    request: LiveForecastRequest,
    building_id: str | None,
) -> tuple[PatchTSTInputs | None, dict[str, float] | None, str | None]:
    """Build PatchTST inputs and shared XGBoost lags without synthesizing data."""

    if building_id is None:
        return None, None, "No building_id or coordinates were supplied for meter history"

    try:
        status = meter_history_store.status(building_id)
        meter_history = meter_history_store.history_for_target(
            building_id,
            request.timestamp,
            PATCHTST_HISTORY_HOURS,
        )
    except (MeterHistoryNotFoundError, MeterHistoryError) as exc:
        return None, None, str(exc)

    shared_lags = {
        "cons_lag1": meter_history[-1].kwh,
        "cons_lag24": meter_history[-24].kwh,
        "cons_lag168": meter_history[-168].kwh,
    }
    if loader.patchtst_model is None or loader.patchtst_scaler is None:
        return None, shared_lags, "PatchTST checkpoint or scaler is not loaded"

    try:
        if request.historical_weather is not None:
            weather_rows = request.historical_weather
        elif request.lat is not None and request.lng is not None:
            weather_rows = fetch_patchtst_weather_history(
                request.lat,
                request.lng,
                request.timestamp - timedelta(hours=PATCHTST_HISTORY_HOURS),
                request.timestamp - timedelta(hours=1),
            )
        else:
            return (
                None,
                shared_lags,
                "PatchTST requires 336 aligned weather rows or building coordinates",
            )

        inputs = build_patchtst_inputs(
            meter_history=meter_history,
            weather_history=_weather_readings(weather_rows),
            target_timestamp=request.timestamp,
            site_timezone=status.site_timezone,
            building=PatchTSTBuildingMetadata(
                sqm=request.sqm,
                number_of_floors=request.numberoffloors,
                year_built=request.yearbuilt,
            ),
            scaler=loader.patchtst_scaler,
        )
        return inputs, shared_lags, None
    except (PatchTSTInputError, WeatherHistoryError) as exc:
        return None, shared_lags, str(exc)


@router.post("/live", response_model=LiveForecastResponse)
def live_forecast(request: LiveForecastRequest):
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="Live forecast model unavailable. Use the planning tool instead.",
        )
    try:
        building_id = _resolve_building_id(request)
        patchtst_inputs, shared_lags, patchtst_reason = _prepare_patchtst(
            request,
            building_id,
        )

        feature_payload = request.model_dump()
        if shared_lags is not None:
            feature_payload.update(shared_lags)
        effective_lags = shared_lags or {
            "cons_lag1": request.cons_lag1,
            "cons_lag24": request.cons_lag24,
            "cons_lag168": request.cons_lag168,
        }
        fusion_result = predict_next_hour(
            feature_payload,
            patchtst_inputs=patchtst_inputs,
            patchtst_unavailable_reason=patchtst_reason,
        )
        predicted_kwh = fusion_result["predicted_kwh"]
        lag1_ok = effective_lags["cons_lag1"] > 0
        lag24_ok = effective_lags["cons_lag24"] > 0
        lag168_ok = effective_lags["cons_lag168"] > 0
        available_lags = sum([lag1_ok, lag24_ok, lag168_ok])
        confidence = (
            "High" if available_lags == 3 else "Medium" if available_lags >= 1 else "Low"
        )

        return LiveForecastResponse(
            predicted_kwh=predicted_kwh,
            predicted_kwh_per_sqm=round(predicted_kwh / request.sqm, 4),
            estimated_cost=round(predicted_kwh * request.tariff_per_kwh, 2),
            confidence_label=confidence,
            lag_quality={
                "lag1_ok": lag1_ok,
                "lag24_ok": lag24_ok,
                "lag168_ok": lag168_ok,
            },
            timestamp_forecasted=request.timestamp,
            model=fusion_result["model_info"],
            fusion_weights_used=fusion_result.get("fusion_weights_used"),
            size_band=fusion_result.get("size_band"),
            xgb_pred_log=fusion_result.get("xgb_pred_log"),
            patchtst_pred_log=fusion_result.get("patchtst_pred_log"),
            building_id=building_id,
            patchtst_used=fusion_result.get("patchtst_pred_log") is not None,
            patchtst_fallback_reason=fusion_result.get("patchtst_fallback_reason"),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/monthly", response_model=MonthlyForecastResponse)
def monthly_forecast(request: MonthlyForecastRequest):
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="Live forecast model unavailable. Use the planning tool instead.",
        )
    try:
        return predict_monthly(request, building_id=_resolve_building_id(request))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
