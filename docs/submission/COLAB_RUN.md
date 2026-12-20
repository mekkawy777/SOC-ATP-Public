# Notebook execution and reproduction

The v1.1.0 integrated notebook contains 21 executed code cells. The dedicated exploration, baseline, training, evaluation and learning notebooks contain 7, 3, 5, 8 and 3 code cells respectively. All six completed in clean local Python 3.12 kernels with saved tables and figures. The integrated default mode reads pinned, saved probability and evaluation artifacts. It checks independent rankings, calibration, operational policies, joint comparison and paired learning statistics. Its preprocessing demonstration fits only a fitting-window transform.

[Open SOC-ATP in Colab](https://colab.research.google.com/github/mekkawy777/SOC-ATP-Public/blob/v1.1.0/notebooks/SOC-ATP.ipynb). A free CPU runtime can obtain the public v1.1.0 submission or use a manual upload. Select Runtime → Run all for saved-artifact evaluation. No personal Drive or compute purchase is needed.

The existing original hosted Colab notebook ran seven saved-artifact cells on 15 December 2026 using a Google Compute Engine CPU runtime (Python 3.13.18). The current 21-cell notebook has locally executed outputs. Hosted execution of the revised notebook requires an actual Colab runtime. Its training-reproduction mode is opt-in and requires Python 3.12. The default mode never fits a classifier.

## Training reproduction

On macOS or Windows, use the Python 3.12 environment and install requirements-research.txt. Run from Application:

```sh
python scripts/run_all.py --models
python scripts/run_all.py --reproduce ../reproduction-run
```

The first verifies saved probabilities and re-scores the frozen model artifacts. The second refits the independent candidates, performs development-only paired learning and an isolated candidate verification in a newly created directory. For exact GUIDE data preparation also supply `--archive /path/to/guide.zip`. Use the v2 archive identified in the dataset record.

Actual local recursive preparation from the raw archive reproduced the same five parquet files byte-for-byte. The new training reran 28 CV profiles, feature ablations, all fixed models, policy selection and 12 paired learning trajectories. All 30 reported comparison metrics matched. Largest probability delta 2.78e-16, maximum threshold delta 5.55e-17, all six risk orders and 30 policy matrices identical. Evidence is in docs/qa/reproduction.json. No production retraining was necessary.

The cross-implementation experiment uses a separately frozen protocol and the original Antigravity model in its matching environment. See docs/research/IMPLEMENTATION_MERGE.md. 


## Post-publication hosted verification

The public v1.1.0 notebook completed every code cell in order, with counters 1–21, on a standard CPU Google Compute Engine backend using Python 3.13.18 and 12.67 GB RAM. All 18 pinned input hashes passed. The common model comparison output matched the local scores. The executed notebook was saved as a new Drive copy with the original notebook preserved. Colab reported all changes saved. The runtime was disconnected after verification. No premium accelerator or compute purchase was used. This run evaluates saved artifacts; actual training reproduction is recorded separately on the local machine.

See the [release verification note](https://github.com/mekkawy777/SOC-ATP-Public/releases/tag/v1.1.0).
