"""Apply reviewed migrations to the configured PostgreSQL instance."""
import os

from cloud.api.review_store import PostgresReviews


def main():
    url = os.getenv("SENTINELAI_DATABASE_URL")
    if not url:
        raise SystemExit("Configure SENTINELAI_DATABASE_URL before migrating.")
    PostgresReviews(url).migrate()
    print("SentinelAI review migration applied.")


if __name__ == "__main__":
    main()
