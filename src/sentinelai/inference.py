"""Validate an intake CSV and rank incidents for human review."""
from io import BytesIO

import numpy as np
import pandas as pd

from .data import CATEGORICAL, FEATURES, KEY, NUMERICAL, model_inputs
from .evaluation import TP

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
REQUIRED = KEY + ["AlertId", "Timestamp"] + FEATURES


def read_intake(content: bytes) -> pd.DataFrame:
    if len(content) > MAX_BYTES:
        raise ValueError("CSV must be 5 MiB or smaller.")
    frame = pd.read_csv(BytesIO(content), nrows=MAX_ROWS + 1,
                        dtype={column: "string" for column in KEY + ["AlertId", *CATEGORICAL]})
    if not 1 <= len(frame) <= MAX_ROWS:
        raise ValueError(f"Upload between 1 and {MAX_ROWS:,} rows.")
    if missing := sorted(set(REQUIRED) - set(frame.columns)):
        raise ValueError("Missing CSV columns: " + ", ".join(missing))
    frame = frame[REQUIRED].copy()
    if frame[KEY + ["AlertId"]].isna().any().any() or frame.duplicated(KEY).any():
        raise ValueError("Supply a unique organization and incident pair and one intake alert ID per row.")
    frame["Timestamp"] = pd.to_datetime(frame["Timestamp"], errors="coerce", utc=True)
    if frame["Timestamp"].isna().any():
        raise ValueError("Every row needs a valid intake timestamp.")
    for column in NUMERICAL:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
        values = frame[column].to_numpy(dtype=float, na_value=np.nan)
        if not (np.isfinite(values) & (values >= 0) & (values == np.floor(values))).all():
            raise ValueError(f"{column} must contain nonnegative integers.")
    if ((frame["utc_hour"] != frame["Timestamp"].dt.hour)
        | (frame["utc_weekday"] != frame["Timestamp"].dt.dayofweek)
        | (frame["intake_alerts"] < 1)
        | (frame["intake_alerts"] > frame["intake_evidence"])).any():
        raise ValueError("Check the UTC time fields and intake counts.")
    return frame


def score(frame: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    estimator = bundle["calibrated"]
    probabilities = estimator.predict_proba(model_inputs(frame))
    classes = np.asarray(estimator.classes_)
    result = frame.copy()
    for index, label in enumerate(classes):
        result[f"p_{label}"] = probabilities[:, index]
    result["prediction"] = classes[probabilities.argmax(axis=1)]
    result["risk_score"] = 100 * result[f"p_{TP}"]
    result["priority_review"] = result[f"p_{TP}"] >= bundle["threshold"]
    result["uncertainty"] = 1 - probabilities.max(axis=1)
    return result.sort_values(["risk_score", "Timestamp", *KEY], ascending=[False, True, True, True])
