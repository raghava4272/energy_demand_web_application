"""Fusion must use only validated PatchTST inputs and recovered weights."""

import numpy as np
import pytest

from app.ml.btx import loader
from app.core.errors import ModelInferenceError
from app.ml.btx.fusion import predict_fused
from app.ml.btx.sequence_builder import PatchTSTInputs


class DummyXGBoost:
    def predict(self, _values):
        return np.asarray([0.01], dtype=np.float32)


class BrokenXGBoost:
    def predict(self, _values):
        raise RuntimeError("broken model")


def call_fusion(inputs=None):
    return predict_fused(
        xgb_model=DummyXGBoost(),
        xgb_encoder=None,
        xgb_feature_row=np.zeros(36, dtype=np.float32),
        cons_lag1=1,
        cons_lag24=1,
        cons_lag168=1,
        historical_weather=[],
        timestamp_str="2026-01-01T00:00:00+00:00",
        building_meta={"sqm": 1000},
        patchtst_inputs=inputs,
    )


def test_fusion_does_not_invent_patchtst_inputs(monkeypatch):
    monkeypatch.setattr(loader, "patchtst_model", object())

    result = call_fusion()

    assert result["patchtst_pred_log"] is None
    assert result["fusion_weights_used"] == {"w_xgb": 1.0, "w_patchtst": 0.0}
    assert "336-hour" in result["patchtst_fallback_reason"]


def test_fusion_uses_size_specific_weights_with_validated_inputs(monkeypatch):
    inputs = PatchTSTInputs(
        sequence=np.zeros((1, 168, 30), dtype=np.float32),
        building_token=np.zeros((1, 5), dtype=np.float32),
    )
    monkeypatch.setattr(loader, "patchtst_model", object())
    monkeypatch.setattr("app.ml.btx.fusion.predict_patchtst", lambda *_args: 0.02)

    result = call_fusion(inputs)

    expected = 0.4941 * 0.01 + 0.5059 * 0.02
    assert result["predicted_log"] == pytest.approx(expected)
    assert result["patchtst_pred_log"] == 0.02
    assert result["fusion_weights_used"] == {
        "w_xgb": 0.4941,
        "w_patchtst": 0.5059,
    }
    assert result["patchtst_fallback_reason"] is None


def test_xgboost_failure_is_explicit_instead_of_returning_zero():
    with pytest.raises(ModelInferenceError, match="broken model"):
        predict_fused(
            xgb_model=BrokenXGBoost(),
            xgb_encoder=None,
            xgb_feature_row=np.zeros(36, dtype=np.float32),
            cons_lag1=1,
            cons_lag24=1,
            cons_lag168=1,
            historical_weather=[],
            timestamp_str="2026-01-01T00:00:00+00:00",
            building_meta={"sqm": 1000},
        )
