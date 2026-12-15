import pandas as pd

from sentinelai.data import COLUMNS, FEATURES, LABEL, snapshots, temporal_split


def test_intake_excludes_future_evidence_and_target():
    initial = ["1", "2", "first", "2024-06-03T10:00:00Z", "TruePositive", "Email", "Mail", "Related"]
    future = ["1", "2", "later", "2024-06-03T11:00:00Z", "TruePositive", "Future", "Host", "Related"]
    output = snapshots(pd.DataFrame([future, initial], columns=COLUMNS)).iloc[0]
    assert output["AlertId"] == "first"
    assert output["intake_evidence"] == 1
    assert output["Category"] == "Email"
    assert LABEL not in FEATURES
    assert output[LABEL] == "TruePositive"


def test_temporal_split_keeps_timestamp_ties_together():
    timestamps = pd.date_range("2024-01-01", periods=20, tz="UTC")
    frame = pd.DataFrame({
        "OrgId": "one",
        "IncidentId": [str(index) for index in range(40)],
        "Timestamp": timestamps.repeat(2),
    })
    train, validation, test = temporal_split(frame)
    assert train.Timestamp.max() < validation.Timestamp.min()
    assert validation.Timestamp.max() < test.Timestamp.min()
    assert len(train) + len(validation) + len(test) == len(frame)
