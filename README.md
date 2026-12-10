# KCT: evidence PDFs to JSON

KCT (Key Control Testing) prepares evidence before the effectiveness check. For a case, it:

1. lists the evidence PDFs in the case's folder of a Google Cloud Storage bucket;
2. parses the ones you pick into JSON, **without AI** (the same file always gives the same JSON);
3. saves the JSON next to each PDF, with its pictures and embedded files;
4. records each result in BigQuery: case id, file, where the output is, and the JSON.

```
gs://<bucket>/KC-0472/EV-07.pdf                                  the evidence
gs://<bucket>/KC-0472/EV-07.structure/structure.json             the JSON
gs://<bucket>/KC-0472/EV-07.structure/images/p3_1.png            its pictures
gs://<bucket>/KC-0472/EV-07.structure/attachments/1_approval.pdf files embedded in the PDF
BigQuery <dataset>.evidences                                     one row per parsed file
```

## The JSON

Every page with its blocks from top to bottom (headings, paragraphs, tables with drawn
borders, pictures), each with an id (`p3.b2`) and a box; sections from the PDF's bookmarks
(else from headings, else per page) listing the ids of their blocks; links, form fields,
embedded files (embedded PDFs parsed the same way). The full format:
[docs/contracts/evidence_structure.v2.md](docs/contracts/evidence_structure.v2.md).

What it does not do yet: tables without drawn borders come out as text; a table over two
pages is two tables; scanned pages have no text (no OCR).

## Use it

In a notebook: `notebooks/01_evidence_to_json.ipynb` (the app is in the last cell: folder,
**List files**, pick, case id, **Parse selected**).

To read what was parsed (from BigQuery): `notebooks/02_evidence_results.ipynb`. Set `CASE_ID`;
it shows every parse of the case, the newest JSON of each file, its tables and its pictures.

With the parsing agent, a chat over the bucket's `<domain>/<case>/<files>`: it lists the
domains, then the cases of a domain, says per case what is parsed (✅ parsed, ⬜ not parsed),
parses a case after you agree, and shows a summary with ✅ / ❌ per file and links:

```bash
./kct.sh agent                 # in the console (adk run); type "exit" to stop
./kct.sh agent-web             # in the browser on this machine: http://127.0.0.1:8001
```

The model runs on Vertex AI (`KCT_VERTEX_LOCATION`, `KCT_AGENT_MODEL`); on your own computer
you can use a Gemini API key instead (`.env.example`). It only picks the tools: parsing uses no
AI, and the model never gets the evidence content. Links need a Google login that may read the
bucket; when they do not open, ask the agent to download the file: it is copied to
`storage/downloads/` and shows in JupyterLab. Nothing of the chat is stored.

In code:

```python
from bootstrap.app import boot
kct = boot()
kct.evidence.queries.files("KC-0472/")                                   # PDFs of the case
result = kct.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
result.output_uri                                                        # where the JSON is
result.document.sections["2_access_list"].blocks                         # block ids
result.document.blocks("table")[0].rows                                  # a table
kct.evidence.queries.results("KC-0472")                                  # everything parsed for the case
kct.evidence.queries.domains()                                           # domains > cases > PDFs, parsed or not
kct.evidence.parse_case.execute("IAM", "KC-0472")                        # parse the PDFs not parsed yet
kct.evidence.download_evidence.execute("IAM/KC-0472/EV-07.pdf")          # copy PDF + output to storage/downloads
```

Over HTTP (`./kct.sh api`, docs on `/docs`):

| Method and path | What |
|---|---|
| `GET /api/v1/evidence/files?prefix=KC-0472/` | PDFs under the folder |
| `POST /api/v1/evidence/parse` `{"case_id": "KC-0472", "path": "KC-0472/EV-07.pdf"}` | Parse, save, record; returns the result with the JSON |
| `GET /api/v1/evidence/results/KC-0472` | Every result of the case |

Errors: 404 file not found, 415 not a PDF, 422 broken PDF, 500 bucket or BigQuery settings.

## Set up

