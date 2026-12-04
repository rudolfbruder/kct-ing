# Evidence structure: evidence into JSON before the effectiveness check

Evidence is preprocessed into one generic JSON per file (`kct.evidence-structure/1`) before
the AI checks the test steps. The JSON goes to the AI together with the original file.

| What | Where |
|---|---|
| Action | `kct.evidence.parse_evidence.execute(path or UploadedFile)` (`app/Domain/Evidence/Actions/parse_evidence.py`) |
| Reading back | `kct.evidence.parsed` (`Queries/parsed_evidence_queries.py`): `json_path`, `load`, `list` |
| DTOs | `app/Domain/Evidence/Data/structured_document.py` (`StructuredDocumentData`, blocks, sections, ...) |
| Contract (interface) | `app/Domain/Evidence/Contracts/evidence_input_parser.py` (`EvidenceInputParser`) |
| PDF parser | `app/Domain/Evidence/Parsers/Pdf/` (`PdfEvidenceInputParser`, `Steps/`, `Tables/`) |
| Parser per file type | `Services/evidence_parsers.py` (`EvidenceParsers`), registered in `app/Providers/evidence_service_provider.py` |
| JSON contract | `docs/contracts/evidence_structure.v1.md` (for people), `.json` (JSON Schema, made from the DTOs) |
| Viewer and app | `app/Presentation/structure_viewer.py`; `notebooks/02_evidence_structure.ipynb` |
| API | `POST /api/v1/evidence/parse` (`app/Http/Controllers/evidence_controller.py`) |
| Tests | `tests/Unit/Domain/Evidence/Parsers/Pdf/`, `tests/Feature/Evidence/test_parse_evidence.py` |

## Decisions (do not undo without asking)

- **No AI in the parser.** The same file always gives the same JSON: no dates, no random
  ids, positions rounded to 0.1 point. `test_same_file_same_json` guards this.
- **One generic schema for every file**, not a template per document type. Section keys come
  from the file's own bookmarks or headings. Extracting business fields (approver, date, ...)
  is not part of this layer.
- **The JSON goes to the AI together with the file**, not instead of it: the file keeps
  signatures, stamps, colours and screenshots.
- **Pure Python** (the ING machine cannot install packages): reading is
  `app/Support/Pdf/pdf_lite.py`, writing fakes is `app/Support/Pdf/simple_pdf.py`. No pypdf,
  pdfplumber, PyMuPDF or OCR. `test_without_any_package` hides them.
- Only PDF is parsed for now; other files raise `UnsupportedEvidence` (HTTP 415).
  Attachments that are not PDF are saved and listed with `status: not_parsed`.

## How a parser is built

`EvidenceInputParser.parse(data, file_name)` is a template method. It is the same for every
parser and runs these methods in this order on one shared context:

| # | Method | PDF step class (`Parsers/Pdf/Steps/`) | Does |
|---|---|---|---|
| 1 | `parse_metadata` | `ParseMetadata` | Info (title, author, ...), bookmarks, lines per page |
| 2 | `parse_repeated_content` | `ParseRepeatedLines` | running headers and footers: listed once, left out of sections |
| 3 | `parse_images` | `ParseImages` | pictures saved as files, logos listed once, scanned pages found |
| 4 | `parse_tables` | `ParseTables` (+ `Tables/ruled_grid.py`, `Tables/aligned_columns.py`, `Tables/table_rules.py`) | tables take their text first; tables over pages joined |
| 5 | `parse_headings` | `ParseHeadings` | lines that are headings, with a level |
| 6 | `parse_lists` | `ParseLists` | bulleted and numbered lists (two items or more), wrapped items joined, levels by indent |
| 7 | `parse_paragraphs` | `ParseParagraphs` | the remaining lines joined into paragraphs |
| 8 | `parse_sections` | `ParseSections` | blocks grouped into sections (bookmarks, else headings, else pages); block ids; section starts for `section_at()` |
| 9 | `parse_links` | `ParseLinks` | web links (URI annotations) with their words, section and block |
| 10 | `parse_form_fields` | `ParseFormFields` | AcroForm fields: name, type, value, checked, page, section |
| 11 | `parse_attachments` | `ParseAttachments` | embedded files saved; PDFs parsed the same way, nested |

