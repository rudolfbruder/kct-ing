"""Builds the bench repository for KCT_DB_DRIVER (Laravel: DatabaseManager).

memory (default) keeps everything in the process and writes nothing; sqlite writes one
file (KCT_DB_PATH). bigquery is accepted as a setting but has no bench tables yet.
Drivers are imported only when used.
"""
from __future__ import annotations

from typing import Optional

from app.Support.config import Settings, settings
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Domain.Storage.Exceptions import DatabaseConfigurationError


def bench_repository(config: Optional[Settings] = None) -> BenchRepository:
    """Storage of the bench (app/Domain/Bench/), for KCT_DB_DRIVER.

    memory and sqlite (the same file as the rest) are ready. On bigquery the bench is not
    built yet: boot() still works, and the bench says so when it is used.
    """
    config = config or settings()
    if config.db_driver == "memory":
        from app.Domain.Storage.Drivers.memory_bench_repository import MemoryBenchRepository

        return MemoryBenchRepository()
    if config.db_driver == "sqlite":
        from app.Domain.Storage.Drivers.sqlite_bench_repository import SqliteBenchRepository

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
