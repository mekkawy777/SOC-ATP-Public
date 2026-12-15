import pandas as pd

from sentinelai.active_learning import approved_examples, entropy
from sentinelai.feedback import history, record


def test_review_storage_does_not_allow_upload_features_to_replace_pool(tmp_path):
    trusted = pd.Series({
        "OrgId": "01", "IncidentId": "007", "Category": "trusted",
        "EntityType": "Mail", "EvidenceRole": "Related",
        "intake_evidence": 2, "intake_alerts": 1, "utc_hour": 3, "utc_weekday": 2,
    })
    submitted = trusted.copy()
    submitted["Category"] = "untrusted"
    db = tmp_path / "reviews.sqlite"
    record(db, submitted, "TruePositive", "Analyst", "test", "Reviewed", "initial")
    result = approved_examples(pd.DataFrame([trusted]), history(db))
    assert result.iloc[0]["Category"] == "trusted"
    assert result.iloc[0]["IncidentGrade"] == "TruePositive"


def test_uniform_probabilities_have_higher_entropy():
    import numpy as np

    assert entropy(np.array([[0.34, 0.33, 0.33], [1.0, 0.0, 0.0]])).argmax() == 0
