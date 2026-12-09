# Evidence: PDF to JSON

Evidence PDFs of a case are read from a bucket, parsed into one generic JSON per file
(`kct.evidence-structure/2`), saved next to the PDF and recorded in BigQuery.

| What | Where |
|---|---|
| Action | `kct.evidence.parse_evidence.execute(case_id, path)` (`app/Domain/Evidence/Actions/parse_evidence.py`) |
| Reading | `kct.evidence.queries` (`Queries/evidence_queries.py`): `files(prefix)`, `results(case_id)`, `output_file(result, file)` |
| DTOs | `Data/structured_document.py` (the JSON), `Data/parse_result.py` (one recorded result) |
| Contracts (interfaces) | `Contracts/evidence_input_parser.py`, `Contracts/evidence_storage.py`, `Contracts/parse_result_repository.py` |
| PDF parser | `Parsers/Pdf/pdf_evidence_input_parser.py` (`PdfEvidenceInputParser`) |
| Storage | `Services/gcs_evidence_storage.py` (bucket), `Services/local_evidence_storage.py` (folder) |
| Results | `Services/bigquery_parse_result_repository.py`, `Services/memory_parse_result_repository.py` |
| Picking the implementations | `app/Providers/evidence_service_provider.py` (`KCT_EVIDENCE_DRIVER`, `KCT_RESULTS_DRIVER`) |
| JSON contract | `docs/contracts/evidence_structure.v2.md` (for people), `.json` (JSON Schema) |
| App | `app/Presentation/structure_viewer.py` (`StructureApp`); `notebooks/01_evidence_to_json.ipynb` |
| API | `GET /api/v1/evidence/files`, `POST /api/v1/evidence/parse`, `GET /api/v1/evidence/results/{case_id}` |
| Tests | `tests/Unit/Domain/Evidence/`, `tests/Feature/Evidence/`, sample PDF in `tests/sample_pdf.py` |

## Decisions (do not undo without asking)

- **Simple over clever.** The packages do the reading: `pdfplumber` (text lines with font and
  size, tables with drawn borders, pictures, links) and `pypdf` (bookmarks, form fields,
  embedded files, picture bytes). Our code only decides heading or paragraph and builds the
  JSON. Do not add code that works on single characters or rebuilds what a package offers;
  when the package cannot do something, say so in the limits instead.
- **No AI in the parser.** The same file always gives the same JSON. `test_same_file_same_json`
  guards this.
- **One generic schema for every file**, not a template per document type.
- **The JSON goes to the AI together with the PDF**, not instead of it.
- **Interfaces for what has more than one implementation**: parser per file type, storage
  (bucket, folder), results (BigQuery, memory). The provider picks the implementation.

## The flow

`ParseEvidence.execute(case_id, path)`:

1. picks the parser by the file's extension (`EvidenceParsers`; `UnsupportedEvidence` otherwise);
2. reads the bytes from the storage (`EvidenceNotFound` when missing);
3. parses (`InvalidEvidenceError` for a broken PDF);
4. empties `<name>.structure/` next to the file, writes the pictures, the embedded files and
   `structure.json` there;
5. records a `ParseResultData` (case id, file, URIs, sha256, time, the JSON) in the results
   repository: one row in BigQuery.

`queries.files(prefix)` lists the PDFs under a folder and leaves the `.structure/` outputs out.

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

- Bucket layout: one folder per case, `KC-0472/EV-07.pdf`. The case id is given with each
  parse (the app fills it in from the folder name).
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
- Adding a key keeps version 2. Renaming or removing one is version 3.
- Real evidence never goes into the repository or the tests. When a real PDF parses badly,
  describe its layout (not its content) and add that layout to `tests/sample_pdf.py`.
