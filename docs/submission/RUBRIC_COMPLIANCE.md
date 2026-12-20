# Final academic acceptance matrix

This audit paraphrases the project requirements. The original course material is preserved privately. Marks are criterion weights, not claimed grades.

| Phase / weight | Requirement | Evidence | Status |
|---|---|---|---|
| 1 / 2 | Customer, problem, market rationale, initial metric, cost and workflow | Proposal and report pp. 1–2; original metrics retrospective; separate frozen new PROTOCOL.md; cited SOC workflow studies | Verified materials |
| 1 / 3 | Source and permitted use, exploratory analysis, missingness, feature transformation, splits, imbalance | Dataset record, 7-cell EDA, hash and split audit, CDLA text, independently reproduced cohort preparation | Verified |
| 1 / 3 | Logistic baseline, confusion matrix, per-class metrics and rationale | Report p. 5; Phase 1 baseline notebook; actual original measured artifacts | Verified |
| 2 / 4 | Compare at least three tuned algorithms and gain | Three expanding folds, 28 profiles, 12 feature ablations, 16,840 fresh independent cases; 9,944-case joint comparison; unchanged champion justified | Verified |
| 2 / 3 | Business threshold, error explanation and robustness | Original and independent cost ratios 5/20/50/100/500, priority matrix, false positive and false negative SHAP, calibration, drift by day/support, 0–50% corruption, latency and RSS | Verified |
| 2 / 2 | Complete local application and unseen CSV demo | Real native API, 20,000 record upload, all rows combined and exported, 200-row inference parity, SHAP, offline browser and protected analyst workflow | Verified locally; Windows release CI linked in repository |
| 2 / 1.5 | Report, deployment, limitations, ethics and business case | 14-page report, model card, data record, release instructions, report and presentation source outputs | Verified |
| 2 / 1.5 | Genuine individual contribution and oral defense | Empty contribution record and two 10-minute decks with timed notes | Human completion pending |
| Stretch | Analyst feedback triggers training and evaluation | Actual protected feedback, isolated worker, six candidates, three accepted and rolled back, three rejected; 12 independent paired acquisition runs | Verified |
| Phase checklist | One-page proposal, EDA and baseline notebook, two talks, final report, GitHub and Colab | Proposal (1 page), six executed notebooks, Phase 1 and Phase 2 eight-slide decks, 600 seconds each, 14-page report, v1.1.0 release | Materials verified; oral delivery and team-owned contribution records remain pending |

No claimed new hosted execution without runtime evidence. Local notebook execution and raw-data training reproduction are recorded separately. The original hosted seven-cell saved-artifact experiment is documented in COLAB_RUN.md. The primary release uses native local deployment. Docker was not verified. The optional assistant is explainability-based decision support; no automatic response or threat closure is performed.

## Specific comparison safeguards

- Original course PDF read privately, including the phase checklist and alert-triage project requirements.
- Both development projects backed up. Original Codex historical artifacts and champion digest preserved.
- Antigravity model executed in the matching Python dependency environment. Its historical F1 reproduced. A new unused cohort excluded prior keys from both implementations before comparison.
- SuspicionLevel excluded from deployed schema pending provenance. The saved Antigravity comparator and masked diagnostic are released as research only. The existing intake contract, SHAP, worker, registry and demo files remain compatible.

The public source repository and release CI provide the final distribution and platform evidence after publication. 


## Post-publication acceptance

- Windows packaged verification completed successfully, including checksum, first startup, duplicate startup, actual model scoring of 100 held-out GUIDE incidents, 33 regression tests and shutdown. [Release CI](https://github.com/mekkawy777/SOC-ATP-Public/actions/runs/50685875265).
- The main v1.1.0 Colab notebook completed all 21 cells on a standard hosted CPU runtime and the executed copy was saved in Google Drive.
- Anonymous repository and ZIP access, ZIP integrity and SHA-256 matched the Desktop archive. [Release](https://github.com/mekkawy777/SOC-ATP-Public/releases/tag/v1.1.0).
- Remaining human-owned tasks are genuine individual contributions and oral defense. Research-model deployment awaits validated prediction-time inputs and a compatible review pool.
