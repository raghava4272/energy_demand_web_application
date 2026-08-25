#!/usr/bin/env python3
"""Verify model files against checksums stored in package manifests."""

from hashlib import sha256
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def digest(path: Path) -> str:
    checksum = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def verify_package(package: Path) -> None:
    manifest = json.loads((package / "manifest.json").read_text())
    for name, artifact in manifest["artifacts"].items():
        if artifact is None:
            print(f"WARN {package.name}/{name}: artifact is not available")
            continue
        path = package / artifact["path"]
        actual = digest(path)
        if actual != artifact["sha256"]:
            raise SystemExit(f"FAIL {path}: expected {artifact['sha256']}, got {actual}")
        print(f"OK   {path.relative_to(ROOT)}")


for model_package in (ROOT / "models").glob("*/manifest.json"):
    verify_package(model_package.parent)

