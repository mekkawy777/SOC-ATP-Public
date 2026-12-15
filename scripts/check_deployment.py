"""Verify the native runtime and trusted artifacts before starting Streamlit."""
from importlib import import_module
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Use Python 3.12.")
    for name in ("streamlit", "pandas", "numpy", "pyarrow", "sklearn", "shap",
                 "plotly", "lightgbm", "joblib"):
        import_module(name)
    from sentinelai.model_registry import active_path
    from sentinelai.inference import read_intake
    import joblib

    active = active_path(ROOT / "models")
    required = [
        active, ROOT / "artifacts/demo.csv", ROOT / "artifacts/metrics.json",
        ROOT / "artifacts/shap_background.csv",
    ]
    for path in required:
        if not path.is_file():
            raise SystemExit(f"Missing artifact: {path.relative_to(ROOT)}")
    bundle = joblib.load(active)
    demo = read_intake((ROOT / "artifacts/demo.csv").read_bytes())
    from sentinelai.inference import score
    score(demo.head(1), bundle)
    print("Native runtime and active model verified.")


if __name__ == "__main__":
    main()
