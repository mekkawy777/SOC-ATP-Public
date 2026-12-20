"""Durable single-job queue for a separately operated trusted training worker."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path
from uuid import uuid4

from sentinelai.file_lock import file_lock
from sentinelai.model_registry import active_path


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


@contextmanager
def queue_lock(root, blocking=True):
    root.mkdir(parents=True, exist_ok=True)
    from contextlib import ExitStack

    with ExitStack() as stack:
        try:
            stack.enter_context(file_lock(root / "training.lock", blocking))
        except BlockingIOError as exc:
            raise ValueError("A training job is already running.") from exc
        yield


def read_job(root):
    path = root / "training.json"
    return json.loads(path.read_text()) if path.exists() else None


def write_job(root, job):
    temporary = root / f".training-{uuid4()}.tmp"
    temporary.write_text(json.dumps(job, indent=2))
    os.replace(temporary, root / "training.json")


def enqueue(root):
    with queue_lock(root, blocking=False):
        job = read_job(root)
        if job and job["status"] in {"queued", "running"}:
            raise ValueError("A training job is already pending.")
        parent = active_path(root / "models")
        job = {
            "id": str(uuid4()), "status": "queued", "created_at_utc": timestamp(),
            "parent": "initial" if parent.name == "champion.joblib" else parent.stem,
            "parent_sha256": digest(parent),
        }
        write_job(root, job)
        return job


def run_one(root: Path):
    """Run or recover the current job. Never promote automatically."""
    import joblib
    import pandas as pd

    from sentinelai.active_learning import train_candidate
    from sentinelai.feedback import history
    from sentinelai.file_lock import file_lock
from sentinelai.model_registry import candidate_history, save_candidate

    with queue_lock(root):
        job = read_job(root)
        if not job or job["status"] not in {"queued", "running"}:
            return job
        models = root / "models"
        prior = next((entry for entry in candidate_history(models)
                      if entry.get("training_job_id") == job["id"]), None)
        if prior:
            result = job | {"status": "complete", "candidate_version": prior["version"],
                            "completed_at_utc": timestamp()}
            write_job(root, result)
            return result
        write_job(root, job | {"status": "running", "started_at_utc": timestamp()})
        try:
            parent = active_path(models)
            if digest(parent) != job["parent_sha256"]:
                raise ValueError("The champion changed after the request was queued.")
            current = joblib.load(parent)
            partitions = {
                name: pd.read_parquet(root / "development" / f"{name}.parquet")
                for name in ("base", "pool", "gate", "calibration", "policy")
            }
            candidate, comparison = train_candidate(
                current["pipeline"], current,
                reviews=history(root / "development_reviews.sqlite"), **partitions
            )
            version = save_candidate(models, candidate, comparison | {
                "parent": job["parent"], "parent_sha256": job["parent_sha256"],
                "training_job_id": job["id"],
            })
            result = job | {"status": "complete", "candidate_version": version,
                            "eligible": comparison["eligible"]}
        except ValueError as error:
            result = job | {"status": "failed", "detail": str(error)}
        except (OSError, KeyError):
            result = job | {"status": "failed", "detail": "Worker artifacts are unavailable or invalid."}
        result["completed_at_utc"] = timestamp()
        write_job(root, result)
        return result


def main():
    configured = os.getenv("SENTINELAI_STATE_DIR")
    if not configured or os.getenv("SENTINELAI_ENABLE_TRAINING") != "1":
        raise SystemExit("Enable training explicitly on a host with durable worker state.")
    print(json.dumps(run_one(Path(configured)), indent=2))


if __name__ == "__main__":
    main()
