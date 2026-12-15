# SOC-ATP

**AI SOC Alert Triage and Prioritization** is CET433 Project 5. It helps SOC
analysts rank incoming incidents, inspect model explanations and review
uncertain examples for active learning.

## Start on macOS

1. Use Python 3.12 and Node.js 22 or newer.
2. Double-click `Start_SOC-ATP.command`. The first launch installs dependencies
   and builds the frontend. Subsequent launches use the installed packages.
3. Open the default browser at http://127.0.0.1:3000.
4. Double-click `Stop_SOC-ATP.command` to stop the primary app.

The primary app uses Next.js and FastAPI. Both bind to localhost. The launcher
also starts the protected training worker. The Streamlit backup is
`Start_SOC-ATP_Streamlit.command`, and `./stop.sh` stops that backup.
The local administrator credential is stored in the private
`.runtime/analyst-token.txt` file. Keep it off shared documents and archives.

## Model and evidence

The app loads the original calibrated Random Forest champion. Microsoft
GUIDE v2 is available from [the publisher](https://www.kaggle.com/datasets/microsoft/microsoft-security-incident-prediction).
The project includes the model and measured results needed for an offline
demonstration after setup. See [architecture](docs/architecture/workflows.md),
[deployment](docs/deployment/macOS.md) and the [model card](docs/model/MODEL_CARD.md).

## Academic resources

The editable materials and rubric audit are under `docs/submission/`.
The [Colab notebook](https://colab.research.google.com/drive/1O0ZHZtPnovqPBPlbjvTTr6G4xvXBt4Mv)
completed all seven code cells on a free hosted CPU runtime in saved-artifact mode.

The [private source repository](https://github.com/mekkawy777/SOC-ATP)
contains the application code and project skills.

The browser dashboard includes a keyboard command palette (Cmd/Ctrl+K), light and dark themes, and session-based risk and classification charts. See the [browser review](docs/qa/cinematic/review.md) and the [verified Colab run](docs/submission/COLAB_RUN.md).

Docker is an optional future deployment method. Docker was not verified for this release.
