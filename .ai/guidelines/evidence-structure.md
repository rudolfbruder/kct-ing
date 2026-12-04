# Evidence structure: PDF to JSON before the effectiveness check

Code: `app/Domain/Evidence/Parsers/Pdf/`. Service: `kct.structures` (`EvidenceStructureService`).
Contract: `docs/contracts/evidence_structure.v1.md`. Notebook: `notebooks/14_evidence_structure.ipynb`.
Viewer and app: `app/Presentation/structure_viewer.py`. Tests: `tests/test_structure.py`.

## Decisions (do not undo without asking)

- **No AI in the parser.** The same file always gives the same JSON: no dates, no random
  ids, positions rounded to 0.1 point. `test_same_file_same_json` guards this.
- **One generic schema for every PDF**, not a template per document type. Section keys come
  from the file's own headings or bookmarks. Field extraction per business field (approver,
  date, ...) is not part of this layer.
- **The JSON goes to the AI together with the PDF**, not instead of it: the PDF keeps
  signatures, stamps, colours and screenshots.
- **Pure Python** (the ING machine cannot install packages): reading is `pdf_lite`, writing
  fakes is `simple_pdf`. No pypdf, pdfplumber, PyMuPDF or OCR. `test_without_any_package` hides
  them.
- Only PDF is parsed for now; other files raise `UnsupportedEvidence`. Attachments that are
  not PDF are saved and listed with `status: not_parsed`.

## How it works

| File | Does |
|---|---|
| `pdf_layout.py` | Plays each page's drawing commands: every letter with position, size and font (bold from the font name or weight), straight lines and thin filled boxes (table borders), pictures with their box; bookmarks, embedded files, Info. Positions from the top-left corner. |
| `pdf_images.py` | Saves pictures: JPEG and JPEG 2000 as they are, 8-bit gray/RGB/palette and 1-bit as PNG (zlib only). |
| `pdf_structure.py` | Lines, repeated lines, ruled tables, aligned tables, headings, paragraphs, tables over pages, sections. The steps are in its docstring. |
| `structure_service.py` | Parse by extension, write `structure.json` with `images/` and `attachments/` (the folder is emptied first), load. |

Thresholds that matter (change them only with a test that shows why):
- a gap wider than the letter size splits a line into column pieces;
- a table without borders needs at least two lines with two or more pieces and a gap
  (column) that at most one line in ten crosses;
- a line with nothing in the first column, or text in one column only, continues the row above;
- a heading is 15% bigger than the body text, or a bold line (one piece, at most 100
  characters, not ending in `:` `.` `,`); three bold lines in a row are a bold paragraph;
- repeated lines: top 7% or bottom 7% of the page, with space around them, at the same place
  on at least 3 pages and half of all pages;
- a scanned page: no text (other than repeated lines) and a picture over half the page.

## Changing it

- The fake evidence is `StructuredPdfFactory`; the tests compare the tables with its
  `GRID_ROWS`, `EXPORT_ROWS` and `SIGN_OFF`. Add a structure to the factory and a test for it
  together.
- Adding a JSON key keeps version 1; update the contract file. Renaming or removing a key is
  version 2.
- Real evidence cannot leave the ING machine. When a real PDF parses badly, describe its
  layout (not its content) and rebuild that layout with the factory.
