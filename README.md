# KCT: evidence files to JSON

KCT (Key Control Testing) prepares evidence before the effectiveness check. For a case, it:

1. lists the evidence files in the case's folder of a Google Cloud Storage bucket: PDF, Word
   (`.docx`), emails (Outlook `.msg`, `.eml`) and Excel workbooks (`.xlsx`, `.xlsm`);
2. parses the ones you pick into JSON, **without AI** (the same file always gives the same JSON),
   together with the files found inside them (email attachments, files embedded in Word, Excel
   or PDF), two levels deep;
3. saves the JSON next to each file, with its pictures and the files found inside it;
4. records each result in BigQuery: case id, file, where the output is, the JSON, and a
   summary as columns (kind, title, sender, number of pictures, tables and attachments, ...).

```
gs://<bucket>/IAM/KC-0472/EV-14.docx                                      the evidence
gs://<bucket>/IAM/KC-0472/EV-14.structure/structure.json                  the JSON, attachments inside it
gs://<bucket>/IAM/KC-0472/EV-14.structure/images/body_1.png               its pictures
gs://<bucket>/IAM/KC-0472/EV-14.structure/attachments/a1_approval.msg     files found inside it
gs://<bucket>/IAM/KC-0472/EV-14.structure/attachments/a1/images/...       their pictures
BigQuery <dataset>.evidences                                              one row per parsed file
```

## The JSON

One schema for PDF, Word and email (`kct.evidence-structure/3`). A document is split into
parts (the pages of a PDF; the body, header and footer of a Word file; the body of an email),
each with its blocks in reading order: headings, paragraphs, list items, tables (rows with
ids), pictures, and form fields (checkboxes, dropdowns, dates). An email adds its header
(from, to, cc, sent, subject). Sections list the ids of their blocks. Every file found
inside is an attachment with its own parsed JSON, where it was found, and one sentence that
says so (`source`); files that cannot be read are listed with the reason. The full format:
[docs/contracts/evidence_structure.v3.md](docs/contracts/evidence_structure.v3.md).

Excel workbooks have their own schema (`kct.spreadsheet-structure/1`) with the same header:
sheets (hidden ones too), and on each sheet its blocks in reading order: headings, grids of
cells (every filled cell with its reference, the text as Excel shows it, the typed value, the
formula, bold, fill colour, comment and link), tables (an Excel table, or an area of more than
200 rows: 20 rows in the JSON, every row in `tables/<block>.jsonl` next to it), pictures at the
size they were pasted (EMF and WMF flagged as not readable by a model), text boxes, checkboxes
and dropdowns. `coverage` counts what was captured and lists what could not be read. The full
format: [docs/contracts/spreadsheet_structure.v1.md](docs/contracts/spreadsheet_structure.v1.md).

Every unit has an address the assessment can cite and code can check:
`EV-14.docx › a1.a1 › p2.b4.r3.c2` is a cell of a PDF attached to an email embedded in a Word
file; `EV-12.xlsx › Review!C11` is a cell of a workbook. `queries.evidence_text(...)` gives the case as text with these addresses, and
`queries.resolve(case, address, quote)` checks a citation: verified, not found, or no such place.

What it does not do yet: tables without drawn borders in PDFs come out as text; a table over
two pages is two tables; scanned pages have no text (no OCR); Visio and old Office files
(`.doc`, `.xls`) found inside are saved but not parsed; in Excel, colours from conditional
formatting are not worked out (the rules are listed) and charts are counted, not read;
pictures are saved but not described (the image analysis is a later change).

## Use it

In a notebook: `notebooks/01_evidence_to_json.ipynb` (the app is in the last cell: folder,
**List files**, pick, case id, **Parse selected**).

To read what was parsed (from BigQuery): `notebooks/02_evidence_results.ipynb`. Set `CASE_ID`;
it shows every parse of the case with its summary, what is inside the case's files, the newest
JSON of each file, its tables and its pictures.

