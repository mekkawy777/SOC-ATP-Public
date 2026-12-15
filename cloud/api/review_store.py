"""Durable cloud analyst review storage, with the native SQLite adapter as fallback."""
import json
from pathlib import Path

from sentinelai.data import FEATURES, KEY
from sentinelai.feedback import history, record


class PostgresReviews:
    def __init__(self, url: str):
        self.url = url

    def migrate(self):
        from psycopg import connect

        migration = Path(__file__).with_name("migrations") / "001_reviews.sql"
        with connect(self.url, connect_timeout=5) as connection:
            connection.execute(migration.read_text())

    def save(self, row, label, analyst, note, status, version):
        from psycopg import connect
        from psycopg.types.json import Jsonb

        analyst = analyst.strip()
        if not analyst:
            raise ValueError("An analyst name is required.")
        features = json.loads(row[FEATURES].to_json())
        with connect(self.url, connect_timeout=5) as connection:
            connection.execute(
                """
                INSERT INTO sentinelai_reviews
                    (organization, incident, label, analyst, note, status, model_version, features)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (str(row[KEY[0]]), str(row[KEY[1]]), label, analyst, note, status, version, Jsonb(features)),
            )

    def list(self):
        from psycopg import connect
        from psycopg.rows import dict_row

        with connect(self.url, row_factory=dict_row, connect_timeout=5) as connection:
            return connection.execute(
                """
                SELECT id, organization, incident, label, analyst, note,
                       status, model_version, features, reviewed_at
                FROM sentinelai_reviews ORDER BY id DESC LIMIT 100
                """
            ).fetchall()


class SQLiteReviews:
    def __init__(self, path: Path):
        self.path = path

    def save(self, row, label, analyst, note, status, version):
        record(self.path, row, label, analyst, note, status, version)

    def list(self):
        return history(self.path)[:100]
