"""Measure ranking and probability quality of the frozen local champion."""
import json
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import auc, average_precision_score, precision_recall_curve

from sentinelai.data import LABEL, model_inputs, temporal_split


def main():
    directory = Path("artifacts")
    model_path = Path("models/champion.joblib")
    metadata = json.loads((directory / "metrics.json").read_text())
    fingerprint = metadata["archive_sha256"]
    rate = metadata["incident_sampling_rate"]
    cache = Path(f"data/processed/intake-v1-{fingerprint}-{rate}.parquet")
    _, _, holdout = temporal_split(pd.read_parquet(cache))
    inputs = model_inputs(holdout)
    bundle = joblib.load(model_path)
    raw = bundle["pipeline"]
    calibrated = bundle["calibrated"]
    assert np.array_equal(raw.classes_, calibrated.classes_)
    predictions = calibrated.predict_proba(inputs)
    pr_rows, reliability_rows = [], []
    summary = {}
    for index, grade in enumerate(calibrated.classes_):
        actual = holdout[LABEL].eq(grade)
        probability = predictions[:, index]
        precision, recall, _ = precision_recall_curve(actual, probability)
        pr_rows.extend({"grade": grade, "recall": r, "precision": p}
                       for r, p in zip(recall, precision))
        summary[grade] = {"average_precision": average_precision_score(actual, probability),
                          "trapezoidal_pr_auc": auc(recall, precision)}
    tp_index = list(calibrated.classes_).index("TruePositive")
    is_tp = holdout[LABEL].eq("TruePositive")
    for name, probabilities in (("Calibrated", predictions),
                                ("Raw", raw.predict_proba(inputs))):
        score = probabilities[:, tp_index]
        observed, expected = calibration_curve(is_tp, score, n_bins=10, strategy="uniform")
        reliability_rows.extend({"model": name, "mean_predicted": p, "observed_frequency": o}
                                for p, o in zip(expected, observed))
    times = []
    for _ in range(5):
        start = perf_counter()
        calibrated.predict_proba(inputs.head(200))
        times.append((perf_counter() - start) * 1000)
    pd.DataFrame(pr_rows).to_csv(directory / "precision_recall.csv", index=False)
    pd.DataFrame(reliability_rows).to_csv(directory / "reliability.csv", index=False)
    (directory / "curve_metrics.json").write_text(json.dumps({
        "one_vs_rest": summary, "model_artifact_bytes": model_path.stat().st_size,
        "inference_median_ms_per_200": float(np.median(times)),
        "inference_timed_repetitions": len(times),
        "training_duration": None,
        "training_duration_note": "The preserved benchmark did not record wall-clock training duration.",
    }, indent=2))


if __name__ == "__main__":
    main()
