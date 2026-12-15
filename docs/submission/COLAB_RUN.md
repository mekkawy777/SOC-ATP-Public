# Reproduce the notebook in Google Colab

[Open the uploaded SentinelAI notebook](https://colab.research.google.com/drive/1O0ZHZtPnovqPBPlbjvTTr6G4xvXBt4Mv).
Access follows the Google Drive permissions on the uploaded file. Colab
currently displays a terms-of-service prompt before opening the editor.

Use a Python 3.12 runtime. To verify the released measurements without
retraining, open the file pane and upload `SentinelAI_Portable_Project.zip`
to the runtime's session storage. Insert a setup cell before the existing
code cells and execute:

```python
import os
from pathlib import Path
from zipfile import ZipFile

release = Path("/content/SentinelAI_Portable_Project.zip")
with ZipFile(release) as archive:
    archive.extractall("/content")

os.environ["SENTINELAI_PROJECT_DIR"] = "/content/SentinelAI"
os.environ["SENTINELAI_NOTEBOOK_REUSE"] = "1"
```

Then run the notebook in order. This path reads the preserved EDA, baseline,
three-model comparison, publisher test, SHAP error analysis, robustness and
active-learning outputs. If the runtime lacks pandas or Plotly, enable
`SENTINELAI_NOTEBOOK_INSTALL=1` before continuing. The nine-megabyte project
bundle does not include the original GUIDE archive or local review history.

For a full reproduction, place the official GUIDE archive at
`/content/SentinelAI/data/raw/guide.zip` and use
`SENTINELAI_NOTEBOOK_REUSE=0` and `SENTINELAI_NOTEBOOK_INSTALL=1`. The
notebook then invokes the benchmark under the selected kernel.

The six notebooks passed local execution against the frozen artifacts.
Hosted execution requires the Colab editor and runtime to become available.
