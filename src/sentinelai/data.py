"""Build one reproducible intake snapshot per GUIDE incident."""
import hashlib
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

KEY = ["OrgId", "IncidentId"]
LABEL = "IncidentGrade"
CLASSES = ("BenignPositive", "FalsePositive", "TruePositive")
CATEGORICAL = ["Category", "EntityType", "EvidenceRole"]
NUMERICAL = ["intake_evidence", "intake_alerts", "utc_hour", "utc_weekday"]
FEATURES = CATEGORICAL + NUMERICAL
COLUMNS = KEY + ["AlertId", "Timestamp", LABEL] + CATEGORICAL


def fingerprint(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def sample_guide(archive: Path, partition: str, rate: float) -> pd.DataFrame:
    """Sample complete groups by a stable hash before aggregating evidence."""
    if not 0 < rate <= 1:
        raise ValueError("Sampling rate must be in (0, 1].")
    if partition not in {"train", "test"}:
        raise ValueError("Expected train or test.")
    with ZipFile(archive) as source:
        name, = [
            member for member in source.namelist()
            if Path(member).name.lower() == f"guide_{partition}.csv"
        ]
        with source.open(name) as csv:
            samples = []
            for chunk in pd.read_csv(
                csv, chunksize=150_000, usecols=COLUMNS,
                dtype={column: "string" for column in COLUMNS}
            ):
                chunk = chunk.dropna(subset=KEY)
                hashes = pd.util.hash_pandas_object(chunk[KEY], index=False)
                samples.append(chunk.loc[hashes % 1_000_000 < rate * 1_000_000])
    return pd.concat(samples, ignore_index=True)


def snapshots(evidence: pd.DataFrame) -> pd.DataFrame:
    """Use evidence visible at the earliest timestamp in each incident."""
    records = evidence[COLUMNS].dropna(subset=KEY).drop_duplicates().copy()
    records["Timestamp"] = pd.to_datetime(records["Timestamp"], utc=True, errors="coerce")
    grades = records.loc[records[LABEL].isin(CLASSES)].groupby(KEY)[LABEL]
    targets = grades.agg(["first", "nunique"]).query("nunique == 1")["first"]
    records = records.dropna(subset=["Timestamp"])
    first_seen = records.groupby(KEY)["Timestamp"].transform("min")
    intake = records.loc[records["Timestamp"].eq(first_seen)].drop(columns=LABEL)
    intake = intake.drop_duplicates()
    grouped = intake.groupby(KEY)
    counts = grouped.agg(intake_evidence=("Timestamp", "size"), intake_alerts=("AlertId", "nunique"))
    representative = intake.sort_values(["AlertId", *CATEGORICAL]).drop_duplicates(KEY).set_index(KEY)
    frame = representative.join(counts).join(targets.rename(LABEL), how="inner").reset_index()
    frame["utc_hour"] = frame["Timestamp"].dt.hour
    frame["utc_weekday"] = frame["Timestamp"].dt.dayofweek
    return frame.sort_values(["Timestamp", *KEY]).reset_index(drop=True)


def temporal_split(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if frame.duplicated(KEY).any():
        raise ValueError("Each incident must have exactly one snapshot.")
    ordered = frame.sort_values("Timestamp")
    first = ordered["Timestamp"].quantile(0.70, interpolation="higher")
    second = ordered["Timestamp"].quantile(0.85, interpolation="higher")
    train = ordered.loc[ordered["Timestamp"] < first].copy()
    validation = ordered.loc[ordered["Timestamp"].between(first, second, inclusive="left")].copy()
    test = ordered.loc[ordered["Timestamp"] >= second].copy()
    if any(part.empty for part in (train, validation, test)):
        raise ValueError("Insufficient distinct timestamps for a temporal split.")
    return train, validation, test


def model_inputs(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize pandas' nullable values for the fitted sklearn imputers."""
    inputs = frame[FEATURES].copy()
    for column in CATEGORICAL:
        series = inputs[column].astype(object)
        inputs[column] = series.where(series.notna(), float("nan"))
    for column in NUMERICAL:
        inputs[column] = pd.to_numeric(inputs[column], errors="raise").astype(float)
    return inputs
