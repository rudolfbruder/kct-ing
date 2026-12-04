# Storage: database and files

## Database (`KCT_DB_DRIVER`)

| Driver | Where | Notes |
|---|---|---|
| `memory` (default) | the Python process | gone after a restart; for trying things |
| `sqlite` | `KCT_DB_PATH` (default `storage/database.sqlite`) | demos and local work; notebooks 04-06 need it |
| `bigquery` | `KCT_BQ_DATASET` in `KCT_PROJECT_ID`, `KCT_BQ_LOCATION` | ING; tested there, not locally |

- Contracts (Protocols) in `app/Domain/Storage/Contracts/bench_repository.py`:
  `CaseInterpretationRepository`, `AssessmentRepository`, `BenchRepository`. Callers depend on
  the contract only; `manager.py` picks the driver (`repository()`, `bench_repository()`).
- Every driver behaves the same: UUID IDs made in code (BigQuery has no auto-increment),
  newest first, `RecordNotFoundError` for unknown IDs. Test each driver the same way.
- Drivers are imported only when used, so SQLite runs without `google-cloud-bigquery`.
- Tables are created on first use (`CREATE TABLE IF NOT EXISTS`). No migrations: after a
  schema change, delete the SQLite file or drop the BigQuery tables. A column added later to
  a table that already exists is added with `ALTER TABLE` on start (see `sqlite_assessments.py`).
- SQLite: lists and nested data as JSON text. BigQuery: `ARRAY<STRING>` or JSON text in
  `STRING`.

### BigQuery rules

- Write with DML (`INSERT`, `UPDATE`, scripts with `BEGIN TRANSACTION`), never streaming
  inserts: streamed rows cannot be updated for up to 90 minutes, and runs update progress.
- Parameters, never string formatting of values.
- `CLUSTER BY` the column most queries filter on (`case_reference`, `assessment_id`).
- Roles in ING: BigQuery Job User (project), BigQuery Data Editor (dataset).
- The bench has no BigQuery driver yet: build it from ING's connection examples when the
  owner shares them, on the pattern of `bigquery.py` / `bigquery_assessments.py`.

## Files (`KCT_FILES_DRIVER`)

`FileService` (`services/files/file_service.py`) on a disk from `services/files/disks/`:
`local` (under `KCT_STORAGE_ROOT`, default `storage/`) or `gcs` (`KCT_GCS_BUCKET`,
`KCT_GCS_PREFIX`). Same layout on both:

```
uploads/<case>/<kind>/*.pdf     control details and test plan
outputs/<case>/*                summaries, interpretation JSON, assessment PDFs
```

Evidence is separate: `KCT_EVIDENCES_ROOT` (assessment) and `KCT_BENCH_EVIDENCES_ROOT`
(bench), local folders. Imports: `storage/imports/`. Logs: `storage/logs/`.

## Rules

- Nothing under `storage/` is committed (`.gitignore`, `tests/test_repository_hygiene.py`).
- Cleaning up goes through `CleanupService` (`services/maintenance/cleanup_service.py`,
  notebook 00): it shows a plan first, then deletes exactly that.
