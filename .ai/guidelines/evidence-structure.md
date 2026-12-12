# Evidence: files to JSON

Evidence files of a case (PDF, Word `.docx`, Outlook `.msg`, `.eml`, Excel `.xlsx`, `.xlsm`)
are read from a bucket, parsed into one generic JSON per file (`kct.evidence-structure/3`; Excel:
`kct.spreadsheet-structure/1`), together with the files found inside them, saved next to the
file and recorded in BigQuery with a summary.

| What | Where |
|---|---|
| Action | `kct.evidence.parse_evidence.execute(case_id, path)` (`app/Domain/Evidence/Actions/parse_evidence.py`) |
| Reading | `kct.evidence.queries` (`Queries/evidence_queries.py`): `files`, `results`, `output_file`, `domains`, `cases`, `case`, `evidence_map`, `evidence_text`, `resolve` |
| DTOs | `Data/structured_document.py` (the JSON; `EvidenceDocument` is either schema), `Data/spreadsheet_document.py` (Excel), `Data/parse_result.py` (one recorded result), `Data/document_summary.py` (the BigQuery summary columns), `Data/evidence_map.py`, `Data/locator.py`, `Data/citation_check.py` |
| Enums | `Enums/`: `EvidenceKind`, `PartKind`, `BlockType`, `FieldControl`, `AttachmentLocationKind`, `NotParsedReason`, `CitationStatus` |
| Contracts (interfaces) | `Contracts/`: `evidence_input_parser.py`, `evidence_storage.py`, `parse_result_repository.py`, `file_type_detector.py`, `email_reader.py`, `html_block_reader.py`, `evidence_text_renderer.py` |
| Parsers | `Parsers/Pdf/` (`PdfEvidenceInputParser`), `Parsers/Word/` (`WordEvidenceInputParser`, steps in `Steps/`), `Parsers/Email/` (`EmailEvidenceInputParser`, `MsgReader`, `EmlReader`), `Parsers/Spreadsheet/` (`SpreadsheetEvidenceInputParser`, `WorkbookPackage`, `CellText`, steps in `Steps/`) |
| Files inside files | `Services/attachment_resolver.py` (depth, limits, ids, `path`, `source`), `Services/ole_unwrapper.py`, `Services/content_file_type_detector.py` |
| Locators | `Services/evidence_units.py`, `sheet_units.py` (workbook cells), `locator_labels.py`, `anchored_text_renderer.py`, `quote_normaliser.py`, `citation_resolver.py` |
| Storage | `Services/gcs_evidence_storage.py` (bucket), `Services/local_evidence_storage.py` (folder) |
| Results | `Services/bigquery_parse_result_repository.py`, `Services/memory_parse_result_repository.py` |
| Picking the implementations | `app/Providers/evidence_service_provider.py` (`KCT_EVIDENCE_DRIVER`, `KCT_RESULTS_DRIVER`) |
| JSON contract | `docs/contracts/evidence_structure.v3.md` and `spreadsheet_structure.v1.md` (for people), `.json` (JSON Schema, written by `scripts/write_contracts.py`) |
| App | `app/Presentation/structure_viewer.py` (`StructureApp`); `notebooks/01_evidence_to_json.ipynb` |
| API | `GET /api/v1/evidence/files`, `POST /api/v1/evidence/parse`, `GET /api/v1/evidence/results/{case_id}` |
| Tests | `tests/Unit/Domain/Evidence/`, `tests/Feature/Evidence/`, sample PDF in `tests/sample_pdf.py`, fake Word, emails and workbooks in `tests/factories/` |

## Decisions (do not undo without asking)

- **Simple over clever.** The packages do the reading: `pdfplumber` (text lines with font and
  size, tables with drawn borders, pictures, links), `pypdf` (bookmarks, form fields,
  embedded files, picture bytes), `python-docx` (Word), `extract-msg` (Outlook), `openpyxl`
  (Excel cells, styles, merges, comments, validations), the standard
  `email` package (`.eml`), `olefile` (embedded objects). Our code only decides heading or paragraph and builds the
  JSON. Do not add code that works on single characters or rebuilds what a package offers;
  when the package cannot do something, say so in the limits instead.
- **No AI in the parser.** The same file always gives the same JSON. `test_same_file_same_json`
  guards this.
- **One generic schema for PDF, Word and email**, not a template per document type. Excel
  has its own schema (`kct.spreadsheet-structure/1`: sheets, cells, formulas) with the same
  header; `AttachmentData.document` holds either, picked by `schema`.
