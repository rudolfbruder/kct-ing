"""Run the BigQuery migrations (database/migrations/*.sql) on KCT_BQ_DATASET.

    python scripts/migrate.py              run the files not run yet
    python scripts/migrate.py --status     which files have run
    python scripts/migrate.py --pretend    print the SQL that would run, run nothing

Uses the Google login of the machine and KCT_PROJECT_ID, KCT_BQ_DATASET, KCT_BQ_LOCATION from .env.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.Support.bigquery_migrator import BigQueryMigrator  # noqa: E402
from app.Support.config import settings  # noqa: E402


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(description="Run the BigQuery migrations.")
    parser.add_argument("--status", action="store_true", help="show which migrations have run")
    parser.add_argument("--pretend", action="store_true", help="print the SQL, run nothing")
    args = parser.parse_args(argv)

    config = settings()
    if not config.bq_dataset:
        print("KCT_BQ_DATASET is empty: set the dataset in .env")
        return 1
    from google.cloud import bigquery

    client = bigquery.Client(project=config.gcp_project or None, location=config.bq_location)
    migrator = BigQueryMigrator(client, config.bq_dataset)
    print(f"Dataset: {migrator.dataset}\n")

    if args.status:
        return status(migrator)
    if args.pretend:
        return pretend(migrator)
    return migrate(migrator)


def status(migrator: BigQueryMigrator) -> int:
    for name, done in migrator.status():
        state = "ran    " if done else "pending"
        print(f"{state}  {name}")
    return 0


def pretend(migrator: BigQueryMigrator) -> int:
    pending = migrator.pretend()
    if not pending:
        print("Nothing to migrate.")
        return 0
    for name, sql in pending:
        print(f"-- {name}\n{sql}")
    return 0


def migrate(migrator: BigQueryMigrator) -> int:
    ran = migrator.migrate()
    if not ran:
        print("Nothing to migrate.")
        return 0
    for name in ran:
        print(f"migrated  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
