"""Evaluate the frozen champion on a sampled publisher test partition."""
import json
from pathlib import Path

import joblib
import pandas as pd

from sentinelai.data import KEY, LABEL, model_inputs, sample_guide, snapshots
from sentinelai.evaluation import measure


def main():
    report = json.loads(Path("artifacts/metrics.json").read_text())
    rate = report["incident_sampling_rate"]
    cache = Path(f"data/processed/intake-v1-{report['archive_sha256']}-{rate}.parquet")
    existing = pd.read_parquet(cache, columns=KEY)
    test = snapshots(sample_guide(Path("data/raw/guide.zip"), "test", rate))
    shared = test.merge(existing, on=KEY, how="inner")
    independent = test.merge(existing, on=KEY, how="left", indicator=True)
    independent = independent.loc[independent["_merge"].eq("left_only")].drop(columns="_merge")
    champion = joblib.load("models/champion.joblib")["calibrated"]
    result = measure(independent[LABEL], champion.predict_proba(model_inputs(independent)),
                     champion.classes_)
    result.update({
        "sample_rate": rate, "sampled_snapshots": len(test),
        "overlap_removed": len(shared), "scored_snapshots": len(independent),
        "grade_counts": independent[LABEL].value_counts().to_dict(),
        "start_utc": independent.Timestamp.min().isoformat(),
        "end_utc": independent.Timestamp.max().isoformat(),
    })
    Path("artifacts/official_test.json").write_text(json.dumps(result, indent=2))
    print(result["scored_snapshots"], result["classification"]["macro avg"], result["ranking"]["100"])


if __name__ == "__main__":
    main()
