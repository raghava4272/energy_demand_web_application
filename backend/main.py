import warnings
warnings.filterwarnings("ignore", message="X has feature names")

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, validator
from typing import Optional, List
import math
from datetime import datetime, timedelta
import calendar
import os
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.preprocessing import OrdinalEncoder

from predictor import predict_hourly
from weather import (
    get_weather_for_day, get_weather_for_month,
    get_weather_summary,
)
from output_layer import format_report
from energy_price import get_energy_price
# solar_calculator is still used by output_layer; not imported here directly

from dotenv import load_dotenv
load_dotenv()

# === Model B — XGBoost Live Forecasting ===

MODEL_B_FEATURES = [
    "airTemperature", "cloudCoverage", "dewTemperature",
    "precipDepth1HR", "seaLvlPressure", "windDirection", "windSpeed",
    "sqm", "numberoffloors", "yearbuilt", "steam", "chilledwater",
    "log_sqm", "building_age", "sqm_per_floor",
    "hour", "dayofweek", "month",
    "is_weekend", "is_business_hour",
    "hour_sin", "hour_cos", "dayofweek_sin", "dayofweek_cos",
    "month_sin", "month_cos",
    "temp_diff", "cooling_degree", "heating_degree",
    "is_raining", "high_cloud",
    "cons_lag1", "cons_lag24", "cons_lag168",
    "primaryspaceusage", "sub_primaryspaceusage",
]

_B_PRIMARY = [
    "Education", "Entertainment/public assembly", "Food sales and service",
    "Healthcare", "Lodging/residential", "Manufacturing/industrial",
    "Mixed use", "Nonenergy", "Office", "Other", "Parking",
    "Public assembly", "Retail", "Services", "Technology/science",
    "Warehouse/storage",
]

_B_SUB = [
    "Classroom", "College", "Dormitory", "Laboratory", "Library",
    "Preschool", "Religious", "Stadium", "Arena", "Convention",
    "Entertainment", "Movie Theater", "Museum", "Performance",
    "Sports", "Bar", "Fast food", "Food retail", "Restaurant",
    "Clinic", "Hospital", "Nursing", "Outpatient", "Hotel",
    "Multifamily", "Senior", "Assembly", "Distribution", "Factory",
    "Industrial", "Warehouse", "Mixed", "None", "Administrative",
    "Bank", "Courthouse", "Government", "Post office",
    "Public safety", "Assembly hall", "Community center",
    "Place of worship", "Recreation", "Retail store", "Strip mall",
    "Auto", "Laundry", "Personal services", "Repair", "Data center",
    "Laboratory/R&D", "Technology", "Cold storage", "Self storage",
    "Other", "Unknown",
]

_b_encoder = OrdinalEncoder(
    categories=[_B_PRIMARY, _B_SUB],
    handle_unknown="use_encoded_value",
    unknown_value=-1,
)
_b_encoder.fit([[_B_PRIMARY[0], _B_SUB[0]]])

model_b = None
try:
    _model_b_path = os.path.join(os.path.dirname(__file__), "models", "xgb_bdg2_no_location_light_v2.json")
    _tmp_b = xgb.XGBRegressor()
    _tmp_b.load_model(_model_b_path)
    model_b = _tmp_b
    print("Model B loaded successfully.")
except Exception as _e:
    model_b = None
    print(f"Model B not loaded: {_e}")


