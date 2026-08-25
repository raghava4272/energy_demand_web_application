"""Recursive 720-hour BTX rollout through the shared one-hour predictor."""

from __future__ import annotations

from collections import deque
from datetime import timedelta

from ...core.errors import (
    MeterHistoryError,
    MeterHistoryNotFoundError,
    PatchTSTInputError,
    WeatherHistoryError,
)
from ...schemas.forecast import MonthlyForecastRequest, MonthlyForecastResponse
from ...services.meter_history import (
    PATCHTST_HISTORY_HOURS,
    MeterReading,
    meter_history_store,
)
from ...services.weather import fetch_patchtst_weather_history
from . import loader
from .predictor import predict_next_hour
from .sequence_builder import (
    PatchTSTBuildingMetadata,
    PatchTSTWeatherReading,
    build_patchtst_inputs,
)


FORECAST_HOURS = 720
MODEL_ENERGY_WEIGHT = 0.20
HISTORY_ENERGY_WEIGHT = 0.80


def _future_weather(
    req: MonthlyForecastRequest,
    index: int,
    timestamp,
) -> PatchTSTWeatherReading:
    return PatchTSTWeatherReading(
        timestamp=timestamp,
        air_temperature_c=req.hourly_air_temperature[index],
        cloud_coverage_oktas=req.hourly_cloud_coverage[index],
        dew_temperature_c=req.hourly_dew_temperature[index],
        precipitation_mm=req.hourly_precip[index],
        sea_level_pressure_hpa=req.hourly_sea_level_pressure[index],
        wind_direction_degrees=req.hourly_wind_direction[index],
        wind_speed_mps=req.hourly_wind_speed[index],
    )


