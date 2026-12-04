# AGENTS.md

Instructions for AI coding assistants working on KCT (Key Control Testing). The business gives
test steps, cases and desired results. KCT preprocesses the evidence into structured JSON
(without AI), runs the AI (Gemini or Claude) over the evidence to decide each test step, and
scores the AI's answer against the business's desired results on a bench.

Start with `README.md` (what it does, how to run it). Then read
[architecture.md](.ai/guidelines/architecture.md) (always), and the guideline of the domain you
work on, in `.ai/guidelines/`:

| Guideline | Read it when you work on |
|---|---|
| [architecture.md](.ai/guidelines/architecture.md) | Anything: the Laravel-style layout (Domain, Actions, Queries, Data, Contracts, Providers), `boot()`, routes and controllers, configuration, logging, writing style |
| [cases-and-logic.md](.ai/guidelines/cases-and-logic.md) | The bench: cases with desired results, runs, quote checks, scoring, the `RunResult` contract, the bench app |
| [importing-cases.md](.ai/guidelines/importing-cases.md) | Getting bench cases in: the JSON format and its import rules, evidence upload |
| [evidence-structure.md](.ai/guidelines/evidence-structure.md) | Preprocessing evidence into structured JSON: the parser contract, the PDF parser and its steps, the JSON contract |
| [evidence.md](.ai/guidelines/evidence.md) | Evidence upload, conversion (Word, Excel, email), splitting, working without packages |
| [ai-agents.md](.ai/guidelines/ai-agents.md) | Agents, prompts in `prompts/`, output schemas, providers (fake, Gemini, Claude, replay) |
| [storage.md](.ai/guidelines/storage.md) | The bench repository and its drivers (memory, SQLite; BigQuery later), folders under `storage/` |
| [testing.md](.ai/guidelines/testing.md) | Tests in `tests/Unit` and `tests/Feature`, the fake AI and its fixtures, factories, settings isolation, notebooks |
| [notebooks-and-apps.md](.ai/guidelines/notebooks-and-apps.md) | Notebooks and the Jupyter apps (`BenchApp`, `StructureApp`) |
| [data-and-security.md](.ai/guidelines/data-and-security.md) | What must never be committed or sent anywhere; fake data |

## The layout in one look

```
app/Domain/<Area>/Actions/    one class per change, execute()     kct.bench.launch_run.execute("KC-1")
app/Domain/<Area>/Queries/    reads only                          kct.bench.cases.find("KC-1")
app/Domain/<Area>/Data/       pydantic DTOs                       StructuredDocumentData, Case, RunResult
app/Domain/<Area>/Contracts/  interfaces                          EvidenceInputParser, BenchRepository
app/Providers/                build each domain once              register() -> AiDomain, EvidenceDomain, BenchDomain
bootstrap/app.py              boot() -> App(ai, evidence, bench)
app/Http/Controllers/         thin: call one action or query      routes in routes/api.py
app/Presentation/             Jupyter apps: call actions and queries
tests/Unit/..., tests/Feature/...   mirror app/
```

## The rules that matter most

1. No real ING data and no secrets in the repository; fake data from `factories/` only.
2. Changes go through Actions, reads through Queries; controllers, apps and notebooks only
   call them. Everything is built once by the providers in `boot()`.
3. Tests and every notebook pass, with the fake AI, before any commit:
   `python -m unittest discover tests` and `python scripts/run_notebooks.py`.
4. The bench never sends the desired results to the AI.
5. The evidence parser uses no AI and no packages: the same file always gives the same JSON.
6. Plain English for non-native speakers in code comments, docs and messages.

When a change makes a guideline wrong, update the guideline in the same commit.
