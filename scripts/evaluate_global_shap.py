"""Summarize feature attributions on a fixed sample of the temporal holdout."""
import json
from pathlib import Path

import joblib
import pandas as pd

from sentinelai.data import temporal_split
from sentinelai.explainability import explain_batch


def main():
    artifacts = Path("artifacts")
    metrics = json.loads((artifacts / "metrics.json").read_text())
    fingerprint = metrics["archive_sha256"]
    rate = metrics["incident_sampling_rate"]
    path = Path(f"data/processed/intake-v1-{fingerprint}-{rate}.parquet")
    _, _, test = temporal_split(pd.read_parquet(path))
    sample = test.sample(n=min(64, len(test)), random_state=42)
    reference = pd.read_csv(artifacts / "shap_background.csv")
    model = joblib.load("models/champion.joblib")
    values = explain_batch(model, sample, reference)
    table = pd.DataFrame({
        "feature": values.columns,
        "mean_absolute_shap": values.abs().mean().to_numpy(),
        "mean_signed_shap": values.mean().to_numpy(),
    }).sort_values("mean_absolute_shap", ascending=False)
    table.to_csv(artifacts / "global_shap.csv", index=False)
    (artifacts / "global_shap_metadata.json").write_text(json.dumps({
        "explained_output": "Uncalibrated True Positive probability",
        "sample_size": len(sample), "reference_size": len(reference), "seed": 42,
        "source_partition": "Temporal benchmark holdout",
    }, indent=2))


if __name__ == "__main__":
    main()