def _historical_weather(rows) -> list[PatchTSTWeatherReading]:
    result = []
    for row in rows:
        value = row if isinstance(row, dict) else row.model_dump()
        result.append(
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
    return result


def _initial_meter_history(building_id: str | None, start_timestamp):
    if building_id is None:
        return None, None, "No building_id or coordinates were supplied for meter history"
    try:
        status = meter_history_store.status(building_id)
        readings = meter_history_store.history_for_target(
            building_id,
            start_timestamp,
            PATCHTST_HISTORY_HOURS,
        )
        return readings, status.site_timezone, None
    except (MeterHistoryNotFoundError, MeterHistoryError) as exc:
        return None, None, str(exc)


def _initial_patch_weather(req: MonthlyForecastRequest):
    if req.historical_weather is not None:
        return _historical_weather(req.historical_weather)
    if req.lat is None or req.lng is None:
        raise WeatherHistoryError(
            "PatchTST requires 336 aligned weather rows or building coordinates"
        )
    rows = fetch_patchtst_weather_history(
        req.lat,
        req.lng,
        req.start_timestamp - timedelta(hours=PATCHTST_HISTORY_HOURS),
        req.start_timestamp - timedelta(hours=1),
    )
    return _historical_weather(rows)


def predict_monthly(
    req: MonthlyForecastRequest,
    *,
    building_id: str | None = None,
) -> MonthlyForecastResponse:
    """Roll the shared next-hour predictor forward for exactly 720 hours."""

    start = req.start_timestamp
    meter_history, site_timezone, patch_reason = _initial_meter_history(
        building_id,
        start,
    )

    if meter_history is not None:
        lag_buffer = [reading.kwh for reading in meter_history[-168:]]
        rolling_meter = deque(meter_history, maxlen=PATCHTST_HISTORY_HOURS)
        history_source = "meter_history"
    else:
        # The visible UI supplies only these three XGBoost lags. Preserve the
        # existing approximation explicitly; it is never presented as BTX.
        lag_buffer = [req.cons_lag1] * 168
        lag_buffer[-24] = req.cons_lag24
        lag_buffer[-168] = req.cons_lag168
        rolling_meter = None
        history_source = "three_lag_seeded_profile"

    initial_lags = {
        "lag1_ok": lag_buffer[-1] > 0,
        "lag24_ok": lag_buffer[-24] > 0,
        "lag168_ok": lag_buffer[-168] > 0,
    }

    rolling_weather = None
    patch_context_usable = bool(
        rolling_meter is not None
        and loader.patchtst_model is not None
        and loader.patchtst_scaler is not None
    )
    if rolling_meter is not None and not patch_context_usable:
        patch_reason = "PatchTST checkpoint or scaler is not loaded"
    if patch_context_usable:
        try:
            rolling_weather = deque(
                _initial_patch_weather(req),
                maxlen=PATCHTST_HISTORY_HOURS,
            )
        except (PatchTSTInputError, WeatherHistoryError) as exc:
            patch_context_usable = False
            patch_reason = str(exc)

    building = PatchTSTBuildingMetadata(
        sqm=req.sqm,
        number_of_floors=req.numberoffloors,
        year_built=req.yearbuilt,
    )
    predictions: list[float] = []
    timestamps: list[str] = []
    patchtst_hours_used = 0
    last_result = None

    for index in range(FORECAST_HOURS):
        timestamp = start + timedelta(hours=index)
        weather = _future_weather(req, index, timestamp)
        patchtst_inputs = None

        if patch_context_usable:
            try:
                patchtst_inputs = build_patchtst_inputs(
                    meter_history=list(rolling_meter),
                    weather_history=list(rolling_weather),
                    target_timestamp=timestamp,
                    site_timezone=site_timezone,
                    building=building,
                    scaler=loader.patchtst_scaler,
                )
            except PatchTSTInputError as exc:
                patch_context_usable = False
                patch_reason = str(exc)

        payload = {
            "timestamp": timestamp,
            "airTemperature": weather.air_temperature_c,
            "dewTemperature": weather.dew_temperature_c,
            "cloudCoverage": weather.cloud_coverage_oktas,
            "precipDepth1HR": weather.precipitation_mm,
            "seaLvlPressure": weather.sea_level_pressure_hpa,
            "windDirection": weather.wind_direction_degrees,
            "windSpeed": weather.wind_speed_mps,
            "sqm": req.sqm,
            "numberoffloors": req.numberoffloors,
            "yearbuilt": req.yearbuilt,
            "steam": req.steam,
            "chilledwater": req.chilledwater,
            "cons_lag1": lag_buffer[-1],
            "cons_lag24": lag_buffer[-24],
            "cons_lag168": lag_buffer[-168],
            "primaryspaceusage": req.primaryspaceusage,
            "sub_primaryspaceusage": req.sub_primaryspaceusage,
            "site_timezone": req.site_timezone or site_timezone,
        }
        last_result = predict_next_hour(
            payload,
            patchtst_inputs=patchtst_inputs,
            patchtst_unavailable_reason=patch_reason,
        )
        prediction = float(last_result["predicted_kwh"])
        predictions.append(round(prediction, 2))
        timestamps.append(timestamp.isoformat())
        lag_buffer.append(prediction)

        if last_result.get("patchtst_pred_log") is not None:
            patchtst_hours_used += 1
        elif last_result.get("patchtst_fallback_reason"):
            patch_reason = last_result["patchtst_fallback_reason"]

        if rolling_meter is not None:
            rolling_meter.append(MeterReading(timestamp=timestamp, kwh=prediction))
        if rolling_weather is not None:
            rolling_weather.append(weather)

    raw_model_total = sum(predictions)
    calibration_method = "none"
    history_anchor_total = None
    if meter_history is not None:
        history_hourly_mean = sum(row.kwh for row in meter_history) / len(meter_history)
        history_anchor_total = history_hourly_mean * FORECAST_HOURS
        calibrated_total = (
            MODEL_ENERGY_WEIGHT * raw_model_total
            + HISTORY_ENERGY_WEIGHT * history_anchor_total
        )
        if raw_model_total > 0:
            scale = calibrated_total / raw_model_total
            predictions = [round(value * scale, 2) for value in predictions]
        elif calibrated_total > 0:
            predictions = [round(calibrated_total / FORECAST_HOURS, 2)] * FORECAST_HOURS
        calibration_method = "recent_336h_energy_anchor_80pct"

    daily_kwh = [
        round(sum(predictions[day * 24:(day + 1) * 24]), 1)
        for day in range(30)
    ]
    daily_dates = [(start + timedelta(days=day)).date().isoformat() for day in range(30)]
    total = sum(predictions)
    peak_index = max(range(FORECAST_HOURS), key=predictions.__getitem__)

    if patchtst_hours_used == FORECAST_HOURS:
        model_mode = "btx_size_stratified"
        model_label = "Bayesian Fusion (XGBoost + PatchTST v3) — 720-hour rollout"
        patch_reason = None
    elif patchtst_hours_used:
        model_mode = "mixed_fusion_fallback"
        model_label = (
            "Mixed BTX/XGBoost autoregressive rollout "
            f"({patchtst_hours_used}/{FORECAST_HOURS} fused hours)"
        )
    else:
        model_mode = "xgboost_fallback"
        model_label = "XGBoost autoregressive rollout (Transformer unavailable)"

    return MonthlyForecastResponse(
        total_monthly_kwh=round(total, 1),
        avg_daily_kwh=round(total / 30, 1),
        peak_hour_kwh=round(predictions[peak_index], 2),
        peak_hour_timestamp=timestamps[peak_index],
        min_hour_kwh=round(min(predictions), 2),
        estimated_monthly_cost=round(total * req.tariff_per_kwh, 2),
        estimated_daily_avg_cost=round(total / 30 * req.tariff_per_kwh, 2),
        hourly_predictions=predictions,
        hourly_timestamps=timestamps,
        daily_kwh=daily_kwh,
        daily_dates=daily_dates,
        daily_cost=[round(value * req.tariff_per_kwh, 2) for value in daily_kwh],
        model=model_label,
        lag_quality=initial_lags,
        peak_day_kwh=round(max(daily_kwh), 1),
        building_id=building_id,
        model_mode=model_mode,
        history_source=history_source,
        patchtst_hours_used=patchtst_hours_used,
        patchtst_fallback_reason=patch_reason,
        fusion_weights_used=last_result.get("fusion_weights_used"),
        size_band=last_result.get("size_band"),
        weather_source=req.weather_source,
        live_weather_hours=req.live_weather_hours,
        calibration_method=calibration_method,
        raw_model_total_kwh=round(raw_model_total, 1),
        history_anchor_total_kwh=(
            round(history_anchor_total, 1) if history_anchor_total is not None else None
        ),
    )
