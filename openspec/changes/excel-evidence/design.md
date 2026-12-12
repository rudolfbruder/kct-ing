# Design

## Context

KCT parses PDF, Word and email into `kct.evidence-structure/3`
(`app/Domain/Evidence/Data/structured_document.py`), one parser per kind behind
`EvidenceInputParser` (`Contracts/evidence_input_parser.py`), picked by
`EvidenceParsers.for_kind` (`Services/evidence_parsers.py`). Parsers return the files they find
(`FoundAttachmentData`); `AttachmentResolver` (`Services/attachment_resolver.py`) parses them two
levels deep. Today an `.xlsx` found inside an email gets `NotParsedReason.NO_PARSER`, and an
`.xlsx` evidence file fails with `UnsupportedEvidence`. Citations are resolved by
`CitationResolver` over `EvidenceUnits` and `LocatorLabels`.

Excel evidence is form-like (agreed 2026-12-11/12): labels next to values, merged cells,
sections, checkboxes, colours with meaning, pasted screenshots, embedded emails and PDFs; 700
different cases, no templates.

## Goals / Non-Goals

Goals: keep everything in the file with its position, deterministic; cite single cells; take
out pictures at full resolution; parse embedded files; measure what was missed (coverage).

Non-goals: per-template label/value mapping; rendering sheets to images; evaluating
conditional formatting; old `.xls`; AI on pictures.

## Decisions

### 1. Own schema, same header

`kct.spreadsheet-structure/1` (`Data/spreadsheet_document.py`, `SpreadsheetDocumentData`).
The header fields are the same names and meaning as in v3: `schema`, `kind` (`spreadsheet`),
`file`, `sha256`, `size_bytes`, `title` (workbook title property, else the first heading of the
first visible sheet), `metadata`, `attachments` (the existing `AttachmentData`), `warnings`.
Then `sheets` and `coverage`.

`AttachmentData.document` becomes `StructuredDocumentData | SpreadsheetDocumentData`, picked by
the `schema` value (pydantic discriminated union), so a Word file holding an Excel file keeps
one inline tree.

Rejected: one schema for everything (user choice 2026-12-11: Excel has cells, sheets,
formulas; forcing them into `parts` and paragraphs loses the grid); a separate file per
attachment (user chose inline).

### 2. Sheets and blocks

```
sheets[]: name, index, state (visible | hidden | very_hidden), used_range ("A1:H40"),
          hidden_rows, hidden_columns, merged ("C3:F3", ...), conditional_formats (rules as text),
          blocks[]
```

Block ids are `s<sheet index>.b<n>` (`s1.b3`), in reading order (by top row, then left column).
Blocks:

| type | What |
|---|---|
| `heading` | A row whose only filled cell is bold, or merged over 3 or more columns, with at most 100 characters. `text`, `ref` |
| `grid` | A rectangle of filled cells, split from the next one by at least one empty row. `range`, `cells[]` |
| `table` | An Excel defined table (Insert > Table), or a grid over 200 rows. `name`, `range`, `columns`, `row_count`, `rows` (first 20), `rows_file` (`tables/s1.b4.jsonl`, every row) |
| `image` | `file`, `sha256`, `format`, `width`, `height`, `anchor` ("B16:H32"), `alt_text`, `in_cell`, `readable` (false for EMF/WMF) |
| `textbox` | `text`, `anchor` |
| `field` | `control` (checkbox, dropdown), `label`, `value`, `checked`, `ref` or `anchor` |

A cell: `ref` ("C11"), `text` (as shown), `value` (typed: number, bool, ISO date), `formula`
(when it has one), `merged` ("C3:F3", on the top-left cell only), and only when set: `bold`,
`fill` ("#FF0000"), `color`, `comment` (`author`, `text`), `link`.

Why split grids at empty rows: forms are blocks of rows with gaps between sections; it is
deterministic and needs no guessing. Rejected: detecting label/value pairs (breaks on each
template that differs; the reason the business failed).

Why 200 rows: a form fits in far fewer; more rows are a data export. A constant at the top of
the step, changed only with a test.

### 3. Values as shown

openpyxl gives the typed value and the number format, not the shown text. The workbook is read
twice: `data_only=True` for the values Excel saved, `data_only=False` for formulas. `text` is
made from value and number format for the common formats (dates and times, percent, fixed
decimals, thousands separator, text `@`); for any other format `text` is the plain value and the
cell keeps `number_format`. A formula with no saved value (file never opened in Excel) has
`value` null and a warning.

### 4. Pictures, text boxes, checkboxes, embedded files

openpyxl does not keep these, so they are read from the package XML (an `.xlsx` is a ZIP),
with `lxml` and a parser that does not resolve entities or load from the network:

- `xl/drawings/drawingN.xml` (linked from the sheet): `pic` (picture: media file, `from`/`to`
  anchor cells, `descr` = alt text), `sp` with `txBody` (text box), `graphicFrame` (chart:
  counted in coverage).
- Pictures in cells (`xl/richData/`): taken out, `in_cell: true`.
- Checkboxes: `xl/ctrlProps/ctrlPropN.xml` (`checked="Checked"`), anchor from the sheet's
  `<controls>`; the label is the control's text, else the cell to its left.
