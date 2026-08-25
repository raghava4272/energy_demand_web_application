"""Live XGBoost artifact loading, feature engineering, and inference."""

import numpy as np
import pandas as pd
import xgboost as xgb
import joblib
from sklearn.preprocessing import OrdinalEncoder

from ...core.config import MODEL_ROOT
from .contract import XGBOOST_FEATURE_ORDER


MODEL_B_FEATURES = XGBOOST_FEATURE_ORDER

PRIMARY_CATEGORIES = [
    "Education", "Entertainment/public assembly", "Food sales and service",
    "Healthcare", "Lodging/residential", "Manufacturing/industrial",
    "Mixed use", "Nonenergy", "Office", "Other", "Parking",
    "Public assembly", "Retail", "Services", "Technology/science",
    "Warehouse/storage",
]

SUB_CATEGORIES = [
    "Classroom", "College", "Dormitory", "Laboratory", "Library",
    "Preschool", "Religious", "Stadium", "Arena", "Convention",
    "Entertainment", "Movie Theater", "Museum", "Performance", "Sports",
    "Bar", "Fast food", "Food retail", "Restaurant", "Clinic", "Hospital",
    "Nursing", "Outpatient", "Hotel", "Multifamily", "Senior", "Assembly",
    "Distribution", "Factory", "Industrial", "Warehouse", "Mixed", "None",
    "Administrative", "Bank", "Courthouse", "Government", "Post office",
    "Public safety", "Assembly hall", "Community center", "Place of worship",
    "Recreation", "Retail store", "Strip mall", "Auto", "Laundry",
    "Personal services", "Repair", "Data center", "Laboratory/R&D",
    "Technology", "Cold storage", "Self storage", "Other", "Unknown",
]

# The UI keeps its concise labels, while the recovered encoder expects the
# original Energy Star/BDG2 vocabulary. Resolve only known aliases here so
# valid fitted categories never become the encoder's unknown value (-1).
PRIMARY_CATEGORY_ALIASES = {
    "Public assembly": "Entertainment/public assembly",
    "Mixed use": "Other",
    "Nonenergy": "Other",
}

SUB_CATEGORY_ALIASES = {
    "College": "College Classroom",
    "Dormitory": "Residence Hall/Dormitory",
    "Laboratory": "College Laboratory",
    "Preschool": "Primary/Secondary Classroom",
    "Religious": "Chapel",
    "Arena": "Sports Arena",
    "Convention": "Conference Center",
    "Entertainment": "Entertainment/public assembly",
    "Movie Theater": "Theater",
    "Performance": "Performing Arts, Community Centers",
    "Sports": "Sports Facility",
    "Fast food": "Restaurant",
    "Food retail": "Market",
    "Clinic": "Urgent Care Center/Clinic/Other Outpatient Office",
    "Nursing": "Senior Care Community",
    "Outpatient": "Urgent Care Center/Clinic/Other Outpatient Office",
    "Multifamily": "Multifamily Housing",
    "Senior": "Senior Care Community",
    "Assembly": "Manufacturing Facility",
    "Distribution": "Warehouse",
    "Factory": "Manufacturing Facility",
    "Administrative": "Office",
    "Bank": "Office",
    "Government": "Office",
    "Post office": "Other - Public Services",
    "Public safety": "Police Station",
    "Assembly hall": "Social/Meeting Hall",
    "Community center": "Community Center",
    "Place of worship": "Worship Facility",
    "Recreation": "Recreation Center",
    "Laboratory/R&D": "Laboratory",
    "Technology": "Technology/science",
    "Cold storage": "Warehouse (Conditioned)",
    "Self storage": "Warehouse",
}

ENCODER_PATH = MODEL_ROOT / "btx-v3" / "category_encoder.pkl"
try:
    encoder = joblib.load(ENCODER_PATH)
except (FileNotFoundError, OSError, ValueError):
    encoder = OrdinalEncoder(
        categories=[PRIMARY_CATEGORIES, SUB_CATEGORIES],
        handle_unknown="use_encoded_value",
        unknown_value=-1,
    )
    encoder.fit([[PRIMARY_CATEGORIES[0], SUB_CATEGORIES[0]]])


def load_model():
    model_path = MODEL_ROOT / "btx-v3" / "xgboost.json"
    loaded = xgb.XGBRegressor()
    loaded.load_model(str(model_path))
    return loaded


try:
    model = load_model()
    print("Model B loaded successfully.")
except Exception as exc:
    model = None
    print(f"Model B not loaded: {exc}")


def engineer_features(row: dict) -> dict:
    ts = pd.Timestamp(row["timestamp"])
    site_timezone = row.get("site_timezone")
    if site_timezone:
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        ts = ts.tz_convert(str(site_timezone))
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
        "airTemperature": air_temp,
        "cloudCoverage": cloud,
        "dewTemperature": dew_temp,
        "precipDepth1HR": precip,
        "seaLvlPressure": float(row.get("seaLvlPressure", 1013)),
        "windDirection": float(row.get("windDirection", 180)),
        "windSpeed": wind,
        "sqm": sqm,
        "numberoffloors": floors,
        "yearbuilt": yearbuilt,
        "steam": float(row.get("steam", 0)),
        "chilledwater": float(row.get("chilledwater", 0)),
        "log_sqm": np.log1p(sqm),
        "building_age": max(0, ts.year - yearbuilt),
        "sqm_per_floor": sqm / floors,
        "hour": hour,
        "dayofweek": dow,
        "month": month,
        "is_weekend": int(dow >= 5),
        "is_business_hour": int(8 <= hour <= 18),
        "hour_sin": np.sin(2 * np.pi * hour / 24),
        "hour_cos": np.cos(2 * np.pi * hour / 24),
        "dayofweek_sin": np.sin(2 * np.pi * dow / 7),
        "dayofweek_cos": np.cos(2 * np.pi * dow / 7),
        "month_sin": np.sin(2 * np.pi * month / 12),
        "month_cos": np.cos(2 * np.pi * month / 12),
        "temp_diff": air_temp - dew_temp,
        "cooling_degree": max(air_temp - 18, 0),
        "heating_degree": max(18 - air_temp, 0),
        "is_raining": int(precip > 0),
        "high_cloud": int(cloud >= 6),
        "cons_lag1": float(row["cons_lag1"]),
        "cons_lag24": float(row["cons_lag24"]),
        "cons_lag168": float(row["cons_lag168"]),
        "primaryspaceusage": PRIMARY_CATEGORY_ALIASES.get(
            row.get("primaryspaceusage", "Office"),
            row.get("primaryspaceusage", "Office"),
        ),
        "sub_primaryspaceusage": SUB_CATEGORY_ALIASES.get(
            row.get("sub_primaryspaceusage", "Unknown"),
            row.get("sub_primaryspaceusage", "Unknown"),
        ),
    }


def encode_feature_row(features: dict) -> np.ndarray:
    frame = pd.DataFrame([features])
    frame[["primaryspaceusage", "sub_primaryspaceusage"]] = encoder.transform(
        frame[["primaryspaceusage", "sub_primaryspaceusage"]]
    )
    return frame[MODEL_B_FEATURES].astype(float).values[0]


def predict_kwh(features: dict) -> float:
    feature_row = encode_feature_row(features)
    log_prediction = model.predict(feature_row.reshape(1, -1))[0]
    prediction = float(np.expm1(log_prediction) * features["sqm"])
    return round(max(prediction, 0.0), 2)
