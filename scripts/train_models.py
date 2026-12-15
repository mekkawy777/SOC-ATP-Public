"""Run the fixed temporal GUIDE benchmark from the repository root."""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

from sentinelai.active_learning import development_partitions
from sentinelai.data import FEATURES, KEY, LABEL, fingerprint, sample_guide, snapshots, temporal_split
from sentinelai.evaluation import TP, measure, select_threshold
from sentinelai.training import fit_models


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/raw/guide.zip"))
    parser.add_argument("--rate", type=float, default=0.08)
    args = parser.parse_args()
    output = Path("artifacts")
    output.mkdir(exist_ok=True)
    Path("models").mkdir(exist_ok=True)
    Path("data/processed").mkdir(exist_ok=True)
    identity = fingerprint(args.archive)
    cache = Path("data/processed") / f"intake-v1-{identity}-{args.rate}.parquet"
    if cache.exists():
        frame = pd.read_parquet(cache)
    else:
        evidence = sample_guide(args.archive, "train", args.rate)
        frame = snapshots(evidence)
        eda = {
            "selected_evidence_rows": len(evidence),
            "distinct_alert_keys": len(evidence[[*KEY, "AlertId"]].drop_duplicates()),
            "incident_snapshots": len(frame),
            "evidence_missing": evidence.isna().sum().to_dict(),
            "selected_column_duplicate_rows": int(evidence.duplicated().sum()),
            "cardinality": evidence.nunique().to_dict(),
            "incident_class_counts": frame[LABEL].value_counts().to_dict(),
            "incidents_by_utc_date": frame["Timestamp"].dt.strftime("%Y-%m-%d").value_counts().sort_index().to_dict(),
        }
        (output / "eda.json").write_text(json.dumps(eda, indent=2))
        frame.to_parquet(cache, index=False)
    train, validation, test = temporal_split(frame)
    cutoff = validation["Timestamp"].quantile(0.5, interpolation="higher")
    calibration = validation.loc[validation["Timestamp"] < cutoff]
    policy = validation.loc[validation["Timestamp"] >= cutoff]
    base, pool, gate = development_partitions(train)
    baseline, results = fit_models(base)
    winner = max(results, key=lambda name: results[name].best_score_)
    selected = results[winner].best_estimator_
    calibrated = CalibratedClassifierCV(FrozenEstimator(selected), method="sigmoid")
    calibrated.fit(calibration[FEATURES], calibration[LABEL])
    tp_index = list(calibrated.classes_).index(TP)
    threshold, cost = select_threshold(
        policy[LABEL], calibrated.predict_proba(policy[FEATURES])[:, tp_index]
    )
    test_proba = calibrated.predict_proba(test[FEATURES])
    predicted_review = test_proba[:, tp_index] >= threshold
    report = {
        "source_partition": "GUIDE_Train.csv sampled by complete incident groups",
        "archive_sha256": identity,
        "archive_bytes": args.archive.stat().st_size,
        "incident_sampling_rate": args.rate,
        "seed": 42,
        "partitions": {name: {
            "size": len(part),
            "start": part["Timestamp"].min().isoformat(),
            "end": part["Timestamp"].max().isoformat(),
            "labels": part[LABEL].value_counts().to_dict(),
        } for name, part in [("train", base), ("development_pool", pool), ("promotion_gate", gate), ("calibration", calibration),
                              ("threshold_validation", policy), ("test", test)]},
        "comparison": {
            name: {"cv_macro_f1": result.best_score_, "parameters": result.best_params_}
            for name, result in results.items()
        },
        "winner": winner,
        "baseline_test": measure(test[LABEL], baseline.predict_proba(test[FEATURES]), baseline.classes_),
        "uncalibrated_test": measure(test[LABEL], selected.predict_proba(test[FEATURES]), selected.classes_),
        "calibrated_test": measure(test[LABEL], test_proba, calibrated.classes_),
        "threshold": threshold,
        "threshold_validation_cost_units": cost,
        "test_review_count": int(predicted_review.sum()),
        "test_tp_below_threshold": int(((test[LABEL] == TP) & ~predicted_review).sum()),
        "estimated_test_review_hours_saved": float((~predicted_review).sum() * 5 / 60),
        "assumed_minutes_per_review": 5,
        "threshold_cost_assumptions": {"review": 1, "missed_tp": 20},
    }
    joblib.dump({"pipeline": selected, "calibrated": calibrated, "threshold": threshold,
                 "name": winner}, "models/champion.joblib")
    base[FEATURES].sample(n=min(32, len(base)), random_state=42).to_csv(output / "shap_background.csv", index=False)
    for name, partition in (("base", base), ("pool", pool), ("gate", gate),
                            ("calibration", calibration), ("policy", policy)):
        if name == "pool":
            partition = partition.drop(columns=LABEL)
        partition.to_parquet(Path("data/processed") / f"{name}.parquet", index=False)
    test.drop(columns=LABEL).head(200).to_csv(output / "demo.csv", index=False)
    (output / "metrics.json").write_text(json.dumps(report, indent=2))
    print(winner, len(frame), report["calibrated_test"]["classification"]["macro avg"])


if __name__ == "__main__":
    main()
