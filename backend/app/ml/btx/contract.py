"""Validation contract for the recovered BTX v3 model package."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import joblib

from ...core.config import MODEL_ROOT
from ...core.errors import ModelArtifactError


SCHEMA_VERSION = 3
PACKAGE_NAME = "btx-v3"
PACKAGE_ROOT = MODEL_ROOT / PACKAGE_NAME

XGBOOST_FEATURE_ORDER = [
    "airTemperature", "cloudCoverage", "dewTemperature",
    "precipDepth1HR", "seaLvlPressure", "windDirection", "windSpeed",
    "sqm", "numberoffloors", "yearbuilt", "steam", "chilledwater",
    "log_sqm", "building_age", "sqm_per_floor", "hour", "dayofweek",
    "month", "is_weekend", "is_business_hour", "hour_sin", "hour_cos",
    "dayofweek_sin", "dayofweek_cos", "month_sin", "month_cos",
    "temp_diff", "cooling_degree", "heating_degree", "is_raining",
    "high_cloud", "cons_lag1", "cons_lag24", "cons_lag168",
    "primaryspaceusage", "sub_primaryspaceusage",
]

PATCHTST_SCALED_INPUT_ORDER = [
    "airTemperature", "cloudCoverage", "dewTemperature",
    "precipDepth1HR", "seaLvlPressure", "windDirection", "windSpeed",
    "sqm", "numberoffloors", "yearbuilt", "log_sqm", "building_age",
    "sqm_per_floor", "hour_sin", "hour_cos", "dayofweek_sin",
    "dayofweek_cos", "month_sin", "month_cos", "is_weekend",
    "is_business_hour", "temp_diff", "cooling_degree", "heating_degree",
    "is_raining", "high_cloud", "electricity_consumption",
]

PATCHTST_CHANNEL_ORDER = PATCHTST_SCALED_INPUT_ORDER + [
    "cons_lag1",
    "cons_lag24",
    "cons_lag168",
]

BUILDING_TOKEN_FIELDS = [
    "sqm",
    "log_sqm",
    "yearbuilt",
    "building_age",
    "sqm_per_floor",
]

REQUIRED_ARTIFACTS = {
    "xgboost",
    "patchtst",
    "scaler",
    "category_encoder",
    "fusion_weights",
    "fusion_weights_source_pickle",
    "patchtst_training_contract",
    "runtime_inference_contract",
    "xgboost_feature_order_contract",
    "xgboost_category_mapping",
    "feature_units_and_timezone",
    "scaler_provenance",
    "runtime_versions",
    "golden_sequence",
    "golden_raw_history",
    "golden_preprocessing_case",
}


@dataclass(frozen=True)
class PackageValidation:
    model_version: str
    runtime_status: str
    patchtst_artifacts_validated: bool
    patchtst_ready: bool
    activation_blockers: tuple[str, ...]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ModelArtifactError(message)


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ModelArtifactError(f"Cannot read valid JSON from {path}: {exc}") from exc


def _digest(path: Path) -> str:
    digest = sha256()
    try:
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise ModelArtifactError(f"Cannot read model artifact {path}: {exc}") from exc
    return digest.hexdigest()


def _artifact_path(package: Path, artifact: dict[str, Any], name: str) -> Path:
    relative_path = artifact.get("path")
    _require(isinstance(relative_path, str) and relative_path, f"Artifact {name} has no path")
    path = (package / relative_path).resolve()
    try:
        path.relative_to(package.resolve())
    except ValueError as exc:
        raise ModelArtifactError(f"Artifact {name} escapes its model package") from exc
    _require(path.is_file(), f"Required model artifact is missing: {path}")
    expected = artifact.get("sha256")
    _require(isinstance(expected, str) and len(expected) == 64, f"Artifact {name} has no valid SHA-256")
    actual = _digest(path)
    _require(actual == expected, f"Checksum mismatch for {name}: expected {expected}, got {actual}")
    return path


def _checkpoint_shapes(path: Path, expected: dict[str, list[int]]) -> None:
    try:
        import torch
    except (ImportError, OSError) as exc:
        raise ModelArtifactError("PyTorch is required for deep checkpoint validation") from exc

    try:
        state = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as exc:
        raise ModelArtifactError(f"Cannot load PatchTST checkpoint {path}: {exc}") from exc

    for key, expected_shape in expected.items():
        _require(key in state, f"PatchTST checkpoint is missing tensor {key}")
        actual_shape = list(state[key].shape)
        _require(
            actual_shape == expected_shape,
            f"PatchTST tensor {key} has shape {actual_shape}; expected {expected_shape}",
        )


def _validate_encoder(path: Path, mapping_path: Path, contract: dict[str, Any]) -> None:
    try:
        encoder = joblib.load(path)
    except Exception as exc:
        raise ModelArtifactError(f"Cannot load fitted category encoder: {exc}") from exc

    fields = contract.get("input_fields")
    _require(fields == ["primaryspaceusage", "sub_primaryspaceusage"], "Category encoder field order is invalid")
    _require(getattr(encoder, "n_features_in_", None) == 2, "Category encoder must accept two fields")
    feature_names = getattr(encoder, "feature_names_in_", None)
    _require(feature_names is not None and feature_names.tolist() == fields, "Category encoder feature names are invalid")
    _require(getattr(encoder, "unknown_value", None) == -1, "Category encoder unknown value must be -1")

    category_counts = [len(categories) for categories in encoder.categories_]
    _require(category_counts == contract.get("category_counts") == [16, 101], "Category encoder dimensions are invalid")
    mapping = _read_json(mapping_path)
    for index, field in enumerate(fields):
        expected_mapping = {
            str(category): category_index
            for category_index, category in enumerate(encoder.categories_[index])
        }
        _require(mapping.get(field) == expected_mapping, f"Category mapping does not match fitted encoder field {field}")
    _require(mapping.get("unknown_value") == -1, "Category mapping unknown value must be -1")


def _validate_fusion(path: Path, contract: dict[str, Any]) -> None:
    recovered = _read_json(path)
    _require(contract.get("strategy") == "size_stratified_inverse_variance", "Fusion strategy is invalid")
    _require(contract.get("size_stratified") is True, "Fusion weights must be size stratified")
    _require(recovered.get("threshold_sqm") == contract.get("threshold_sqm") == 19044.9, "Fusion threshold is invalid")

    recovered_weights = recovered.get("weights", {})
    pairs = {
        "large": recovered_weights.get("top_10_percent_largest", {}),
        "small_medium": recovered_weights.get("remaining_90_percent", {}),
    }
    for band, recovered_pair in pairs.items():
        manifest_pair = contract.get("weights", {}).get(band, {})
        xgb_weight = recovered_pair.get("xgboost")
        patchtst_weight = recovered_pair.get("patchtst")
        _require(
            manifest_pair == {"xgboost": xgb_weight, "patchtst": patchtst_weight},
            f"Fusion weights do not match for {band}",
        )
        _require(
            isinstance(xgb_weight, (int, float))
            and isinstance(patchtst_weight, (int, float))
            and 0 <= xgb_weight <= 1
            and 0 <= patchtst_weight <= 1,
            f"Fusion weights must be within [0, 1] for {band}",
        )
        _require(abs((xgb_weight + patchtst_weight) - 1.0) <= 1e-6, f"Fusion weights must sum to 1 for {band}")


def validate_btx_package(
    package: Path | None = None,
    *,
    require_patchtst: bool = False,
    deep_checkpoint: bool = False,
) -> PackageValidation:
    """Validate recovered artifacts and return the safe runtime capability."""
    package = (package or PACKAGE_ROOT).resolve()
    manifest = _read_json(package / "manifest.json")
    _require(isinstance(manifest, dict), "BTX manifest must be a JSON object")
    _require(manifest.get("schema_version") == SCHEMA_VERSION, f"BTX manifest schema must be {SCHEMA_VERSION}")

    package_info = manifest.get("package", {})
    _require(package_info.get("name") == PACKAGE_NAME, f"BTX package name must be {PACKAGE_NAME}")
    _require(package_info.get("version") == PACKAGE_NAME, f"BTX package version must be {PACKAGE_NAME}")
    _require(package_info.get("runtime_status") == "fusion_ready", "Unexpected BTX runtime status")
    _require(package_info.get("target") == "log1p_kwh_per_sqm", "Unexpected BTX target definition")

    artifacts = manifest.get("artifacts", {})
    _require(isinstance(artifacts, dict), "BTX artifacts must be an object")
    _require(REQUIRED_ARTIFACTS <= set(artifacts), "BTX manifest is missing required artifact entries")
    for name in REQUIRED_ARTIFACTS:
        _require(isinstance(artifacts[name], dict), f"Artifact {name} entry must be an object")
    paths = {name: _artifact_path(package, artifacts[name], name) for name in REQUIRED_ARTIFACTS}

    xgboost_contract = manifest.get("xgboost", {})
    _require(xgboost_contract.get("feature_count") == 36, "XGBoost feature count must be 36")
    _require(xgboost_contract.get("feature_order") == XGBOOST_FEATURE_ORDER, "Manifest XGBoost feature order is invalid")
    _require(_read_json(paths["xgboost_feature_order_contract"]) == XGBOOST_FEATURE_ORDER, "Recovered XGBoost feature-order contract is invalid")
    xgboost_data = _read_json(paths["xgboost"])
    _require(xgboost_data.get("learner", {}).get("feature_names") == XGBOOST_FEATURE_ORDER, "XGBoost artifact feature order does not match")
    _validate_encoder(paths["category_encoder"], paths["xgboost_category_mapping"], xgboost_contract.get("category_encoder", {}))

    patchtst_contract = manifest.get("patchtst", {})
    input_contract = patchtst_contract.get("input", {})
    _require(patchtst_contract.get("artifact_status") == "validated", "PatchTST artifact status must be validated")
    _require(input_contract.get("minimum_meter_history_hours") == 336, "PatchTST requires 336 history hours")
    _require(input_contract.get("lookback_hours") == 168, "PatchTST lookback must be 168 hours")
    _require(input_contract.get("scaled_input_count") == 27, "PatchTST scaler width must be 27")
    _require(input_contract.get("scaled_input_order") == PATCHTST_SCALED_INPUT_ORDER, "PatchTST scaled-input order is invalid")
    _require(input_contract.get("lag_source") == "standardized_electricity_consumption", "PatchTST lag source is invalid")
    _require(input_contract.get("lag_hours") == [1, 24, 168], "PatchTST lag hours are invalid")
    _require(input_contract.get("channel_count") == 30, "PatchTST channel count must be 30")
    _require(input_contract.get("channel_order") == PATCHTST_CHANNEL_ORDER, "PatchTST channel order is invalid")
    _require(input_contract.get("patch_length") == 24 and input_contract.get("stride") == 12, "PatchTST patch geometry is invalid")
    _require(input_contract.get("building_token_fields") == BUILDING_TOKEN_FIELDS, "PatchTST building-token order is invalid")

    recovered_training = _read_json(paths["patchtst_training_contract"])
    _require(recovered_training.get("scaled_input_columns") == PATCHTST_SCALED_INPUT_ORDER, "Recovered scaled-input order is invalid")
    _require(recovered_training.get("sequence_channel_order") == PATCHTST_CHANNEL_ORDER, "Recovered PatchTST channel order is invalid")
    _require(recovered_training.get("building_token_columns") == BUILDING_TOKEN_FIELDS, "Recovered building-token order is invalid")
    recovered_runtime = _read_json(paths["runtime_inference_contract"])
    _require(recovered_runtime.get("minimum_meter_history_hours") == 336, "Recovered runtime history contract is invalid")

    try:
        scaler = joblib.load(paths["scaler"])
    except Exception as exc:
        raise ModelArtifactError(f"Cannot load PatchTST scaler: {exc}") from exc
    _require(getattr(scaler, "n_features_in_", None) == 27, "PatchTST scaler width must be 27")
    _require(len(getattr(scaler, "mean_", ())) == 27, "PatchTST scaler mean vector must have width 27")
    _require(len(getattr(scaler, "scale_", ())) == 27, "PatchTST scaler scale vector must have width 27")

    scaler_provenance = _read_json(paths["scaler_provenance"])
    _require(scaler_provenance.get("packaged_sha256") == artifacts["scaler"]["sha256"], "Scaler provenance checksum is invalid")
    _require(scaler_provenance.get("used_for_package_held_out_validation") is True, "Scaler lacks held-out validation evidence")

    architecture = patchtst_contract.get("architecture", {})
    _require(
        architecture == {
            "horizon": 1,
            "d_model": 256,
            "heads": 8,
            "layers": 4,
            "feed_forward_width": 512,
            "patch_count": 13,
            "tokens_including_building": 14,
        },
        "PatchTST architecture metadata is invalid",
    )
    if deep_checkpoint:
        expected_shapes = patchtst_contract.get("checkpoint_tensor_shapes", {})
        _require(isinstance(expected_shapes, dict) and expected_shapes, "Checkpoint shape contract is missing")
        _checkpoint_shapes(paths["patchtst"], expected_shapes)

    _validate_fusion(paths["fusion_weights"], manifest.get("fusion", {}))

    blockers = tuple(patchtst_contract.get("activation_blockers", ()))
    patchtst_ready = patchtst_contract.get("activation_status") == "ready"
    if patchtst_ready:
        _require(not blockers, "A ready PatchTST package cannot declare activation blockers")
    else:
        _require(patchtst_contract.get("activation_status") == "blocked", "PatchTST activation status is invalid")
        _require(bool(blockers), "A blocked PatchTST package must explain why")
    if require_patchtst and not patchtst_ready:
        raise ModelArtifactError("PatchTST activation is blocked: " + "; ".join(blockers))

    return PackageValidation(
        model_version=package_info["version"],
        runtime_status=package_info["runtime_status"],
        patchtst_artifacts_validated=True,
        patchtst_ready=patchtst_ready,
        activation_blockers=blockers,
    )
