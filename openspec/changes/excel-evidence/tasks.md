# Tasks

## 1. Packages and fake workbooks

- [x] 1.1 Install `openpyxl`, `defusedxml`; pin them in `requirements.txt` with licence comments
- [x] 1.2 `tests/factories/xlsx_factory.py` (`XlsxFactory`): form sheet (title, merged cells, bold, fill, comment, formula, link, dropdown), hidden lookup sheet, defined table, data sheet of 300 rows, pasted picture and an EMF picture, then XML added after saving: checkbox, text box, embedded email (OLE package), picture in a cell; fake data only
- [x] 1.3 Check openpyxl on the fake: values and formulas (two loads), merges, styles, comments, validations, defined tables; write anything missing into design.md

## 2. Schema

- [x] 2.1 `SpreadsheetDocumentData` and its blocks, cells, coverage; `AttachmentLocationKind.SPREADSHEET_EMBEDDED`; `AttachmentData.document` as a union by `schema`
- [x] 2.2 `docs/contracts/spreadsheet_structure.v1.md` and the generated `.json`; contract test like v3

## 3. Parser

- [x] 3.1 `SpreadsheetEvidenceInputParser` with `CellStep` (shown text, values, formulas, styles, comments, links) and `RegionStep` (headings, grids split at empty rows, defined and large tables with `tables/*.jsonl`); unit tests
- [x] 3.2 `DrawingStep` and `ControlStep`: pictures with anchors (EMF/WMF flagged, in-cell pictures), text boxes, charts counted, checkboxes, dropdowns; unit tests
- [x] 3.3 `EmbeddedStep`: OLE objects with sheet and anchor through `OleUnwrapper`, icons marked; `CoverageStep`; unit tests incl. `captured == cells`
- [x] 3.4 Broken, encrypted and `.xlsm` files; same file same JSON; feature tests per spec scenario

## 4. Wiring

- [x] 4.1 Register the parser; Excel inside email and Word is parsed (feature test email > xlsx > embedded PDF, depth 2); `DocumentSummariser` and the BigQuery repository handle the spreadsheet schema
- [x] 4.2 Agent wording and notebook 01 (a fake workbook); evidence map describes workbooks (`Excel, 3 sheets`)

## 5. Locators

- [x] 5.1 `LocatorData` sheet units (`Review!C11`, quoted names, ranges, `s1.b3`); unit tests incl. bad input
- [x] 5.2 `EvidenceUnits`, `LocatorLabels`, `AnchoredTextRenderer` for sheets; rows from `tables/*.jsonl` through a row loader; feature tests per spec scenario

## 6. Docs and checks

- [x] 6.1 README, AGENTS.md, `.ai/guidelines/evidence-structure.md` and `architecture.md`; `deployment-manuals/03-excel.md`
- [x] 6.2 `python -m unittest discover tests`, `python scripts/run_notebooks.py`, `openspec validate --all --strict` pass
