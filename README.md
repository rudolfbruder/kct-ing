# KCT

Key Control Testing helper. The business gives, per control, the test steps, the result
each step should get and the evidence. KCT runs Gemini or Claude over the evidence, checks
every quote the AI gives against the documents, and compares the AI's answer with the
business's answer. That is the **bench**: prompts and logic are tuned on it until the AI
reproduces the business's results.

The parts, in the words used everywhere in this project (code, logs, docs):

| Part | What it does |
|---|---|
| **Bench** | Cases with test steps and desired results; runs of the AI over the evidence; quote checks; scores per step and per case |
| **Evidence** | Upload per case; Word, Excel and Outlook emails converted for the AI; big files split into parts |
| **Evidence structure** | A PDF turned into structured JSON (sections, paragraphs, tables, pictures, attachments), without AI, before the effectiveness check |
| **AI providers** | `fake`, `gemini`, `anthropic` (Claude) and `replay`, chosen by one setting |
| **Storage** | `memory` (nothing stored) or `sqlite` |
| **API** | A small HTTP API over the same code |

## The notebooks in order

Open the notebooks in `notebooks/` and run them by number (Run All in each). Everything runs
with the fake AI unless `.env` says otherwise. Set `KCT_DB_DRIVER=sqlite` in `.env` so cases
and runs are still there after the kernel restarts.

| # | Notebook | Shows |
|---|---|---|
| 01 | `01_setup.ipynb` | Python and packages are fine, settings, AI smoke test ("What is 5+2?"), SQLite check, tests, API start and stop |
| 02 | `02_evidence_structure.ipynb` | A PDF as JSON (sections, paragraphs, tables, pictures, attachments) without AI, shown as a tree; at the end an app to parse any PDF |
| 03 | `03_bench.ipynb` | A case with the business's desired results, a run of the AI over its evidence, result vs desired per step with checked quotes, all runs; at the end the bench as a clickable app |

Each notebook starts with a description: what it does, why, and how to use it.

## The bench app (Jupyter)

The last cell of `notebooks/03_bench.ipynb` shows the bench as an app inside Jupyter
(`BenchApp` in `app/Presentation/bench_app.py`). It needs no web server and no open port, so
it works on a machine where no web page can be opened. Pick a case at the top, then use the
tabs:

| Tab | What you do |
|---|---|
| 1 Test steps | The steps with their desired results and the last run's result. **+ New case** in the case list, **Edit** |
| 2 Run history | Every run of the case; pick one to see the result vs desired per step, with checked quotes |
| 3 Evidence | The case's evidence files; add more |
| 4 New run | Start a run, with a live progress bar |

Two buttons at the top:

- **Import / export**: all cases as JSON, in and out (the format is in "Bench").
- **Settings**: AI provider (fake or Gemini) and model, Google Cloud project (found from your
  Google login when empty) and region (EU regions prefilled; **Find models** lists the Gemini
  models of the region), Word engine (only the installed ones), PDF splitting. **Apply** uses
  them in this session; **Apply and save to .env** also writes them to `.env`; **Test AI: What
  is 5+2?** applies them and asks the AI one small question. API keys are never shown or saved
  (`app/Support/settings_service.py`).

Every button calls a plain method of `BenchApp` (`open_case`, `save_case`, `upload_evidence`,
`run`, `show_run`, ...), so the same work can be done from code. The work itself is done by
the bench actions and queries (`kct.bench.*`), as everywhere else.

## Ways to run it

| Where | Needs | API | Notebooks |
|---|---|---|---|
| Docker on your computer | Docker Desktop only | `docker compose up api` | `docker compose up jupyter`, or VS Code |
| Python on your computer | Python 3.9+ | `uvicorn main:app ...` | `jupyter lab`, or VS Code |
| Vertex AI Workbench (ING, or a personal project) | A workbench instance | Terminal in JupyterLab | JupyterLab, or VS Code if allowed |

Try everything first without any cloud access: `KCT_AI_PROVIDER=fake`. The smoke test is
`./kct.sh ask` or Step 5 of `notebooks/01_setup.ipynb`, both asking "What is 5+2?". In fake
mode the answer is always `5 + 2 = 7.`; with a real provider you also see which model answered
and how many tokens it used.

### Setup with play buttons: `notebooks/01_setup.ipynb`

Prefer JupyterLab to a terminal? Open `notebooks/01_setup.ipynb` and press ▶ on each cell, top
to bottom. It checks Python and the packages, installs what is missing, shows the settings,
asks "What is 5+2?", checks SQLite, runs the tests, and starts and stops the API. Settings go
in its first cell; Step 1b writes them into `.env`.

### One script for all commands: `kct.sh`

The same from a terminal. In a JupyterLab terminal, from the project folder:

```bash
chmod +x kct.sh              # once
./kct.sh install             # notebook packages, only what is missing
./kct.sh install --api       # plus the API packages
./kct.sh install --claude    # plus Claude (anthropic[vertex])
./kct.sh check               # what is installed, which settings are active
./kct.sh ask                 # smoke test: "What is 5+2?"
./kct.sh sqlite              # check SQLite works (writes storage/sqlite_test.sqlite)
./kct.sh api                 # start the API on port 8000 (./kct.sh api 8010 for another)
./kct.sh curl                # in a second terminal: call /health and list the bench cases
./kct.sh test                # run the tests
```

It loads `.env` when there is one. Without `.env` it runs in fake mode. For an internal pip
mirror: `export KCT_PIP_INDEX=<mirror-url>` before `./kct.sh install`.

## Run with Docker (no local Python needed)

1. Install Docker Desktop and start it.
2. Optional: `cp .env.example .env` and fill it in. Without `.env` everything runs in fake
   mode. Docker Compose reads `.env` itself; no `source` needed.
3. Build once (again after changing `requirements.txt`):

   ```bash
   docker compose build
   ```

4. Start what you need, from the project folder:

   ```bash
   docker compose up api        # http://localhost:8000/docs
   docker compose up jupyter    # http://localhost:8888, open notebooks/01_setup.ipynb
   docker compose up            # both
   ```

5. Stop with Ctrl+C, or `docker compose down`.

