from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from cloud.api.main import app, bundle
from sentinelai.inference import read_intake, score

CLIENT = TestClient(app)
DEMO = Path("artifacts/demo.csv").read_bytes()


def test_api_predictions_match_local_pipeline():
    response = CLIENT.post("/infer/csv", content=DEMO, headers={"Content-Type": "text/csv"})
    assert response.status_code == 200
    actual = response.json()
    expected = score(read_intake(DEMO), bundle())
    assert [row["IncidentId"] for row in actual] == expected["IncidentId"].tolist()
    for label in ("TruePositive", "BenignPositive", "FalsePositive"):
        column = "p_" + label
        np.testing.assert_allclose([row[column] for row in actual], expected[column],
                                   rtol=0, atol=1e-12)


def test_explanation_uses_actual_champion():
    scored = CLIENT.post("/infer/csv", content=DEMO, headers={"Content-Type": "text/csv"}).json()
    incident = {k: scored[0][k] for k in CLIENT.get("/schema").json()["required_csv_columns"]}
    response = CLIENT.post("/explain", json=incident)
    assert response.status_code == 200
    assert len(response.json()["contributions"]) == 7
    assert response.json()["prediction"]["p_TruePositive"] == scored[0]["p_TruePositive"]


def test_admin_disabled_without_secret_and_unauthorized_with_secret(monkeypatch):
    monkeypatch.delenv("SENTINELAI_ADMIN_TOKEN", raising=False)
    assert CLIENT.get("/admin/feedback").status_code == 503
    monkeypatch.setenv("SENTINELAI_ADMIN_TOKEN", "test-only-secret")
    assert CLIENT.get("/admin/feedback").status_code == 401


def test_bounded_upload_and_validation():
    assert CLIENT.post("/infer/csv", content=b"x" * 1048577,
                       headers={"Content-Type": "text/csv"}).status_code == 413
    assert CLIENT.post("/infer/csv", content=b"invalid\nvalue",
                       headers={"Content-Type": "text/csv"}).status_code == 422


def test_schema_and_safe_csv_roundtrip():
    import pandas as pd
    from io import BytesIO
    from sentinelai.data import FEATURES
    from sentinelai.inference import REQUIRED
    schema=CLIENT.get("/schema").json()
    assert schema["model_features"]==FEATURES and schema["required_csv_columns"]==REQUIRED
    assert schema["request_rows"]==500 and schema["dashboard_rows"]==20000
    sample=pd.read_csv(BytesIO(DEMO),dtype={"OrgId":str,"IncidentId":str,"AlertId":str}).head(1)
    def send(frame):
        return CLIENT.post("/infer/csv",content=frame.to_csv(index=False).encode(),headers={"Content-Type":"text/csv"})
    plain=send(sample)
    assert plain.status_code==200
    assert send(sample.assign(DetectorId="unused",ActionGranular="ignored")).json()==plain.json()
    assert send(sample.assign(ActualGrade="TruePositive")).status_code==422
    assert send(pd.concat([sample,sample])).status_code==422
    many=pd.concat([sample]*501,ignore_index=True)
    many["IncidentId"]=many.index.astype(str)
    assert send(many.iloc[:500]).status_code==200
    assert send(many).status_code==422


def test_csv_errors_do_not_echo_row_content():
    raw = DEMO.splitlines()[:2]
    fields = raw[1].split(b",")
    fields[raw[0].split(b",").index(b"intake_alerts")] = b"private-free-text"
    response = CLIENT.post("/infer/csv", content=raw[0] + b"\n" + b",".join(fields),
                           headers={"Content-Type": "text/csv"})
    assert response.status_code == 422
    assert "intake_alerts" in response.json()["detail"]
    assert "private-free-text" not in response.text
