# Native macOS deployment

Native macOS deployment uses Python 3.12, the project-local virtual environment
and Streamlit. Run `./setup.sh` once in the project directory to install and
check dependencies. If the existing Python 3.12 environment is present, setup
reuses it. Initial package installation may need internet access.

Run `./start.sh` or double-click `Start_SentinelAI.command` to start the server
and open the default browser. Run `./stop.sh` to stop that project instance.
The default bind is localhost on port 8501. If it is occupied, use
`SENTINELAI_PORT=8513 ./start.sh`. Set `SENTINELAI_NO_BROWSER=1` for automated
checks. Startup verifies the dependencies, active model, demo input and
explanation reference before opening the browser. It does not install packages
or retrain models.

The project root is resolved from the launcher path. After relocating the
project, run setup to create a local virtual environment. Keep `models/`,
`artifacts/` and `data/processed/` together with the project. Feedback stays
in `artifacts/reviews.sqlite` and `artifacts/pool_reviews.sqlite`. Model
versions and the active model pointer remain in `models/`. Back up those
paths if moving an existing installation, and keep `.runtime/` local to
each copy. The portable release starts with empty review histories.

The core uses local inference, SHAP and SQLite and does not require an internet
connection after setup. Optional Ollama summaries require a running local
Ollama instance. Docker files are retained for future deployment. Docker
container execution was not verified.

Start and stop operations are serialized per project. Starting twice reuses
the existing healthy server. A stale process record does not authorize
termination of an unrelated application.