Port taken (for example by `php artisan serve` on 8000)? Pick others, on the command line or
in `.env`:

```bash
KCT_API_PORT=8010 KCT_JUPYTER_PORT=8890 docker compose up
```

The project folder is mounted into the containers, so code changes apply without a rebuild
(the API reloads by itself; in Jupyter restart the kernel), and `storage/` lands in your
project folder as usual.

Google credentials for Gemini or Claude on Vertex AI: the containers read your gcloud login
from `~/.config/gcloud`. Log in once on your computer. Without a local gcloud, log in through
a container instead:

```bash
docker run --rm -it -v ~/.config/gcloud:/root/.config/gcloud \
  gcr.io/google.com/cloudsdktool/google-cloud-cli:stable \
  gcloud auth application-default login
```

## Run with Python

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt      # skip what the workbench already has
pip install jupyterlab               # only for notebooks outside a workbench
cp .env.example .env                 # then fill it in
```

The app reads `.env` from the project folder by itself (API, notebooks, `kct.sh`). Variables
already set in the shell or in a notebook cell win over it. `KCT_ENV_FILE=<path>` reads another
file; `KCT_ENV_FILE=` turns it off.

No vim or nano needed to edit it: in JupyterLab use **File > Open from Path...** and type
`.env` (**View > Show Hidden Files** shows dot files), or run Step 1b of
`notebooks/01_setup.ipynb`, or use **Settings > Apply and save to .env** in the bench app.

Gemini and Claude on Vertex AI use Google Application Default Credentials. On a Vertex AI
Workbench this works out of the box; elsewhere run `gcloud auth application-default login`.

API:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Open http://localhost:8000/docs (interactive docs, try every endpoint there), or see "API"
below for `curl` examples.

Notebooks: run `jupyter lab` in the project folder and open `notebooks/01_setup.ipynb`. The
notebooks call the domains directly, so the API does not need to be running.

## Run on Windows

Works the same, with three differences:

- `kct.sh` is a bash script and does not run in the Windows command prompt or PowerShell. Use
  `notebooks/01_setup.ipynb` instead (it does the same), or Git Bash.
- Python commands:
  ```bat
  py -m venv .venv
  .venv\Scripts\activate
  pip install -r requirements.txt
  ```
  `.env` needs no exporting: the app reads it itself.
- Gemini needs a Google login on the laptop: install the Google Cloud CLI for Windows and run
  `gcloud auth application-default login` once. If that is not allowed, ask the platform team
  how laptops reach Vertex AI.

## Run on Vertex AI Workbench (as in ING)

Docker is for your own computer only. In ING there is no Docker: the workbench already has
Python and JupyterLab, and you install the few packages with pip.

What to install in ING, and what not:

| Package | Needed for | Install? |
|---|---|---|
| Python 3.9+, JupyterLab, `sqlite3` | Everything | No: on the workbench already (`sqlite3` is part of Python) |
| `pydantic` | Everything | Usually there already; must be version 2.x (`pip install --user "pydantic>=2"` if 1.x) |
| `google-genai` | Gemini (`KCT_AI_PROVIDER=gemini`) | Yes, if missing |
| `ipywidgets` | The apps in notebooks 02 and 03 | Usually there with Jupyter; else yes |
| `openpyxl` | Excel evidence | Yes, if missing |
| `extract-msg` | Outlook email evidence (`.msg`). GPL-3.0 | Yes, if missing; check the license with ING first |
| `python-docx`, `reportlab` | Word to PDF with the `python` engine | Optional: without them the `builtin` engine is used (see "Without python-docx, pypdf, Pillow or reportlab") |
| `pypdf` | Splitting large evidence PDFs | Optional: without it `app/Support/Pdf/pdf_lite.py` is used |
| `fastapi`, `uvicorn`, `python-multipart` | Only the API | Only if you run the API |
| `anthropic[vertex]` | Only Claude | Only if you use Claude |
| `httpx` | Only the API tests | Only if you run the tests |

1. Open the workbench's JupyterLab and clone or upload the project folder.
2. In a JupyterLab terminal, from the project folder:

   ```bash
   ./kct.sh check               # what is there and what is missing
   ./kct.sh install             # notebook packages, only the missing ones
   ./kct.sh install --api       # only for the API
   ```

   No PyPI access? Set the internal mirror first: `export KCT_PIP_INDEX=<mirror-url>`.
   After installing, restart the notebook kernel.
3. Notebooks: open `notebooks/01_setup.ipynb`. It reads `.env`; or set the variables in its
   Step 1, before `boot()`:

   ```python
   os.environ["KCT_AI_PROVIDER"] = "gemini"
   os.environ["KCT_PROJECT_ID"] = "<project>"
   ```

   Settings are read once per kernel, so after changing a variable restart the kernel
   (Kernel > Restart Kernel).
4. API: in a JupyterLab terminal run `./kct.sh api` (or
   `uvicorn main:app --host 0.0.0.0 --port 8000`; it reads `.env` itself), or use Step 8 of
   `notebooks/01_setup.ipynb`. Open it through the JupyterLab proxy:
   `https://<workbench-url>/proxy/8000/docs`.

## Notebooks in VS Code

What you need:

1. VS Code with two extensions: **Python** and **Jupyter** (both by Microsoft).
2. A Python kernel that has the project's packages. One of:
   - **Docker** (no local Python): run `docker compose up jupyter`, then in VS Code open a
     notebook, click **Select Kernel** (top right) > **Existing Jupyter Server**, enter
     `http://localhost:8888`, and pick **Python 3**.
   - **Local Python**: create `.venv` as in "Run with Python", also `pip install ipykernel`,
     then **Select Kernel** > **Python Environments** > `.venv`.
3. Open the project folder itself in VS Code (File > Open Folder), so the notebooks find
   `app/` and `bootstrap/`.
4. Settings: the notebooks read the project's `.env` themselves; values set in a notebook cell
   before `boot()` win over it.
5. Google credentials: `gcloud auth application-default login` on your computer (or the Docker
   command above). Not needed in fake mode.

