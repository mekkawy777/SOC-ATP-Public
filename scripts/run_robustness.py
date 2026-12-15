"""Measure failures when sources change or intake fields become unavailable."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sentinelai.data import CATEGORICAL, FEATURES, LABEL, model_inputs, temporal_split
from sentinelai.evaluation import measure


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("snapshots", type=Path)
    path = args.parse_args().snapshots
    _, _, test = temporal_split(pd.read_parquet(path))
    bundle = joblib.load("models/champion.joblib")
    model = bundle["calibrated"]
    inputs = test[FEATURES].copy()
    missing = inputs.copy()
    unknown = inputs.copy()
    rng = np.random.default_rng(42)
    for field in CATEGORICAL:
        missing.loc[rng.random(len(inputs)) < 0.30, field] = pd.NA
        unknown.loc[rng.random(len(inputs)) < 0.30, field] = "__unseen_source__"
    output = {}
    for name, frame in (("reference", inputs), ("30_percent_missing", missing),
                        ("30_percent_unseen_categories", unknown)):
        probabilities = model.predict_proba(model_inputs(frame))
        report = measure(test[LABEL], probabilities, model.classes_)
        output[name] = {
            "macro_f1": report["classification"]["macro avg"]["f1-score"],
            "tp_recall": report["classification"]["TruePositive"]["recall"],
            "tp_brier": report["tp_brier"],
            "precision_at_100": report["ranking"]["100"]["precision"],
        }
    Path("artifacts/robustness.json").write_text(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
