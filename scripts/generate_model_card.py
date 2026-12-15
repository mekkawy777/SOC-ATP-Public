"""Create a model card from the measured champion evidence."""
import json
from pathlib import Path


def read_artifact(name):
    return json.loads(Path("artifacts", name + ".json").read_text())


def main():
    metrics = read_artifact("metrics")
    external = read_artifact("official_test")
    robustness = read_artifact("robustness")
    champion = metrics["calibrated_test"]
    model = metrics["winner"]
    text = f"""# SentinelAI model card

## Intended use

The {model} prioritizes incident intake for defensive review by SOC analysts.
Use the rank to organize human review. Analyst decisions, investigation status,
and escalations remain separate from the model prediction. The benchmark
provides no evidence that low-priority records can be safely closed.

## Model and evaluation

Training uses historical Microsoft GUIDE incident grades and prediction-time
features. The estimate applies to one organization–incident pair at its first
observed evidence timestamp. A later development window calibrates output
with a sigmoid. A separate window sets a {metrics['threshold']:.0%} probability
threshold under a 20-to-1 illustrative missed-incident versus review cost.

| Evaluation cohort | Incidents | Macro F1 | Precision@100 |
|---|---:|---:|---:|
| Temporal benchmark holdout | {metrics['partitions']['test']['size']:,} | {champion['classification']['macro avg']['f1-score']:.3f} | {champion['ranking']['100']['precision']:.0%} |
| Publisher test sample | {external['scored_snapshots']:,} | {external['classification']['macro avg']['f1-score']:.3f} | {external['ranking']['100']['precision']:.0%} |

The publisher test sample was scored with the frozen model. Its macro F1
and queue precision were lower than on the temporal benchmark holdout.

At the validation-selected threshold the benchmark prioritized
{metrics['test_review_count']:,} incidents and left
{metrics['test_tp_below_threshold']} genuine incidents below the cutoff.
The {metrics['estimated_test_review_hours_saved']:.1f}-hour workload estimate
assumes five minutes per deferred immediate review.

## Robustness and monitoring

Macro F1 fell to {robustness['30_percent_missing']['macro_f1']:.3f} when 30%
of values per categorical field were masked and
{robustness['30_percent_unseen_categories']['macro_f1']:.3f} when they were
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
"""
    destination = Path("docs/model/MODEL_CARD.md")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text)
    print(destination)


if __name__ == "__main__":
    main()
