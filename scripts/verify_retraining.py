"""Exercise the live review-to-candidate path in an isolated temporary registry."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import pandas as pd

from sentinelai.active_learning import development_partitions, train_candidate
from sentinelai.data import temporal_split
from sentinelai.feedback import history, record
from sentinelai.model_registry import active_path, promote, rollback, save_candidate


def main():
    cached, = Path("data/processed").glob("intake-v1-*-0.08.parquet")
    oracle = development_partitions(temporal_split(pd.read_parquet(cached))[0])[1]
    partitions = {name: pd.read_parquet(f"data/processed/{name}.parquet")
                  for name in ("base", "pool", "gate", "calibration", "policy")}
    current = joblib.load("models/champion.joblib")
    with TemporaryDirectory(dir="artifacts") as directory:
        root = Path(directory)
        db = root / "feedback.sqlite"
        for _, row in oracle.head(15).iterrows():
            record(db, row, row.IncidentGrade, "Simulated reviewer", "Hidden development label",
                   "Reviewed", "initial")
        candidate, metrics = train_candidate(current["pipeline"], current,
                                             **partitions, reviews=history(db))
        assert metrics["approved_labels"] == 15
        version = save_candidate(root, candidate, metrics | {"parent": "initial"})
        joblib.dump(current, root / "champion.joblib")
        if metrics["eligible"]:
            promote(root, version)
            assert active_path(root).stem == version
            rollback(root)
        else:
            try:
                promote(root, version)
            except ValueError:
                pass
            else:
                raise AssertionError("Promotion accepted an ineligible candidate.")
        assert active_path(root).name == "champion.joblib"
    Path("artifacts/retraining_verification.json").write_text(json.dumps(
        metrics | {"label_source": "Simulated review using 15 hidden GUIDE development labels",
                   "active_pointer_restored_or_unchanged": True}, indent=2
    ))
    print(metrics)


if __name__ == "__main__":
    main()
