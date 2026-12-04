# Architecture

KCT is written in Python, structured like a Laravel app (the reference is the owner's Laravel
project: domains, actions, DTOs as in spatie/laravel-data, service providers). Follow this
layout for every change; do not add code outside it.

## The layout

```
app/
  Domain/<Area>/                 one folder per domain: Ai, Bench, Evidence, Storage
    Actions/                     one class per thing that CHANGES something: execute()
    Queries/                     classes that only READ: find, list, ...
    Data/                        pydantic models (DTOs): what goes in and out
    Contracts/                   abstract classes (interfaces) other code depends on
    Services/                    helpers the actions share (no state of their own besides config)
    Agents/                      AI agents of the domain (see ai-agents.md)
    Parsers/, Drivers/, Providers/   implementations of a contract, one folder per kind
    Exceptions/__init__.py       the domain's errors
  Providers/<area>_service_provider.py   register(): builds the domain once (Laravel: service provider)
  Http/Controllers/              FastAPI controllers: read the request, call one action or query
  Http/exception_handlers.py     exception to HTTP status (Laravel: app/Exceptions/Handler.php)
  Presentation/                  Jupyter apps and notebook helpers (BenchApp, structure viewer)
  Support/                       code used by every domain: config, settings, branding, clock, text, Pdf/
bootstrap/app.py                 boot(): calls every provider, returns App(ai, evidence, bench)
bootstrap/logging.py             logging setup
routes/api.py                    routes bound to controller methods, under /api/v1
main.py                          the FastAPI app
factories/                       fake data (tests, notebooks)
prompts/<agent name>.md          instructions of each agent
tests/Unit/..., tests/Feature/...  tests, mirroring app/ (see testing.md)
notebooks/NN_name.ipynb          demo notebooks, numbered in order
docs/contracts/                  JSON contracts KCT hands to other applications
```

Naming: folders under `app/` are PascalCase (`Domain/Evidence/Actions/`), modules are
snake_case (`parse_evidence.py`), classes are PascalCase and named for what they do
(`ParseEvidence`, `CaseQueries`, `PdfEvidenceInputParser`). DTO classes end in `Data` when
they describe a document or payload (`StructuredDocumentData`, `TableBlockData`); older bench
models keep their names (`Case`, `Run`, `RunResult`).

## How code is called

```python
from bootstrap.app import boot
kct = boot()                                     # built once (lru_cache); same object everywhere

kct.ai.ask.execute("What is 5+2?")               # an action
kct.bench.import_cases.execute(path)             # an action
kct.bench.cases.find("KC-0472")                  # a query
kct.evidence.parse_evidence.execute(pdf_path)    # returns StructuredDocumentData
```

- **Actions** change something (database, files) or call the AI. One public method,
  `execute(...)`. They get what they need in `__init__` (other actions, queries, the
  repository); they never call `boot()`.
- **Queries** only read. They never write and never call the AI.
- **Services** are shared helpers that actions use (`EvidenceService`, `QuoteChecker`,
  `run_prompts`). They are not on `kct` unless a notebook needs them directly.
- **Data** classes are pydantic models. Validate at the edge (input from JSON, the AI, the
  API) and pass Data objects inside; do not pass loose dicts between layers.
- **Contracts** are ABCs for things with more than one implementation (a parser per file
  type, a repository per database). Code depends on the contract, `boot()` picks the
  implementation.
- **Providers** (`app/Providers/`) build a domain: `register(...)` returns a frozen dataclass
  (`AiDomain`, `EvidenceDomain`, `BenchDomain`) with its actions and queries as attributes.
  `bootstrap/app.py` calls them in order and passes what one domain needs from another.
- **Controllers** and **apps** (`app/Presentation/`) only call actions and queries on
  `boot()` (or the `kct` they were given). No logic in them.

The API, the notebooks and the Jupyter apps all use `boot()`, so they run the same code.
A new action is built in its domain's provider and added to the domain dataclass; never build
a second copy somewhere else.

## Adding something

| To add | Do |
|---|---|
| A change (save, run, convert) | `app/Domain/<Area>/Actions/<verb>_<thing>.py` with `class VerbThing: execute()`; register it in the provider; a Feature test |
| A read | a method on the domain's Queries class, or a new `Queries/<thing>_queries.py` |
| A DTO | `app/Domain/<Area>/Data/<thing>.py` (pydantic); if it is a contract, regenerate its JSON Schema in `docs/contracts/` |
| An implementation of a contract | its own module under `Parsers/`, `Drivers/` or `Providers/`; register it in the provider |
| An HTTP endpoint | a controller method in `app/Http/Controllers/`, a route in `routes/api.py`, an exception mapping if new errors appear, a test in `tests/Feature/Http/` |
| A domain | `app/Domain/<Area>/...`, `app/Providers/<area>_service_provider.py`, a field on `App` in `bootstrap/app.py`, a guideline here |

## Domains

| Folder | Domain | Guideline |
|---|---|---|
| `app/Domain/Bench/` | Cases with desired results, runs, quote checks, scores | `cases-and-logic.md`, `importing-cases.md` |
| `app/Domain/Evidence/` | Evidence upload, conversion, splitting; parsing into structured JSON | `evidence.md`, `evidence-structure.md` |
| `app/Domain/Ai/` | Agents, providers, the ask smoke test | `ai-agents.md` |
| `app/Domain/Storage/` | The bench repository and its drivers | `storage.md` |
| `app/Presentation/` | Jupyter apps and notebook helpers | `notebooks-and-apps.md` |

Words used everywhere (code, logs, docs): **case**, **test step**, **desired result**,
**evidence**, **run**, **citation**, **check**, **verdict**, **structured document**.

## Configuration

- All settings are `KCT_*` environment variables, read by `settings()` in
  `app/Support/config.py` into the frozen `Settings` dataclass. `.env` is loaded by the app
  (no python-dotenv); variables already set win; `KCT_ENV_FILE=""` disables it.
- `settings()` is cached: code that changes the environment at run time must call
  `settings.cache_clear()` (see `testing.md`).
- A new setting goes into `Settings`, `settings()`, `.env.example` and the README table
  "Configuration", in the same commit. Remove a setting from all of them when nothing reads it.
- Users change settings at run time on the bench app's Settings screen (`SettingsService`);
  a new setting that is safe to change while running also goes into its `FIELDS`, and
  `settings_service.refresh(kct)` passes it to the objects `boot()` built.
- Optional packages (Gemini, Anthropic, BigQuery, LibreOffice, python-docx, ...) are imported
  only when used, so the rest runs without them.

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
