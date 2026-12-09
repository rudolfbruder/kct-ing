"""BigQueryMigrator: runs the SQL files in database/migrations/ once each, in order (Laravel: php artisan migrate).

    migrator = BigQueryMigrator(client, "my-project.kct")
    migrator.status()        [("001_create_cases_table", True), ("002_...", False), ...]
    migrator.migrate()       runs the files not run yet; returns their names
    migrator.pretend()       the SQL it would run, without running it

Each file is one or more SQL statements; `{dataset}` in it becomes the dataset (project.dataset).
What has run is recorded in the table `migrations` of the same dataset (made on first use),
with a batch number, like Laravel. The dataset itself must exist.

There is no rollback: BigQuery tables are append only here. To change a table, add a new
file (ALTER TABLE ... ADD COLUMN ...), never edit a file that has run.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

MIGRATIONS = Path(__file__).resolve().parents[2] / "database" / "migrations"


class BigQueryMigrator:
    def __init__(self, client, dataset: str, folder: Path = MIGRATIONS) -> None:
        self.client = client
        self.dataset = dataset if "." in dataset else f"{client.project}.{dataset}"
        self.folder = Path(folder)

    def files(self) -> List[Path]:
        return sorted(self.folder.glob("*.sql"))

    def sql(self, file: Path) -> str:
        return file.read_text(encoding="utf-8").replace("{dataset}", self.dataset)

    def ran(self) -> List[str]:
        self._query(f"CREATE TABLE IF NOT EXISTS `{self.dataset}.migrations` "
                    f"(migration STRING NOT NULL, batch INT64 NOT NULL, ran_at TIMESTAMP NOT NULL)")
        return [row["migration"] for row in self._query(f"SELECT migration FROM `{self.dataset}.migrations`")]

    def status(self) -> List[Tuple[str, bool]]:
        done = set(self.ran())
        return [(file.stem, file.stem in done) for file in self.files()]

    def pretend(self) -> List[Tuple[str, str]]:
        done = set(self.ran())
        return [(file.stem, self.sql(file)) for file in self.files() if file.stem not in done]

    def migrate(self) -> List[str]:
        done = set(self.ran())
        todo = [file for file in self.files() if file.stem not in done]
        if not todo:
            return []
        rows = list(self._query(f"SELECT IFNULL(MAX(batch), 0) + 1 AS batch FROM `{self.dataset}.migrations`"))
        batch = rows[0]["batch"]
        for file in todo:
            self._query(self.sql(file))
            self._query(f"INSERT INTO `{self.dataset}.migrations` (migration, batch, ran_at) "
                        f"VALUES ('{file.stem}', {int(batch)}, CURRENT_TIMESTAMP())")
        return [file.stem for file in todo]

    def _query(self, sql: str):
        return self.client.query(sql).result()