In ING, VS Code would have to reach the Vertex AI Workbench instead of a local kernel. Ask the
platform team first whether that is allowed and how (the workbench's Code editor, Remote - SSH,
or a remote Jupyter server URL), whether the extensions may be installed, which project and
region to use, and where data may be stored (until then keep `KCT_DB_DRIVER=memory`).

## Testing on a personal Google Cloud project

Before ING approves anything, the same code runs on a private Google Cloud project with a few
euros of credit. Use only fake documents there (see "Fake evidence: factories"), never real
ING documents or evidence.

1. In the Google Cloud console create a project and link billing (the credit). Set a budget
   alert under Billing > Budgets & alerts, for example at 5 EUR.
2. Enable the Vertex AI API: APIs & Services > Enable APIs and services > "Vertex AI API".
3. Pick where to run it:
   - **Your computer, with Docker** (cheapest; only model calls are billed). Log in with the
     Docker command in "Run with Docker", then put this in `.env` and run `docker compose up`:

     ```bash
     KCT_AI_PROVIDER=gemini
     KCT_PROJECT_ID=<project>
     KCT_LOCATION=europe-west4
     ```

   - **Cloud Shell** (free, nothing to install): clone the project, `pip install -r
     requirements.txt`, export the three variables and run `uvicorn main:app --port 8080`;
     open it with Web Preview on port 8080 and add `/docs`.
   - **Vertex AI Workbench**, closest to ING: Vertex AI > Workbench > Create new, smallest
     machine type, then follow "Run on Vertex AI Workbench". A workbench is billed per hour
     while it runs, so stop it when you are done.
4. Smoke test with `./kct.sh ask` or Step 5 of `notebooks/01_setup.ipynb` first: a question
   costs a fraction of a cent. A bench run makes one call per evidence part plus one verdict
   call, so its cost depends on the size of the evidence. `storage/logs/agents.log` has the
   token counts of each call; set `KCT_PRICE_INPUT_PER_MTOK` and `KCT_PRICE_OUTPUT_PER_MTOK` to
   see the cost of each run.

Start with Gemini. Claude needs extra steps: enable the model in Vertex AI Model Garden and
check its region.

## Choosing the AI provider

Set `KCT_AI_PROVIDER`; every agent then runs on that provider. Nothing else changes.

| `KCT_AI_PROVIDER` | Runs on | Needs |
|---|---|---|
| `gemini` (default) | Gemini on Vertex AI | `KCT_PROJECT_ID` (or a Google login that names a project), `google-genai` |
| `anthropic` | Claude on Vertex AI (`KCT_ANTHROPIC_PLATFORM=vertex`) or the Anthropic API (`api`) | `KCT_PROJECT_ID` or `ANTHROPIC_API_KEY`, `anthropic[vertex]` |
| `fake` | Fixture files in `tests/fixtures/fake_ai/` | nothing |
| `replay` | Real answers recorded earlier with `KCT_AI_RECORD=<name>`, from `demo/recordings/<name>/` (`KCT_AI_REPLAY`) | a recording |

`KCT_AI_MODEL` picks the model, for example `gemini-2.5-pro`, `claude-opus-5-5` or
`claude-sonnet-5-5`. Which Claude models your project can use depends on what is enabled in
Vertex AI Model Garden; check there, and check the region (`KCT_ANTHROPIC_REGION`) the model is
offered in.

