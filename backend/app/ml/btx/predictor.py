"""Shared one-hour BTX prediction boundary used by live and monthly routes."""

from __future__ import annotations

from typing import Mapping

import numpy as np
import pandas as pd

from .fusion import predict_fused
from .sequence_builder import PatchTSTInputs
from .xgboost_predictor import encode_feature_row, encoder, engineer_features, model


def predict_next_hour(
    payload: Mapping[str, object],
    *,
    patchtst_inputs: PatchTSTInputs | None = None,
    patchtst_unavailable_reason: str | None = None,
) -> dict:
    """Predict one hour from a validated feature payload.

    Both HTTP forecast paths cross this boundary so feature engineering,
    XGBoost inference, PatchTST inference, fusion, and inverse transformation
    cannot drift apart.
    """

    if model is None:
        raise RuntimeError("BTX XGBoost model is unavailable")

    values = dict(payload)
    features = engineer_features(values)
    timestamp = pd.Timestamp(values["timestamp"])
    sqm = float(values["sqm"])
    floors = max(float(values.get("numberoffloors", 1)), 1)
    year_built = float(values.get("yearbuilt", 1990))

    return predict_fused(
        xgb_model=model,
        xgb_encoder=encoder,
        xgb_feature_row=encode_feature_row(features),
        cons_lag1=float(values["cons_lag1"]),
        cons_lag24=float(values["cons_lag24"]),
        cons_lag168=float(values["cons_lag168"]),
        historical_weather=[],
        timestamp_str=timestamp.isoformat(),
        building_meta={
            "sqm": sqm,
            "log_sqm": np.log1p(sqm),
            "numberoffloors": floors,
            "yearbuilt": year_built,
            "building_age": timestamp.year - year_built,
            "sqm_per_floor": sqm / floors,
        },
        patchtst_inputs=patchtst_inputs,
        patchtst_unavailable_reason=patchtst_unavailable_reason,
    )
