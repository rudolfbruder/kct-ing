# Proposal

## Why

Excel evidence is the part nobody on the project can handle today: the business, the testers
and the data scientists said so. The files are not data tables. They are corporate forms laid
out on a grid: labels next to values, merged cells, sections, checkboxes and dropdowns, colours
that mean something, pasted screenshots, and emails or PDFs embedded as objects. All 700 cases
differ, so there are no templates to map. KCT already reads PDF, Word and email; Excel files are
saved but marked "no parser", so the effectiveness check cannot see them.

## What Changes

- **Excel parser** for `.xlsx` and `.xlsm`, without AI (same file, same JSON). It is generic:
  it keeps every filled cell with its position, and lets the reader (person or model) see the
  layout, instead of guessing labels and values.
- **Own schema `kct.spreadsheet-structure/1`**, with the same header as the other evidence
  (`schema`, `kind`, `file`, `sha256`, `size_bytes`, `title`, `metadata`, `attachments`,
  `warnings`) so the agent, BigQuery and the map treat every file alike. Per sheet: name,
  hidden or not, used range, and blocks in reading order:
  - `heading`: a title row (one bold or merged cell alone on its row);
  - `grid`: a form-like area, every filled cell with its reference (`C11`), the text as Excel
    shows it, the typed value, the formula, merged range, and bold, fill, font colour, comment
    and link only when set;
  - `table`: Excel's own defined tables, and areas over 200 rows; the JSON holds the column
    names, the row count and the first 20 rows, all rows go to `tables/<block>.jsonl`;
  - `image`: pasted pictures taken out at full resolution (not a render of the sheet), with the
    cells they cover, `sha256`, size, alt text; EMF/WMF pictures saved and flagged;
  - `textbox` and `field` (checkboxes, dropdowns from data validation).
- **Coverage report** per file: cells captured, pictures, unreadable picture formats, objects
  not understood, hidden sheets, rows and columns. Run over all cases at ING, it shows where the
  parser falls short without sharing any file.
- **Files embedded in Excel** (emails, PDFs, Word, other Excel files) are found with their sheet
  and cell and parsed through the existing attachment resolver, two levels deep. Excel files
  inside emails and Word files, today "no parser", are now parsed.
- **Locators**: a cell is cited as `EV-12.xlsx › Review!C11` (also inside attachments:
  `EV-14.docx › a1 › Users!B7`); labels like `sheet "Review", cell C11 (row "Result")`. The text
  view and `resolve()` handle sheets, including rows that are only in `tables/*.jsonl`.
- **The parsing agent, notebook 01 and the bucket listing** accept `.xlsx` and `.xlsm`.
- **JSON contract:** new `docs/contracts/spreadsheet_structure.v1.md` and `.json`.
  `kct.evidence-structure/3` is unchanged except that an attachment's `document` may now be a
  spreadsheet document (picked by its `schema`). **BigQuery:** no new migration; the summary
  columns of migration 008 are filled for Excel too (`kind` `spreadsheet`, `part_count` = sheets).
- **New packages** (to be approved by the bank):
  | Package | Licence | Native code | For |
  |---|---|---|---|
  | `openpyxl` | MIT | no (needs `et-xmlfile`, MIT, no) | cells, styles, merges, comments, validation, defined tables |
  | `defusedxml` | PSF | no | openpyxl uses it on its own to block XML attacks in untrusted files |
- Out of scope: old `.xls` (stays "old Office format"), evaluating conditional formatting
  (the rules are recorded, not the resulting colours), charts (flagged), pivot tables (their
  cached cells are read as cells), AI on pictures (image-analysis change), a picture of each
  sheet.

## Capabilities

### New Capabilities
- `evidence-spreadsheet-parsing`: Excel workbooks into `kct.spreadsheet-structure/1`: sheets,
  blocks, cells, pictures, controls, embedded files, coverage.

### Modified Capabilities
- `evidence-locators`: addresses, labels, text and resolving for sheet cells and rows.
- `evidence-nested-attachments`: Excel files inside other files are parsed; files embedded in
  Excel are attachments with sheet and cell.
- `evidence-parse-results`: `.xlsx` and `.xlsm` are read; the summary covers spreadsheets.

## Impact

- New: `app/Domain/Evidence/Parsers/Spreadsheet/` (parser and steps), `Data/spreadsheet_document.py`,
  `tests/factories/xlsx_factory.py`, `docs/contracts/spreadsheet_structure.v1.*`,
  `deployment-manuals/03-excel.md`.
- Changed: `EvidenceKind` (already has `spreadsheet`), `AttachmentLocationKind`
  (`spreadsheet_embedded`), `AttachmentData.document`, the provider, `DocumentSummariser`,
  `EvidenceUnits`, `LocatorLabels`, `AnchoredTextRenderer`, `CitationResolver`,
  `BigQueryParseResultRepository.for_case` (reads both schemas), the agent's wording, notebook 01.