When `KCT_PROJECT_ID` is empty, Gemini and Claude on Vertex AI use the project of your Google
login (`GOOGLE_CLOUD_PROJECT`, the gcloud config, or the workbench's own project).

### Fake mode

```bash
KCT_AI_PROVIDER=fake KCT_STORAGE_ROOT=/tmp/kct uvicorn main:app --port 8000 --reload
```

Each agent answers with `tests/fixtures/fake_ai/<agent name>.json|md` (`ask.md`,
`bench_findings.json`, `bench_verdict.json`). The answers fit the fake bench case
`KC-0472-SAMPLE` whatever you upload, but the rest runs as it would with a real model: files
are stored and converted, answers are validated against the schema, quotes are checked,
everything is logged, and a token limit that is too low fails the same way.

`KCT_FAKE_DELAY=1-3` waits a random 1 to 3 seconds per fake answer, so the apps' progress bars
show as with a real model. Empty means no wait (the tests).

### Record and replay

`KCT_AI_RECORD=<name>` saves every real answer under `demo/recordings/<name>/`.
`KCT_AI_PROVIDER=replay` with `KCT_AI_REPLAY=<name>` answers with those recordings later,
without network and without cost.

## Configuration

All settings are environment variables, read once by `app/Support/config.py` (from `.env` or
the environment). `.env.example` lists them with comments.

| Variable | Default | Meaning |
|---|---|---|
| `KCT_AI_PROVIDER` | `gemini` | `gemini`, `anthropic`, `fake` or `replay` |
| `KCT_AI_MODEL` | per provider | Model name. Defaults: `gemini-2.5-pro`, `claude-opus-5-5` |
| `KCT_TEMPERATURE` | `0` | Gemini sampling temperature. Not sent to Claude: current Claude models reject sampling parameters |
| `KCT_ASSESSMENT_MAX_TOKENS` | `32768` | Output limit per evidence part (bench agent `bench_findings`) |
| `KCT_VERDICT_MAX_TOKENS` | `32768` | Output limit of the verdict call (bench agent `bench_verdict`) |
| `KCT_PRICE_INPUT_PER_MTOK`, `KCT_PRICE_OUTPUT_PER_MTOK` | `0`, `0` | Prices per million tokens, to show each run's cost; take them from the Vertex AI pricing page. `0` shows tokens only |
| `KCT_PROJECT_ID` | | Google Cloud project. Empty: the project of your Google login |
| `KCT_LOCATION` | `europe-west4` | Gemini region |
| `KCT_ANTHROPIC_PLATFORM` | `vertex` | `vertex` or `api` |
| `KCT_ANTHROPIC_REGION` | `europe-west1` | Claude on Vertex AI region |
| `ANTHROPIC_API_KEY` | | Only with `KCT_ANTHROPIC_PLATFORM=api` |
| `KCT_DB_DRIVER` | `memory` | Database: `memory` (nothing stored) or `sqlite`. `bigquery` is accepted, but the bench has no BigQuery tables yet |
| `KCT_DB_PATH` | `<storage>/database.sqlite` | SQLite file |
| `KCT_BQ_DATASET` | | BigQuery dataset, for later |
| `KCT_STORAGE_ROOT` | `./storage` | Logs, the SQLite file, bench evidence, parsed evidence |
| `KCT_BENCH_EVIDENCES_ROOT` | `<storage>/bench/evidences` | Evidence of the bench cases, one folder per case reference |
| `KCT_DOCX_ENGINE` | `auto` | Word to PDF: `auto` (LibreOffice when installed, else `python`, else `builtin`), `libreoffice`, `python`, `builtin` |
| `KCT_PDF_MAX_PAGES` | `50` | Evidence PDFs with more pages are split into parts |
| `KCT_PDF_MAX_MB` | `20` | Evidence PDFs (or parts) bigger than this are split further |
| `KCT_PDF_OVERLAP_PAGES` | `2` | Pages repeated at each cut, so nothing is lost at a page break |
| `KCT_EVIDENCE_MAX_TOKENS` | `300000` | Estimated tokens per part; bigger evidence is split |
| `KCT_FAKE_DELAY` | | Fake AI only: seconds to wait per answer, e.g. `1-3` |
| `KCT_AI_RECORD` | | Save every real answer under `demo/recordings/<name>/` |
| `KCT_AI_REPLAY` | `demo` | Recording used by `KCT_AI_PROVIDER=replay` |
| `KCT_RECORDINGS_ROOT` | `./demo/recordings` | Where recordings are kept |
| `KCT_BRAND_NAME`, `KCT_BRAND_LOGO` | `ING`, `./branding/logo.png` | Brand in the notebooks and apps (see "Branding") |
| `KCT_PROMPTS_ROOT` | `./prompts` | Agent instructions |
| `KCT_FIXTURES_ROOT` | `./tests/fixtures/fake_ai` | Fake mode answers |
| `KCT_ENV_FILE` | `./.env` | Another settings file; empty = do not read one |
| `KCT_API_PORT`, `KCT_JUPYTER_PORT` | `8000`, `8888` | Docker and `kct.sh` only: ports on this machine |

Thinking tokens count against the output limits. If a call fails with "answer hit
max_tokens", raise the limit for that agent.

## Using the domains from a notebook

`bootstrap/app.py` builds everything once: `boot()` returns `App(ai, evidence, bench)`. Each
domain is registered by its provider in `app/Providers/` (Laravel: service providers). The API
controllers and the notebooks use the same object, so a notebook runs exactly the code the API
runs.

- Changes go through **actions**: `kct.<domain>.<action>.execute(...)`.
- Reading goes through **queries**: `kct.bench.cases`, `kct.bench.runs`, `kct.evidence.parsed`.

```python
from pathlib import Path
from bootstrap.app import boot
from app.Domain.Evidence.Data.uploaded_file import UploadedFile

kct = boot()                                       # reads KCT_* settings, sets up logging
kct.ai.ask.execute("What is 5+2?").answer          # smoke test of the AI provider

kct.bench.import_cases.execute("docs/samples/bench_cases_SAMPLE.json")
kct.bench.upload_case_evidence.execute("KC-0472-SAMPLE", [UploadedFile("EV-01.docx", data)])
run = kct.bench.launch_run.execute("KC-0472-SAMPLE", label="poc-1", progress=print)
run.result, run.score

document = kct.evidence.parse_evidence.execute(Path("EV-07.pdf"))   # StructuredDocumentData
```

| Domain | Actions (change) | Queries (read) |
|---|---|---|
| `kct.ai` | `ask` | |
| `kct.bench` | `create_case`, `update_case`, `archive_case`, `import_cases`, `export_cases`, `upload_case_evidence`, `start_run`, `execute_run`, `launch_run` | `cases` (`find`, `list`, `exists`, `evidence`, `evidence_files`), `runs` (`find`, `list`, `result`, `score`) |
| `kct.evidence` | `parse_evidence` | `parsed` (`folder_for`, `json_path`, `load`, `list`) |

`kct.evidence` also holds the converters: `docx_converter`, `excel_converter`,
`msg_converter` (see "Evidence files and conversion").

Settings are read once per kernel: set `KCT_*` variables before `boot()`, or restart the
kernel after changing them. The bench app's **Settings** screen is the exception: it changes
the provider, model, Word engine and PDF splitting while the kernel runs.

No browser GUI (as on the ING machine)? Use only the notebooks and the terminal: the notebooks
call the domains directly, and the API is reachable with `curl` from a JupyterLab terminal
(`curl http://localhost:8000/api/v1/health`) even when `/docs` cannot be opened.

## API

All endpoints are under `/api/v1`. Routes are in `routes/api.py`, controllers in
`app/Http/Controllers/`. Examples assume `localhost:8000`.

| Method and path | Does |
|---|---|
| `GET /health` | `{"status": "ok"}` |
| `GET /cases` | Every bench case. `?include_archived=true` for archived ones too |
| `POST /cases` | Create a case (JSON body: one case of the bench format). 409 when the reference exists |
| `POST /cases/import` | Import the bench format `{"cases": [...]}`: creates new cases, updates changed ones, never deletes |
| `GET /cases/export` | Every case in the bench format. `?include_archived=true` for archived ones too |
| `GET /cases/{reference}` | One case |
| `PUT /cases/{reference}` | Replace a case's title, control, steps and desired results |
| `GET /cases/{reference}/evidence` | The case's evidence files: name, size, SHA-256 |
| `POST /cases/{reference}/evidence` | Upload evidence: multipart field `files` (repeat for more). Same name replaces the file |
| `POST /cases/{reference}/runs` | Run the AI over the case and wait for the result (takes minutes). Optional body `{"label": "poc-1"}` |
| `GET /runs` | Runs, newest first. `?reference=KC-0472` for one case |
| `GET /runs/{run_id}` | One run: metadata, the case copy, parts, result and score |
| `POST /evidence/parse` | Multipart field `file` (a PDF): returns its structured JSON (see "Evidence structure") |

```bash
curl -H 'Content-Type: application/json' -d @docs/samples/bench_cases_SAMPLE.json \
     http://localhost:8000/api/v1/cases/import
curl -F files=@EV-01_tickets.docx -F files=@EV-05_log.pdf \
     http://localhost:8000/api/v1/cases/KC-0472-SAMPLE/evidence
curl -H 'Content-Type: application/json' -d '{"label": "poc-1"}' \
     http://localhost:8000/api/v1/cases/KC-0472-SAMPLE/runs
curl -F file=@EV-07.pdf http://localhost:8000/api/v1/evidence/parse
```

Errors (`app/Http/exception_handlers.py`):

| Code | When |
|---|---|
| 400 | An evidence upload is refused: not an accepted kind, empty, or a reserved name |
| 404 | Unknown case or run |
| 409 | A case with this reference exists already |
| 415 | `POST /evidence/parse` with a kind of file no parser reads yet (only PDF now) |
| 422 | A conversion failed, or the request body is not valid |
| 500 | The AI provider or the database is not configured (for example `KCT_DB_DRIVER=bigquery` for the bench) |

## Storage

| What | Where |
|---|---|
| Bench cases and runs | `KCT_DB_DRIVER`: `memory` (default, nothing stored) or `sqlite` (`storage/database.sqlite`) |
| Bench evidence | `storage/bench/evidences/<case reference>/` (`KCT_BENCH_EVIDENCES_ROOT`), with the converted files next to the uploads |
| Parsed evidence | `storage/structure/<file name>/` |
| Logs | `storage/logs/` |

No database is approved yet, so the default is `memory`: nothing is written to any database,
and cases and runs live only until the API or the notebook kernel restarts. For work that
should last, set `KCT_DB_DRIVER=sqlite`. `KCT_DB_DRIVER=bigquery` still boots, but the bench
says "no BigQuery tables yet" when it is used.

`storage/` is never committed (`.gitignore`).

### Bench tables

On SQLite, created on first use (`CREATE TABLE IF NOT EXISTS`,
`app/Domain/Storage/Drivers/sqlite_bench_repository.py`):

| Table | One row per |
|---|---|
| `bench_cases` | Case: reference, title, control, desired verdict and reason, archived |
| `bench_case_steps` | Step of a case: ref, description, desired result, reason and evidence |
| `bench_runs` | Run: status, label, provider, model, prompt hash, progress, verdict, match counts, tokens, cost, and the case copy, prompts, result and score as JSON |
| `bench_run_parts` | Evidence part of a run, with its findings as JSON |
| `bench_run_steps` | Step result of a run, with the desired result and whether they match (flat, for SQL) |
| `bench_citations` | Quote of a run, with its check (flat, for SQL) |

```sql
SELECT case_reference, step_ref, quote, note FROM bench_citations WHERE "check" = 'not_found';
```

There are no migrations yet. After a schema change, delete `storage/database.sqlite`.

To add another backend later, add a driver in `app/Domain/Storage/Drivers/` that follows
`app/Domain/Storage/Contracts/bench_repository.py`, and a branch for it in
`app/Domain/Storage/Services/database_manager.py`.

## Evidence files and conversion

Gemini and Claude read PDF, plain text and pictures, not Word, Excel or Outlook files. So
evidence is converted before it goes to the AI. The converters live in
`app/Domain/Evidence/Services/`, and `EvidenceService` finds a case's files and hands each to
the right one. The outputs are written next to the evidence file.

```python
evidence = kct.bench.cases.evidence("KC-0472-SAMPLE")   # EvidenceService of the case's folder
evidence.files()                                        # every file
evidence.convert("EV-01.docx")                          # picks the converter by extension
evidence.convert_all()                                  # every file without an up-to-date output
evidence.units()                                        # one per uploaded file, converted
evidence.parts()                                        # split, as a run will send them

kct.evidence.docx_converter.convert(Path("x.docx"))     # the converters on their own,
kct.evidence.excel_converter.convert(Path("y.xlsx"))    # for any file
kct.evidence.msg_converter.convert(Path("z.msg"))
```

Accepted evidence: `.docx`, `.xlsx`, `.xlsm`, `.msg`, `.pdf`, `.png`, `.jpg`, `.jpeg`, `.gif`,
`.webp`, `.txt`, `.csv`. Anything else is refused, as are empty files. File and folder names
are cleaned, so an upload can never leave the case's folder.

### Word

`DocxConverter` writes `<name>.pdf` next to the `.docx`. Three engines, picked by
`KCT_DOCX_ENGINE=auto`:

| Engine | Used when | Result |
|---|---|---|
| `libreoffice` | LibreOffice (`soffice`) is installed | Exact Word layout |
| `python` | Otherwise, when `python-docx` and `reportlab` are installed | Text, headings, bold/italic, lists, tables and pictures. Not the exact layout: columns, text boxes, headers and footers are dropped |
| `builtin` | Otherwise. Python only, no package | About the same content as `python`; Western European letters only, JPEG and PNG pictures only |

The `python` engine uses DejaVu (on most Linux workbenches) or Arial (macOS) for the text. If
accented letters come out as boxes on the workbench, ask for the `fonts-dejavu` package or
LibreOffice.

### Excel

ING evidence workbooks often have 10 to 40 columns, 1 to 5 sheets, colored rows, comments and
pasted screenshots. Text formats keep exact values better than pictures of pages, so
`ExcelConverter` (needs `openpyxl`) makes:

| Sent to the AI | For |
|---|---|
| `<name>.xlsx.md` | Exact values. Every sheet as a Markdown table with Excel column letters and row numbers, so the AI cites "F14". Colors, comments, merged cells, hidden rows/columns/sheets and uncalculated formulas written next to the value: `{row fill: light red}`, `{text: red}`, `{comment: "..."}`, `(hidden)` |
| `<name>.xlsx_images/*.png` | Screenshots pasted into the sheets, as images. The text says which cell each sits at |
| `<name>.xlsx.pdf` | Only when LibreOffice is installed: the look of every sheet (charts, conditional-formatting colors) |

Without LibreOffice these are not covered: charts, colors set by conditional formatting (the
text flags the ranges), and formulas in a file never saved by Excel (shown as the formula).

### Email

`MsgConverter` (needs `extract-msg`) turns an Outlook email (`.msg`) into:

| Output | Contents |
|---|---|
| `<name>.msg.md` | Header (From, To, Cc, date, subject); the body, from the HTML version when there is one, keeping lists, tables, colored text, links as `text (url)` and where inline images sit; every earlier email of the thread as its own section (`### Earlier email 2 of 5`); a list of attachments with what each became |
| `<name>.msg_attachments/` | Every attachment, converted by the matching converter: Word to PDF, Excel to text + pictures, attached emails the same way (up to 3 levels deep). PDFs, images and text files are kept as they are. Other formats are listed but not sent |

A broken attachment never fails the whole email; the list says why it was skipped. Encrypted
or signed emails (S/MIME) may not open.

`extract-msg` is **GPL-3.0** licensed. Using it internally is normally fine, but check it
against ING's rules for open-source licenses before production.

### Units and parts

Each uploaded file is one *unit*. An email is one unit together with its attachments, so the
model sees the approval in the email next to the log attached to it. A unit too big for one
call is split into *parts* (`EvidenceSplitter`,
`app/Domain/Evidence/Services/evidence_splitter.py`):

| Kind | Split |
|---|---|
| PDF (also Word, after conversion) | Over `KCT_PDF_MAX_PAGES` pages or `KCT_PDF_MAX_MB`: page ranges with `KCT_PDF_OVERLAP_PAGES` pages repeated at each cut; titles keep the real pages, e.g. `EV-05.pdf (pages 49-98 of 120)`. A range still too big in MB is halved |
| Excel | By sheet, then by row blocks under `KCT_EVIDENCE_MAX_TOKENS`, with the workbook heading and table header repeated in every block; pictures go with their sheet |
| Email | The email text goes with every part; attachments are packed into parts |
| Text, images | Text by lines; images are never split |

Small pieces are packed together, so a unit that fits is one part. Why 50 pages when Gemini
accepts far more: accuracy drops deep inside long documents, and the answer for all test steps
must fit the output limit. Tune the limits after the first real runs.

## Fake evidence: factories

`factories/` (Laravel: `database/factories`) makes fake evidence files and a fake bench case
for demos and tests. All data is made up.

| Factory | Makes |
|---|---|
| `DocxFactory` | `EV-01_password_reset_tickets_SAMPLE.docx`: headings, a list, a table, a screenshot |
| `DocxAttachmentsFactory` | `EV-07_access_review_with_attachments_SAMPLE.docx`: a Word document with an Excel workbook, a PDF, an email and a Word document embedded in it |
| `ExcelFactory(rows=100)` | `EV-03_ADX_audit_log_extract_SAMPLE.xlsx`: 4 sheets (one hidden), 20 columns, colored exception rows, comments, hidden parts, formulas, conditional formatting, a pasted screenshot |
| `MsgFactory(history=2, images=1, links=True, attachments=True)` | `EV-04_evidence_email_SAMPLE.msg`: an email thread with earlier emails quoted below, inline screenshots, links, and a Word file, an Excel extract and a forwarded email attached |
| `PdfFactory(pages=120)` | `EV-05_service_desk_log_export_SAMPLE.pdf`: a long log export; for trying out splitting |
| `StructuredPdfFactory(bookmarks=True)` | `EV-07_user_access_review_SAMPLE.pdf`: 4 pages with bookmarks, headings, a ruled table over two pages, a table without borders, a form, a screenshot, a scanned page, a running header and footer, and two embedded files; for the evidence structure parser |
| `BenchCaseFactory` | The bench case `KC-0472-SAMPLE` with its desired results, and its evidence (EV-01 and EV-05) |

```python
from factories import BenchCaseFactory, DocxFactory, ExcelFactory, MsgFactory

DocxFactory().create(folder)                     # writes the file, returns its path
ExcelFactory(rows=15).make()                     # the file as bytes
MsgFactory(history=6, images=3).create(folder)   # a longer thread
BenchCaseFactory().seed(kct)                     # imports the case and uploads its evidence
```

## Without python-docx, pypdf, Pillow or reportlab

On a machine where these cannot be installed (the ING workbench), KCT uses its own
standard-library stand-ins, automatically:

- `app/Support/Pdf/pdf_lite.py` reads, splits and quotes PDFs, instead of pypdf;
- the `builtin` Word engine converts Word to PDF (`app/Domain/Evidence/Services/docx_builtin.py`);
- `factories/docx_lite.py`, `factories/images.py` and `app/Support/Pdf/simple_pdf.py` make the
  fake evidence, instead of python-docx, Pillow and reportlab.

The evidence structure parser needs no package at all. Where the real packages are
installed, they are used. `tests/Feature/test_without_packages.py` checks it all, a whole
bench run included.

## Evidence structure: a PDF as JSON

Before the effectiveness check, a PDF evidence file can be turned into structured JSON, without
AI and without any package: the same file always gives the same JSON. The JSON is meant to go
to the AI *together with* the PDF; the PDF keeps what JSON cannot (signatures, stamps, colours,
screenshots).

```python
document = kct.evidence.parse_evidence.execute(Path("EV-07.pdf"))   # or an UploadedFile
document.sections["2_access_list"].blocks[0].rows                   # a table's rows
document.to_json()                                                  # the plain dict
kct.evidence.parsed.json_path("EV-07.pdf")    # <storage>/structure/EV-07/structure.json
kct.evidence.parsed.load(json_path)           # StructuredDocumentData again
kct.evidence.parsed.list()                    # every structure.json saved
```

`parse_evidence` returns a `StructuredDocumentData` (pydantic,
`app/Domain/Evidence/Data/structured_document.py`) and saves, in
`<storage>/structure/<file name>/`: `structure.json`, the pictures (`images/`) and the files
embedded in the PDF (`attachments/`). The folder is emptied first. `save=False` only parses.

What it finds:

- **Sections**: from the PDF's bookmarks; without bookmarks from headings (bigger or bold
  short lines); without headings one section per page. Each section has its blocks:
  paragraphs, headings, tables, lists and pictures, each with its page and box.
