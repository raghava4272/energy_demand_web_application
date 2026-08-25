"""EnergyAI FastAPI application entry point."""

import os
import warnings

# XGBoost and PyTorch both use native OpenMP runtimes. A single model thread is
# deterministic for this one-row API workload and prevents a macOS deadlock.
os.environ.setdefault("OMP_NUM_THREADS", os.getenv("MODEL_CPU_THREADS", "1"))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .core.logging import configure_logging
from .ml.btx.contract import validate_btx_package


warnings.filterwarnings("ignore", message="X has feature names")
configure_logging()

# Validate artifact bytes and preprocessing contracts before either native ML
# runtime loads. On Apple Silicon, XGBoost must initialize before PyTorch to
# avoid a native OpenMP collision during XGBoost model loading.
validate_btx_package()
from .ml.btx.xgboost_predictor import model as _xgboost_model  # noqa: E402, F401
from .ml.btx.loader import initialize_fusion_models  # noqa: E402

fusion_available = initialize_fusion_models()

# Import routes only after validation and model initialization.
from .api.router import api_router  # noqa: E402

app = FastAPI(title="Energy Demand Prediction API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://127.0.0.1:5174",
        "http://localhost:5175", "http://127.0.0.1:5175",
        "http://localhost:5176", "http://127.0.0.1:5176",
        "http://localhost:5177", "http://127.0.0.1:5177",
        "http://localhost:5178", "http://127.0.0.1:5178",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
