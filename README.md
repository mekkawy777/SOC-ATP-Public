# SOC-ATP

**AI SOC Alert Triage and Prioritization** ranks security incidents for human review. A calibrated Random Forest estimates risk, and SHAP shows which features contributed to each prediction. The dashboard and API run on your computer.

**[Download SOC-ATP v1.0.0 for Windows and macOS (ZIP, 9.2 MiB)](https://github.com/mekkawy777/SOC-ATP-Public/releases/download/v1.0.0/SOC-ATP_Final_Submission.zip)** · [Release notes](https://github.com/mekkawy777/SOC-ATP-Public/releases/tag/v1.0.0) · [Verify the download](#verify-the-download)

Choose **SOC-ATP_Final_Submission.zip** for the working application. It contains the trained model, prepared data, launchers, report, slide decks and executed notebook. GitHub’s automatic source archives omit the trained model and data.

## Start on Windows or macOS

Extract the entire ZIP, then open **SOC-ATP → Application**. Keep the folders together. The first launch needs internet access to install dependencies and build the dashboard. You can use the local app offline after setup.

| Platform | Install first | Double-click to start | Double-click to stop |
| --- | --- | --- | --- |
| Windows 10 or 11, x64 | Python 3.12 (64-bit) and Node.js **22.x** | `Start_SOC-ATP.bat` | `Stop_SOC-ATP.bat` |
| macOS | Python 3.12 and Node.js 22 | `Start_SOC-ATP.command` | `Stop_SOC-ATP.command` |

The launcher opens [the dashboard](http://127.0.0.1:3000/) in your default browser. On Windows, `Status_SOC-ATP.bat` checks whether it is running. On macOS, you can also run `./Start_SOC-ATP.command` from Terminal in the Application folder.

## Try a sample

1. Select **Run sample intake** for a quick tour. To score 100 held-out incidents, select **Alert triage → Upload CSV** and open `SOC-ATP/Demo_Data/GUIDE_100.csv`.
2. Select an incident in the ranked queue and choose **Generate SHAP explanation**. The priority score helps order human review. A low score alone does not justify closing an incident.
3. Use **Export** to save the results. Compare them with the separate labels under `Demo_Data/Reference/`. Keep these evaluation incidents out of the training pool.

The ZIP also includes 1,000- and 5,000-incident samples. The main dashboard accepts one CSV of up to **20,000 incidents and 5 MiB**. It sends at most 500 incidents and 1 MiB per local API request, then combines every result into one ranked queue. Filters, pagination and export use the combined queue. [See the 20,000-row test](docs/qa/bulk-intake.md).

| Overview after sample intake | Ranked queue and SHAP explanation |
| --- | --- |
| [![Dark dashboard with risk distribution for three sample incidents](docs/qa/cinematic/overview-1440-dark.png)](docs/qa/cinematic/overview-1440-dark.png) | [![Light dashboard showing ranked demo incidents and feature contributions for DEMO-01](docs/qa/cinematic/alert-triage-1440-light.png)](docs/qa/cinematic/alert-triage-1440-light.png) |

## Measured performance

These results come from historical Microsoft GUIDE v2 data. The Logistic Regression baseline scored 0.577 macro F1 on the temporal holdout.

| Frozen Random Forest evaluation | Incidents | Macro F1 | Precision@100 |
| --- | ---: | ---: | ---: |
| Temporal holdout | 8,500 | 0.626 | 72% |
| Publisher test sample | 24,259 | 0.585 | 61% |

Read the [model card](docs/model/MODEL_CARD.md) for the decision threshold and limitations. The [notebook source](notebooks/SOC-ATP.ipynb) is available here. The ZIP contains the executed copy with all seven code cells and their outputs in `Research/SOC-ATP.ipynb`. The [Colab run record](docs/submission/COLAB_RUN.md) distinguishes saved-artifact evaluation from full training. The ZIP includes the [Microsoft GUIDE](https://www.kaggle.com/datasets/microsoft/microsoft-security-incident-prediction) derivatives and their [CDLA-Permissive-2.0 license](https://cdla.dev/permissive-2-0/).

## Local operation

- The Next.js dashboard, FastAPI service and protected training worker run locally. Administrator access is only needed for protected analyst actions. Keep `Application/.runtime/analyst-token.txt` and local review databases private. Windows users can use `Copy_Admin_Token.bat` after startup.
- The Streamlit fallback uses `Start_SOC-ATP_Streamlit.bat` on Windows or `Start_SOC-ATP_Streamlit.command` on macOS. Its upload limit is 10,000 rows. Docker is optional and was not verified for this release.
- See the [architecture](docs/architecture/workflows.md), [macOS guide](docs/deployment/macOS.md), [browser checks](docs/qa/cinematic/review.md) and [academic documentation](docs/submission/). Historical references in the original submission refer to the private development archive. Use the public download above for this release.

## Verify the download

Compare the SHA-256 of `SOC-ATP_Final_Submission.zip` with the value below.

```text
26febc60b39437692c9f1c8407bad617479c9b02e81c096cfd67b40c269ca2e4
```

**Windows PowerShell**

```powershell
Get-FileHash .\SOC-ATP_Final_Submission.zip -Algorithm SHA256
```

**macOS Terminal**

```sh
shasum -a 256 SOC-ATP_Final_Submission.zip
```
