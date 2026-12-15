"""Manage trusted local model candidates and the active version pointer."""
from datetime import datetime, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import joblib

from .data import CLASSES, FEATURES


def _version_path(root: Path, version: str) -> Path:
    if str(UUID(version)) != version:
        raise ValueError("Invalid model version.")
    return root / f"{version}.joblib"


def active_path(root: Path) -> Path:
    pointer = root / "active.json"
    if not pointer.exists():
        return root / "champion.joblib"
    version = json.loads(pointer.read_text())["version"]
    return root / "champion.joblib" if version == "initial" else _version_path(root, version)


def _atomic_json(path: Path, value):
    temporary = path.with_name(f".{path.name}.{uuid4()}.tmp")
    temporary.write_text(json.dumps(value, indent=2))
    os.replace(temporary, path)


def save_candidate(root: Path, bundle: dict, metadata: dict) -> str:
    version = str(uuid4())
    path = _version_path(root, version)
    temporary = path.with_suffix(".tmp")
    joblib.dump(bundle | {"version": version}, temporary)
    os.replace(temporary, path)
    with path.open("rb") as source:
        digest = file_digest(source, "sha256").hexdigest()
    _atomic_json(path.with_suffix(".json"), metadata | {
        "version": version,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "artifact_sha256": digest,
    })
    return version


def candidate_history(root: Path) -> list[dict]:
    candidates = []
    for path in root.glob("*.json"):
        try:
            version = path.stem
            artifact = _version_path(root, version)
            metadata = json.loads(path.read_text())
            if artifact.is_file() and metadata.get("version") == version:
                candidates.append(metadata)
        except (ValueError, OSError):
            continue
    return sorted(candidates, key=lambda item: item.get("created_at_utc", ""), reverse=True)


def promote(root: Path, version: str):
    path = _version_path(root, version)
    metadata = json.loads(path.with_suffix(".json").read_text())
    current = active_path(root)
    previous = "initial" if current.name == "champion.joblib" else current.stem
    if not metadata["eligible"] or metadata["parent"] != previous:
        raise ValueError("Candidate failed validation or was evaluated against another active model.")
    if expected_parent := metadata.get("parent_sha256"):
        with current.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != expected_parent:
                raise ValueError("The active artifact changed after candidate evaluation.")
    if expected_digest := metadata.get("artifact_sha256"):
        with path.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != expected_digest:
                raise ValueError("Candidate artifact does not match its recorded checksum.")
    bundle = joblib.load(path)
    if bundle["version"] != version or set(bundle["calibrated"].classes_) != set(CLASSES):
        raise ValueError("Candidate artifact has an incompatible identity or class mapping.")
    if list(bundle["pipeline"].feature_names_in_) != FEATURES:
        raise ValueError("Candidate has an incompatible feature schema.")
    if not 0 <= bundle["threshold"] <= 1:
        raise ValueError("Candidate has an invalid operational threshold.")
    _atomic_json(root / "active.json", {"version": version, "previous": previous})


def rollback(root: Path):
    pointer = root / "active.json"
    if not pointer.exists():
        raise ValueError("There is no previous active version.")
    state = json.loads(pointer.read_text())
    previous = state["previous"]
    if previous is None:
        raise ValueError("There is no previous active version.")
    path = root / "champion.joblib" if previous == "initial" else _version_path(root, previous)
    if not path.is_file():
        raise ValueError("Previous model is missing.")
    _atomic_json(pointer, {"version": previous, "previous": None})
