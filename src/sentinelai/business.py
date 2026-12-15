"""Estimate triage workload and residual risk from calibrated predictions."""
import numpy as np


def forecast(probabilities, threshold, minutes, hourly_cost, missed_tp_cost):
    probabilities = np.asarray(probabilities, dtype=float)
    reviewed = probabilities >= threshold
    deferred = int((~reviewed).sum())
    review_hours = float(reviewed.sum()) * minutes / 60
    deferred_hours = deferred * minutes / 60
    expected_misses = float(probabilities[~reviewed].sum())
    total_expected_tp = float(probabilities.sum())
    return {
        "review_count": int(reviewed.sum()),
        "deferred_hours": deferred_hours,
        "expected_missed_tp": expected_misses,
        "expected_tp_recall": 1 - expected_misses / total_expected_tp if total_expected_tp else None,
        "estimated_cost": review_hours * hourly_cost + expected_misses * missed_tp_cost,
    }