- **Tables**: with drawn borders (a grid) or columns by spacing only (system exports). Wrapped
  cells are joined; a table that goes on over several pages becomes one table.
- **Lists**: bulleted and numbered (`•`, `-`, `1.`, `a)`, ...), one item per entry even when
  it wraps over lines; indented items get a deeper `level`.
- **Web links** (`links`): where each goes, the words it sits on, its section and block.
- **Form fields** (`form_fields`): a PDF form's fields (text, check boxes, choices,
  signatures) and what was filled in, even when the value is not drawn as text.
- **Running headers, footers and logos** are listed once (`repeated_lines`,
  `repeated_images`), not in every section.
- **Scanned pages** have no text (no OCR), only their picture, and a warning.
- **Embedded files** are saved; embedded PDFs are parsed the same way and nested under
  `attachments`.

The format: `docs/contracts/evidence_structure.v1.md` (and `.json`). To see it:
`notebooks/02_evidence_structure.ipynb` (a JSON tree you can open and close, and an app to
parse any PDF, `StructureApp` in `app/Presentation/structure_viewer.py`). Over HTTP:
`POST /api/v1/evidence/parse`.

How the parser is built: `EvidenceInputParser`
(`app/Domain/Evidence/Contracts/evidence_input_parser.py`) has one `parse()` that runs the
`parse_*` methods in a fixed order (metadata, repeated content, images, tables, headings,
lists, paragraphs, sections, links, form fields, attachments); a step only sees what the
steps before it left.
`PdfEvidenceInputParser` (`app/Domain/Evidence/Parsers/Pdf/`) implements each with one class
from `Steps/`, with table finding in `Tables/` and shared state in `pdf_parse_context.py`.

