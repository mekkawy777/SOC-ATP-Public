# SentinelAI oral defense

1. **Who is the customer?** An enterprise SOC or managed security service provider with constrained analyst review capacity.
2. **Where does the prototype fit?** It ranks incident intake records immediately before analyst triage.
3. **What does a True Positive represent?** A historical grade indicating a genuine security incident.
4. **What is a Benign Positive?** A valid detection of activity that was ultimately judged benign.
5. **What is a False Positive?** An incorrect detection under the historical triage rubric.
6. **What is an evidence row?** One entity or observation associated with an alert and incident.
7. **What is the prediction unit?** One intake snapshot for each organization–incident pair.
8. **Why use a composite key?** The organization scopes the incident identifier and prevents unrelated records from merging.
9. **Why select whole groups?** Sampling independent evidence rows would fragment incident histories and alter intake counts.
10. **What dataset was used?** Microsoft GUIDE version 2, released under CDLA-Permissive-2.0.
11. **How large was the sample?** The run read 739,077 selected evidence rows and derived 56,662 incident snapshots.
12. **Why keep the publisher test set separate?** It remains available as an external validation partition. The reported holdout is later in time within the publisher training member.
13. **What is the observation cutoff?** The earliest recorded valid evidence timestamp for each incident.
14. **Which data does intake use?** Category, entity type, evidence role, intake counts, UTC hour and UTC weekday.
15. **Which fields would create leakage?** Incident grades, post-investigation action fields, later evidence and analyst verdicts.
16. **How does temporal splitting handle ties?** All incidents with the same boundary timestamp move together into the later partition.
17. **Where is encoding fitted?** Inside each model pipeline using the applicable training fold.
18. **How are unfamiliar categories treated?** One-hot encoding has unknown handling. Stress tests measure the resulting impact on model quality.
19. **Why use Logistic Regression initially?** It supplies a simple regularized multiclass baseline with fast fitting and interpretable coefficients.
20. **Why add Random Forest?** Multiple trees can learn nonlinear interactions between categorical values, counts and time fields.
21. **Why evaluate LightGBM?** Boosted trees provide another way to model nonlinear interactions and can produce class probabilities.
22. **How did you address class imbalance?** Class weighting during fitting and macro F1 for the main model-selection metric.
23. **What does macro F1 measure?** The arithmetic mean of class F1 values with equal weight for each grade.
24. **What is the difference between precision and recall?** Precision divides correct positive predictions by predicted positives. Recall divides them by actual positives.
25. **How do you read a confusion matrix?** Rows are actual labels and columns are model predictions in the recorded class order.
26. **Which algorithm won model selection?** Random Forest with cross-validation macro F1 of about 0.547.
27. **Did it improve over the original baseline?** Calibrated holdout macro F1 was 0.626, compared with baseline 0.577.
28. **What is probability calibration?** It maps model output to a probability estimated from a separate labeled development window.
29. **How is ranking calculated?** Descending calibrated True Positive probability, with timestamp and identifiers resolving ties.
30. **How good was the top 100?** Precision@100 was 72% and Recall@100 was 4.34%.
31. **Why can those two numbers differ so much?** A small queue may contain many genuine cases while covering a small share of all positives.
32. **How was the review threshold chosen?** It minimized validation cost using one unit per review and 20 per missed True Positive.
33. **What was the threshold?** A True Positive probability of 9%.
34. **What does the hours estimate represent?** Deferred immediate reviews multiplied by an assumed five minutes each. It is a scenario estimate.
35. **Which model output does SHAP explain?** The uncalibrated True Positive probability for the selected model.
36. **What is the explanation reference?** A fixed sample of 32 core training incidents.
37. **Do SHAP values prove causality?** They attribute changes in this model output relative to its reference sample. Causal claims require a separate design.
38. **How did you test robustness?** Replace or mask 30% of values independently in each categorical field and rescore the same holdout.
39. **What changed under missingness?** Macro F1 went from 0.626 to 0.508, and True Positive recall also fell sharply.
40. **How is uncertainty measured?** Entropy of the predicted class distribution. More evenly distributed probabilities imply higher entropy.
41. **Where do candidate labels come from?** Approved analyst reviews joined to canonical development-pool features.
42. **How is demo feedback kept separate?** The app writes regular and development feedback to different SQLite files. Candidate training reads only the development database.
43. **What did the label-budget experiment show?** Entropy led slightly at 100 labels and random led slightly at 400. The advantage was inconsistent across tested budgets.
44. **What happened in the retraining verification?** A candidate trained using 15 simulated GUIDE reviews. Its independent gate scores were lower, so the champion remained active.
45. **What is the promotion rule?** Development macro F1 must improve and True Positive recall may fall by at most one percentage point.
46. **How is rollback performed?** The registry restores the previous model pointer without deleting either artifact.
47. **Why SQLite?** It provides transactional local review storage without a separate database service.
48. **What is the security boundary?** The app performs defensive scoring and local review. Users upload CSV records and model artifacts come only from trusted local training.
49. **Why is analyst oversight necessary?** Triage errors can delay real investigations and the dataset may differ from a deployment environment.
50. **What would you validate before deployment?** External incident cohorts, calibration under drift, reviewer access controls and operational workload costs.
