# SOC-ATP on Google Colab

[Open the executed SOC-ATP notebook](https://colab.research.google.com/drive/1O0ZHZtPnovqPBPlbjvTTr6G4xvXBt4Mv).
Access follows its Google Drive permissions.

## Verified hosted evaluation

On December 15, 2026, Colab connected to a free Google Compute Engine CPU backend with Python 3.13.18. Run all completed seven code cells in order with execution counters [1] through [7]. The setup cell reported `SOC-ATP saved-artifact evaluation | Python 3.13.18` and Drive confirmed all changes were saved with outputs.

To repeat this mode, upload the included `SOC-ATP_Colab_Demo.zip` in the Colab Files pane and select **Runtime → Run all**. The setup cell detects the demo archive, extracts it into the session and enables `SENTINELAI_NOTEBOOK_REUSE=1`. The resulting tables and figures read the saved benchmark, publisher test, error analysis, robustness and active-learning measurements. Session uploads expire when the runtime resets.

## Training reproduction

For a separate training reproduction, use Python 3.12 and the full portable project. Put the official GUIDE ZIP at `data/raw/guide.zip` inside the extracted project, set `SENTINELAI_PROJECT_DIR` to that directory, set `SENTINELAI_NOTEBOOK_REUSE=0` and optionally set `SENTINELAI_NOTEBOOK_INSTALL=1`. The verified Colab run used saved artifacts. Training reproduction remains a separate execution mode.
