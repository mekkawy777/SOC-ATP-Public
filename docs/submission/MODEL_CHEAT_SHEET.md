# Model reference

| Model | Role | Development macro F1 |
|---|---|---:|
| Logistic Regression | Tuned comparison, linear coefficients and regularization | 0.526 |
| Random Forest | Champion, nonlinear and class-weighted tree ensemble | 0.547 |
| LightGBM | Boosted tree comparison | 0.504 |

Original baseline test macro F1 was 0.577. Calibrated champion test macro F1
was 0.626. Precision@100 was 72% and Recall@100 was 4.34%. The ranking score
is 100 times calibrated True Positive probability. The business threshold is
9%. SHAP explains the probability before calibration.

Promote a candidate only when gate macro F1 improves and gate True Positive
recall decreases by at most one percentage point. Keep held-out reviews
outside the candidate training pool.
