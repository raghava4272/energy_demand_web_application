#!/usr/bin/env python3
"""Verify the frozen UI baseline files without third-party dependencies."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASELINE_DIR = ROOT / "docs" / "screenshots" / "baseline"
MANIFEST_PATH = BASELINE_DIR / "manifest.json"


def jpeg_size(data: bytes) -> tuple[int, int]:
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("not a JPEG file")

    offset = 2
    while offset < len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        marker = data[offset]
        offset += 1
        if marker in {0xD8, 0xD9}:
            continue
        if offset + 2 > len(data):
            break
        segment_length = int.from_bytes(data[offset : offset + 2], "big")
        if marker in {
            0xC0,
            0xC1,
            0xC2,
            0xC3,
            0xC5,
            0xC6,
            0xC7,
            0xC9,
            0xCA,
            0xCB,
            0xCD,
            0xCE,
            0xCF,
        }:
            height = int.from_bytes(data[offset + 3 : offset + 5], "big")
            width = int.from_bytes(data[offset + 5 : offset + 7], "big")
            return width, height
        offset += segment_length

    raise ValueError("JPEG dimensions not found")


def main() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []

    for entry in manifest["screenshots"]:
        path = BASELINE_DIR / entry["file"]
        if not path.is_file():
            errors.append(f"missing: {path.relative_to(ROOT)}")
            continue

        data = path.read_bytes()
        actual_hash = hashlib.sha256(data).hexdigest()
        if actual_hash != entry["sha256"]:
            errors.append(f"checksum mismatch: {entry['file']}")

        try:
            actual_size = jpeg_size(data)
        except ValueError as exc:
            errors.append(f"invalid image: {entry['file']} ({exc})")
            continue
        expected_size = (entry["width"], entry["height"])
        if actual_size != expected_size:
            errors.append(
                f"size mismatch: {entry['file']} "
                f"(expected {expected_size}, got {actual_size})"
            )

    if errors:
        print("UI baseline verification failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    count = len(manifest["screenshots"])
    viewport = manifest["capture"]["viewport"]
    print(
        f"Verified {count} UI baselines at "
        f"{viewport['width']}x{viewport['height']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
