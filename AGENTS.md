# AGENTS.md

Instructions for AI coding assistants working on KCT (Key Control Testing): it turns a
control's documents and evidence into test steps and verdicts, with Gemini or Claude, and
runs a bench that checks whether the AI reproduces the business's results.

Start with `README.md` (what it does, how to run it). Then read the guideline of the domain
you work on, in `.ai/guidelines/`:

| Guideline | Read it when you work on |
|---|---|
| [architecture.md](.ai/guidelines/architecture.md) | Anything: Laravel-style layout, `boot()`, routes and controllers, configuration, logging, writing style |
| [importing-cases.md](.ai/guidelines/importing-cases.md) | Getting cases in: the bench JSON format and its import rules, evidence upload, the SharePoint import |
| [cases-and-logic.md](.ai/guidelines/cases-and-logic.md) | The bench: cases with desired results, runs, quote checks, scoring, the `RunResult` contract, the bench app |
| [testing.md](.ai/guidelines/testing.md) | Tests: the fake AI and its fixtures, factories, settings isolation, notebooks, what must pass |
| [ai-agents.md](.ai/guidelines/ai-agents.md) | Agents, prompts in `prompts/`, output schemas, providers (fake, Gemini, Claude, replay) |
| [interpretation.md](.ai/guidelines/interpretation.md) | Control details and test plan into test steps |
| [evidence.md](.ai/guidelines/evidence.md) | Evidence upload, conversion (Word, Excel, email), splitting, the converter bucket |
| [evidence-structure.md](.ai/guidelines/evidence-structure.md) | Evidence as structured JSON before the check: PDF layout, tables, sections, the JSON contract |
| [assessment.md](.ai/guidelines/assessment.md) | Verdicts per test step, reference checks, the PDF report |
| [storage.md](.ai/guidelines/storage.md) | Database drivers (memory, SQLite, BigQuery), files on local disk or GCS, cleanup |
| [notebooks-and-apps.md](.ai/guidelines/notebooks-and-apps.md) | Notebooks and the Jupyter apps (`KctApp`, `BenchApp`, converter) |
| [data-and-security.md](.ai/guidelines/data-and-security.md) | What must never be committed or sent anywhere; fake data |

## The rules that matter most

1. No real ING data and no secrets in the repository; fake data from `factories/` only.
2. Controllers and apps only call services; services are built once in `bootstrap/app.py`.
3. Tests and every notebook pass, with the fake AI, before any commit:
   `python -m unittest discover tests` and `python scripts/run_notebooks.py`.
4. The bench never sends the desired results to the AI.
5. Plain English for non-native speakers in code comments, docs and messages.

When a change makes a guideline wrong, update the guideline in the same commit.
