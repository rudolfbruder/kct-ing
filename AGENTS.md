# AGENTS.md

Instructions for AI coding assistants working on KCT (Key Control Testing): evidence files of a
case (PDF, Word, Outlook and other emails, Excel) are read from a Google Cloud Storage bucket, parsed
into JSON without AI together with the files found inside them, the JSON is saved next to each
file, and every result is recorded in BigQuery (case id, file, output, a summary). Every unit
of evidence has an address the assessment can cite and code can check.

Start with `README.md`. Then read [architecture.md](.ai/guidelines/architecture.md) (always),
and the guideline of what you work on:

| Guideline | Read it when you work on |
|---|---|
| [architecture.md](.ai/guidelines/architecture.md) | Anything: the Laravel-style layout (Actions, Queries, Data, Contracts, Providers), `boot()`, routes, configuration, writing style |
| [evidence-structure.md](.ai/guidelines/evidence-structure.md) | The parser, the JSON contract, the bucket and BigQuery |
| [testing.md](.ai/guidelines/testing.md) | Tests in `tests/Unit` and `tests/Feature`, the sample PDF, the fake Word, email and Excel factories, no cloud in tests |
| [notebooks-and-apps.md](.ai/guidelines/notebooks-and-apps.md) | The notebook and the Jupyter app |
| [data-and-security.md](.ai/guidelines/data-and-security.md) | What must never be committed or sent anywhere |

## The layout in one look

```
app/Domain/Evidence/Actions/     ParseEvidence.execute(case_id, path), ParseCase, DownloadEvidence
app/Domain/Evidence/Queries/     EvidenceQueries: files, results, output_file, domains, cases, case,
                                 evidence_map, evidence_text, resolve
app/Domain/Evidence/Agents/      the parsing agent (ADK) and its tools; prompts/ holds its instruction
agents/kct_parsing/              the folder ADK loads: ./kct.sh agent (adk run), ./kct.sh agent-web
app/Domain/Evidence/Data/        StructuredDocumentData (the JSON), SpreadsheetDocumentData (Excel), ParseResultData,
                                 DocumentSummaryData, LocatorData
app/Domain/Evidence/Enums/       EvidenceKind, NotParsedReason, CitationStatus, ... (str enums with label())
app/Domain/Evidence/Contracts/   EvidenceInputParser, EvidenceStorage, ParseResultRepository, FileTypeDetector, ...
app/Domain/Evidence/Parsers/     Pdf/ (pdfplumber + pypdf), Word/ (python-docx), Email/ (extract-msg, email),
                                 Spreadsheet/ (openpyxl + the workbook's own XML)
app/Domain/Evidence/Services/    storage, results, AttachmentResolver, ContentFileTypeDetector, locators
tests/factories/                 DocxFactory, MsgFactory, EmlFactory, XlsxFactory: fake evidence files for tests
app/Providers/                   evidence_service_provider.register(): picks implementations from settings
bootstrap/app.py                 boot() -> App(evidence)
app/Http/Controllers/, routes/   the API
app/Presentation/                StructureApp (Jupyter)
database/migrations/             BigQuery tables as SQL files, ./kct.sh migrate
openspec/specs/                  what the system does today, one folder per capability
openspec/changes/                proposed changes, until they are archived
```

## The rules that matter most

1. No real ING data and no secrets in the repository; the only test PDF is made by `tests/sample_pdf.py`.
2. Simple code a colleague can review line by line. Use what pdfplumber and pypdf offer; do
   not rebuild it on single characters.
3. Changes go through Actions, reads through Queries; controllers, the app and notebooks only call them.
4. Tests and the notebook pass before any commit, without any cloud:
   `python -m unittest discover tests` and `python scripts/run_notebooks.py`.
5. The parser uses no AI: the same file always gives the same JSON.
6. Plain English for non-native speakers in code comments, docs and messages.

When a change makes a guideline wrong, update the guideline in the same commit.

## Specs and changes (OpenSpec)

What the system does is written down in `openspec/specs/<capability>/spec.md`, as
requirements with scenarios. Every change of behaviour goes through OpenSpec:

1. `/opsx:propose <idea>` (Claude Code), `/opsx-propose <idea>` (GitHub Copilot) or the
   `openspec-propose` skill (other assistants):
   writes `openspec/changes/<name>/` with `proposal.md`, `design.md`, `tasks.md` and the
   changed requirements (delta specs).
2. The user reviews and agrees the proposal before any code is written.
3. `/opsx:apply <name>`: works through `tasks.md`, with tests and notebooks passing.
4. `/opsx:archive <name>`: merges the delta specs into `openspec/specs/` and moves the change
   to `openspec/changes/archive/`.

`openspec list`, `openspec show <name>` and `openspec validate --all --strict` from the
terminal. Project rules for proposals, designs, tasks and specs are in
`openspec/config.yaml`. A small fix that changes no behaviour needs no change folder; still
update the spec if it became wrong.

