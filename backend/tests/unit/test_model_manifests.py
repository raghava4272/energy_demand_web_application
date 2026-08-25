"""Model package manifests must match the artifact bytes in the repository."""

from hashlib import sha256
import json
from pathlib import Path
import shutil

import joblib
import pytest

from app.core.errors import ModelArtifactError
from app.ml.btx.contract import (
    XGBOOST_FEATURE_ORDER,
    validate_btx_package,
)
from app.ml.btx import loader
from app.ml.btx.fusion import get_fusion_weights


PROJECT_ROOT = Path(__file__).resolve().parents[3]

RETIRED_ARTIFACT_TOKENS = (
    "model_a",
    "calendar_demand",
    "planning-xgb",
    "planning_xgb",
)


def checksum(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def test_model_artifact_checksums():
    manifests = sorted((PROJECT_ROOT / "models").glob("*/manifest.json"))

    assert manifests
    for manifest_path in manifests:
        manifest = json.loads(manifest_path.read_text())
        for artifact in manifest["artifacts"].values():
            if artifact is None:
                continue
            artifact_path = manifest_path.parent / artifact["path"]
            assert artifact_path.is_file()
            assert checksum(artifact_path) == artifact["sha256"]


def test_retired_model_a_is_absent_from_active_model_packages():
    active_files = [
        path
        for path in (PROJECT_ROOT / "models").rglob("*")
        if path.is_file() and "legacy" not in path.parts
    ]

    assert active_files
    for path in active_files:
        normalized_name = path.name.lower().replace(" ", "_").replace("-", "_")
        assert not any(
            token.replace("-", "_") in normalized_name
            for token in RETIRED_ARTIFACT_TOKENS
        ), f"retired artifact found in active model package: {path}"


def test_only_btx_manifests_are_active():
    active_manifests = sorted(
        path.parent.relative_to(PROJECT_ROOT / "models").as_posix()
        for path in (PROJECT_ROOT / "models").glob("*/manifest.json")
    )

    assert active_manifests == ["btx-v3"]


def test_btx_package_contract_matches_supplied_artifacts():
    status = validate_btx_package(deep_checkpoint=True)

    assert status.model_version == "btx-v3"
    assert status.runtime_status == "fusion_ready"
    assert status.patchtst_artifacts_validated is True
    assert status.patchtst_ready is True
    assert status.activation_blockers == ()


def test_patchtst_activation_contract_is_ready():
    status = validate_btx_package(require_patchtst=True)

    assert status.patchtst_ready is True
    assert status.activation_blockers == ()


def test_feature_order_mismatch_is_rejected(tmp_path):
    package = _copy_package(tmp_path)
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["xgboost"]["feature_order"] = list(reversed(XGBOOST_FEATURE_ORDER))
    manifest_path.write_text(json.dumps(manifest))

    with pytest.raises(ModelArtifactError, match="feature order"):
        validate_btx_package(package)


def test_checksum_mismatch_is_rejected(tmp_path):
    package = _copy_package(tmp_path)
    with (package / "fusion_weights.json").open("ab") as stream:
        stream.write(b"\n")

    with pytest.raises(ModelArtifactError, match="Checksum mismatch"):
        validate_btx_package(package)


def test_missing_encoder_is_rejected(tmp_path):
    package = _copy_package(tmp_path)
    (package / "category_encoder.pkl").unlink()

    with pytest.raises(ModelArtifactError, match="artifact is missing"):
        validate_btx_package(package)


def test_scaler_width_mismatch_is_rejected(tmp_path):
    package = _copy_package(tmp_path)
    scaler_path = package / "scaler.pkl"
    scaler = joblib.load(scaler_path)
    scaler.n_features_in_ = 26
    replacement = package / "replacement-scaler.pkl"
    joblib.dump(scaler, replacement)
    scaler_path.unlink()
    replacement.rename(scaler_path)
    _update_artifact_checksum(package, "scaler")

    with pytest.raises(ModelArtifactError, match="scaler width"):
        validate_btx_package(package)


def test_non_normalized_fusion_weights_are_rejected(tmp_path):
    package = _copy_package(tmp_path)
    weights_path = package / "fusion_weights.json"
    weights = json.loads(weights_path.read_text())
    pair = weights["weights"]["remaining_90_percent"]
    pair["xgboost"] = 0.9
    pair["patchtst"] = 0.9
    weights_path.write_text(json.dumps(weights))
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest_pair = manifest["fusion"]["weights"]["small_medium"]
    manifest_pair["xgboost"] = 0.9
    manifest_pair["patchtst"] = 0.9
    manifest_path.write_text(json.dumps(manifest))
    _update_artifact_checksum(package, "fusion_weights")

    with pytest.raises(ModelArtifactError, match="sum to 1"):
        validate_btx_package(package)


def test_checkpoint_shape_mismatch_is_rejected(tmp_path):
    package = _copy_package(tmp_path)
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["patchtst"]["checkpoint_tensor_shapes"]["pos_embed"] = [1, 15, 256]
    manifest_path.write_text(json.dumps(manifest))

    with pytest.raises(ModelArtifactError, match="pos_embed has shape"):
        validate_btx_package(package, deep_checkpoint=True)


def test_runtime_selects_recovered_size_stratified_weights(monkeypatch):
    monkeypatch.setattr(loader, "FUSION_WEIGHTS", loader.load_fusion_weights())

    assert get_fusion_weights(19044.9) == (0.4941, 0.5059, "small_medium")
    assert get_fusion_weights(19045.0) == (0.1826, 0.8174, "large")


def _copy_package(tmp_path: Path) -> Path:
    source = PROJECT_ROOT / "models" / "btx-v3"
    package = tmp_path / "btx-v3"
    shutil.copytree(source, package)
    return package


def _update_artifact_checksum(package: Path, artifact_name: str) -> None:
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    artifact_path = package / manifest["artifacts"][artifact_name]["path"]
    manifest["artifacts"][artifact_name]["sha256"] = checksum(artifact_path)
    manifest_path.write_text(json.dumps(manifest))
