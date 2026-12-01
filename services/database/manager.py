"""Builds the repository for KCT_DB_DRIVER (Laravel: DatabaseManager).

memory (default) keeps everything in the process and writes nothing; sqlite
and bigquery are ready for when a database is approved.

Drivers are imported only when used, so SQLite runs without
google-cloud-bigquery installed.
"""
from __future__ import annotations

from typing import Optional

from services.config import Settings, settings
from services.database.contracts import BenchRepository, CaseInterpretationRepository
from services.database.exceptions import DatabaseConfigurationError


def repository(config: Optional[Settings] = None) -> CaseInterpretationRepository:
    config = config or settings()
    if config.db_driver == "memory":
        from services.database.drivers.memory import MemoryRepository

        return MemoryRepository()
    if config.db_driver == "sqlite":
        from services.database.drivers.sqlite import SqliteRepository

        return SqliteRepository(config.db_path)
    if config.db_driver == "bigquery":
        from services.database.drivers.bigquery import BigQueryRepository

        return BigQueryRepository(config.bq_dataset, config.gcp_project, config.bq_location)
    raise DatabaseConfigurationError(f"Unknown database driver {config.db_driver!r}")


def bench_repository(config: Optional[Settings] = None) -> BenchRepository:
    """Storage of the bench (services/bench/), for KCT_DB_DRIVER.

    memory and sqlite (the same file as the rest) are ready. On bigquery the bench is not
    built yet: boot() still works, and the bench says so when it is used.
    """
    config = config or settings()
    if config.db_driver == "memory":
        from services.database.drivers.bench_memory import MemoryBenchRepository

        return MemoryBenchRepository()
    if config.db_driver == "sqlite":
        from services.database.drivers.bench_sqlite import SqliteBenchRepository

        return SqliteBenchRepository(config.db_path)
    if config.db_driver == "bigquery":
        return _NotYet("The bench has no BigQuery tables yet; use KCT_DB_DRIVER=sqlite or memory for the bench")
    raise DatabaseConfigurationError(f"Unknown database driver {config.db_driver!r}")


class _NotYet:
    """Stands in for a driver that is not built yet: fails on first use, not at boot."""

    def __init__(self, message: str) -> None:
        self._message = message

    def __getattr__(self, name: str):
        raise DatabaseConfigurationError(self._message)
