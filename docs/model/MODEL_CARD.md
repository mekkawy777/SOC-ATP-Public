# SentinelAI model card

## Intended use

The Random Forest prioritizes incident intake for defensive review by SOC analysts.
Use the rank to organize human review. Analyst decisions, investigation status,
and escalations remain separate from the model prediction. The benchmark
provides no evidence that low-priority records can be safely closed.

## Model and evaluation

Training uses historical Microsoft GUIDE incident grades and prediction-time
features. The estimate applies to one organization–incident pair at its first
observed evidence timestamp. A later development window calibrates output
with a sigmoid. A separate window sets a 9% probability
threshold under a 20-to-1 illustrative missed-incident versus review cost.

| Evaluation cohort | Incidents | Macro F1 | Precision@100 |
|---|---:|---:|---:|
| Temporal benchmark holdout | 8,500 | 0.626 | 72% |
| Publisher test sample | 24,259 | 0.585 | 61% |

The publisher test sample was scored with the frozen model. Its macro F1
and queue precision were lower than on the temporal benchmark holdout.

At the validation-selected threshold the benchmark prioritized
5,813 incidents and left
92 genuine incidents below the cutoff.
The 223.9-hour workload estimate
assumes five minutes per deferred immediate review.

## Robustness and monitoring

Macro F1 fell to 0.508 when 30%
of values per categorical field were masked and
0.512 when they were
replaced with an unseen category. Track category missingness and novelty,
analyst labels, calibration, and recall after deployment. The benchmark
does not establish equal performance by organization or detector source.

Kernel SHAP explains the True Positive probability before calibration.
The explanation describes model behavior relative to 32 core training
snapshots. Interpret attributions together with source evidence.

## Updates

Only approved development-pool labels can augment candidate training.
Promotion requires a macro F1 gain on an independent gate and limits
True Positive recall regression to one percentage point. Each eligible
update needs manual promotion. Existing model artifacts remain available
for rollback. The held-out benchmark is reserved for evaluation.
