"""Verify one immutable Cantina publication and every admitted local asset."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


NAMES = [
    "database.json",
    "native-definitions.json",
    "audio/dialogue-audio-manifest.json",
    "audio/classic-manifest.json",
    "audio/delivery-settings.json",
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    path.relative_to(root.resolve())
    return path


def audit(assets: Path, revision: str) -> dict:
    assets = assets.resolve()
    namespace = safe_path(assets, f"metadata/{revision}")
    receipt_path = namespace / "publication.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("revision") != revision:
        raise ValueError("publication revision does not match requested namespace")

    payload_hashes = {}
    for name in NAMES:
        filename = name.replace("audio/", "")
        path = namespace / filename
        data = path.read_bytes()
        digest = sha256(data)
        payload_hashes[name] = digest
        expected = next((row["sha256"] for row in receipt["metadata"] if row["path"].endswith("/" + filename)), None)
        if expected != digest:
            raise ValueError(f"metadata hash mismatch: {name}")

    calculated = sha256(b"".join(name.encode() + b"\0" + (namespace / name.replace("audio/", "")).read_bytes() for name in NAMES))
    if calculated != revision:
        raise ValueError(f"revision digest mismatch: expected {revision}, calculated {calculated}")

    media = receipt.get("media", [])
    missing = []
    mismatched = []
    for row in media:
        relative = row["path"]
        try:
            path = safe_path(assets, relative)
        except ValueError:
            mismatched.append({"path": relative, "reason": "path traversal"})
            continue
        if not path.is_file():
            missing.append(relative)
            continue
        digest = sha256(path.read_bytes())
        if digest != row["sha256"]:
            mismatched.append({"path": relative, "expected": row["sha256"], "actual": digest})

    result = {
        "revision": revision,
        "metadata": len(NAMES),
        "media": len(media),
        "missing": missing,
        "mismatched": mismatched,
        "approvedDialogueIds": len(receipt.get("approvedDialogueIds", [])),
        "ready": not missing and not mismatched,
    }
    if not result["ready"]:
        raise ValueError(json.dumps(result, separators=(",", ":")))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True, help="assets/cantina-custom-interactions directory")
    parser.add_argument("--revision", required=True, help="immutable publication revision")
    args = parser.parse_args()
    print(json.dumps(audit(args.assets, args.revision), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