- **Excel is read as it is laid out, never guessed.** Every filled cell keeps its reference, its
  shown text and its look; no "label" or "value" fields, no per-template rules (700 cases, all
  different). Grids are split at empty rows; only Excel tables and areas over 200 rows are
  tables. Pictures are taken from inside the file at full size, never rendered from the sheet.
- **openpyxl gets a copy without the drawings.** It opens every picture with Pillow while
  loading, and one broken EMF stops it; the steps read drawings from the XML themselves
  (`WorkbookPackage.for_openpyxl`).
- **Parsers do not parse what they find inside.** They return it as `found`;
  `AttachmentResolver` decides: parse it (two levels deep, `KCT_MAX_ATTACHMENT_DEPTH`), or save
  it with a reason (`NotParsedReason`). A file inside never fails its parent.
- **Addresses, not page numbers.** The assessment cites `<file> › <attachment> › <unit>` copied
  from `evidence_text`; code checks it with `resolve`. The model never counts pages or lines.
- **The JSON goes to the AI together with the PDF**, not instead of it.
- **Interfaces for what has more than one implementation**: parser per file type, storage
  (bucket, folder), results (BigQuery, memory). The provider picks the implementation.

## The flow

`ParseEvidence.execute(case_id, path)`:

1. checks the extension is one KCT reads (`UnsupportedEvidence` otherwise);
2. reads the bytes from the storage (`EvidenceNotFound` when missing);
3. finds the kind from the content (`ContentFileTypeDetector`) and picks its parser;
4. parses (`InvalidEvidenceError` for a broken file), then `AttachmentResolver` parses the
   files found inside, gives them ids (`a1`, `a1.a2`), `path` and `source`;
5. empties `<name>.structure/` next to the file, writes the pictures, the files found inside
   and `structure.json` there;
6. records a `ParseResultData` (case id, file, URIs, sha256, time, the JSON, the summary from
   `DocumentSummariser`) in the results repository: one row in BigQuery.

`queries.files(prefix)` lists the evidence files under a folder and leaves the `.structure/`
outputs out.

## How the PDF parser decides

Page by page:

1. `page.find_tables()`: tables with drawn borders. Their area is left out of the text.
2. `extract_text_lines(return_chars=True)`: the other lines, with font and size.
3. A line is a heading (`_heading_level`): size at least 1.15 x body size (level 2) or
   1.15² (level 1); or all letters bold, at most 100 characters, not ending in `:` `.` `,`
   (level 3). Body size is the letter size of most of the text.
4. Other lines are joined into paragraphs until a gap bigger than 0.8 x the letter size.
5. Pictures: place from pdfplumber, bytes from pypdf, matched by name. A picture over half
   the page with no text on it makes the page `scanned`.
6. Sections from bookmarks, else headings, else pages; each lists the ids of its blocks.

The thresholds are constants at the top of the parser. Change them only with a test that
shows why.

## Bucket and BigQuery

- Bucket layout: `<domain>/<case>/<file>`, for example `IAM/KC-0472/EV-07.pdf`. The case id is
  given with each parse (the agent and the app take it from the folder name).
- Google credentials come from the machine's Google login (Workbench service account, or
  `gcloud auth application-default login`); never from code or committed files.
- The BigQuery dataset must exist; the tables are made by the migrations
  (`database/migrations/*.sql`, `./kct.sh migrate`, runner `app/Support/bigquery_migrator.py`).
  The code never creates or changes tables. A table change is a new numbered SQL file
  (`ALTER TABLE ... ADD COLUMN`), never an edit of a file that has run; update the DTO and its
  repository in the same commit. Rows are added with the streaming API. Parsing the same file again adds
  a new row (history); the files in the bucket are replaced.
- Tests never call Google: the drivers get fake clients (`tests/Unit/Domain/Evidence/test_storage_drivers.py`),
  everything else runs on `LocalEvidenceStorage` and `MemoryParseResultRepository`.

## Changing the JSON

- Change the classes in `Data/structured_document.py`, regenerate the `.json` schema (command in
  `docs/contracts/README.md`), describe the change in the `.md`.
- Adding a key keeps version 3. Renaming or removing one is version 4.
- Real evidence never goes into the repository or the tests. When a real PDF parses badly,
  describe its layout (not its content) and add that layout to `tests/sample_pdf.py`.
