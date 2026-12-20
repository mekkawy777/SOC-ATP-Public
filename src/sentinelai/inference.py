"""Validate an intake CSV and rank incidents for human review."""
import csv
from io import BytesIO, StringIO

import numpy as np
import pandas as pd

from .data import CATEGORICAL, FEATURES, KEY, NUMERICAL, model_inputs
from .evaluation import TP

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10_000
REQUIRED = KEY + ["AlertId", "Timestamp"] + FEATURES


class IntakeError(ValueError):
    """A user-facing validation message that never echoes private input values."""


def read_intake(content: bytes) -> pd.DataFrame:
    if len(content) > MAX_BYTES:
        raise IntakeError("CSV must be 5 MiB or smaller.")
    if b"\x00" in content:
        raise IntakeError("Upload a UTF-8 CSV without NUL bytes.")
    try:
        reader = csv.reader(StringIO(content.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        if not header or len(set(header)) != len(header):
            raise IntakeError("Supply a CSV with unique column names.")
        if {name.strip().casefold() for name in header} & {"incidentgrade", "actualgrade", "groundtruth", "label"}:
            raise IntakeError("Keep ground-truth labels in a separate reference file.")
        if any(len(row) != len(header) for row in reader if row):
            raise IntakeError("Every CSV record must match the header width.")
    except csv.Error as exc:
        raise IntakeError("Check the CSV quoting and field sizes.") from exc
    frame = pd.read_csv(BytesIO(content), nrows=MAX_ROWS + 1,
                        dtype={column: "string" for column in KEY + ["AlertId", *CATEGORICAL]})
    if not 1 <= len(frame) <= MAX_ROWS:
        raise IntakeError(f"Upload between 1 and {MAX_ROWS:,} rows.")
    if missing := sorted(set(REQUIRED) - set(frame.columns)):
        raise IntakeError("Missing CSV columns: " + ", ".join(missing))
    frame = frame[REQUIRED].copy()
    if frame[KEY + ["AlertId"]].isna().any().any() or frame.duplicated(KEY).any():
        raise IntakeError("Supply a unique organization and incident pair and one intake alert ID per row.")
    for field in [*KEY, "AlertId", *CATEGORICAL]:
        if (frame[field].str.strip().str.len().eq(0) | frame[field].str.len().gt(120)).any():
            raise IntakeError(f"Check {field}. Provide 1 to 120 characters for non-missing values.")
    frame["Timestamp"] = pd.to_datetime(frame["Timestamp"], errors="coerce", utc=True, format="ISO8601")
    if frame["Timestamp"].isna().any():
        raise IntakeError("Every row needs a valid intake timestamp.")
    for column in NUMERICAL:
        try:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        except (ValueError, TypeError) as exc:
            raise IntakeError(f"{column} must contain nonnegative integers.") from exc
        values = frame[column].to_numpy(dtype=float, na_value=np.nan)
        if not (np.isfinite(values) & (values >= 0) & (values == np.floor(values))).all():
            raise IntakeError(f"{column} must contain nonnegative integers.")
    if ((frame["utc_hour"] != frame["Timestamp"].dt.hour)
        | (frame["utc_weekday"] != frame["Timestamp"].dt.dayofweek)
        | (frame["intake_evidence"] > 100000)
        | (frame["intake_alerts"] < 1)
        | (frame["intake_alerts"] > frame["intake_evidence"])).any():
        raise IntakeError("Check the UTC time fields and intake counts.")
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