Limits: only PDF for now; tables are found from the layout, so an unusual table can come out
with columns split or joined.

## Bench: reproduce the business's results

The business gives, per case, the test steps, the result each step should get (pass or fail)
and the reason, and the evidence. The bench runs the AI over the evidence and compares its
answer with the desired one, so prompts and logic can be tuned until they agree. Code:
`app/Domain/Bench/`. Storage: `memory` or `sqlite`.

```python
from bootstrap.app import boot
from factories import BenchCaseFactory

kct = boot()
reference = BenchCaseFactory().seed(kct)       # a fake case with desired results + its evidence
run = kct.bench.launch_run.execute(reference, label="poc-1", progress=print)
run.result      # RunResult: verdict, reason, per step result, reason and checked citations
run.score       # RunScore: desired vs AI per step, verdict match, evidence match
```

**Cases.** Actions: `create_case`, `update_case`, `archive_case` (`archived=False` restores),
`import_cases` (creates or updates by reference, never deletes; the whole file is checked
first), `export_cases` (the same format), `upload_case_evidence`. Queries: `kct.bench.cases`
(`find`, `list`, `evidence_files` with SHA-256). The seed file:

```json
{"cases": [{
  "reference": "KC-0472",
  "title": "Privileged password resets, 2026 Q1",
  "control": "CTL-IAM-0472",
  "desired_verdict": "not_effective",
  "desired_reason": "One emergency reset was executed before identity verification.",
  "steps": [
    {"ref": "01",
     "description": "Check that identity was verified before each reset.",
     "desired_result": "fail",
     "desired_reason": "SD-105112 was reset at 08:04, verified at 08:05.",
     "desired_evidence": [{"file": "EV-01_tickets.docx", "location": "table, row SD-105112"}]}
  ]
}]}
```