```bash
python -m venv .venv && source .venv/bin/activate
./kct.sh install                 # requirements.txt (KCT_PIP_INDEX=<mirror> for an internal mirror)
cp .env.example .env             # then fill it in
```

Then create the BigQuery tables (the dataset must exist):

```bash
./kct.sh migrate --pretend       # show the SQL
./kct.sh migrate                 # run what has not run yet
./kct.sh migrate --status
```

Google login: on Vertex AI Workbench the machine's service account is used. Elsewhere run
`gcloud auth application-default login` once. The account needs read and write on the bucket
and `BigQuery Data Editor` + `BigQuery Job User` on the dataset.

## Configuration (`.env`)

| Setting | Default | What |
|---|---|---|
| `KCT_EVIDENCE_DRIVER` | `local` | `gcs` (the bucket) or `local` (a folder) |
| `KCT_BUCKET` | | The bucket name, for `gcs` |
| `KCT_LOCAL_EVIDENCE_ROOT` | `storage/evidence` | The folder, for `local` |
| `KCT_RESULTS_DRIVER` | `memory` | `bigquery`, or `memory` (nothing kept after a restart) |
| `KCT_BQ_DATASET` | | The dataset (must exist), `dataset` or `project.dataset` |
| `KCT_BQ_TABLE` | `evidences` | Made by the migrations |
| `KCT_BQ_LOCATION` | `EU` | |
| `KCT_PROJECT_ID` | the login's project | Google Cloud project |
| `KCT_STORAGE_ROOT` | `storage` | Logs (`storage/logs/app.log`) |

Without any settings it runs on a local folder with results in memory: no cloud needed.

## BigQuery tables

Made by the SQL files in `database/migrations/` (Laravel-style: each file runs once, in
order, recorded in the table `migrations`; to change a table, add a new file). All tables are
append only: a change adds a new row, the newest row wins.

| Table | One row per |
|---|---|
| `cases` | case version: `case_id` (made-up id), `title` |
| `test_steps` | step of a case, as given by the business: `step_ref`, `position`, `text`, `desired_outcome`, `desired_reason` |
| `test_plans`, `control_details`, `evidences` | parsed PDF of a case: `file`, `file_uri`, `output_uri`, `sha256`, `parsed_at`, `document` (the JSON) |
| `runs` | launch of the check: status, model, tokens, cost, time, summaries of the test plan and the control details, score |
| `run_step_results` | step of a run: `actual_outcome` (as the AI found), `reason`, `citations`, `desired_outcome`, `matches_desired` |

Today the code writes `evidences` only; cases, steps, test plans, control details and runs
have their tables but no code yet.

## Packages

`pdfplumber` (reading the PDF), `pypdf` (bookmarks, form fields, embedded files),
`google-cloud-storage`, `google-cloud-bigquery`, `pydantic`, `ipywidgets`, `fastapi`,
`uvicorn`; for tests `httpx` and `reportlab`. Versions are pinned in `requirements.txt`.
Why these and what was checked: `docs/suggestions/`.

## Code

Laravel-style layout: `app/Domain/Evidence/` with `Actions/`, `Queries/`, `Data/` (pydantic
DTOs), `Contracts/` (interfaces), `Parsers/Pdf/`, `Services/` (bucket, folder, BigQuery,
memory); `app/Providers/` picks the implementations from the settings. Details for
developers and AI assistants: [AGENTS.md](AGENTS.md) and `.ai/guidelines/`.

## Specs

`openspec/specs/` describes what KCT does, capability by capability (parsing, storage,
results, migrations, API, notebook app). New work starts as an OpenSpec change
(`openspec/changes/`); see AGENTS.md, "Specs and changes".

## Checks before a commit

```bash
python -m unittest discover tests        # no cloud needed
python scripts/run_notebooks.py          # the notebooks, on a temporary folder
openspec validate --all --strict         # the specs (needs: npm install -g @fission-ai/openspec)
```

The repository is public: never commit real evidence, parse output of real evidence, `.env`
or keys. Commit notebooks without outputs.
