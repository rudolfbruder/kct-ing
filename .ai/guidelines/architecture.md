# Architecture

## Laravel style, in Python

| Laravel | KCT |
|---|---|
| `routes/api.php` | `routes/api.py`: `router.add_api_route(path, controller.method, ...)` under `/api/v1` |
| Controllers | `controllers/*_controller.py`: read the request, call ONE service, return its data. No logic. |
| Services | `services/<domain>/*_service.py`: all the work |
| Service container | `bootstrap/app.py`: `boot()` builds every service once (`lru_cache`), returns the `App` dataclass |
| Repositories | `app/Domain/Storage/Contracts/bench_repository.py` (Protocols) + `drivers/` |
| Filesystem disks | `services/files/disks/` (`local`, `gcs`) |
| Laravel AI SDK | `app/Domain/Ai/` (`Agent`, providers) |
| Spatie Data | pydantic models in `services/<domain>/data.py` |
| Factories | `factories/` (fake data only) |

The API (`routes/api.py`), the notebooks and the Jupyter apps all use `boot()`, so they run
the same code. A new service is added to `App` and built in `boot()`; never build a second
copy somewhere else.

## Domains

| Folder | Domain | Guideline |
|---|---|---|
| `services/control_testing/` | Interpretation: control details + test plan into test steps | `interpretation.md` |
| `app/Domain/Evidence/` | Evidence: upload, conversion, splitting | `evidence.md` |
| `services/assessment/` | Assessment: verdicts per step, report | `assessment.md` |
| `app/Domain/Bench/` | Bench: cases with desired results, runs, scores | `cases-and-logic.md` |
| `services/importing/` | SharePoint import | `importing-cases.md` |
| `app/Domain/Storage/`, `services/files/` | Storage | `storage.md` |
| `app/Domain/Ai/` | Agents and providers | `ai-agents.md` |
| `app/Presentation/` | Notebook blocks and Jupyter apps | `notebooks-and-apps.md` |
| `services/maintenance/` | `CleanupService` (notebook 00) | - |
| `services/playground/` | `AskService`: the "What is 5+2?" smoke test | - |

Words used everywhere (code, logs, docs): **Case**, **Interpretation**, **Evidence**,
**Assessment**, **Report**, and for the bench **case**, **run**, **desired result**,
**citation**, **check**. Do not bring back "Stage 1/2/3".

## Configuration

- All settings are `KCT_*` environment variables, read by `settings()` in
  `app/Support/config.py` into the frozen `Settings` dataclass. `.env` is loaded by the app
  (no python-dotenv); variables already set win; `KCT_ENV_FILE=""` disables it.
- `settings()` is cached: code that changes the environment at run time must call
  `settings.cache_clear()` (see `testing.md`).
- A new setting goes into `Settings`, `settings()`, `.env.example` and the README table
  "Configuration", in the same commit.
- Users change settings at run time on the bench app's Settings screen (`SettingsService`);
  a new setting that is safe to change while running also goes into its `FIELDS`.
- Optional packages (Gemini, Anthropic, BigQuery, GCS, LibreOffice) are imported only when
  used, so the rest runs without them.

## Logging

`bootstrap/logging.py`: logger `kct` writes `storage/logs/app.log` and the console;
`kct.ai.calls` writes one JSON line per agent call to `storage/logs/agents.log` (provider,
model, tokens, time, full output). Log what happened in plain words; never log document
content outside `agents.log`.

## Writing

- Code comments, docstrings, docs and messages: plain English for non-native speakers,
  short sentences. Each module starts with a docstring showing how it is used.
- Every notebook starts with a description: what, why, how to use.
- Keep functions small and named for what they do. No new abstraction for one caller.
