import os
import numpy as np
import pandas as pd
import xgboost as xgb
from math import log1p, exp, sin, cos, pi, expm1
from sklearn.preprocessing import OrdinalEncoder
from typing import Dict, List

_MODEL_NAMES = ["model_a_xgb_v2.json", "model_a_xgb_calendar_demand_no_service_v2.json"]
MODEL_PATH = next(
    (os.path.join(os.path.dirname(__file__), n) for n in _MODEL_NAMES
     if os.path.exists(os.path.join(os.path.dirname(__file__), n))),
    os.path.join(os.path.dirname(__file__), _MODEL_NAMES[0])
)

model = xgb.XGBRegressor()
model.load_model(MODEL_PATH)
print("Model loaded successfully.")

PRIMARY_CATEGORIES = [
    "Education", "Entertainment/public assembly",
    "Food sales and service", "Healthcare",
    "Lodging/residential", "Manufacturing/industrial",
    "Mixed use", "Nonenergy", "Office", "Other", "Parking",
    "Public assembly", "Retail", "Services",
    "Technology/science", "Warehouse/storage"
]

SUB_CATEGORIES = [
    "Ambulatory Surgical Center", "Aquarium",
    "Automobile Dealership", "Bank Branch", "Bar/Nightclub",
    "Barracks", "Bowling Alley", "College/University",
    "Convenience Store with Gas Station",
    "Convenience Store without Gas Station",
    "Convention Center", "Courthouse", "Data Center",
    "Distribution Center",
    "Drug Store/Pharmacy with Drive-Through",
    "Drug Store/Pharmacy without Drive-Through",
    "Enclosed Mall", "Energy/Power Station",
    "Fast Food Restaurant", "Financial Office",
    "Fire Station", "Fitness Center/Health Club/Gym",
    "Food Service", "Grocery Store/Food Market",
    "Hospital (General Medical and Surgical)", "Hotel",
    "K-12 School", "Laboratory", "Library",
    "Lifestyle Center", "Mailing Center/Post Office",
    "Manufacturing/Industrial Plant", "Medical Office",
    "Mixed Use Predominantly Commercial",
    "Mixed Use Predominantly Residential",
    "Movie Theater", "Museum", "Non-Refrigerated Warehouse",
    "Office", "Other - Education",
    "Other - Entertainment/Public Assembly",
    "Other - Food Sales and Service", "Other - Healthcare",
    "Other - Lodging/Residential", "Other - Mall",
    "Other - Manufacturing/Industrial", "Other - Office",
    "Other - Public Assembly", "Other - Recreation",
    "Other - Restaurant/Bar", "Other - Retail/Mall",
    "Other - Services", "Other - Technology/Science",
    "Other - Utility", "Other - Warehouse/Storage",
    "Other/Specialty Hospital",
    "Outpatient Rehabilitation/Physical Therapy",
    "Parking", "Performing Arts",
    "Personal Services (Laundry, Dry Cleaning, etc.)",
    "Police Station", "Pre-school/Daycare",
    "Prison/Incarceration", "Race Track",
    "Refrigerated Warehouse",
    "Repair Services (Vehicle, Shoe, Locksmith, etc.)",
    "Residence Hall/Dormitory", "Residential Care Facility",
    "Restaurant", "Retail Store", "Roller Rink",
    "Self-Storage Facility", "Senior Care Community",
    "Single Family Home", "Social/Meeting Hall",
    "Stadium (Closed)", "Stadium (Open)", "Strip Mall",
    "Supermarket/Grocery Store (No Gas)", "Swimming Pool",
    "Transportation Terminal/Station",
    "Urgent Care/Clinic/Other Outpatient",
    "Veterinary Office", "Vocational School",
    "Wastewater Treatment Plant",
    "Wholesale Club/Supercenter", "Worship Facility", "Zoo"
]

encoder = OrdinalEncoder(
    categories=[PRIMARY_CATEGORIES, SUB_CATEGORIES],
    handle_unknown="use_encoded_value",
    unknown_value=-1
)
encoder.fit([[PRIMARY_CATEGORIES[0], SUB_CATEGORIES[0]]])

FEATURE_COLUMNS = [
    "airTemperature", "cloudCoverage", "dewTemperature",
    "precipDepth1HR", "seaLvlPressure", "windDirection", "windSpeed",
    "relative_humidity", "apparent_temp", "solar_hour",
    "extreme_heat", "extreme_cold",
    "sqm", "numberoffloors", "yearbuilt",
    "log_sqm", "building_age", "sqm_per_floor",
    "floor_density", "age_band", "is_old_building",
    "temp_x_hour_sin", "cooling_x_business", "heating_x_business",
    "sqm_x_cooling", "sqm_x_heating", "old_x_heating",
    "density_x_business",
    "hour", "dayofweek", "month",
    "is_weekend", "is_business_hour",
    "hour_sin", "hour_cos",
    "dayofweek_sin", "dayofweek_cos",
    "month_sin", "month_cos",
    "temp_diff", "cooling_degree", "heating_degree",
    "is_raining", "high_cloud",
    "primaryspaceusage", "sub_primaryspaceusage",
]


