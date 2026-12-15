# SentinelAI

CET433 Project 5 at Elsewedy University of Technology. SentinelAI is a defensive
SOC triage prototype. It ranks incident intake snapshots for analyst review and
records separate analyst decisions.

## Reproduce the benchmark

Use Python 3.12. Install the OpenMP runtime on macOS if LightGBM cannot load it.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
PYTHONPATH=src .venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python scripts/train_models.py
PYTHONPATH=src .venv/bin/python -m streamlit run app/main.py
```

Place the official [Microsoft GUIDE archive](https://www.kaggle.com/datasets/Microsoft/microsoft-security-incident-prediction)
at `data/raw/guide.zip`. Keep raw data local. The benchmark samples whole
organization–incident groups from the official training member, uses one
snapshot per incident and holds out the latest snapshots for evaluation.
The publisher's official test member is evaluated separately with the frozen model.

The dashboard consumes one row per intake incident. The benchmark writes the
input schema as a demonstration CSV to `artifacts/demo.csv`. Joblib artifacts
must originate from the local training or registry process. The dashboard
uses SQLite for analyst decisions and keeps development-pool reviews separate
from demo and upload reviews.

## Native macOS deployment

```sh
./setup.sh
./start.sh
./stop.sh
```

Run setup once. Start opens the default browser after checking the local
model and dependencies. You can also double-click `Start_SentinelAI.command`.
The core works offline after setup. Local SQLite reviews and model versions
remain in the project directories during stop and restart. See
[macOS deployment](docs/deployment/macOS.md) for portability and port options.
Docker files are retained as an optional future approach. Docker container
execution was not verified.

## Portable demo and submission

The portable ZIP includes the trained model and separate development partitions.
It excludes the original GUIDE ZIP and local SQLite review histories. The
derived benchmark data is from Microsoft GUIDE v2 under CDLA-Permissive-2.0.
Reinstall dependencies in the extracted folder, then run the dashboard.
Download GUIDE separately if you plan to regenerate the benchmark.

The sequential Colab notebooks are under `notebooks/`. The integrated notebook
covers the same workflow in a single file. See `docs/submission/` for the
editable academic files, screenshots, and defense materials.

See the [model card](docs/model/MODEL_CARD.md) and
[dataset record](docs/model/DATASET_RECORD.md) for provenance, evaluation
scope, monitoring limits and model update policy.

## Cloud application

See [cloud setup](cloud/README.md) for the separately runnable Next.js dashboard
and FastAPI service. The cloud interface uses the preserved Python champion
and SHAP pipeline. Local integration has been verified. No online deployment
URL has been verified.
