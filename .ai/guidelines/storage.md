# Storage: database and files

## Database (`KCT_DB_DRIVER`)

| Driver | Where | Notes |
|---|---|---|
| `memory` (default) | the Python process | gone after a restart; for trying things |
| `sqlite` | `KCT_DB_PATH` (default `storage/database.sqlite`) | demos and local work |
| `bigquery` | `KCT_BQ_DATASET` in `KCT_PROJECT_ID` | not built for the bench yet: boots, then raises `DatabaseConfigurationError` on first use |

- The contract is `BenchRepository` (`app/Domain/Storage/Contracts/bench_repository.py`).
  Callers depend on the contract only; `bench_repository()` in
  `app/Domain/Storage/Services/database_manager.py` picks the driver from
  `app/Domain/Storage/Drivers/` (`memory_bench_repository.py`, `sqlite_bench_repository.py`).
- Every driver behaves the same: UUID IDs made in code, newest first, `RecordNotFoundError`
  for unknown IDs. Test each driver the same way (`subTest(driver=...)`).
- Drivers are imported only when used.
- Tables are created on first use (`CREATE TABLE IF NOT EXISTS`). No migrations: after a
  schema change, delete the SQLite file.
- SQLite: lists and nested data as JSON text.

### When the BigQuery driver is built

- Build it from ING's connection examples when the owner shares them, as
  `Drivers/bigquery_bench_repository.py`, implementing `BenchRepository`.
- Write with DML (`INSERT`, `UPDATE`, scripts with `BEGIN TRANSACTION`), never streaming
  inserts: streamed rows cannot be updated for up to 90 minutes, and runs update progress.
- Parameters, never string formatting of values.
- `CLUSTER BY` the column most queries filter on (`case_reference`).
- Roles in ING: BigQuery Job User (project), BigQuery Data Editor (dataset).

## Files

Everything is a local folder under `KCT_STORAGE_ROOT` (default `storage/`):

```
bench/evidences/<reference>/*     evidence of each bench case (KCT_BENCH_EVIDENCES_ROOT)
structure/<file name>/            parsed evidence: structure.json, images/, attachments/
structure_inbox/                  PDFs for notebooks/02_evidence_structure.ipynb
database.sqlite                   the SQLite database (KCT_DB_PATH)
logs/                             app.log, agents.log
```

## Rules

- Nothing under `storage/` is committed (`.gitignore` has `/storage/`, with a leading slash so
  it does not hide `app/Domain/Storage/` on case-insensitive macOS;
  `tests/Feature/test_repository_hygiene.py`).
- Code never deletes outside its own folder. `ParseEvidence` empties only
  `structure/<file name>/` before writing it again.