A sample to start from: `docs/samples/bench_cases_SAMPLE.json` (two made-up cases, one with
every field, one with only what is required). `desired_verdict` is optional: without it, any
failing step means not effective. `desired_evidence` is optional; `location` is free text.

**Runs.** `launch_run` starts a run and waits for it; `start_run` then `execute_run` do the
same in two steps. Queries: `kct.bench.runs` (`list`, `find`, `result`, `score`). A run:

1. keeps a copy of the case and of the prompts (`prompts/bench_findings.md`,
   `prompts/bench_verdict.md`, and their hash), so a case can be edited later and old runs are
   still scored against what they ran on (`score().case_changed` says so);
2. converts and splits the case's evidence (see "Units and parts");
3. asks the AI per evidence part what it shows for every step, with exact quotes; only the
   step references and descriptions are sent, **never the desired results**;
4. checks every quote against the documents sent
   (`app/Domain/Bench/Services/quote_checker.py`): `verified`, `wrong_page`, `not_found` or
   `unverifiable` (pictures, scans);
5. asks the AI once more for the result of each step (`pass`, `fail`, `no_evidence`) and the
   verdict, naming the citations that prove it;
6. scores the result against the case copy (`app/Domain/Bench/Services/scoring.py`) and stores
   it.

`RunResult` is the contract for other applications. It is versioned (`schema_version`); its
JSON Schema is `docs/contracts/run_result.v1.json`. `needs_review` is true when a step has no
evidence or none of its quotes was found.

## Branding

The notebooks and apps use ING's colours, orange `#FF6200` and navy `#000066`
(`app/Support/branding.py`, `app/Presentation/notebook.py`), and show the ING logo when the
file is there. The logo is a trademark and this repository is public, so it is never
committed: put the official file from ING's brand portal at `branding/logo.png` or set
`KCT_BRAND_LOGO` (see `branding/README.md`). Without it, "ING" appears as a wordmark in orange.

## Cleaning up

There is no cleanup command. Everything KCT writes is under `KCT_STORAGE_ROOT` (default
`storage/`); delete what you no longer need:

| Path | What |
|---|---|
| `storage/database.sqlite` | All bench cases and runs (with `KCT_DB_DRIVER=sqlite`) |
| `storage/bench/evidences/` | Bench evidence, with the converted files next to it |
| `storage/structure/`, `storage/structure_inbox/` | Parsed evidence, and the PDFs notebook 02 parses |
| `storage/sqlite_test.sqlite`, `storage/api_from_notebook.log` | Left by the SQLite check and the API step of `01_setup` |
| `storage/logs/` | Logs |

After deleting the database, restart the kernels of open notebooks and the API.
`python scripts/run_notebooks.py` and the tests use a temporary folder, so they leave nothing
behind.

## Logs

