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

## Tools and style

- `unittest` only (no pytest). One file per area: `tests/test_<area>.py`.
- Tests never call a real AI and never need the cloud. They pass with no `.env` and with any
  `KCT_*` settings of the person running them.
- A test that needs an optional package skips the whole module when it is missing
  (`raise unittest.SkipTest(...)` after `importlib.util.find_spec`), as `test_bench.py` and
  `test_bench_app.py` do.

## Settings isolation

`app.Support.config.settings()` is cached (`lru_cache`). A test that changes `KCT_*` variables
must clear the cache, or it reads another test's settings (this broke a bench test once):

```python
patcher = mock.patch.dict(os.environ, env, clear=True)
patcher.start()
self.addCleanup(patcher.stop)
settings.cache_clear()
self.addCleanup(settings.cache_clear)
```

`FakeAiTest` in `tests/test_bench.py` does this with the fake AI, a temporary
`KCT_STORAGE_ROOT` and `KCT_ENV_FILE=""`. Reuse it for bench tests. `tests/__init__.py` makes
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

## Fake data

- Only fake data, made by `factories/` (`DocxFactory`, `PdfFactory`, `ExcelFactory`,
  `MsgFactory`, `BenchCaseFactory`, ...). File names end in `_SAMPLE`.
- `make()` gives bytes, `create(folder)` writes files, `BenchCaseFactory().seed(kct)` imports
  the case and uploads its evidence.
- Never commit real evidence, databases, logs, documents or ZIPs:
  `tests/test_repository_hygiene.py` fails. Notebooks are committed without outputs.

## Without packages

`tests/test_without_packages.py` hides python-docx, pypdf, Pillow and reportlab, as on the ING
machine: `mock.patch.dict(sys.modules, hidden())`, which also hides submodules already loaded
(hiding only the top name is not enough).

## What to test for the bench

- Every rule of the case model (`CaseInputTest`) and of import (`created` / `unchanged` /
  `updated`, a bad file changes nothing).
- Every driver the same way (`subTest(driver=...)` over memory and SQLite).
- Quote checks with small PDFs made by reportlab (the `pdf()` helper), text and image
  documents.
- A whole run with the fake AI: results, checks, score, the flat SQL tables.
- That no desired result is in any prompt (spy on `Agent.prompt`).
- `docs/contracts/run_result.v1.json` matches `RunResult` (`ContractTest`).
- The app from code (`tests/test_bench_app.py`): call the button methods, then check widget
  values (for example that content appears once). Expected errors are wrapped in
  `assertLogs("kct", "ERROR")` so the test output stays clean.

## Notebooks

- Every notebook must run top to bottom with the fake AI: `scripts/run_notebooks.py`.
- A notebook starts with a description (what, why, how to use) and is numbered in demo order.
- Clear all outputs before committing.
