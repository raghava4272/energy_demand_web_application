"""Golden checks for the recovered raw-to-PatchTST inference contract."""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from app.ml.btx.contract import (
    BUILDING_TOKEN_FIELDS,
    PATCHTST_CHANNEL_ORDER,
    PATCHTST_SCALED_INPUT_ORDER,
)
from app.ml.btx.patchtst import predict_patchtst
from app.ml.btx.sequence_builder import PatchTSTInputs


PROJECT_ROOT = Path(__file__).resolve().parents[3]
PACKAGE = PROJECT_ROOT / "models" / "btx-v3"


def _rebuild_golden_inputs() -> tuple[np.ndarray, np.ndarray]:
    raw = pd.read_parquet(
        PACKAGE / "golden" / "patchtst_raw_336h_example.parquet"
    ).sort_values("timestamp").reset_index(drop=True)
    assert len(raw) == 336

    scaler = joblib.load(PACKAGE / "scaler.pkl")
    scaled = scaler.transform(raw[PATCHTST_SCALED_INPUT_ORDER])
    consumption_index = PATCHTST_SCALED_INPUT_ORDER.index(
        "electricity_consumption"
    )
    standardized_consumption = scaled[:, consumption_index]

    lags = np.full((len(raw), 3), np.nan, dtype=np.float64)
    for column, shift in enumerate((1, 24, 168)):
        lags[shift:, column] = standardized_consumption[:-shift]

    sequence = np.concatenate([scaled, lags], axis=1)[168:336]
    building_indices = [
        PATCHTST_SCALED_INPUT_ORDER.index(name)
        for name in BUILDING_TOKEN_FIELDS
    ]
    building_token = scaled[335, building_indices]
    return (
        sequence.astype(np.float32)[None, :, :],
        building_token.astype(np.float32)[None, :],
    )


def test_raw_history_reproduces_golden_patchtst_inputs():
    sequence, building_token = _rebuild_golden_inputs()
    with np.load(
        PACKAGE / "golden" / "patchtst_golden_example.npz",
        allow_pickle=False,
    ) as golden:
        assert golden["channel_names"].tolist() == PATCHTST_CHANNEL_ORDER
        assert golden["building_token_names"].tolist() == BUILDING_TOKEN_FIELDS
        np.testing.assert_allclose(sequence, golden["sequence"], atol=2e-6, rtol=0)
        np.testing.assert_allclose(
            building_token,
            golden["building_token"],
            atol=2e-6,
            rtol=0,
        )


def test_recovered_contract_describes_the_golden_shapes():
    case = json.loads(
        (PACKAGE / "golden" / "raw_preprocessing_case.json").read_text()
    )

    assert case["raw_rows"] == 336
    assert case["sequence_shape"] == [1, 168, 30]
    assert case["building_token_shape"] == [1, 5]


def test_rebuilt_inputs_reproduce_golden_checkpoint_prediction():
    torch = pytest.importorskip("torch")
    from app.ml.btx.patchtst import PatchTSTv3

    if PatchTSTv3 is None:
        pytest.skip("Set ENABLE_PATCHTST=1 to run the checkpoint prediction")

    sequence, building_token = _rebuild_golden_inputs()
    model = PatchTSTv3()
    state = torch.load(
        PACKAGE / "patchtst.pt",
        map_location="cpu",
        weights_only=True,
    )
    model.load_state_dict(state, strict=True)
    model.eval()

    with torch.no_grad():
        actual_log = predict_patchtst(
            model,
            PatchTSTInputs(
                sequence=sequence,
                building_token=building_token,
            ),
        )

    with np.load(
        PACKAGE / "golden" / "patchtst_golden_example.npz",
        allow_pickle=False,
    ) as golden:
        expected_log = float(golden["expected_log_prediction"][0])
        expected_kwh = float(golden["expected_kwh_prediction"][0])
        sqm = float(golden["sqm"][0])

    assert actual_log == pytest.approx(expected_log, abs=1e-7)
    actual_kwh = float(np.expm1(actual_log) * sqm)
    assert actual_kwh == pytest.approx(expected_kwh, abs=1e-4)


def test_opt_in_loader_initializes_validated_patchtst_checkpoint():
    from app.ml.btx import loader
    from app.ml.btx.patchtst import PATCHTST_ENABLED

    if not PATCHTST_ENABLED:
        pytest.skip("Set ENABLE_PATCHTST=1 to exercise model initialization")

    assert loader.initialize_fusion_models() is True
    assert loader.patchtst_model is not None
    assert loader.patchtst_scaler.n_features_in_ == 27
    assert loader.PACKAGE_STATUS.patchtst_ready is True
