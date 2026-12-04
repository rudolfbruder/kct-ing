# Testing

## What must pass

Before every commit and push:

```bash
python -m unittest discover tests        # fake AI, no cloud, no cost
python scripts/run_notebooks.py          # every notebook in order, fake AI, temporary storage
```

Use the project's `.venv` (`.venv/bin/python`). `run_notebooks.py NN` runs only the notebooks
starting with `NN`. A change is not done while either fails; report failures with their
output, never hide them.

## Where tests go

Tests mirror `app/`, Laravel style:

```
tests/
  support.py                     shared helpers: FakeAiTest, case_data, pdf, hidden, ROOT
  Unit/                          one class or module, no boot(), no files beyond a temp folder
    Domain/Bench/                test_case_input.py, test_quote_checker.py, test_scoring.py, ...
    Domain/Evidence/             test_bucket.py, test_evidence_splitter.py, ...
    Domain/Evidence/Parsers/Pdf/ test_pdf_layout.py, test_pdf_evidence_input_parser.py
    Domain/Ai/                   test_providers.py
    Support/                     test_branding.py, test_settings_service.py
  Feature/                       a whole action or flow, through the domain or the API
    Bench/                       test_case_actions.py, test_run_actions.py
    Evidence/                    test_parse_evidence.py
    Http/                        test_api.py (FastAPI TestClient)
    Presentation/                test_bench_app.py, test_structure_viewer.py
    test_boot.py, test_without_packages.py, test_repository_hygiene.py
  fixtures/fake_ai/              answers of the fake AI, one file per agent
```

A new module in `app/Domain/X/Y/z.py` gets `tests/Unit/Domain/X/Y/test_z.py`; a new action
also gets a Feature test. Every test folder has an `__init__.py` (unittest discovery needs it).
Shared helpers go into `tests/support.py`, never imported from another test module.

## Tools and style

- `unittest` only (no pytest).
- Tests never call a real AI and never need the cloud. They pass with no `.env` and with any
  `KCT_*` settings of the person running them.
- A test that needs an optional package skips the whole module when it is missing
  (`raise unittest.SkipTest(...)` after `importlib.util.find_spec`), as the bench tests and
  `test_bench_app.py` do.

## Settings isolation

`app.Support.config.settings()` is cached (`lru_cache`). A test that changes `KCT_*` variables
must clear the cache, or it reads another test's settings:

```python
patcher = mock.patch.dict(os.environ, env, clear=True)
patcher.start()
self.addCleanup(patcher.stop)
settings.cache_clear()
self.addCleanup(settings.cache_clear)
```

`FakeAiTest` in `tests/support.py` does this with the fake AI, a temporary
`KCT_STORAGE_ROOT` and `KCT_ENV_FILE=""`. `self.services(driver)` gives the bench domain
(`kct.bench`) on a temporary SQLite or memory database. A test that uses `boot()` (the API
tests) also calls `boot.cache_clear()` in `setUp` and as cleanup. `tests/__init__.py` makes
sure no test reads the developer's `.env`.

## The fake AI

- `KCT_AI_PROVIDER=fake`: every agent answers from `tests/fixtures/fake_ai/<agent name>.json`
  (or `.md`). See `app/Domain/Ai/Providers/fake.py`:
  - a JSON object: the same answer every time;
  - a JSON list: the items in turn;
  - `{"_match": [{"regex": ..., "answer": ...}], "_default": ...}`: the first rule whose regex
    is found in the prompt, so each evidence part can get its own answer.
- Inside one test: `SomeAgent.fake([...answers])`, then `SomeAgent.stop_faking()`.
- Fake answers must fit the fake evidence. The bench fixtures (`bench_findings.json`,
  `bench_verdict.json`) are written for `BenchCaseFactory`: their quotes are real text of that
  evidence, with one on another page and one made up on purpose, so every quote check is
  covered. Change factory and fixtures together.
- Citation IDs in `bench_verdict.json` (`p1.c1`, ...) depend on the order of the evidence
  parts (files sorted by name, PDFs split at 50 pages).
- To patch an agent inside an action, patch where the action imports it, for example
  `mock.patch("app.Domain.Bench.Actions.execute_run.BenchVerdictAgent.prompt", ...)`.

## Fake data

- Only fake data, made by `factories/` (`DocxFactory`, `PdfFactory`, `ExcelFactory`,
  `MsgFactory`, `BenchCaseFactory`, `StructuredPdfFactory`, ...). File names end in `_SAMPLE`.
- `make()` gives bytes, `create(folder)` writes files, `BenchCaseFactory().seed(kct)` imports
  the case and uploads its evidence (it needs only `kct.bench`).
- Never commit real evidence, databases, logs, documents or ZIPs:
  `tests/Feature/test_repository_hygiene.py` fails. Notebooks are committed without outputs.

## Without packages

`tests/Feature/test_without_packages.py` hides python-docx, pypdf, Pillow and reportlab, as on
the ING machine: `mock.patch.dict(sys.modules, hidden())` (from `tests/support.py`), which also
hides submodules already loaded (hiding only the top name is not enough).

## What to test

- Bench: every rule of the case model (`CaseInputTest`) and of import (`created` /
  `unchanged` / `updated`, a bad file changes nothing); every driver the same way
  (`subTest(driver=...)` over memory and SQLite); a whole run with the fake AI; that no
  desired result is in any prompt (spy on `Agent.prompt`).
- Evidence parser: every structure of `StructuredPdfFactory` (tables A-D, bookmarks and
  headings, repeated lines, pictures, the scan, attachments); the same file gives the same
  JSON; it works without any package.
- Contracts: `docs/contracts/run_result.v1.json` matches `RunResult`;
  `docs/contracts/evidence_structure.v1.json` matches `StructuredDocumentData`.
- The API end to end (`tests/Feature/Http/test_api.py`), with status codes for errors.
- The apps from code: call the button methods, then check widget values. Expected errors are
  wrapped in `assertLogs("kct", "ERROR")` so the test output stays clean.

## Notebooks

- Every notebook must run top to bottom with the fake AI: `scripts/run_notebooks.py`.
- A notebook starts with a description (what, why, how to use) and is numbered in demo order.
- Clear all outputs before committing.
