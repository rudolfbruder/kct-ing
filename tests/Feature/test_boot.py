"""boot() and the storage drivers it picks."""
from __future__ import annotations
import importlib.util
import os
import unittest
from unittest import mock
for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from app.Support.config import settings  # noqa: E402
from app.Domain.Storage.Exceptions import DatabaseConfigurationError  # noqa: E402
from tests.support import FakeAiTest  # noqa: E402


class BootTest(FakeAiTest):
    def test_bigquery_boots_but_the_bench_says_not_yet(self) -> None:
        from app.Domain.Storage.Services.database_manager import bench_repository

        with mock.patch.dict(os.environ, {"KCT_DB_DRIVER": "bigquery"}):
            settings.cache_clear()
            repository = bench_repository(settings())
        with self.assertRaisesRegex(DatabaseConfigurationError, "no BigQuery tables yet"):
            repository.cases()


if __name__ == "__main__":
    unittest.main()