With the parsing agent, a chat over the bucket's `<domain>/<case>/<files>`: it lists the
domains, then the cases of a domain, says per case what is parsed (✅ parsed, ⬜ not parsed)
with the kind, title and files found inside, parses a case after you agree, shows a summary
with ✅ / ❌ per file and links, and shows the tree of files inside the case's files:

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
kct.evidence.queries.files("IAM/KC-0472/")                               # evidence files of the case
result = kct.evidence.parse_evidence.execute("KC-0472", "IAM/KC-0472/EV-14.docx")
result.output_uri                                                        # where the JSON is
result.summary                                                           # kind, title, counts (BigQuery columns)
result.document.blocks("table")[0].rows                                  # a table, rows with ids
result.document.attachments[0].source                                    # where a file inside was found
kct.evidence.queries.results("KC-0472")                                  # everything parsed for the case
kct.evidence.queries.domains()                                           # domains > cases > files, parsed or not
kct.evidence.queries.evidence_map("IAM", "KC-0472")                      # the tree of files inside files
kct.evidence.queries.evidence_text("IAM", "KC-0472")                     # the case as text with addresses
kct.evidence.queries.resolve("KC-0472", "EV-14.docx › body.b7.r1", "jdoe")   # check a citation
kct.evidence.parse_case.execute("IAM", "KC-0472")                        # parse the files not parsed yet
kct.evidence.download_evidence.execute("IAM/KC-0472/EV-07.pdf")          # copy file + output to storage/downloads
```

Over HTTP (`./kct.sh api`, docs on `/docs`):

| Method and path | What |
|---|---|
| `GET /api/v1/evidence/files?prefix=IAM/KC-0472/` | Evidence files under the folder |
| `POST /api/v1/evidence/parse` `{"case_id": "KC-0472", "path": "IAM/KC-0472/EV-07.pdf"}` | Parse, save, record; returns the result with the JSON |
| `GET /api/v1/evidence/results/KC-0472` | Every result of the case |

Errors: 404 file not found, 415 a kind of file KCT cannot parse, 422 broken file, 500 bucket or BigQuery settings.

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
| `KCT_MAX_ATTACHMENT_DEPTH` | `2` | How deep files inside files are parsed; deeper ones are saved, not opened |
| `KCT_MAX_ATTACHMENT_BYTES` | `209715200` | Files inside bigger than this (200 MB) are saved, not parsed |

Without any settings it runs on a local folder with results in memory: no cloud needed.

## BigQuery tables

Made by the SQL files in `database/migrations/` (Laravel-style: each file runs once, in
order, recorded in the table `migrations`; to change a table, add a new file). All tables are
append only: a change adds a new row, the newest row wins.

| Table | One row per |
|---|---|
| `cases` | case version: `case_id` (made-up id), `title` |
| `test_steps` | step of a case, as given by the business: `step_ref`, `position`, `text`, `desired_outcome`, `desired_reason` |
| `test_plans`, `control_details` | parsed document of a case (no code yet) |
| `evidences` | parsed evidence file of a case: `file`, `file_uri`, `output_uri`, `sha256`, `parsed_at`, `document` (the JSON), and the summary: `domain`, `kind`, `file_name`, `size_bytes`, `title`, `sender`, `sent_at`, `part_count`, `table_count`, `image_count`, `field_count`, `warning_count`, `has_attachments`, `attachment_count`, `attachment_kinds`, `not_parsed_count`, `schema` (migration 008) |
| `runs` | launch of the check: status, model, tokens, cost, time, summaries of the test plan and the control details, score |
| `run_step_results` | step of a run: `actual_outcome` (as the AI found), `reason`, `citations`, `desired_outcome`, `matches_desired` |

Today the code writes `evidences` only; cases, steps, test plans, control details and runs
have their tables but no code yet.

## Packages

`pdfplumber` (reading the PDF), `pypdf` (bookmarks, form fields, embedded files),
`python-docx` (Word), `extract-msg` (Outlook `.msg`; GPL-3.0, allowed for this internal tool),
`openpyxl` (Excel) with `defusedxml` (it guards openpyxl against XML attacks),
`olefile` (files embedded with "Insert Object"), `filetype` (the kind of a file from its
content), `google-cloud-storage`, `google-cloud-bigquery`, `pydantic`, `ipywidgets`, `fastapi`,
`uvicorn`; for tests `httpx` and `reportlab`. Versions are pinned in `requirements.txt`.
Why these and what was checked: `docs/suggestions/`.

## Code

Laravel-style layout: `app/Domain/Evidence/` with `Actions/`, `Queries/`, `Data/` (pydantic
DTOs), `Contracts/` (interfaces), `Enums/`, `Parsers/Pdf/`, `Parsers/Word/`, `Parsers/Email/`, `Parsers/Spreadsheet/`,
`Services/` (bucket, folder, BigQuery, memory, attachments, locators); `app/Providers/` picks
the implementations from the settings. Details for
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