- Dropdowns: data validations of type `list`: a `field` for each validated cell that has a value.
- Embedded files: the sheet's `<oleObjects>` (anchor, progId) and `xl/embeddings/*`, unwrapped
  by the existing `OleUnwrapper`; found with `AttachmentLocationKind.SPREADSHEET_EMBEDDED`,
  `sheet` and `anchor`. Their icon pictures are `icon: true`.

Pictures are the original bytes from `xl/media/` at full size; cropping in Excel is recorded,
not applied. EMF/WMF are saved with `readable: false` and counted.

### 5. Large tables

The JSON keeps `columns`, `row_count` and the first 20 rows; every row goes to
`tables/<block id>.jsonl` next to `structure.json` (one JSON array of cells per line). The JSON
stays readable and small enough for one BigQuery row. Rejected: all rows inline (a 10 000-row
export makes the JSON and the prompt huge); dropping rows (loses evidence).

### 6. Coverage

`coverage`: `cells` (filled cells in the file), `captured` (cells in blocks), `images`,
`unreadable_images` (EMF/WMF), `in_cell_images`, `embedded_files`, `charts`, `not_understood`
(names of parts the parser did not read), `hidden_sheets`. A test checks `captured == cells` on
the fake workbook.

### 7. Locators

A sheet unit is `<sheet>!<cell or range>`, quoted like Excel when the name has spaces:
`EV-12.xlsx › Review!C11`, `EV-12.xlsx › 'Access list'!A3:E3`, `EV-14.docx › a1 › Users!B7`.
Block ids (`s1.b3`) are also valid units. `LocatorData` gets the sheet unit; `EvidenceUnits`
finds a cell in grids and tables, reading rows beyond the first 20 from `tables/*.jsonl` through
a row loader the query passes in (storage read). Labels: `sheet "Review", cell C11`, plus
`(row "Result")` when the row's first filled cell is text, and `column "Status"` in tables.
`AnchoredTextRenderer` shows each sheet as:

```
--- sheet Review
[Review!A1] heading: Access review KC-0472
[Review!A3] Control owner: | [Review!C3:F3] J. Novak
[Review!A11] Result: | [Review!C11] 1 exception {fill:#FF0000}
[s1.b6] picture: Screenshot SU01 (images/s1_1.png) at B16:H32
[Users!A1:E1] table "Users" (400 rows, first 20 shown): User | Role | Status | ...
[Users!A2] jdoe | Admin | Disabled ...
```

### 8. Code structure

- `Parsers/Spreadsheet/spreadsheet_evidence_input_parser.py` (`SpreadsheetEvidenceInputParser`,
  implements `EvidenceInputParser`, `kind = SPREADSHEET`, extensions `.xlsx`, `.xlsm`),
  registered in the provider's parser list; `ContentFileTypeDetector` already returns
  `SPREADSHEET` for `xl/` packages.
- Steps in `Parsers/Spreadsheet/Steps/`: `CellStep` (cells and text), `RegionStep` (headings,
  grids, tables), `DrawingStep` (pictures, text boxes, charts), `ControlStep` (checkboxes,
  dropdowns), `EmbeddedStep` (OLE objects), `CoverageStep`.
- `SheetContext` like `WordContext`. XML helpers in `Parsers/Spreadsheet/sheet_xml.py`.
- No AI, no network.

### 9. Results and summary

No migration. `DocumentSummariser` handles both document types: `part_count` = sheets,
`table_count`, `image_count` (not icons, not unreadable), `field_count`. The BigQuery repository
reads rows whose `schema` is v3 or spreadsheet v1.

### 10. What openpyxl does and does not do (checked on the fake workbook, task 1.3)

- Reads values (dates as `datetime`), number formats, bold, fill (`00FF0000`, alpha first),
  comments with author, links, merged ranges, list validations, defined tables, sheet state and
  the workbook title. Formulas come from the second load; a formula openpyxl or another tool
  saved without a result has value `None` in the first load.
- Font colours from the theme are not plain colours: only `rgb` colours are kept.
- A picture in a cell is a cell with value `#VALUE!` (type `e`) and a `vm` attribute: the
  parser shows the picture instead of the error text.
- **openpyxl opens every picture with Pillow while loading, and a broken EMF picture stops the
  whole load** (`ZeroDivisionError` in Pillow's WMF reader). The parser therefore hands
  openpyxl a copy of the package without the sheets' links to their drawings; pictures,
  text boxes and charts are read from the XML by the parser itself (decision 4).

## Risks / Trade-offs

- Shown text for rare number formats is the plain value: `number_format` is kept so a person
  can check. Coverage counts these.
- Big grids that are really forms over 200 rows become tables: rare; the threshold is a constant.
- Fake workbooks are built with openpyxl plus XML added after saving (checkboxes, text boxes,
  embedded objects, in-cell pictures). Real Excel may write variants; coverage at ING shows them.

## Open Questions

- Should hidden sheets be rendered for the assessment, or only listed? Proposed: rendered, marked hidden.
