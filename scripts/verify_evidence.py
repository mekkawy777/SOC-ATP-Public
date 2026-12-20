"""Read-only checks of scored records, selection inputs, app displays and the released forest."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sentinelai.data import CLASSES, FEATURES, KEY, LABEL, fingerprint, temporal_split
from sentinelai.inference import read_intake, score
from sentinelai.study import RESULTS, STUDY, TP, full_metrics, probabilities, read_part
from scripts.publish_evidence import TARGET, evidence


def compare(expected, actual, loc="metric"):
    if isinstance(expected, dict):
        for key, value in expected.items():
            compare(value, actual[key], f"{loc}.{key}")
    elif isinstance(expected, list):
        assert len(expected) == len(actual), loc
        for idx, (a, b) in enumerate(zip(expected, actual)):
            compare(a, b, f"{loc}[{idx}]")
    elif isinstance(expected, (float, np.floating)):
        np.testing.assert_allclose(expected, actual, rtol=1e-10, atol=1e-11, err_msg=loc)
    else:
        assert expected == actual, loc


def verify(models=False):
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled.")
    def read(path):
        return json.loads(Path(path).read_text(encoding="utf-8"))
    lock = read(RESULTS / "lock.json")
    release = read(RESULTS / "results.json")
    model = Path("models/champion.joblib")
    saved = RESULTS / "holdout_scores.parquet"
    assert fingerprint(model) == lock["frozen_digest"]
    assert fingerprint(saved) == release["score_digest"]
    assert fingerprint(RESULTS / "lock.json") == release["selection_sha256"]
    assert fingerprint(RESULTS / "search.json") == lock["search"]
    assert fingerprint(Path("docs/research/PROTOCOL.md")) == lock["protocol"]
    assert fingerprint(STUDY / "cohorts.json") == lock["data"]
    old = pd.read_parquet(next(Path("data/processed").glob("intake-v1-*-0.08.parquet")))
    previous = None
    seen = set(old[KEY].itertuples(index=False, name=None))
    for name in ("fit", "calibrate", "policy", "selection", "unopened"):
        part = read_part(name)
        keys = set(part[KEY].itertuples(index=False, name=None))
        assert len(keys) == len(part) and keys.isdisjoint(seen)
        seen.update(keys)
        assert previous is None or previous < part.Timestamp.min()
        previous = part.Timestamp.max()
    assert LABEL not in pd.read_parquet("data/processed/pool.parquet").columns
    test = part
    table = pd.read_parquet(saved)
    assert table.actual.tolist() == test[LABEL].tolist()
    assert len(test) == release["n"]
    assert lock["winner"] == release["nominee"]
    assert all(release["requirements"].values()) == release["eligible"]
    original = joblib.load(model)
    legacy = temporal_split(old)[-1]
    original_report = read(RESULTS / "champion.json")
    measured = original_report["benchmark"]
    cuts = {str(p["ratio"]): p["threshold"] for p in measured["policies"]}
    got = full_metrics(legacy, probabilities(original["calibrated"], legacy, FEATURES), cuts)
    compare(got, measured, "original")
    compare(read("artifacts/metrics.json")["calibrated_test"], got, "original_metrics")
    intake = read_intake(Path("artifacts/demo.csv").read_bytes())
    ranked = score(intake, original)
    assert len(ranked) == 200 and ranked.risk_score.is_monotonic_decreasing
    assert np.array_equal(ranked.priority_review, ranked.p_TruePositive >= original["threshold"])
    for err in original_report["errors"]:
        assert np.isclose(err["expected_raw"] + sum(err["contribution"].values()), err["raw_p"])
    for family, row in release["models"].items():
        proba = table[[family + "_" + c for c in CLASSES]].to_numpy()
        np.testing.assert_allclose(proba.sum(axis=1), 1)
        assert np.all((proba >= 0) & (proba <= 1))
        if family == "rf0":
            cuts = lock["incumbent_cuts"]
            bundle, columns = original, FEATURES
        else:
            desc = lock["nominees"][family]
            candidate = STUDY / "models" / (family + ".joblib")
            assert fingerprint(candidate) == desc["digest"]
            cuts = desc["thresholds"]
            if models:
                bundle, columns = joblib.load(candidate), desc["inputs"]
                assert bundle["inputs"] == columns and bundle["cuts"] == cuts
        compare(full_metrics(test, proba, cuts), row, family)
        if models or family == "rf0":
            live = probabilities(bundle["calibrated"], test, columns)
            np.testing.assert_allclose(live, proba, rtol=1e-6, atol=1e-7)
        print(f"{family:>4}  n={len(test)}  macro F1={row['macro_f1']:.6f}  P@100={row['precision100']:.2f}")
    learning = read(RESULTS / "learning.json")
    runs = pd.DataFrame(learning["runs"])
    assert runs.model_seed.nunique() == runs.initial_sha256.nunique() == learning["repetitions"]
    for summary in learning["summary"]:
        pair = runs[runs.added == summary["added"]]
        assert len(pair) == 2 * learning["repetitions"]
        for metric in ("macro_f1", "tp_recall"):
            wide = pair.pivot(index="pair", columns="strategy", values=metric)
            for policy in ("entropy", "random"):
                np.testing.assert_allclose([wide[policy].mean(), wide[policy].std(ddof=1)],
                                           [summary[metric][policy][k] for k in ("mean", "sd")])
            np.testing.assert_allclose((wide.entropy - wide.random).mean(), summary[metric]["delta"])
    merge=read(RESULTS/"merge.json")
    merge_file=RESULTS/"merge_scores.parquet"
    assert fingerprint(merge_file)==merge["score_sha256"]
    assert fingerprint(Path("docs/research/MERGE_PROTOCOL.md"))==merge["protocol_sha256"]
    m=pd.read_parquet(merge_file)
    assert m.actual.value_counts().to_dict()==merge["cohort"]["labels"]
    for key, row in merge["models"].items():
        probs=m[[key+"_"+c for c in CLASSES]].to_numpy()
        np.testing.assert_allclose(probs.sum(1),1)
        result=full_metrics(pd.DataFrame({LABEL:m.actual}),probs,{str(r):row["operating_point"]["threshold"] for r in (5,20,50,100,500)})
        result["operating_point"]=result.pop("policies")[1]
        compare(result,row,"merge."+key)
    compare(evidence(), read(TARGET), "dashboard")
    print("Verified disjoint splits, original inference, all 30 independent policies, class metrics, "
          "rankings, calibration, learning curves and dashboard figures.")
    print("Research model predictions recomputed." if models else "Research comparisons use saved probabilities.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", action="store_true")
    verify(parser.parse_args().models)
