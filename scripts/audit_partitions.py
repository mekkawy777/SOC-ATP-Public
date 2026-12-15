"""Audit the frozen benchmark cohorts and chronological tuning folds."""
from itertools import pairwise
import json
from pathlib import Path

import joblib
import pandas as pd

from sentinelai.data import FEATURES, KEY, LABEL, temporal_split
from sentinelai.training import chronological_folds

PARTITIONS = ("base", "pool", "gate", "calibration", "policy", "test")


def main():
    artifact = Path("artifacts")
    metrics = json.loads((artifact / "metrics.json").read_text())
    processed = Path("data/processed")
    snapshots = pd.read_parquet(
        processed / f"intake-v1-{metrics['archive_sha256']}-{metrics['incident_sampling_rate']}.parquet"
    )
    _, _, holdout = temporal_split(snapshots)
    frames = {name: pd.read_parquet(processed / f"{name}.parquet")
              for name in PARTITIONS if name != "test"}
    frames["test"] = holdout
    all_keys = set()
    counts = {}
    for name, frame in frames.items():
        keys = set(frame[KEY].itertuples(index=False, name=None))
        assert len(keys) == len(frame), f"Duplicate key within {name}."
        assert not all_keys.intersection(keys), f"Incident overlap at {name}."
        all_keys.update(keys)
        counts[name] = len(keys)
    assert len(all_keys) == len(snapshots)
    for left, right in pairwise(PARTITIONS):
        assert frames[left].Timestamp.max() < frames[right].Timestamp.min(), (left, right)
    assert LABEL not in frames["pool"]
    model = joblib.load("models/champion.joblib")["pipeline"]
    assert list(model.feature_names_in_) == FEATURES
    assert not {LABEL, "OrgId", "IncidentId", "AlertId", "Timestamp"}.intersection(FEATURES)
    ordered = frames["base"].sort_values("Timestamp").reset_index(drop=True)
    folds = []
    for train, validation in chronological_folds(ordered):
        earlier, later = ordered.iloc[train], ordered.iloc[validation]
        assert earlier.Timestamp.max() < later.Timestamp.min()
        folds.append({"train": len(earlier), "validation": len(later),
                      "train_end": earlier.Timestamp.max().isoformat(),
                      "validation_start": later.Timestamp.min().isoformat()})
    report = {
        "partition_sizes": counts,
        "cross_partition_incident_overlap": 0,
        "strict_chronological_order": True,
        "pool_excludes_labels": True,
        "fitted_feature_names": FEATURES,
        "chronological_training_folds": folds,
    }
    (artifact / "partition_audit.json").write_text(json.dumps(report, indent=2))
    print(f"Verified {len(all_keys):,} incident keys across six cohorts and {len(folds)} CV folds.")


if __name__ == "__main__":
    main()
