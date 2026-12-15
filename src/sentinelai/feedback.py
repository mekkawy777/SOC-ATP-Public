"""Append analyst decisions to a local review history."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .data import FEATURES, KEY, CLASSES

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY,
    organization TEXT NOT NULL,
    incident TEXT NOT NULL,
    label TEXT NOT NULL,
    analyst TEXT NOT NULL,
    note TEXT NOT NULL,
    status TEXT NOT NULL,
    model_version TEXT NOT NULL,
    features TEXT NOT NULL,
    reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def record(path: Path, row, label: str, analyst: str, note: str, status: str, version: str):
    if label not in CLASSES or not 1 <= len(analyst.strip()) <= 80 or len(note) > 1000:
        raise ValueError("Supply a valid label and analyst name with a note up to 1,000 characters.")
    if status not in {"In review", "Reviewed", "Escalated"}:
        raise ValueError("Unknown review status.")
    features = row[FEATURES].to_json()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(SCHEMA)
        db.execute(
            """INSERT INTO reviews
               (organization, incident, label, analyst, note, status, model_version, features)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(row[KEY[0]]), str(row[KEY[1]]), label, analyst.strip(), note, status, version, features),
        )


def history(path: Path) -> list[dict]:
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute(SCHEMA)
        return [
            dict(row) | {"features": json.loads(row["features"])}
            for row in db.execute("SELECT * FROM reviews ORDER BY id DESC")
        ]
