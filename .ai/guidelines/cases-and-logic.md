# Cases and logic (the bench)

The business gives, per case, the test steps, the desired result and reason per step, and the
evidence. The bench runs the AI over the evidence and scores its answer against the desired
one, so prompts and logic can be tuned until they agree. Code: `app/Domain/Bench/`.

```
kct.bench.cases                 CaseQueries   find, list, exists, evidence, evidence_files
kct.bench.runs                  RunQueries    find, list, result, score
kct.bench.create_case           CreateCase.execute(data)
kct.bench.update_case           UpdateCase.execute(reference, data)
kct.bench.archive_case          ArchiveCase.execute(reference, archived=True)   (False restores)
kct.bench.import_cases          ImportCases.execute(path | JSON text | dict)
kct.bench.export_cases          ExportCases.execute(references=None, include_archived=False)
kct.bench.upload_case_evidence  UploadCaseEvidence.execute(reference, [UploadedFile])
kct.bench.start_run             StartRun.execute(reference, label)        -> RunMetadata
kct.bench.execute_run           ExecuteRun.execute(run_id, progress)      -> Run
kct.bench.launch_run            LaunchRun.execute(reference, label, progress) = start + execute
```

All are built once by `app/Providers/bench_service_provider.py`, called from `boot()`. The
notebook, the app and the API call the same objects. Controllers and the app only call
actions and queries; logic goes in actions and `Services/`.

## Rule 1: the desired results never reach the AI

Only `ref` and `description` of each step are sent (`steps_for_prompt` in
`app/Domain/Bench/Services/run_prompts.py`). Never add `desired_*`, the case's desired verdict
or reason, or anything derived from them to a prompt.
`tests/Feature/Bench/test_run_actions.py` (`test_the_desired_results_never_reach_the_ai`)
checks every prompt; keep it passing.

## How a run works (`StartRun`, `ExecuteRun`)

1. `StartRun`: stores a copy of the case (`Run.case`) and the prompts used, with their hash
   (`prompt_hash`, first 12 characters of a SHA-256). Editing the case later does not change
   old runs; `score()` sets `case_changed` when the case differs from the copy.
2. `ExecuteRun`: evidence is converted and split by `EvidenceService` (`units()`, `parts()`).
   Split PDFs keep the real page numbers in the title:
   `"EV-05.pdf (pages 49-98 of 120)"`.
3. One call per part: `BenchFindingsAgent` (`prompts/bench_findings.md`, answer
   `BenchFindings`): per step relevance, summary, citations (document, page, location, quote).
4. Every quote is checked by `QuoteChecker` (`Services/quote_checker.py`) against the documents of that part,
   and gets an ID `p<part>.c<n>`.
5. One call: `BenchVerdictAgent` (`prompts/bench_verdict.md`, answer `BenchVerdict`): result
   per step (`pass`, `fail`, `no_evidence`), the reason, and the IDs of the citations that
   prove it, plus the case verdict. It names IDs only, so it cannot invent new quotes; unknown
   IDs are dropped and logged.
6. Score (`Services/scoring.py`) against the case copy; store everything (`finish_run`).
   Per-step outcomes come from `Services/run_outcomes.py`.

A failed part is stored as failed and the run goes on. Any other error marks the run `failed`
with the error text, then re-raises.

## Quote checks (`app/Domain/Bench/Services/quote_checker.py`)

| Check | Meaning |
|---|---|
| `verified` | The quote is on the cited page (PDF) or in the text (Excel, email) |
| `wrong_page` | The quote is in the document, on another page (`found_page`) |
| `not_found` | Not in the document, or the document was not sent |
| `unverifiable` | A picture, a PDF without text (scan), or no quote |

- Both sides are normalised: lower case, spaces and line breaks collapsed, `|` `*` `` ` `` `#`
  removed, curly quotes and dashes made plain. Table rows that PDF text gives one cell per
  line still match.
- Only our code sets `check`, never the AI.
- Known gap, left alone on purpose: Excel as the builtin PDF wraps narrow cells
  (`RESET_PA|SSWORD`), so a correct quote can come back `not_found`. Do not change the Excel
  conversion without asking.

## Results and scores (`Data/run_result.py`)

- `RunResult` is the contract other applications will get. It has `schema_version`
  (`SCHEMA_VERSION`). Adding a field: raise the minor version. Renaming or removing one: raise
  the major version and add `docs/contracts/run_result.v2.json`. After any change, regenerate
  `docs/contracts/run_result.v1.json` (command in `docs/contracts/README.md`); a test fails
  until it matches.
- `needs_review` is true when a step is `no_evidence` or has no `verified` / `wrong_page`
  citation. The verdict stays as the AI gave it.
- `RunScore` is bench only (production has no desired results): `match` per step,
  `verdict_match`, `evidence_match` (the AI cites a file the business named; names compared
  without folder, extension, case, `_` vs space; `None` when the business named none).
- `CheckCounts` counts each citation once, even when two steps use it.

## Storage

- `BenchRepository` (`app/Domain/Storage/Contracts/bench_repository.py`); drivers in
  `app/Domain/Storage/Drivers/` (`memory_bench_repository.py`, `sqlite_bench_repository.py`);
  picked by `bench_repository()` in `app/Domain/Storage/Services/database_manager.py`.
- `KCT_DB_DRIVER=bigquery`: not built yet. `boot()` still works; the bench raises
  `DatabaseConfigurationError` on first use. See `storage.md` for the rules when building it.
- SQLite tables: `bench_cases`, `bench_case_steps`, `bench_runs` (case copy, prompts, result
  and score as JSON), `bench_run_parts`, and flat `bench_run_steps`, `bench_citations` for
  plain SQL. Keep the flat tables in step with `RunResult`.
- Runs are append-only: a new prompt or model is a new run; never overwrite an old one.
- No migrations yet: after a schema change, delete `storage/database.sqlite`.

## Tuning

- Prompts live in `prompts/bench_findings.md` and `prompts/bench_verdict.md`. A changed prompt
  changes `prompt_hash`, so runs stay comparable by hash and label.
- Change the answer schemas (`Data/answers.py`) and the fake answers
  (`tests/fixtures/fake_ai/bench_*.json`) together.

## The app (`app/Presentation/bench_app.py`, `notebooks/03_bench.ipynb`)

- Tabs, all for the case chosen at the top: 1 Test steps, 2 Run history, 3 Evidence,
  4 New run. Import / export is a header button that switches to a view of its own (it is
  about all cases, not one); the case view and the import view are never shown together.
- Every button calls a plain method (`open_case`, `save_case`, `upload_evidence`, `run`,
  `show_run`, `import_json`, `export_json`, `load_sample`), which calls `kct.bench.*`, so it
  works from code and is tested without a screen.
- Show content in `ipywidgets.HTML` widgets (`_show` replaces the value). Do not display into
  `Output` widgets: VS Code shows that content twice. Only the run's progress bar uses an
  `Output`.
- Errors go through `_safe`: a red note in the app, the traceback in the log.
- Downloads are `data:` links (`_download_link`): they work in JupyterLab and VS Code
  without a server or a file path.
- Not in the app on purpose: archive / restore and comparing two runs.