def _engineer_model_b_features(row: dict) -> dict:
    ts = pd.Timestamp(row["timestamp"])
    hour = ts.hour
    dow = ts.dayofweek
    month = ts.month

    sqm = float(row["sqm"])
    floors = float(row.get("numberoffloors", 1)) or 1
    yearbuilt = float(row.get("yearbuilt", 1990))

    air_temp = float(row.get("airTemperature", 20))
    dew_temp = float(row.get("dewTemperature", 10))
    wind = float(row.get("windSpeed", 3))
    precip = float(row.get("precipDepth1HR", 0))
    cloud = float(row.get("cloudCoverage", 3))

    return {
        "airTemperature":        air_temp,
        "cloudCoverage":         cloud,
        "dewTemperature":        dew_temp,
        "precipDepth1HR":        precip,
        "seaLvlPressure":        float(row.get("seaLvlPressure", 1013)),
        "windDirection":         float(row.get("windDirection", 180)),
        "windSpeed":             wind,
        "sqm":                   sqm,
        "numberoffloors":        floors,
        "yearbuilt":             yearbuilt,
        "steam":                 float(row.get("steam", 0)),
        "chilledwater":          float(row.get("chilledwater", 0)),
        "log_sqm":               np.log1p(sqm),
        "building_age":          max(0, ts.year - yearbuilt),
        "sqm_per_floor":         sqm / floors,
        "hour":                  hour,
        "dayofweek":             dow,
        "month":                 month,
        "is_weekend":            int(dow >= 5),
        "is_business_hour":      int(8 <= hour <= 18),
        "hour_sin":              np.sin(2 * np.pi * hour / 24),
        "hour_cos":              np.cos(2 * np.pi * hour / 24),
        "dayofweek_sin":         np.sin(2 * np.pi * dow / 7),
        "dayofweek_cos":         np.cos(2 * np.pi * dow / 7),
        "month_sin":             np.sin(2 * np.pi * month / 12),
        "month_cos":             np.cos(2 * np.pi * month / 12),
        "temp_diff":             air_temp - dew_temp,
        "cooling_degree":        max(air_temp - 18, 0),
        "heating_degree":        max(18 - air_temp, 0),
        "is_raining":            int(precip > 0),
        "high_cloud":            int(cloud >= 6),
        "cons_lag1":             float(row["cons_lag1"]),
        "cons_lag24":            float(row["cons_lag24"]),
        "cons_lag168":           float(row["cons_lag168"]),
        "primaryspaceusage":     row.get("primaryspaceusage", "Office"),
        "sub_primaryspaceusage": row.get("sub_primaryspaceusage", "Unknown"),
    }


def _encode_and_predict_b(features: dict) -> float:
    df = pd.DataFrame([features])
    df[["primaryspaceusage", "sub_primaryspaceusage"]] = _b_encoder.transform(
        df[["primaryspaceusage", "sub_primaryspaceusage"]]
    )
    X = df[MODEL_B_FEATURES].astype(float)
    log_pred = model_b.predict(X)[0]
    kwh = float(np.expm1(log_pred) * features["sqm"])
    return round(max(kwh, 0.0), 2)


app = FastAPI(title="Energy Demand Prediction API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


class PredictRequest(BaseModel):
    lat: float
    lng: float
    sqm: float = Field(..., ge=50, le=500000, description="Floor area in m²")
    numberoffloors: int = Field(..., ge=1, le=200)
    yearbuilt: int = Field(..., ge=1800, le=2024)
    primaryspaceusage: str
    sub_primaryspaceusage: str
    prediction_type: str = "day"  # day | month | hour | year
    date: Optional[str] = None
    hour: Optional[int] = Field(None, ge=0, le=23)
    month: Optional[int] = Field(None, ge=1, le=12)
    year: Optional[int] = Field(None, ge=2024, le=2100)
    tariff: float = Field(0.12, ge=0, le=10)
    currency: str = "$"
    solar_kw: float = Field(0.0, ge=0, le=50000)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model": "BAX Model A XGBoost v2",
        "model_loaded": True,
        "features": 46,
        "buildings_trained_on": 1512,
        "training_period": "2016-2017",
        "test_r2": 0.8527,
        "version": "1.0.0",
    }


@app.get("/weather")
def weather_endpoint(
    lat: float = Query(...),
    lng: float = Query(...),
    date: str = Query(...),
):
    """Return a daily weather summary for the given location and date."""
    try:
        summary = get_weather_summary(lat, lng, date)
        if not summary:
            raise HTTPException(status_code=503, detail="Weather data unavailable")
        return summary
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/energy-price")
def energy_price_endpoint(
    lat: float = Query(..., description="Latitude of the building"),
    lng: float = Query(..., description="Longitude of the building"),
):
    """
    Returns the estimated retail electricity tariff for the given coordinates.
    Uses Electricity Maps API to determine grid zone, then maps zone → price.
    Falls back to 0.12 USD/kWh if the API key is unset or the call fails.
    """
    return get_energy_price(lat, lng)


