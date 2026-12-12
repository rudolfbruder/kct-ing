"""BigQueryMigrator with a fake BigQuery client: order, once only, batches, {dataset}."""
from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from app.Support.bigquery_migrator import MIGRATIONS, BigQueryMigrator


class FakeJob:
    def __init__(self, rows) -> None:
        self.rows = rows

    def result(self):
        return self.rows


class FakeBigQuery:
    """Remembers every SQL; keeps the migrations table in a list."""
    project = "my-project"

    def __init__(self) -> None:
        self.sql = []
        self.migrations = []          # (name, batch)

    def query(self, sql: str) -> FakeJob:
        self.sql.append(sql)
        if sql.startswith("SELECT migration"):
            return FakeJob([{"migration": name} for name, _ in self.migrations])
        if "MAX(batch)" in sql:
            return FakeJob([{"batch": max([b for _, b in self.migrations], default=0) + 1}])
        insert = re.search(r"VALUES \('([^']+)', (\d+)", sql)
        if insert:
            self.migrations.append((insert.group(1), int(insert.group(2))))
        return FakeJob([])


class BigQueryMigratorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        (self.folder / "002_b.sql").write_text("CREATE TABLE `{dataset}.b` (x INT64);")
        (self.folder / "001_a.sql").write_text("CREATE TABLE `{dataset}.a` (x INT64);")
        self.client = FakeBigQuery()
        self.migrator = BigQueryMigrator(self.client, "kct", self.folder)

    def test_runs_each_file_once_in_order_with_the_dataset(self) -> None:
        self.assertEqual(self.migrator.migrate(), ["001_a", "002_b"])
        self.assertIn("CREATE TABLE `my-project.kct.a` (x INT64);", self.client.sql)
        self.assertEqual(self.migrator.migrate(), [])
        self.assertEqual(self.client.migrations, [("001_a", 1), ("002_b", 1)])

    def test_new_files_run_in_the_next_batch(self) -> None:
        self.migrator.migrate()
        (self.folder / "003_c.sql").write_text("ALTER TABLE `{dataset}.a` ADD COLUMN y STRING;")
        self.assertEqual(self.migrator.status(), [("001_a", True), ("002_b", True), ("003_c", False)])
        self.assertEqual([name for name, _ in self.migrator.pretend()], ["003_c"])
        self.migrator.migrate()
        self.assertEqual(self.client.migrations[-1], ("003_c", 2))

    def test_the_real_migrations(self) -> None:
        names = [f.stem for f in sorted(MIGRATIONS.glob("*.sql"))]
        self.assertEqual(names[:3], ["001_create_cases_table", "002_create_test_steps_table",
                                     "003_create_test_plans_table"])
        # A migration makes a table, or adds columns to one; it never drops anything.
        for file in MIGRATIONS.glob("*.sql"):
            sql = file.read_text()
            self.assertNotIn("DROP ", sql.upper(), file.name)
            if "ALTER TABLE" in sql:
                self.assertIn("ADD COLUMN IF NOT EXISTS", sql, file.name)
                continue
            self.assertIn("CREATE TABLE IF NOT EXISTS `{dataset}.", sql, file.name)
            self.assertIn("CLUSTER BY case_id", sql, file.name)


if __name__ == "__main__":
    unittest.main()