`parse()` calls `start()`, then `run()` (the steps above), which ends with `finish()`.
`start()` reads the file into the context (`PdfParseContext` in `pdf_parse_context.py`:
lines, blocks, assets, warnings, ...); `finish()` builds `ParsedEvidence(document, assets)`.
The order matters: a step only sees what earlier steps left (tables claim their words before
headings and paragraphs see the lines).

Below the steps, `pdf_layout.py` plays each page's drawing commands: every letter with
position, size and font (bold from the font name or weight), straight lines and thin filled
boxes (table borders), pictures with their box; and reads web links, form fields, bookmarks,
embedded files and Info. The fakes are written with `simple_pdf.py` (`link()`,
`text_field()`, `checkbox()`, `bookmark()`, `attach()`). Positions
are from the top-left corner. `pdf_images.py` saves pictures: JPEG and JPEG 2000 as they
are, 8-bit gray/RGB/palette and 1-bit as PNG (zlib only).

### To change how one thing is read

Change its step class (and its helpers in `Tables/`), with a test in
`tests/Unit/Domain/Evidence/Parsers/Pdf/` that shows why. Do not move logic into
`PdfEvidenceInputParser`; its `parse_*` methods only call the step.

### To add a step

1. A step class in `Parsers/Pdf/Steps/parse_<thing>.py` with `handle(context)`.
2. An abstract `parse_<thing>` method in `EvidenceInputParser`, called in `parse()` at the
   right place in the order, and implemented in every parser.
3. New DTO fields or a new block type in `Data/structured_document.py` (a new block type is
   added to the `BlockData` union and gets its `type` literal).
4. A structure in `StructuredPdfFactory` that shows it, and tests.
5. Regenerate `docs/contracts/evidence_structure.v1.json` (command in
   `docs/contracts/README.md`) and describe the field in `evidence_structure.v1.md`.

### To add a file type (Word, Excel, email)

A new `Parsers/<Type>/<type>_evidence_input_parser.py` implementing `EvidenceInputParser`
(same methods, its own context and steps), added to the list in
`evidence_service_provider.register()`. It must give the same schema.

## Thresholds that matter

Change them only with a test that shows why:
- a gap wider than the letter size splits a line into column pieces;
- a table without borders needs at least two lines with two or more pieces and a gap
  (column) that at most one line in ten crosses;
- a line with nothing in the first column, or text in one column only, continues the row above;
- a heading is 15% bigger than the body text, or a bold line (one piece, at most 100
  characters, not ending in `:` `.` `,`); three bold lines in a row are a bold paragraph;
- repeated lines: top 7% or bottom 7% of the page, with space around them, at the same place
  on at least 3 pages and half of all pages;
- a scanned page: no text (other than repeated lines) and a picture over half the page;
- a list item starts with a bullet (`• ● ▪ ◦ · ‣ ∙ - – *`) or a number/letter with `.` or `)`;
  a list needs two items; an item 8 points further right is one level deeper; a line without
  a marker that starts at the item's text continues the item.

## Changing the JSON

- The fake evidence is `StructuredPdfFactory`; the tests compare with its `GRID_ROWS`,
  `EXPORT_ROWS`, `SIGN_OFF`, `CHECKS`, `ACTIONS`, `TICKET_URL` and `FORM_FIELDS`. Add a structure to the factory and a test for it
  together.
- Adding a JSON key keeps version 1: add it to the DTO, regenerate the `.json` schema, describe
  it in the `.md`. Renaming or removing a key, or changing what a value means, is version 2.
- Real evidence cannot leave the ING machine. When a real PDF parses badly, describe its
  layout (not its content) and rebuild that layout with the factory.
