"""Verify migration and review persistence against an isolated PostgreSQL database."""
import os
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from psycopg import connect

from cloud.api.main import app
from cloud.api.review_store import PostgresReviews

ROOT = Path(__file__).resolve().parents[2]


def main():
    uri = os.environ["SENTINELAI_DATABASE_URL"]
    token = os.environ["SENTINELAI_ADMIN_TOKEN"]
    store = PostgresReviews(uri)
    store.migrate()
    store.migrate()
    if os.getenv("SENTINELAI_VERIFY_REVIEW_ID"):
        incident = os.environ["SENTINELAI_VERIFY_REVIEW_ID"]
        with TestClient(app) as client:
            response = client.get("/admin/feedback", headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == 200
            assert any(row["incident"] == incident for row in response.json())
        print("Review survived PostgreSQL and API restart.")
        return
    name = f"QA-{uuid4()}"
    with TestClient(app) as client:
        assert client.get("/admin/feedback").status_code == 401
        scored = client.post("/infer/csv", content=(ROOT / "artifacts/demo.csv").read_bytes(),
                             headers={"Content-Type": "text/csv"})
        assert scored.status_code == 200
        record = scored.json()[0]
        incident = {field: record[field] for field in client.get("/schema").json()["required_csv_columns"]}
        incident["IncidentId"] = name
        saved = client.post("/admin/feedback",
                            headers={"Authorization": f"Bearer {token}"},
                            json={"incident": incident, "label": "TruePositive",
                                  "analyst": "Isolated test reviewer"})
        assert saved.status_code == 200, saved.text
    with connect(uri) as connection:
        assert connection.execute("SELECT count(*) FROM sentinelai_reviews WHERE incident = %s",
                                  (name,)).fetchone()[0] == 1
    print(name)


if __name__ == "__main__":
    main()
