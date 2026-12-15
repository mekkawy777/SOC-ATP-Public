"""Exercise real protected candidate training in an isolated state directory."""
from pathlib import Path
import os
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from cloud.api.main import app
from cloud.api.training_queue import run_one


def main():
    with TemporaryDirectory() as directory:
        state = Path(directory)
        (state / "models").mkdir()
        (state / "development").mkdir()
        shutil.copyfile("models/champion.joblib", state / "models/champion.joblib")
        for name in ("base", "pool", "gate", "calibration", "policy"):
            shutil.copyfile(f"data/processed/{name}.parquet", state / f"development/{name}.parquet")
        settings = {"SENTINELAI_STATE_DIR": directory, "SENTINELAI_ENABLE_TRAINING": "1",
                    "SENTINELAI_ADMIN_TOKEN": "isolated-worker-smoke-test"}
        headers = {"Authorization": "Bearer isolated-worker-smoke-test"}
        with patch.dict(os.environ, settings), TestClient(app) as api:
            assert api.post("/admin/training", json={}).status_code == 401
            pool = api.get("/admin/development", headers=headers)
            assert pool.status_code == 200, pool.text
            incident = pool.json()[0]
            review = {"organization": str(incident["OrgId"]), "incident": str(incident["IncidentId"]),
                      "label": "TruePositive", "analyst": "Isolated worker test"}
            rejected = api.post("/admin/development/review", headers=headers,
                                json=review | {"incident": "outside-development"})
            assert rejected.status_code == 404
            assert api.post("/admin/development/review", headers=headers, json=review).status_code == 200
            queued = api.post("/admin/training", headers=headers, json={})
            assert queued.status_code == 202, queued.text
            assert api.post("/admin/training", headers=headers, json={}).status_code == 409
            result = run_one(state)
            assert result["status"] == "complete", result
            assert run_one(state) == result
            current = api.get("/admin/registry", headers=headers).json()
            assert current["active"]["version"] == "initial"
            assert current["candidates"][0]["version"] == result["candidate_version"]
        with patch.dict(os.environ, settings), TestClient(app) as fresh:
            assert fresh.get("/admin/training", headers=headers).json()["status"] == "complete"
            assert fresh.get("/admin/registry", headers=headers).json()["active"]["version"] == "initial"
    print("Protected development review, durable queue, real retraining, and candidate recovery passed.")


if __name__ == "__main__":
    main()
