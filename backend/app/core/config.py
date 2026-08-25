"""Filesystem and runtime configuration shared by the backend."""

from pathlib import Path
import os

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = PROJECT_ROOT / "backend"
ENV_FILE = BACKEND_ROOT / ".env"
load_dotenv(ENV_FILE)

_model_root = Path(os.getenv("MODEL_ROOT", "../models"))
MODEL_ROOT = (
    _model_root.resolve()
    if _model_root.is_absolute()
    else (BACKEND_ROOT / _model_root).resolve()
)
