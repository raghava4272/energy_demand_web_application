"""Bayesian fusion of BTX XGBoost and PatchTST predictions."""

import logging
from typing import Dict, List, Tuple

import numpy as np

from ...core.errors import ModelInferenceError
from ..common.transforms import log_density_to_kwh
from . import loader
from .patchtst import predict_patchtst
from .sequence_builder import PatchTSTInputs


logger = logging.getLogger(__name__)


def get_fusion_weights(sqm: float) -> Tuple[float, float, str]:
    if loader.FUSION_WEIGHTS is None:
        return 1.0, 0.0, "fallback"
    weights = loader.FUSION_WEIGHTS
    if sqm > weights["threshold_sqm"]:
        band = "large"
        pair = weights["weights"]["top_10_percent_largest"]
    else:
        band = "small_medium"
        pair = weights["weights"]["remaining_90_percent"]
    return pair["xgboost"], pair["patchtst"], band


def predict_fused(xgb_model, xgb_encoder, xgb_feature_row: np.ndarray,
                  cons_lag1: float, cons_lag24: float, cons_lag168: float,
                  historical_weather: List[Dict], timestamp_str: str,
                  building_meta: Dict,
                  patchtst_inputs: PatchTSTInputs | None = None,
                  patchtst_unavailable_reason: str | None = None) -> Dict:
    del xgb_encoder  # Encoder is applied before this boundary.
    sqm = building_meta.get("sqm", 1)
    try:
        xgb_prediction = float(xgb_model.predict(xgb_feature_row.reshape(1, -1))[0])
    except Exception as exc:
        logger.error("XGBoost prediction failed: %s", exc)
        raise ModelInferenceError(f"XGBoost prediction failed: {exc}") from exc
    if not np.isfinite(xgb_prediction):
        raise ModelInferenceError("XGBoost prediction returned a non-finite value")

    del cons_lag1, cons_lag24, cons_lag168, historical_weather, timestamp_str
    patchtst_prediction = None
    patchtst_available = False
    patchtst_fallback_reason = None
    if patchtst_inputs is None:
        patchtst_fallback_reason = patchtst_unavailable_reason or (
            "validated 336-hour PatchTST input is unavailable"
        )
    elif loader.patchtst_model is None:
        patchtst_fallback_reason = "PatchTST checkpoint is not loaded"
    else:
        try:
            patchtst_prediction = predict_patchtst(
                loader.patchtst_model,
                patchtst_inputs,
                loader.PATCHTST_DEVICE,
            )
            patchtst_available = True
        except Exception as exc:
            logger.warning("PatchTST prediction failed: %s", exc)
            patchtst_fallback_reason = str(exc)

    xgb_weight, patchtst_weight, size_band = get_fusion_weights(sqm)
    if patchtst_available and patchtst_weight > 0:
        fused_prediction = xgb_weight * xgb_prediction + patchtst_weight * patchtst_prediction
        model_info = "Bayesian Fusion (XGBoost + PatchTST v3)"
    else:
        fused_prediction = xgb_prediction
        xgb_weight, patchtst_weight = 1.0, 0.0
        model_info = "XGBoost only (Transformer unavailable)"

    return {
        "predicted_kwh": round(log_density_to_kwh(fused_prediction, sqm), 2),
        "predicted_log": fused_prediction,
        "xgb_pred_log": xgb_prediction,
        "patchtst_pred_log": patchtst_prediction,
        "patchtst_fallback_reason": patchtst_fallback_reason,
        "fusion_weights_used": {"w_xgb": xgb_weight, "w_patchtst": patchtst_weight},
        "size_band": size_band,
        "model_info": model_info,
    }