@app.post("/predict")
def predict(req: PredictRequest):
    try:
        if req.prediction_type == "hour":
            # --- Single hour mode ---
            if not req.date:
                raise HTTPException(status_code=400, detail="date required for hour prediction")
            if req.hour is None:
                raise HTTPException(status_code=400, detail="hour required for hour prediction")
            weather_rows = get_weather_for_day(req.lat, req.lng, req.date)
            if not weather_rows:
                raise HTTPException(status_code=503, detail="Weather data unavailable")

            # Only predict for the target hour
            target_row = [weather_rows[req.hour]]
            prediction_year = int(req.date[:4])
            hourly_kwh = predict_hourly(
                weather_rows=target_row,
                sqm=req.sqm,
                numberoffloors=req.numberoffloors,
                yearbuilt=req.yearbuilt,
                primaryspaceusage=req.primaryspaceusage,
                sub_primaryspaceusage=req.sub_primaryspaceusage,
                prediction_year=prediction_year,
            )
            building_inputs = {
                "sqm": req.sqm, "numberoffloors": req.numberoffloors,
                "yearbuilt": req.yearbuilt,
                "primaryspaceusage": req.primaryspaceusage,
                "sub_primaryspaceusage": req.sub_primaryspaceusage,
                "lng": req.lng, "date": req.date, "month_year": None,
            }
            return format_report(
                building_inputs=building_inputs,
                hourly_kwh=hourly_kwh,
                prediction_type="hour",
                tariff=req.tariff,
                currency=req.currency,
                solar_kw=req.solar_kw,
                lat=req.lat,
                weather_rows=weather_rows,
                prediction_hour=req.hour,
            )

        elif req.prediction_type == "year":
            # --- Full year mode ---
            if not req.year:
                raise HTTPException(status_code=400, detail="year required for year prediction")

            all_weather: list = []
            all_hourly_kwh: list = []
            monthly_breakdown: list = []

            for m in range(1, 13):
                month_weather = get_weather_for_month(req.lat, req.lng, m, req.year)
                month_pred = predict_hourly(
                    weather_rows=month_weather,
                    sqm=req.sqm,
                    numberoffloors=req.numberoffloors,
                    yearbuilt=req.yearbuilt,
                    primaryspaceusage=req.primaryspaceusage,
                    sub_primaryspaceusage=req.sub_primaryspaceusage,
                    prediction_year=req.year,
                )
                all_weather.extend(month_weather)
                all_hourly_kwh.extend(month_pred)
                month_total = sum(month_pred)
                monthly_breakdown.append({
                    "month": m,
                    "name": MONTH_NAMES[m],
                    "total_kwh": round(month_total, 1),
                    "daily_avg_kwh": round(month_total / max(len(month_pred) // 24, 1), 1),
                })

            building_inputs = {
                "sqm": req.sqm, "numberoffloors": req.numberoffloors,
                "yearbuilt": req.yearbuilt,
                "primaryspaceusage": req.primaryspaceusage,
                "sub_primaryspaceusage": req.sub_primaryspaceusage,
                "lng": req.lng, "date": None, "month_year": None,
            }
            return format_report(
                building_inputs=building_inputs,
                hourly_kwh=all_hourly_kwh,
                prediction_type="year",
                tariff=req.tariff,
                currency=req.currency,
                solar_kw=req.solar_kw,
                lat=req.lat,
                weather_rows=all_weather,
                monthly_breakdown=monthly_breakdown,
                prediction_year=req.year,
            )

        elif req.prediction_type == "day":
            if not req.date:
                raise HTTPException(status_code=400, detail="date required for day prediction")
            weather_rows = get_weather_for_day(req.lat, req.lng, req.date)
            prediction_year = int(req.date[:4])
            month_year_str = None

        else:  # month
            if not req.month or not req.year:
                raise HTTPException(status_code=400, detail="month and year required for month prediction")
            weather_rows = get_weather_for_month(req.lat, req.lng, req.month, req.year)
            prediction_year = req.year
            month_year_str = f"{req.month}/{req.year}"

        if not weather_rows:
            raise HTTPException(status_code=503, detail="Weather data unavailable for this location")

        hourly_kwh = predict_hourly(
            weather_rows=weather_rows,
            sqm=req.sqm,
            numberoffloors=req.numberoffloors,
            yearbuilt=req.yearbuilt,
            primaryspaceusage=req.primaryspaceusage,
            sub_primaryspaceusage=req.sub_primaryspaceusage,
            prediction_year=prediction_year,
        )

        building_inputs = {
            "sqm": req.sqm,
            "numberoffloors": req.numberoffloors,
            "yearbuilt": req.yearbuilt,
            "primaryspaceusage": req.primaryspaceusage,
            "sub_primaryspaceusage": req.sub_primaryspaceusage,
            "lng": req.lng,
            "date": req.date if req.prediction_type == "day" else None,
            "month_year": month_year_str if req.prediction_type == "month" else None,
        }

        return format_report(
            building_inputs=building_inputs,
            hourly_kwh=hourly_kwh,
            prediction_type=req.prediction_type,
            tariff=req.tariff,
            currency=req.currency,
            solar_kw=req.solar_kw,
            lat=req.lat,
            weather_rows=weather_rows,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Model B — Live Forecast Endpoint ===

class LiveForecastRequest(BaseModel):
    sqm: float = Field(..., gt=0)
    numberoffloors: float = Field(1, ge=1)
    yearbuilt: float = Field(1990, ge=1800, le=2100)
    primaryspaceusage: str = "Office"
    sub_primaryspaceusage: str = "Unknown"
    steam: float = 0
    chilledwater: float = 0

    timestamp: str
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


class LiveForecastResponse(BaseModel):
    predicted_kwh: float
    predicted_kwh_per_sqm: float
    estimated_cost: float
    confidence_label: str
    lag_quality: dict
    timestamp_forecasted: str
    model: str = "Model B — XGBoost (BDG-2, R²=0.9829)"


@app.post("/api/forecast/live", response_model=LiveForecastResponse)
def live_forecast(req: LiveForecastRequest):
    if model_b is None:
        raise HTTPException(
            status_code=503,
            detail="Live forecast model unavailable. Use the planning tool instead.",
        )
    try:
        features = _engineer_model_b_features(req.dict())
        predicted_kwh = _encode_and_predict_b(features)

        lag1_ok = req.cons_lag1 > 0
        lag24_ok = req.cons_lag24 > 0
        lag168_ok = req.cons_lag168 > 0
        lags_ok = sum([lag1_ok, lag24_ok, lag168_ok])
        confidence = "High" if lags_ok == 3 else "Medium" if lags_ok >= 1 else "Low"

        return LiveForecastResponse(
            predicted_kwh=predicted_kwh,
            predicted_kwh_per_sqm=round(predicted_kwh / req.sqm, 4),
            estimated_cost=round(predicted_kwh * req.tariff_per_kwh, 2),
            confidence_label=confidence,
            lag_quality={"lag1_ok": lag1_ok, "lag24_ok": lag24_ok, "lag168_ok": lag168_ok},
            timestamp_forecasted=req.timestamp,
            model="Model B — XGBoost (BDG-2, R²=0.9829)",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Model B — Monthly Forecast Endpoint (autoregressive rollout) ===

class MonthlyForecastRequest(BaseModel):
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
    start_timestamp: str

    hourly_air_temperature: List[float]
    hourly_dew_temperature: List[float]
    hourly_cloud_coverage: List[float]
    hourly_precip: List[float]
    hourly_sea_level_pressure: List[float]
    hourly_wind_direction: List[float]
    hourly_wind_speed: List[float]

    tariff_per_kwh: float = 0.12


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


@app.post("/api/forecast/monthly", response_model=MonthlyForecastResponse)
def monthly_forecast(req: MonthlyForecastRequest):
    if model_b is None:
        raise HTTPException(
            status_code=503,
            detail="Live forecast model unavailable. Use the planning tool instead.",
        )
    try:
        HOURS = 720
        start_ts = datetime.fromisoformat(req.start_timestamp)

        # Rolling lag buffer (raw kWh) — same scale as live forecast uses
        lag_buffer: list = [req.cons_lag1] * 168
        lag_buffer[-1]   = req.cons_lag1
        lag_buffer[-24]  = req.cons_lag24
        lag_buffer[-168] = req.cons_lag168

        predictions: list = []

        for t in range(HOURS):
            ts = start_ts + timedelta(hours=t)
            hour  = ts.hour
            dow   = ts.weekday()
            month = ts.month

            lag1   = lag_buffer[-1]
            lag24  = lag_buffer[-24]  if len(lag_buffer) >= 24  else req.cons_lag24
            lag168 = lag_buffer[-168] if len(lag_buffer) >= 168 else req.cons_lag168

            air_temp = req.hourly_air_temperature[t]
            dew_temp = req.hourly_dew_temperature[t]
            cloud    = req.hourly_cloud_coverage[t]
            precip   = req.hourly_precip[t]
            pressure = req.hourly_sea_level_pressure[t]
            wind_dir = req.hourly_wind_direction[t]
            wind     = req.hourly_wind_speed[t]
            sqm      = req.sqm
            floors   = req.numberoffloors
            yearbuilt = req.yearbuilt

            features = {
                "airTemperature":        air_temp,
                "cloudCoverage":         cloud,
                "dewTemperature":        dew_temp,
                "precipDepth1HR":        precip,
                "seaLvlPressure":        pressure,
                "windDirection":         wind_dir,
                "windSpeed":             wind,
                "sqm":                   sqm,
                "numberoffloors":        floors,
                "yearbuilt":             yearbuilt,
                "steam":                 req.steam,
                "chilledwater":          req.chilledwater,
                "log_sqm":               float(np.log1p(sqm)),
                "building_age":          max(0, ts.year - int(yearbuilt)),
                "sqm_per_floor":         sqm / max(floors, 1),
                "hour":                  hour,
                "dayofweek":             dow,
                "month":                 month,
                "is_weekend":            int(dow >= 5),
                "is_business_hour":      int(8 <= hour <= 18),
                "hour_sin":              float(np.sin(2 * np.pi * hour / 24)),
                "hour_cos":              float(np.cos(2 * np.pi * hour / 24)),
                "dayofweek_sin":         float(np.sin(2 * np.pi * dow / 7)),
                "dayofweek_cos":         float(np.cos(2 * np.pi * dow / 7)),
                "month_sin":             float(np.sin(2 * np.pi * month / 12)),
                "month_cos":             float(np.cos(2 * np.pi * month / 12)),
                "temp_diff":             air_temp - dew_temp,
                "cooling_degree":        max(air_temp - 18, 0),
                "heating_degree":        max(18 - air_temp, 0),
                "is_raining":            int(precip > 0),
                "high_cloud":            int(cloud >= 6),
                "cons_lag1":             lag1,
                "cons_lag24":            lag24,
                "cons_lag168":           lag168,
                "primaryspaceusage":     req.primaryspaceusage,
                "sub_primaryspaceusage": req.sub_primaryspaceusage,
            }

            df = pd.DataFrame([features])
            df[["primaryspaceusage", "sub_primaryspaceusage"]] = _b_encoder.transform(
                df[["primaryspaceusage", "sub_primaryspaceusage"]]
            )
            X = df[MODEL_B_FEATURES].astype(float)
            log_pred = float(model_b.predict(X)[0])
            kwh_pred = max(float(np.expm1(log_pred) * sqm), 0.0)

            predictions.append(round(kwh_pred, 2))
            lag_buffer.append(kwh_pred)   # raw kWh — same scale the model reads

        timestamps = [
            (start_ts + timedelta(hours=t)).isoformat()
            for t in range(HOURS)
        ]
        daily_kwh   = [round(sum(predictions[d * 24:(d + 1) * 24]), 1) for d in range(30)]
        daily_dates = [(start_ts + timedelta(days=d)).strftime("%Y-%m-%d") for d in range(30)]
        daily_cost  = [round(d * req.tariff_per_kwh, 2) for d in daily_kwh]

        total_kwh = sum(predictions)
        peak_idx  = int(np.argmax(predictions))

        return MonthlyForecastResponse(
            total_monthly_kwh=round(total_kwh, 1),
            avg_daily_kwh=round(total_kwh / 30, 1),
            peak_hour_kwh=round(predictions[peak_idx], 2),
            peak_hour_timestamp=timestamps[peak_idx],
            min_hour_kwh=round(min(predictions), 2),
            estimated_monthly_cost=round(total_kwh * req.tariff_per_kwh, 2),
            estimated_daily_avg_cost=round(total_kwh / 30 * req.tariff_per_kwh, 2),
            hourly_predictions=predictions,
            hourly_timestamps=timestamps,
            daily_kwh=daily_kwh,
            daily_dates=daily_dates,
            daily_cost=daily_cost,
            lag_quality={
                "lag1_ok":   req.cons_lag1 > 0,
                "lag24_ok":  req.cons_lag24 > 0,
                "lag168_ok": req.cons_lag168 > 0,
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# === Physics-Based Solar Generation Calculator ===
# References: Gagnon 2016 · Hay & Davies 1980 · IEC 61215 · Skoplaki & Palyvos 2009 · Lorenzo 2011 · Reich 2012

_SUITABILITY = 0.75
_GCR = 0.65
_PANEL_AREA = 1.7
_NOCT = 45.0
_ETA_REF = 0.20
_GAMMA = -0.0045
_PR = 0.75
_ALBEDO = 0.20
_COS_ZENITH = 0.866
_DAYTIME_HOURS_PER_MONTH = 13 * 30


class SolarPredictRequest(BaseModel):
    sqm: float = Field(..., gt=0)
    numberoffloors: float = Field(1, ge=1)
    custom_solar_area_m2: Optional[float] = None
    ghi_kwh_per_m2: float
    air_temperature: float
    wind_speed: float = 3.5
    dni_kwh_per_m2: Optional[float] = None
    dhi_kwh_per_m2: Optional[float] = None
    tariff_per_kwh: float = 0.12
    monthly_demand_kwh: Optional[float] = None


class SolarPredictResponse(BaseModel):
    roof_area_m2: float
    usable_roof_m2: float
    solar_area_used_m2: float
    n_panels: int
    system_capacity_kwp: float
    poa_kwh_per_m2: float
    cell_temperature_c: float
    effective_efficiency_pct: float
    monthly_solar_kwh: float
    annual_solar_kwh: float
    monthly_demand_kwh: Optional[float] = None
    solar_coverage_pct: Optional[float] = None
    monthly_cost_saving: float
    annual_cost_saving: float
    area_source: str
    equations_used: str = (
        "Gagnon 2016 · Hay & Davies 1980 · IEC 61215 · "
        "Skoplaki & Palyvos 2009 · Lorenzo 2011 · Reich 2012"
    )


@app.post("/api/solar/predict", response_model=SolarPredictResponse)
def solar_predict(req: SolarPredictRequest):
    try:
        # Equation 1 — Roof and panel capacity
        roof_area = req.sqm / max(req.numberoffloors, 1)
        if req.custom_solar_area_m2 and req.custom_solar_area_m2 > 0:
            usable_roof = req.custom_solar_area_m2
            area_source = "custom (user-defined)"
        else:
            usable_roof = roof_area * _SUITABILITY
            area_source = "auto (rooftop formula)"
        n_panels = max(int(usable_roof * _GCR / _PANEL_AREA), 0)

        # Equation 2 — Plane-of-array (POA) irradiance
        ghi = req.ghi_kwh_per_m2
        if req.dni_kwh_per_m2 is not None and req.dhi_kwh_per_m2 is not None:
            dni, dhi = req.dni_kwh_per_m2, req.dhi_kwh_per_m2
        else:
            dni, dhi = ghi * 0.55, ghi * 0.25
        poa = dhi + dni * _COS_ZENITH + ghi * _ALBEDO * 0.5

        # Equation 3 — Cell temperature (NOCT model, IEC 61215)
        poa_wm2 = poa * 1000 / (_DAYTIME_HOURS_PER_MONTH / 30)
        wind = max(req.wind_speed, 0.1)
        t_cell = req.air_temperature + (
            (_NOCT - 20) / (800 * (5.7 + 3.8 * wind) / 9.5)
        ) * poa_wm2

        # Equation 4 — Effective efficiency (Skoplaki & Palyvos 2009)
        eta_eff = max(_ETA_REF * (1 + _GAMMA * (t_cell - 25)), 0.01)

        # Equation 5 — Energy per panel per avg daytime hour (Lorenzo 2011)
        e_panel = poa * _PANEL_AREA * eta_eff * _PR

        # Equation 6 — Monthly output (daytime hours only)
        monthly_kwh = n_panels * e_panel * 30
        annual_kwh = monthly_kwh * 12

        system_kwp = (n_panels * _PANEL_AREA * _ETA_REF * 1000) / 1000

        coverage = None
        if req.monthly_demand_kwh and req.monthly_demand_kwh > 0:
            coverage = round((monthly_kwh / req.monthly_demand_kwh) * 100, 1)

        return SolarPredictResponse(
            roof_area_m2=round(roof_area, 1),
            usable_roof_m2=round(usable_roof, 1),
            solar_area_used_m2=round(usable_roof, 1),
            n_panels=n_panels,
            system_capacity_kwp=round(system_kwp, 2),
            poa_kwh_per_m2=round(poa, 3),
            cell_temperature_c=round(t_cell, 1),
            effective_efficiency_pct=round(eta_eff * 100, 2),
            monthly_solar_kwh=round(monthly_kwh, 1),
            annual_solar_kwh=round(annual_kwh, 1),
            monthly_demand_kwh=req.monthly_demand_kwh,
            solar_coverage_pct=coverage,
            monthly_cost_saving=round(monthly_kwh * req.tariff_per_kwh, 2),
            annual_cost_saving=round(annual_kwh * req.tariff_per_kwh, 2),
            area_source=area_source,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
