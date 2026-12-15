"""Run the Standard GUIDE benchmark, checks, and submission generation."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENT = os.environ | {"PYTHONPATH": str(ROOT / "src")}


def run(*arguments):
    subprocess.run([sys.executable, *arguments], cwd=ROOT, env=ENVIRONMENT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true", help="Reuse the existing Standard benchmark artifacts.")
    args = parser.parse_args()
    run("-m", "pytest", "-q")
    metrics = ROOT / "artifacts/metrics.json"
    if not args.resume or not metrics.exists() or not (ROOT / "models/champion.joblib").exists():
        run("scripts/train_models.py")
    report = json.loads(metrics.read_text())
    snapshot = f"data/processed/intake-v1-{report['archive_sha256']}-{report['incident_sampling_rate']}.parquet"
    for script in ("run_robustness", "analyze_errors", "run_active_learning"):
        run(f"scripts/{script}.py", snapshot)
    run("scripts/verify_retraining.py")
    run("scripts/evaluate_official_test.py")
    run("scripts/evaluate_curves.py")
    run("scripts/audit_partitions.py")
    run("scripts/evaluate_global_shap.py")
    run("scripts/verify_dashboard.py")
    for script in ("generate_proposal", "generate_figures", "generate_report", "generate_presentations", "generate_model_card"):
        run(f"scripts/{script}.py")


if __name__ == "__main__":
    main()
