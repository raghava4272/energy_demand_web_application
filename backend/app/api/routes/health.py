"""Service health route."""

from fastapi import APIRouter

from ...ml.btx import loader
from ...ml.btx.xgboost_predictor import model


router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    package_status = loader.PACKAGE_STATUS
    return {
        "status": "ok",
        "model": "BTX v3 XGBoost",
        "model_loaded": model is not None,
        "model_version": package_status.model_version if package_status else None,
        "runtime_status": package_status.runtime_status if package_status else "unvalidated",
        "package_validated": package_status is not None,
        "patchtst_artifacts_validated": (
            package_status.patchtst_artifacts_validated if package_status else False
        ),
        "patchtst_ready": package_status.patchtst_ready if package_status else False,
        "patchtst_loaded": loader.patchtst_model is not None,
        "patchtst_activation_blockers": list(package_status.activation_blockers) if package_status else [],
        "features": 36,
        "buildings_trained_on": 1512,
        "training_period": "2016-2017",
        "version": "1.0.0",
    }
