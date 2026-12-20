# SOC-ATP

**AI SOC Alert Triage and Prioritization** helps SOC
analysts rank incoming incidents, inspect model explanations and review
uncertain examples for active learning.

## Start on Windows or macOS

On Windows 10/11 x64, install Python 3.12 and Node.js 22, extract the full
release and double-click `Application\Start_SOC-ATP.bat`. Use
`Stop_SOC-ATP.bat`, `Status_SOC-ATP.bat`, and `Copy_Admin_Token.bat`
for local administration. On macOS, open the Application folder and follow
the steps below.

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

## Upload incident CSVs

The main dashboard accepts up to 20,000 incidents and 5 MiB in one CSV.
Select **Alert triage → Upload CSV**. The dashboard sends batches of up to
500 incidents and 1 MiB to the API, shows progress and combines completed
results into one risk-ranked queue. Pagination, filters and export apply to
that combined queue. A failed batch leaves the previous queue available.
The Streamlit backup has its own 10,000-row limit.

## Model and evidence

The app loads the original calibrated Random Forest champion. Microsoft
GUIDE v2 is available from [the publisher](https://www.kaggle.com/datasets/microsoft/microsoft-security-incident-prediction).
The project includes the model and measured results needed for an offline
demonstration after setup. See [architecture](docs/architecture/workflows.md),
[deployment](docs/deployment/macOS.md) and the [model card](docs/model/MODEL_CARD.md).

## Documentation and reproducibility

The editable materials and rubric audit are under `docs/submission/`.
The [Colab notebook](https://colab.research.google.com/drive/1O0ZHZtPnovqPBPlbjvTTr6G4xvXBt4Mv)
completed all seven code cells on a free hosted CPU runtime in saved-artifact mode.

The [private source repository](https://github.com/mekkawy777/SOC-ATP)
contains the application code and project skills.

The browser dashboard includes a keyboard command palette (Cmd/Ctrl+K), light and dark themes, and session-based risk and classification charts. See the [browser review](docs/qa/cinematic/review.md) and the [verified Colab run](docs/submission/COLAB_RUN.md).

Docker is an optional future deployment method. Docker was not verified for this release.

## Release and benchmark

The calibrated Random Forest achieved macro F1 **0.626** on the temporal
holdout, compared with **0.577** for the Logistic Regression baseline.
Precision@100 was **72%**. These are historical evaluation results.

[Final release download](https://github.com/mekkawy777/SOC-ATP/releases/download/v1.0.0/SOC-ATP_Final_Submission.zip)

![SOC-ATP Overview](docs/qa/release-overview.jpg)