| File | Content |
|---|---|
| `storage/logs/app.log` | What the app did: evidence stored, one line per agent call (provider, model, tokens, time), errors. Also printed to the console |
| `storage/logs/agents.log` | One JSON line per agent call with the full model output |

```bash
tail -f storage/logs/app.log
tail -n 1 storage/logs/agents.log | python -m json.tool
```

## Tests

```bash
python -m unittest discover tests        # fake AI, no cloud needed
python scripts/run_notebooks.py          # every notebook in order, fake AI, temporary storage
python scripts/run_notebooks.py 02 03    # only these notebooks
```

Both must pass before any commit. `scripts/run_notebooks.py` needs `nbclient` and `ipykernel`;
it runs with the fake AI, SQLite and a new temporary storage folder, and never uses your
`.env`.

Tests mirror `app/`: `tests/Unit/...` for one class at a time, `tests/Feature/...` for the
actions, the API (`tests/Feature/Http/test_api.py`), the apps, `boot()`, repository hygiene
and the machine without packages. Shared helpers are in `tests/support.py`: `FakeAiTest`
gives the fake AI, a temporary storage folder and clean `KCT_*` settings.

Tests for optional packages that are not installed are skipped, not failed: the API tests
without `fastapi`/`httpx`, the Claude tests without `anthropic`, the Gemini tests without
`google-genai`, the app tests without `ipywidgets`, and tests whose fake files need
`python-docx`, `openpyxl`, `extract-msg` or `reportlab`.

`tests/Feature/test_repository_hygiene.py` fails when secrets, databases, logs, documents or a
notebook with outputs are committed.

## Code layout

Laravel-style: routes bind to controllers, controllers only call actions and queries. Each
domain is built once by its provider, through `boot()` in `bootstrap/app.py`, for the API and
the notebooks alike.

```
main.py                         The FastAPI app: routes and exception handlers
routes/api.py                   Routes bound to controller methods
bootstrap/
  app.py                        boot(): App(ai, evidence, bench), built once
  logging.py                    app.log and agents.log
app/
  Providers/                    One per domain: builds its actions, queries and services
  Http/
    Controllers/                case_controller, run_controller, evidence_controller
    exception_handlers.py       Exceptions to HTTP status codes
  Domain/
    Ai/
      Actions/                  AskAi: one question to the provider (smoke test)
      Agents/                   Agent base, PromptFileAgent (prompts/<name>.md), AskAgent
      Contracts/                What every provider offers
      Data/                     Attachments (Document), responses, AskResult
      Exceptions/               Configuration, truncated or invalid answers
      Providers/                gemini, anthropic, fake, replay (and recording)
      Services/                 provider_manager: picks the provider by name
    Bench/
      Actions/                  create, update, archive, import, export cases; upload evidence; start, execute, launch runs
      Agents/                   BenchFindingsAgent (per part), BenchVerdictAgent (steps + verdict)
      Data/                     Case, Run, RunResult (the contract), answers, evidence info
      Exceptions/               CaseExistsError
      Queries/                  CaseQueries (kct.bench.cases), RunQueries (kct.bench.runs)
      Services/                 Quote checker, scoring, run prompts, run outcomes
    Evidence/
      Actions/                  ParseEvidence: a file into StructuredDocumentData, saved
      Contracts/                EvidenceInputParser: parse() runs the parse_* steps in order
      Data/                     StructuredDocumentData (pydantic), UploadedFile
      Exceptions/               Invalid, unsupported or failed evidence
      Parsers/Pdf/              PdfEvidenceInputParser, its Steps/ and Tables/, layout, context
      Queries/                  ParsedEvidenceQueries (kct.evidence.parsed)
      Services/                 EvidenceService, units, splitter; Word, Excel and email converters; builtin readers
    Storage/
      Contracts/                BenchRepository: what every driver offers
      Drivers/                  memory and SQLite
      Exceptions/               Not found, database not configured
      Services/                 database_manager: picks the driver from KCT_DB_DRIVER
  Presentation/                 BenchApp, StructureApp and HTML blocks for notebooks (ipywidgets)
  Support/                      config, settings_service, branding, clock, text; Pdf/ (pdf_lite, simple_pdf)
factories/                      Fake evidence files and the fake bench case
notebooks/                      01_setup, 02_evidence_structure, 03_bench
prompts/                        Agent instructions: bench_findings.md, bench_verdict.md
docs/contracts/                 RunResult schema, evidence structure format
docs/samples/                   bench_cases_SAMPLE.json
scripts/run_notebooks.py        Run every notebook in order (fake AI, temporary storage)
tests/                          Unit/ and Feature/ mirror app/; support.py; fixtures/fake_ai/
demo/                           Recorded AI answers for replay
branding/                       Where the logo goes (never committed)
kct.sh                          All setup and run commands without Docker
Dockerfile, docker-compose.yml  API and JupyterLab containers
storage/                        Database, evidence, parsed evidence, logs (never committed)
```

### Writing an agent

An agent is one job for a model: its instructions, its limits and, when the answer must be
structured, the output schema. Put the instructions in `prompts/<name>.md` and the fake answer
in `tests/fixtures/fake_ai/<name>.json` (or `.md` for plain text).

```python
from app.Domain.Ai.Agents.prompt_file_agent import PromptFileAgent
from app.Domain.Ai.Data.attachments import Document

class EvidenceSummaryAgent(PromptFileAgent):
    name = "evidence_summary"          # prompts/evidence_summary.md, also the fake fixture name
    max_tokens = 16384
    output_schema = EvidenceSummary    # a pydantic model; omit for plain text
    # provider = "anthropic"           # optional: pin a provider for this agent
    # model = "claude-opus-5-5"        # optional: pin a model

response = EvidenceSummaryAgent().prompt(
    "Summarize the evidence.",
    attachments=[Document.from_path(path)],
)
response.structured   # validated EvidenceSummary
response.text         # raw answer
```

To write the instructions in code instead, subclass `Agent`
(`app/Domain/Ai/Agents/agent.py`) and return them from `instructions()`.

In tests, `EvidenceSummaryAgent.fake(["...answer..."])` makes the next calls return those
answers without any provider; `stop_faking()` undoes it.
