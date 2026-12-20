"""Train with approved labels from a development-only incident pool."""
import numpy as np
import pandas as pd
from scipy.special import xlogy
from sklearn.base import clone
from sklearn.metrics import f1_score, recall_score

from .data import CLASSES, FEATURES, KEY, LABEL

TP = "TruePositive"


def entropy(probabilities):
    return -xlogy(probabilities, probabilities).sum(axis=1)


def development_partitions(train):
    """Keep the final test and operational validation outside all feedback work."""
    first = train.Timestamp.quantile(0.65, interpolation="higher")
    second = train.Timestamp.quantile(0.85, interpolation="higher")
    base = train.loc[train.Timestamp < first].reset_index(drop=True)
    pool = train.loc[train.Timestamp.between(first, second, inclusive="left")].reset_index(drop=True)
    validation = train.loc[train.Timestamp >= second].reset_index(drop=True)
    if min(len(base), len(pool), len(validation)) == 0:
        raise ValueError("The development partitions need distinct timestamps.")
    return base, pool, validation


def metrics(model, validation):
    predictions = model.predict(validation[FEATURES])
    return {
        "macro_f1": f1_score(validation[LABEL], predictions, labels=CLASSES,
                             average="macro", zero_division=0),
        "tp_recall": recall_score(validation[LABEL].eq(TP), predictions == TP, zero_division=0),
    }


def experiment(template, base, pool, validation, seeds=(42, 43, 44)):
    rows = []
    step = min(100, len(pool) // 4)
    if not step:
        raise ValueError("Development pool is too small for a four-round experiment.")
    initial = clone(template).fit(base[FEATURES], base[LABEL])
    for seed in seeds:
        for strategy in ("entropy", "random"):
            generator = np.random.default_rng(seed)
            available = pool.copy()
            learned = base.copy()
            model = initial
            rows.append(dict(seed=seed, strategy=strategy, labels=0, **metrics(model, validation)))
            for round_number in range(1, 5):
                if strategy == "entropy":
                    scores = entropy(model.predict_proba(available[FEATURES]))
                    positions = np.argsort(-scores, kind="stable")[:step]
                else:
                    positions = generator.choice(len(available), step, replace=False)
                chosen = available.iloc[positions]
                learned = pd.concat([learned, chosen], ignore_index=True)
                available = available.drop(chosen.index)
                model = clone(template).fit(learned[FEATURES], learned[LABEL])
                rows.append(dict(seed=seed, strategy=strategy, labels=step * round_number,
                                 **metrics(model, validation)))
    return rows


def approved_examples(pool, reviews):
    """Use fixed pool features and the latest completed analyst review per key."""
    labels = {}
    for review in reviews:
        key = (str(review["organization"]), str(review["incident"]))
        labels.setdefault(key, review)
    approved = [
        (*key, review["label"])
        for key, review in labels.items()
        if review["label"] in CLASSES and review["status"] in {"Reviewed", "Escalated"}
    ]
    decisions = pd.DataFrame(approved, columns=[*KEY, LABEL])
    unlabeled = pool.drop(columns=LABEL, errors="ignore").copy()
    unlabeled[KEY] = unlabeled[KEY].astype(str)
    return unlabeled.merge(decisions, on=KEY, how="inner", validate="one_to_one")


def train_candidate(template, current, base, pool, gate, calibration, policy, reviews):
    """Refit from approved pool decisions and evaluate on the independent gate."""
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.frozen import FrozenEstimator
    from .evaluation import select_threshold

    pieces = [base, pool, gate, calibration, policy]
    if any(part.empty or part["Timestamp"].isna().any() for part in pieces):
        raise ValueError("All candidate stages require a dated, nonempty partition.")
    if any(a.Timestamp.max() >= b.Timestamp.min() for a, b in zip(pieces, pieces[1:])):
        raise ValueError("Candidate partitions must be strictly chronological.")
    if pd.concat([part[KEY].astype(str) for part in pieces], ignore_index=True).duplicated().any():
        raise ValueError("An incident overlaps candidate partitions.")
    if LABEL in pool:
        raise ValueError("The live review pool must have no target labels.")
    labeled = approved_examples(pool, reviews).head(1000)
    if labeled.empty:
        raise ValueError("Complete at least one review from the development pool.")
    combined = pd.concat([base, labeled], ignore_index=True)
    if combined.duplicated(KEY).any():
        raise ValueError("Duplicate incident in candidate training set.")
    candidate = clone(template).fit(combined[FEATURES], combined[LABEL])
    # Both raw pipelines only saw data preceding this gate. The calibration
    # window is later, and must never feed back into the gate comparison.
    challenger = metrics(candidate, gate)
    incumbent = metrics(current["pipeline"], gate)
    estimator = CalibratedClassifierCV(FrozenEstimator(candidate), method="sigmoid")
    estimator.fit(calibration[FEATURES], calibration[LABEL])
    column = list(estimator.classes_).index(TP)
    threshold, _ = select_threshold(policy[LABEL], estimator.predict_proba(policy[FEATURES])[:, column])
    eligible = (
        challenger["macro_f1"] > incumbent["macro_f1"]
        and challenger["tp_recall"] >= incumbent["tp_recall"] - 0.01
    )
    bundle = {"name": current["name"], "pipeline": candidate, "calibrated": estimator,
              "threshold": min(threshold, 1.0)}
    return bundle, {"candidate": challenger, "incumbent": incumbent,
                    "eligible": bool(eligible), "approved_labels": len(labeled),
                    "gate_basis": "Uncalibrated pipelines on the pre-calibration development gate"}
