# CET433 rubric compliance

| Criterion | Marks | Evidence and verification | Status |
|---|---:|---|---|
| Problem and market case | 2 | Phase 1 proposal and deck identify SOC and MSSP customers, review workflow and success measures | VERIFIED |
| Data and preprocessing | 3 | GUIDE v2 metadata, archive hash, EDA, temporal grouping and intake tests. Selected-column diagnostics are documented | VERIFIED |
| Baseline model and metrics | 3 | Benchmark metrics, holdout confusion matrix and per-class scores in the proposal | VERIFIED |
| Final models and improvement | 4 | Three tuned pipelines evaluated by chronological CV. Held-out champion and original baseline metrics recorded separately | VERIFIED |
| Evaluation, explainability and robustness | 3 | Threshold validation, SHAP false-priority and missed-TP cases, category shift tests | VERIFIED |
| Working prototype and demo | 2 | Streamlit scored 200 holdout records. Chrome verified new CSV upload and rendered SHAP | VERIFIED |
| Report and business case | 1.5 | Twelve-page report PDF renders with evidence tables, screenshots and evaluation figures | VERIFIED |
| Oral defense and individual contribution | 1.5 | Notes, timing, defense questions and contribution template. Only the actual team can record its work and answer in the defense | EXTERNALLY BLOCKED |
| Colab and shared GitHub | — | Private GitHub source published. Colab notebook uploaded. Hosted notebook execution is awaiting Terms of Service acceptance | INCOMPLETE |
| Active-learning stretch | — | Equal-budget offline experiment, real candidate retrain, correctly rejected candidate, and controlled promotion plus rollback test | VERIFIED |
| Optional text classifier | — | GUIDE feature schema lacks suitable natural-language descriptions | NOT APPLICABLE |
| Optional LLM summary | — | Offline summary and mocked Ollama response verified. Live Ollama unavailable locally | IMPLEMENTED BUT UNVERIFIED |

Statuses reflect available evidence and do not predict marks.

## Native deployment verification

- Setup reused the existing Python 3.12 environment and passed dependency checks.
- Launch and stop passed from an extracted folder with spaces in its path.
- On restart, the SQLite database and champion file hashes were unchanged.
- The extracted release scored 200 incidents, rendered SHAP and passed all seven tests.
- Docker configuration is retained for future use. Docker execution was not verified.

The editable Word and PowerPoint files rendered successfully in LibreOffice.
Both slide decks were visually reviewed. In the relocated native release,
automated Streamlit form interaction wrote a regular review and a development
review, trained a candidate, and re-opened both reviews and the candidate
after stopping and restarting the native service.

The integrated and five staged notebooks passed local Python 3.12 execution
against the frozen release artifacts. The validation executed all 19 code
cells in artifact-reuse mode. Hosted Colab execution and a GitHub remote
remain unverified. The notebook check did not train models again.

Model Analytics now displays the confusion matrix, Precision@K, Recall@K,
one-vs-rest precision–recall curves and True Positive reliability plots.
The held-out chart data and summary metrics are preserved in
`artifacts/precision_recall.csv`, `artifacts/reliability.csv` and
`artifacts/curve_metrics.json`. The existing benchmark did not record
training wall time.

The frozen partition audit verified that 56,662 distinct incident keys were
assigned exactly once across six cohorts. All cohort boundaries and all three
training-fold boundaries were strictly chronological. The prepared unlabeled
pool contained no grade column. The saved champion's fitted features excluded
identifiers, the outcome label and the raw timestamp. See
`artifacts/partition_audit.json`.

Chrome verification also passed with non-loopback browser requests blocked.
The native dashboard loaded, scored an uploaded CSV and computed its SHAP
explanation without attempting an external browser request.

Release-candidate recovery was verified in a freshly extracted project.
A development review produced a candidate with parent and artifact
checksums. A new dashboard session enumerated the saved candidate and
the original champion remained active.
