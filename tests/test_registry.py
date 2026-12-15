from types import SimpleNamespace

import joblib
import pytest

from sentinelai.data import CLASSES, FEATURES
from sentinelai.model_registry import active_path, promote, rollback, save_candidate


def test_gate_rejection_promotion_and_rollback(tmp_path):
    # A controlled registry fixture verifies pointer behavior independently of
    # whether a real candidate happens to improve the model.
    bundle = {
        "pipeline": SimpleNamespace(feature_names_in_=FEATURES),
        "calibrated": SimpleNamespace(classes_=CLASSES),
        "threshold": 0.09,
    }
    initial = tmp_path / "champion.joblib"
    joblib.dump(bundle, initial)
    rejected = save_candidate(tmp_path, bundle, {"eligible": False, "parent": "initial"})
    with pytest.raises(ValueError):
        promote(tmp_path, rejected)
    assert active_path(tmp_path) == initial
    accepted = save_candidate(tmp_path, bundle, {"eligible": True, "parent": "initial"})
    promote(tmp_path, accepted)
    assert active_path(tmp_path).stem == accepted
    assert initial.is_file()
    rollback(tmp_path)
    assert active_path(tmp_path) == initial


def test_saved_candidate_history_and_integrity(tmp_path):
    from sentinelai.model_registry import candidate_history

    bundle = {
        "pipeline": SimpleNamespace(feature_names_in_=FEATURES),
        "calibrated": SimpleNamespace(classes_=CLASSES),
        "threshold": 0.09,
    }
    initial = tmp_path / "champion.joblib"
    joblib.dump(bundle, initial)
    version = save_candidate(tmp_path, bundle, {"eligible": True, "parent": "initial"})
    candidate, = candidate_history(tmp_path)
    assert candidate["version"] == version
    assert candidate["created_at_utc"].endswith("+00:00")
    path = tmp_path / f"{version}.joblib"
    with path.open("ab") as artifact:
        artifact.write(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        promote(tmp_path, version)
    assert active_path(tmp_path) == initial
