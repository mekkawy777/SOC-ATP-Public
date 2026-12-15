# SentinelAI demo

1. Start the dashboard with `./start.sh` or double-click `Start_SentinelAI.command`.
2. Open the held-out GUIDE queue. Explain the difference between a risk score,
   a multiclass prediction and the analyst's final disposition.
3. Select an incident and request the SHAP explanation. Describe the feature
   contributions to the uncalibrated True Positive probability.
4. Save a regular review, then confirm it in feedback history.
5. Open Active learning and select an uncertain development incident.
   Explain why feedback from the held-out demo cannot train a candidate.
6. Save a confirmed development label and train a candidate. Discuss the
   development gate and show the comparison. If the gate rejects it, show the
   recorded reason and keep the existing champion.
7. Present held-out metrics, review workload assumptions and the robustness
   loss under missing categories.
