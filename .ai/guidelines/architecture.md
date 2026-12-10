# Architecture

KCT is written in Python, structured like a Laravel app (the reference is the owner's Laravel
project: domains, actions, DTOs as in spatie/laravel-data, interfaces, service providers).
Follow this layout for every change; do not add code outside it.

## The layout

```
app/
  Domain/Evidence/
    Actions/                     one class per thing that CHANGES something: execute()
    Queries/                     classes that only READ
    Data/                        pydantic models (DTOs): what goes in and out
    Contracts/                   interfaces (ABCs) other code depends on
    Parsers/Pdf/                 the PDF parser (implements EvidenceInputParser)
    Services/                    implementations of the contracts (bucket, folder, BigQuery, memory) and helpers
    Agents/                      ADK agents and their tools: tools are plain methods that call actions and queries
    Exceptions/__init__.py       the domain's errors
  Providers/evidence_service_provider.py   register(): builds the domain once, picks implementations from settings
  Http/Controllers/              FastAPI controllers: call one action or query
  Http/exception_handlers.py     exception to HTTP status (Laravel: app/Exceptions/Handler.php)
  Presentation/                  the Jupyter app (StructureApp)
  Support/                       config, text helpers
bootstrap/app.py                 boot(): returns App(evidence)
routes/api.py                    routes bound to controller methods, under /api/v1
main.py                          the FastAPI app
tests/Unit/..., tests/Feature/...  tests, mirroring app/ (see testing.md)
notebooks/NN_name.ipynb          notebooks, numbered in order
docs/contracts/                  the JSON KCT hands to other applications
database/migrations/NNN_*.sql    BigQuery tables (./kct.sh migrate; app/Support/bigquery_migrator.py)
scripts/                         migrate.py, run_notebooks.py
agents/<name>/agent.py           the folder ADK loads (root_agent); built from app/Domain/<Area>/Agents/
prompts/<agent name>.md          an agent's instruction
```

Naming: folders under `app/` are PascalCase, modules snake_case (`parse_evidence.py`),
classes PascalCase and named for what they do (`ParseEvidence`, `EvidenceQueries`,
`GcsEvidenceStorage`). DTOs end in `Data` (`StructuredDocumentData`, `ParseResultData`).

## How code is called

```python
from bootstrap.app import boot
kct = boot()                                                   # built once; same object everywhere

kct.evidence.queries.files("KC-0472/")                         # a query
result = kct.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")   # an action
kct.evidence.queries.results("KC-0472")                        # a query
```

- **Actions** change something (files, the results table). One public method, `execute(...)`.
  They get what they need in `__init__`; they never call `boot()`.
- **Queries** only read.
- **Data** classes are pydantic models. Pass Data objects between layers, not loose dicts.
- **Contracts** are ABCs for things with more than one implementation. Code depends on the
  contract; the provider picks the implementation from the settings.
- **Providers** build the domain: `register(config)` returns the frozen `EvidenceDomain`.
- **Controllers** and the **app** only call actions and queries. No logic in them.

## Adding something

| To add | Do |
|---|---|
| A change | `Actions/<verb>_<thing>.py` with `execute()`; register it in the provider; a Feature test |
| A read | a method on `EvidenceQueries` |
| A DTO | `Data/<thing>.py` (pydantic); if it is part of the JSON, regenerate the schema in `docs/contracts/` |
| An implementation of a contract (a Word parser, another storage) | its own module; register it in the provider; tests |
| An HTTP endpoint | a controller method, a route in `routes/api.py`, an exception mapping if new errors appear, a test in `tests/Feature/Http/` |

## Configuration

- All settings are `KCT_*` environment variables, read by `settings()` in
  `app/Support/config.py` into the frozen `Settings` dataclass. `.env` is loaded by the app;
  variables already set win; `KCT_ENV_FILE=""` disables it.
- `settings()` and `boot()` are cached: tests use `tests.support.clean_settings` and clear `boot`.
- A new setting goes into `Settings`, `settings()`, `.env.example` and the README, in the same commit.
- Google packages are imported only when their driver is used, so local work and tests need no cloud.

## Writing

- Code comments, docstrings, docs and messages: plain English for non-native speakers,
  short sentences. Each module starts with a docstring showing how it is used.
- **Simple code a colleague can review line by line.** Prefer what a package already does;
  no clever one-liners, no new abstraction for one caller.
- Every notebook starts with a description: what, why, how to use.

## Control flow: early returns

- Handle the special case first and return (or `continue`) at once; the normal path stays
  at the left margin, without `else`.
- No `if/elif/else` chains that set a variable: return from each branch instead, or move
  the choice into a small function that returns.
- At most two levels of indentation inside a method; a deeper block becomes its own method.
- One thing per line: no `x if a else y` inside a call or an f-string when a plain `if` reads
  easier.

```python
# yes
def pretend(migrator) -> int:
    pending = migrator.pretend()
    if not pending:
        print("Nothing to migrate.")
        return 0
    for name, sql in pending:
        print(f"-- {name}\n{sql}")
    return 0
```

## Comments

- A short comment (one or two sentences) on every method that holds a decision or a rule:
  why it is done this way, not what each line does.
- Name the thresholds as constants at the top of the file, with a comment on what they mean.
- No comments that repeat the code.
