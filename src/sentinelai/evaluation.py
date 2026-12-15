"""Evaluation for classification and a capacity-limited analyst queue."""
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, log_loss

from .data import CLASSES

TP = "TruePositive"


def measure(labels, probabilities, classes, cutoffs=(25, 50, 100)):
    classes = np.asarray(classes)
    labels = np.asarray(labels)
    predictions = classes[probabilities.argmax(axis=1)]
    positive = labels == TP
    scores = probabilities[:, list(classes).index(TP)]
    order = np.argsort(-scores, kind="stable")
    ranking = {}
    for cutoff in cutoffs:
        reviewed = order[:cutoff]
        found = int(positive[reviewed].sum())
        ranking[str(cutoff)] = {
            "reviewed": len(reviewed),
            "precision": found / len(reviewed),
            "recall": found / positive.sum() if positive.any() else None,
        }
    return {
        "classification": classification_report(
            labels, predictions, labels=list(CLASSES), output_dict=True, zero_division=0
        ),
        "confusion_matrix": confusion_matrix(labels, predictions, labels=CLASSES).tolist(),
        "confusion_labels": list(CLASSES),
        "log_loss": log_loss(labels, probabilities, labels=list(classes)),
        "tp_brier": float(np.mean((positive - scores) ** 2)),
        "ranking": ranking,
    }


def select_threshold(labels, scores, review_cost=1.0, missed_tp_cost=20.0):
    """Find the minimum observed validation cost with deterministic tie breaking."""
    positive = np.asarray(labels) == TP
    candidates = np.r_[np.linspace(0, 1, 201), np.nextafter(1.0, 2.0)]
    costs = [
        review_cost * (scores >= threshold).sum()
        + missed_tp_cost * (positive & (scores < threshold)).sum()
        for threshold in candidates
    ]
    index = int(np.argmin(costs))
    return float(candidates[index]), float(costs[index])
