"""Artifact loading and shared BTX runtime state."""

import json
import logging

import joblib

from ...core.config import MODEL_ROOT
from .contract import PackageValidation, validate_btx_package
from .patchtst import PATCHTST_ENABLED, TORCH_AVAILABLE, PatchTSTv3, torch


logger = logging.getLogger(__name__)
FUSION_WEIGHTS = None
patchtst_model = None
patchtst_scaler = None
PATCHTST_DEVICE = "cpu"
PACKAGE_STATUS: PackageValidation | None = None


def load_fusion_weights() -> dict:
    with (MODEL_ROOT / "btx-v3" / "fusion_weights.json").open() as stream:
        return json.load(stream)


def initialize_fusion_models() -> bool:
    """Load safe metadata always and PatchTST artifacts only when enabled."""
    global FUSION_WEIGHTS, PACKAGE_STATUS, patchtst_model, patchtst_scaler
    PACKAGE_STATUS = validate_btx_package(
        require_patchtst=PATCHTST_ENABLED,
        deep_checkpoint=PATCHTST_ENABLED and TORCH_AVAILABLE,
    )
    FUSION_WEIGHTS = load_fusion_weights()

    if not PATCHTST_ENABLED:
        logger.info("PatchTST initialization skipped because ENABLE_PATCHTST=0")
        return False
    if not TORCH_AVAILABLE:
        logger.warning("PyTorch unavailable; PatchTST initialization skipped")
        return False

    try:
        patchtst_scaler = joblib.load(MODEL_ROOT / "btx-v3" / "scaler.pkl")
        patchtst_model = PatchTSTv3()
        state = torch.load(
            MODEL_ROOT / "btx-v3" / "patchtst.pt",
            map_location=PATCHTST_DEVICE,
            weights_only=True,
        )
        patchtst_model.load_state_dict(state)
        patchtst_model.to(PATCHTST_DEVICE)
        patchtst_model.eval()
        return True
    except Exception as exc:
        patchtst_model = None
        patchtst_scaler = None
        logger.error("PatchTST initialization failed: %s", exc)
        return False
