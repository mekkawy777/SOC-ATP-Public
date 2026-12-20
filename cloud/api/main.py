"""Bounded HTTP interface to the preserved SOC-ATP pipeline."""
import hashlib
import hmac
import json
import os
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore, Lock
from typing import Annotated, Literal

import joblib
from psycopg import Error as DatabaseError
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

from cloud.api.request_limits import RequestLimits

from sentinelai.data import CLASSES
from sentinelai.inference import REQUIRED, IntakeError, read_intake, score

ROOT = Path(os.getenv("SENTINELAI_ROOT", Path(__file__).resolve().parents[2]))
MAX_BODY = 1024 * 1024
Label = Literal["TruePositive", "BenignPositive", "FalsePositive"]
ShortText = Annotated[str, Field(min_length=1, max_length=120)]


class Incident(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    OrgId: ShortText
    IncidentId: ShortText
    AlertId: ShortText
    Timestamp: ShortText
    Category: ShortText | None = None
    EntityType: ShortText | None = None
    EvidenceRole: ShortText | None = None
    intake_evidence: int = Field(ge=1, le=100000)
    intake_alerts: int = Field(ge=1, le=100000)
    utc_hour: int = Field(ge=0, le=23)
    utc_weekday: int = Field(ge=0, le=6)


class Batch(BaseModel):
    incidents: list[Incident] = Field(min_length=1, max_length=500)


class Result(Incident):
    prediction: Label
    risk_score: float
    priority_review: bool
    uncertainty: float
    p_TruePositive: float
    p_BenignPositive: float
    p_FalsePositive: float


class Review(BaseModel):
    incident: Incident
    label: Label
    analyst: Annotated[str, Field(min_length=1, max_length=80)]
    note: Annotated[str, Field(max_length=1000)] = ""
    status: Literal["In review", "Reviewed", "Escalated"] = "Reviewed"


app = FastAPI(title="SOC-ATP", version="1.1.0")
app.add_middleware(RequestLimits, max_body=MAX_BODY, rate_per_minute=int(os.getenv("SENTINELAI_REQUESTS_PER_MINUTE", "60")))
origins = [value.strip() for value in os.getenv("SENTINELAI_CORS_ORIGINS", "").split(",") if value.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type", "Authorization"])
shap_slot = BoundedSemaphore(1)
registry_lock = Lock()


def require_admin(authorization: Annotated[str | None, Header()] = None):
    secret = None if os.getenv("SENTINELAI_READ_ONLY") == "1" else os.getenv("SENTINELAI_ADMIN_TOKEN")
    if not secret:
        raise HTTPException(503, "Administrative operations are disabled.")
    if not hmac.compare_digest((authorization or "").encode(), ("Bearer " + secret).encode()):
        raise HTTPException(401, "Administrative authorization required.")


def durable_root():
    configured = os.getenv("SENTINELAI_STATE_DIR")
    if not configured:
        raise HTTPException(503, "Durable writable storage is not configured.")
    root = Path(configured)
    root.mkdir(parents=True, exist_ok=True)
    return root


@lru_cache(maxsize=2)
def load_verified(path: Path, modified: int, expected_hash: str | None):
    del modified
    if expected_hash:
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected_hash:
                raise ValueError("Model checksum mismatch.")
    return joblib.load(path)


def bundle():
    from sentinelai.model_registry import active_path

    configured = os.getenv("SENTINELAI_STATE_DIR")
    try:
        path = active_path(Path(configured) / "models") if configured else ROOT / "models/champion.joblib"
        candidate = path.name != "champion.joblib"
        if candidate:
            expected = json.loads(path.with_suffix(".json").read_text())["artifact_sha256"]
        else:
            expected = os.getenv("SENTINELAI_MODEL_SHA256")
        return load_verified(path, path.stat().st_mtime_ns, expected)
    except (OSError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Verified model unavailable.") from exc


def json_rows(frame):
    return json.loads(frame.to_json(orient="records", date_format="iso", double_precision=15))


def validated(raw):
    try:
        return read_intake(raw)
    except IntakeError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, "Check CSV encoding and field types. Supply UTF-8 with one incident per row.") from exc


def dataframe(incidents):
    import pandas as pd

    return validated(pd.DataFrame([incident.model_dump() for incident in incidents]).to_csv(index=False).encode())


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    current = bundle()
    return {"status": "ready", "model": current["name"]}


@app.get("/schema")
def schema():
    from sentinelai.data import FEATURES
    return {"schema_version": "intake-v1", "required_csv_columns": REQUIRED, "model_features": FEATURES, "classes": CLASSES,
            "research_fields": ["DetectorId", "AlertTitle", "MitreTechniques", "SuspicionLevel"],
            "research_fields_policy": "Excluded from deployed inference and feedback. SuspicionLevel assignment time is undocumented.",
            "csv_max_bytes": MAX_BODY, "request_rows": 500, "dashboard_rows": 20000,
            "dashboard_bytes": 5 * 1024 * 1024}


@app.get("/model")
def model():
    current = bundle()
    return {"name": current["name"], "threshold": current["threshold"],
            "version": current.get("version", "initial")}


@app.get("/evaluation")
def evaluation():
    return {name: json.loads((ROOT / "artifacts" / f"{name}.json").read_text())
            for name in ("metrics", "robustness", "active_learning", "official_test", "curve_metrics")}


@app.post("/infer", response_model=Result)
def infer(incident: Incident):
    return json_rows(score(dataframe([incident]), bundle()))[0]


@app.post("/infer/batch", response_model=list[Result])
def infer_batch(batch: Batch):
    return json_rows(score(dataframe(batch.incidents), bundle()))


@app.post("/infer/csv", response_model=list[Result])
async def infer_csv(request: Request):
    from starlette.concurrency import run_in_threadpool

    if request.headers.get("content-type", "").split(";")[0] != "text/csv":
        raise HTTPException(415, "Send text/csv.")
    payload = bytearray()
    async for chunk in request.stream():
        payload.extend(chunk)
        if len(payload) > MAX_BODY:
            raise HTTPException(413, "Request exceeds 1 MiB.")
    frame = await run_in_threadpool(validated, bytes(payload))
    if len(frame) > 500:
        raise HTTPException(422, "Limit each cloud request to 500 records.")
    return await run_in_threadpool(lambda: json_rows(score(frame, bundle())))


@app.post("/explain")
def explain_incident(incident: Incident):
    import pandas as pd
    from sentinelai.explainability import explain

    if not shap_slot.acquire(blocking=False):
        raise HTTPException(429, "An explanation is already running.")
    try:
        current = bundle()
        row = score(dataframe([incident]), current).iloc[0]
        reference = pd.read_csv(ROOT / "artifacts/shap_background.csv")
        return {"output": "Uncalibrated True Positive probability",
                "prediction": json_rows(row.to_frame().T)[0],
                "contributions": json_rows(explain(current, row, reference))}
    finally:
        shap_slot.release()


def review_store():
    from cloud.api.review_store import PostgresReviews, SQLiteReviews

    database = os.getenv("SENTINELAI_DATABASE_URL")
    return PostgresReviews(database) if database else SQLiteReviews(durable_root() / "reviews.sqlite")


@app.post("/admin/feedback", dependencies=[Depends(require_admin)])
def save_feedback(review: Review):
    row = dataframe([review.incident]).iloc[0]
    try:
        review_store().save(row, review.label, review.analyst, review.note,
                            review.status, bundle().get("version", "initial"))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except DatabaseError as exc:
        raise HTTPException(503, "Durable review storage unavailable.") from exc
    return {"status": "saved"}


@app.get("/admin/feedback", dependencies=[Depends(require_admin)])
def feedback_history():
    try:
        return review_store().list()
    except DatabaseError as exc:
        raise HTTPException(503, "Durable review storage unavailable.") from exc


@app.get("/admin/registry", dependencies=[Depends(require_admin)])
def registry():
    from sentinelai.model_registry import candidate_history

    return {"active": model(), "candidates": candidate_history(durable_root() / "models")}


@app.post("/admin/registry/{version}/promote", dependencies=[Depends(require_admin)])
def promote_model(version: str):
    from sentinelai.model_registry import promote

    with registry_lock:
        try:
            promote(durable_root() / "models", version)
        except (ValueError, OSError) as exc:
            raise HTTPException(409, "Candidate cannot be promoted.") from exc
    return model()


@app.post("/admin/registry/rollback", dependencies=[Depends(require_admin)])
def rollback_model():
    from sentinelai.model_registry import rollback

    with registry_lock:
        try:
            rollback(durable_root() / "models")
        except (ValueError, OSError) as exc:
            raise HTTPException(409, "No rollback is available.") from exc
    return model()


class DevelopmentReview(BaseModel):
    organization: ShortText
    incident: ShortText
    label: Label
    analyst: Annotated[str, Field(min_length=1, max_length=80)]
    note: Annotated[str, Field(max_length=1000)] = ""


def training_root():
    if os.getenv("SENTINELAI_ENABLE_TRAINING") != "1":
        raise HTTPException(503, "The protected candidate worker is disabled.")
    root = durable_root()
    if not (root / "development/pool.parquet").is_file():
        raise HTTPException(503, "Permitted worker partitions are missing.")
    return root


@app.get("/admin/development", dependencies=[Depends(require_admin)])
def development_queue():
    import pandas as pd
    from sentinelai.active_learning import entropy
    from sentinelai.data import model_inputs
    from sentinelai.feedback import history

    root = training_root()
    pool = pd.read_parquet(root / "development/pool.parquet")
    reviewed = {(item["organization"], item["incident"])
                for item in history(root / "development_reviews.sqlite")}
    allowed = [(str(org), str(incident)) not in reviewed
               for org, incident in zip(pool.OrgId, pool.IncidentId)]
    available = pool.loc[allowed].copy()
    if available.empty:
        return []
    current = bundle()
    available["entropy"] = entropy(current["calibrated"].predict_proba(model_inputs(available)))
    return json_rows(available[REQUIRED + ["entropy"]].nlargest(30, "entropy"))


@app.post("/admin/development/review", dependencies=[Depends(require_admin)])
def review_development(review: DevelopmentReview):
    import pandas as pd
    from sentinelai.feedback import record

    root = training_root()
    pool = pd.read_parquet(root / "development/pool.parquet")
    incident = pool.loc[pool.OrgId.astype(str).eq(review.organization)
                        & pool.IncidentId.astype(str).eq(review.incident)]
    if len(incident) != 1:
        raise HTTPException(404, "Incident is outside the permitted development pool.")
    try:
        record(root / "development_reviews.sqlite", incident.iloc[0], review.label,
               review.analyst, review.note, "Reviewed", bundle().get("version", "initial"))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {"status": "saved"}


@app.post("/admin/training", status_code=202, dependencies=[Depends(require_admin)])
def queue_training():
    from cloud.api.training_queue import enqueue

    try:
        return enqueue(training_root())
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@app.get("/admin/training", dependencies=[Depends(require_admin)])
def training_status():
    from cloud.api.training_queue import read_job

    return read_job(training_root()) or {"status": "idle"}
