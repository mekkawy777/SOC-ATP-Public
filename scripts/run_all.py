"""Verify the release by default. Opt in to independent fitting in a *new* directory."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(cwd, name, *args):
    env = os.environ.copy()
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="3", MKL_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1", PYTHONUTF8="1")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(ROOT / "src"), str(ROOT), env.get("PYTHONPATH")]))
    subprocess.run([sys.executable, str(ROOT / "scripts" / (name + ".py")), *map(str, args)],
                   cwd=cwd, env=env, check=True)


def replicate(folder, archive=None):
    folder = folder.expanduser().resolve()
    if folder == ROOT or folder.is_relative_to(ROOT):
        raise ValueError("Supply a new directory outside Application. The release is read-only.")
    folder.mkdir(parents=True, exist_ok=False)
    def copy(rel):
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    for rel in ["models/champion.joblib", "artifacts/metrics.json", "docs/research/PROTOCOL.md"]:
        copy(rel)
    for f in (ROOT / "data/processed").glob("*.parquet"):
        copy(f.relative_to(ROOT))
    if archive:
        run(folder, "prepare_study", "--archive", archive.resolve())
    else:
        for suffix in ["cohorts.json", "fit.parquet", "calibrate.parquet", "policy.parquet",
                       "selection.parquet", "unopened.parquet"]:
            copy(Path("data/processed/study") / suffix)
    location = Path("artifacts/study")
    run(folder, "tune_study")
    run(folder, "evaluate_study")
    run(folder, "study_diagnostics")
    run(folder, "study_learning")
    run(folder, "verify_retraining")
    # Compare with frozen results only after completing the reproduction.
    def read(base, filename):
        return json.loads((base / location / filename).read_text(encoding="utf-8"))
    target, achieved = (read(base, "results.json") for base in [ROOT, folder])
    runs = [read(base, "learning.json") for base in [ROOT, folder]]
    fields = ("macro_f1", "tp_recall", "precision100", "brier", "cost20")
    delta = {k: {m: achieved["models"][k][m] - v[m] for m in fields} for k,v in target["models"].items()}
    report = dict(incident_count=achieved["n"], chosen=achieved["nominee"],
                  same_nominee=target["nominee"] == achieved["nominee"],
                  independent_metric_differences=delta,
                  identical_learning_trajectory=runs[0]["runs"] == runs[1]["runs"],
                  equal_within_1e_6=all(abs(n) <= 1e-6 for row in delta.values() for n in row.values()))
    (folder / location / "comparison.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))
    if not report["same_nominee"] or not report["equal_within_1e_6"]:
        print("Reproduction differs. Preserve both outputs and investigate platform/library effects.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true", help="Compatibility alias for default checks")
    parser.add_argument("--models", action="store_true", help="Also recompute all research predictions")
    parser.add_argument("--reproduce", type=Path, metavar="NEW_FOLDER",
                        help="Refit the research families and paired learning runs outside the release")
    parser.add_argument("--archive", type=Path, help="Rebuild study cohorts from the documented GUIDE v2 ZIP")
    opts = parser.parse_args()
    if opts.archive and not opts.reproduce:
        parser.error("--archive requires --reproduce NEW_FOLDER")
    if opts.reproduce:
        replicate(opts.reproduce, opts.archive)
    else:
        run(ROOT, "verify_evidence", *(["--models"] if opts.models else []))


if __name__ == "__main__":
    main()
