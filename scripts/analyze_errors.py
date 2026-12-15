"""Explain representative held-out threshold errors without changing the model."""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd

from sentinelai.data import LABEL, temporal_split
from sentinelai.evaluation import TP
from sentinelai.explainability import explain
from sentinelai.inference import score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", type=Path)
    args = parser.parse_args()
    _, _, test = temporal_split(pd.read_parquet(args.snapshots))
    bundle = joblib.load("models/champion.joblib")
    ranked = score(test, bundle)
    reference = pd.read_csv("artifacts/shap_background.csv")
    errors = {
        "false_priority": ranked.loc[ranked.priority_review & ranked[LABEL].ne(TP)],
        "missed_tp": ranked.loc[~ranked.priority_review & ranked[LABEL].eq(TP)],
    }
    output = {}
    for kind, examples in errors.items():
        output[kind] = {"count": len(examples), "example": None}
        if examples.empty:
            continue
        example = examples.iloc[0]
        reasons = explain(bundle, example, reference)
        output[kind]["example"] = {
            "timestamp": example.Timestamp.isoformat(),
            "actual_grade": example[LABEL],
            "calibrated_tp_probability": float(example.p_TruePositive),
            "threshold": bundle["threshold"],
            "uncalibrated_shap": reasons.to_dict(orient="records"),
        }
    Path("artifacts/error_analysis.json").write_text(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