def _get_age_band(yearbuilt: int) -> float:
    bins = [0, 1950, 1970, 1985, 1995, 2005, 2015, 2050]
    labels = [0, 1, 2, 3, 4, 5, 6]
    for i in range(len(bins) - 1):
        if bins[i] < yearbuilt <= bins[i + 1]:
            return float(labels[i])
    return float(labels[-1])


def _build_features(weather_row: Dict, sqm: float, numberoffloors: int,
                    yearbuilt: int, primaryspaceusage: str,
                    sub_primaryspaceusage: str, prediction_year: int) -> List:
    air_temp = weather_row["airTemperature"]
    cloud = weather_row["cloudCoverage"]
    dew_temp = weather_row["dewTemperature"]
    precip = weather_row["precipDepth1HR"]
    pressure = weather_row["seaLvlPressure"]
    wind_dir = weather_row["windDirection"]
    wind_speed = weather_row["windSpeed"]
    hour = weather_row["hour"]
    dow = weather_row["dayofweek"]
    month = weather_row["month"]

    rh = float(np.clip(100 - 5 * (air_temp - dew_temp), 0, 100))
    apparent_temp = (
        air_temp
        + 0.33 * (rh / 100 * 6.105 * exp(17.27 * air_temp / (237.7 + air_temp)))
        - 0.70 * wind_speed
        - 4.0
    )
    solar_hour = float(np.clip(sin(pi * max(hour - 6, 0) / 12), 0, 1))
    extreme_heat = 1 if air_temp > 35 else 0
    extreme_cold = 1 if air_temp < -5 else 0

    log_sqm = log1p(sqm)
    building_age = max(prediction_year - yearbuilt, 0)
    sqm_per_floor = sqm / numberoffloors
    floor_density = numberoffloors / log1p(sqm)
    age_band = _get_age_band(yearbuilt)
    is_old_building = 1 if yearbuilt < 1970 else 0

    temp_diff = air_temp - dew_temp
    cooling_degree = max(air_temp - 18, 0)
    heating_degree = max(18 - air_temp, 0)
    is_raining = 1 if precip > 0 else 0
    high_cloud = 1 if cloud >= 6 else 0

    hour_sin = sin(2 * pi * hour / 24)
    hour_cos = cos(2 * pi * hour / 24)
    dayofweek_sin = sin(2 * pi * dow / 7)
    dayofweek_cos = cos(2 * pi * dow / 7)
    month_sin = sin(2 * pi * month / 12)
    month_cos = cos(2 * pi * month / 12)

    is_weekend = 1 if dow >= 5 else 0
    is_business_hour = 1 if 8 <= hour <= 18 else 0

    temp_x_hour_sin = air_temp * hour_sin
    cooling_x_business = cooling_degree * is_business_hour
    heating_x_business = heating_degree * is_business_hour
    sqm_x_cooling = log_sqm * cooling_degree
    sqm_x_heating = log_sqm * heating_degree
    old_x_heating = is_old_building * heating_degree
    density_x_business = sqm_per_floor * is_business_hour

    cat_encoded = encoder.transform([[primaryspaceusage, sub_primaryspaceusage]])[0]
    psu_enc = float(cat_encoded[0])
    sub_enc = float(cat_encoded[1])

    return [
        air_temp, cloud, dew_temp,
        precip, pressure, wind_dir, wind_speed,
        rh, apparent_temp, solar_hour,
        extreme_heat, extreme_cold,
        sqm, numberoffloors, yearbuilt,
        log_sqm, building_age, sqm_per_floor,
        floor_density, age_band, is_old_building,
        temp_x_hour_sin, cooling_x_business, heating_x_business,
        sqm_x_cooling, sqm_x_heating, old_x_heating,
        density_x_business,
        hour, dow, month,
        is_weekend, is_business_hour,
        hour_sin, hour_cos,
        dayofweek_sin, dayofweek_cos,
        month_sin, month_cos,
        temp_diff, cooling_degree, heating_degree,
        is_raining, high_cloud,
        psu_enc, sub_enc,
    ]


def predict_hourly(weather_rows: List[Dict], sqm: float, numberoffloors: int,
                   yearbuilt: int, primaryspaceusage: str,
                   sub_primaryspaceusage: str, prediction_year: int) -> List[float]:
    rows = []
    for row in weather_rows:
        feats = _build_features(
            row, sqm, numberoffloors, yearbuilt,
            primaryspaceusage, sub_primaryspaceusage, prediction_year
        )
        rows.append(feats)

    df = pd.DataFrame(rows, columns=FEATURE_COLUMNS)
    preds_log = model.predict(df)
    kwh_per_sqm = [expm1(float(p)) for p in preds_log]
    kwh_abs = [v * sqm for v in kwh_per_sqm]
    kwh_abs = [max(0.0, v) for v in kwh_abs]
    return kwh_abs
