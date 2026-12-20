# SOC-ATP

**AI SOC Alert Triage and Prioritization** is a local security analyst workspace for calibrated classification, ranked review, SHAP explanations and protected analyst feedback.

**[Download SOC-ATP v1.1.0 for Windows and macOS](https://github.com/mekkawy777/SOC-ATP-Public/releases/download/v1.1.0/SOC-ATP_Final_Submission.zip)** · [Release](https://github.com/mekkawy777/SOC-ATP-Public/releases/tag/v1.1.0) · [v1.0.0 rollback release](https://github.com/mekkawy777/SOC-ATP-Public/releases/tag/v1.0.0).

Extract the complete archive. It includes the application, prepared datasets, trained models, executed notebooks, technical report, proposal, presentation decks and licenses. Automatic GitHub source archives do not include trained model artifacts.

## Native startup

Open **SOC-ATP → Application**. Install Python 3.12 and Node.js 22 first. The initial setup needs internet access for dependencies. Subsequent operation is offline.

| System | Start | Stop |
|---|---|---|
| macOS | Double-click `Start_SOC-ATP.command` or run `./Start_SOC-ATP.command` | `Stop_SOC-ATP.command` |
| Windows 10/11 x64 | Double-click `Start_SOC-ATP.bat` | `Stop_SOC-ATP.bat` |

The launcher opens [the dashboard](http://127.0.0.1:3000/). Use the Streamlit backup launcher for port 8501, if desired. Refer to the [native deployment guide](docs/deployment/macOS.md). Docker is optional and was not verified.

## Run the demonstration

1. Choose **Run sample intake**, or upload `Demo_Data/GUIDE_100.csv` in Alert triage. Larger files up to 20,000 rows and 5 MiB are included. A single upload sends at most 500 incidents and 1 MiB per API request, then combines and ranks all results.
2. Search, sort and filter the queue. Click an incident and generate a signed SHAP explanation.
3. Export the current result. Historical labels are separate in `Demo_Data/Reference/`. Keep evaluation records out of Active Learning.
4. Open Model performance to inspect the original benchmark, independent study, common implementation comparison, cost sensitivity, drift, SHAP and learning.
5. Use Active learning with the local administrator token to review development-only incidents. Access the token under `Application/.runtime/analyst-token.txt` or use `Copy_Admin_Token.bat` on Windows. Keep it private. Confirm promotion only after inspecting the gate and registry.

| Dashboard | Joint model comparison |
|---|---|
| [![Overview](docs/qa/cinematic/overview-1440-dark.png)](docs/qa/cinematic/overview-1440-dark.png) | [![Independent research](docs/qa/study/3-1440-dark.png)](docs/qa/study/3-1440-dark.png) |

## Verified results

| Evaluation cohort | Model | Macro F1 | Precision@100 |
|---|---|---:|---:|
| Original temporal (8,500) | Logistic baseline | 0.5771 | 62% |
| Original temporal (8,500) | Deployed Random Forest | 0.6256 | 72% |
| Independent (16,840) | Deployed Random Forest | 0.6354 | 74% |
| Independent (16,840) | Validation-selected enriched forest | 0.7284 | 100% |
| Common comparison (9,944) | Deployed Random Forest | 0.6289 | 58% |
| Common comparison (9,944) | Enriched Codex forest | 0.7190 | 100% |
| Common comparison (9,944) | Recovered Antigravity forest | 0.6848 | 100% |
| Common comparison (9,944) | Antigravity, SuspicionLevel masked | 0.6828 | 100% |

The original 9% cutoff surfaced 1,568 of 1,660 genuine incidents on the original benchmark (94.46% operational recall). The 20:1 scenario defers 2,687 immediate reviews (223.9 assumed hours). A lower grade-level TP recall and a high operational recall are distinct outcomes.

The release retains the approved seven-field model because the enriched pipelines require additional verified input and a compatible development review pool. SuspicionLevel assignment time is undocumented. The comparison and cross-implementation audit are in [Implementation merge](docs/research/IMPLEMENTATION_MERGE.md), [dataset record](docs/model/DATASET_RECORD.md) and [model card](docs/model/MODEL_CARD.md).

## Reproduce the research

[Main Colab notebook](https://colab.research.google.com/github/mekkawy777/SOC-ATP-Public/blob/v1.1.0/notebooks/SOC-ATP.ipynb) · [Executed notebook source](notebooks/SOC-ATP.ipynb) · [Colab run record](docs/submission/COLAB_RUN.md).

Six notebooks were executed locally. Use `python scripts/run_all.py --models` with the research requirements to verify saved results and predict from the frozen artifacts. For an actual independent training reproduction, use `python scripts/run_all.py --reproduce ../new-run`. The latter creates an isolated directory, including an option to rebuild study data from the Microsoft GUIDE v2 archive. The complete raw-data reproduction matched all 30 reported model measures and all paired acquisition trajectories.

Microsoft GUIDE derivatives are packaged with [CDLA-Permissive-2.0](https://cdla.dev/permissive-2-0/). The academic acceptance matrix is in [RUBRIC_COMPLIANCE.md](docs/submission/RUBRIC_COMPLIANCE.md).

## Verify the ZIP

Compare its SHA-256 to the release asset digest shown on the [release page](https://github.com/mekkawy777/SOC-ATP-Public/releases/tag/v1.1.0). The archive also includes SHA256SUMS.txt for its individual files.

macOS: `shasum -a 256 SOC-ATP_Final_Submission.zip`

Windows PowerShell: `Get-FileHash .\SOC-ATP_Final_Submission.zip -Algorithm SHA256`

