# 03: Excel evidence (`.xlsx`, `.xlsm`)

Adds parsing of Excel workbooks into their own JSON (`kct.spreadsheet-structure/1`, same
header as v3): sheets (hidden ones too), every filled cell with its reference, shown text,
typed value, formula and look, headings, grids, tables (long ones in `tables/*.jsonl`),
pictures at full size, text boxes, checkboxes, dropdowns, files embedded in sheets, and a
coverage report. Cells get addresses the assessment can cite (`EV-12.xlsx › Review!C11`).
No migration: the summary columns of 008 are filled for workbooks too.

Needs manuals 01 and 02 applied first.

Read `README.md` of this folder first (the token rules). Paths below are as in the ZIP
(`app/...`); map them to the ING layout (`src/...`) once, as the README says.

## Step 0: Unzip and install

```bash
Z=/tmp/kct-zip/kct-ing-<branch>         # the unzipped ZIP, one folder
pip install openpyxl==3.1.5 defusedxml==0.7.1
```

Both are pure Python. `openpyxl` (MIT) needs `et-xmlfile` (MIT), installed with it.
`defusedxml` (PSF) is used by openpyxl on its own to block XML attacks in untrusted files.
Add the two lines with their comments from `$Z/requirements.txt` to the ING `requirements.txt`.

## Step 1: Find ING fixes in the files this change touches

```bash
git log --oneline -- <ING path of>/structured_document.py <ING path of>/attachment_resolver.py <ING path of>/evidence_units.py <ING path of>/anchored_text_renderer.py
```

If a commit after manual 02 touched them, keep that commit's fix when you make the changes of
Step 3 (they are small edits, not replacements).

## Step 2: Copy (new files)

Copy each with `cp`, then fix only the imports (`grep -n "^from\|^import"`).

| From the ZIP | What it is |
|---|---|
| `app/Domain/Evidence/Parsers/Spreadsheet/` (whole folder, with `Steps/`) | the parser: `SpreadsheetEvidenceInputParser`, `WorkbookPackage`, `CellText`, `SheetContext`, six steps |
| `app/Domain/Evidence/Data/spreadsheet_document.py` | the workbook DTOs |
| `app/Domain/Evidence/Services/sheet_units.py` | finding cells, ranges and blocks of a workbook, their text and labels |
| `scripts/write_contracts.py` | writes both JSON Schema files |
| `docs/contracts/spreadsheet_structure.v1.md`, `.json` | the contract |
| `tests/factories/xlsx_factory.py` | the fake workbook (fake data only) |
| `tests/Unit/Domain/Evidence/Parsers/Spreadsheet/` (whole folder) | parser unit tests |
| `tests/Feature/Evidence/{test_spreadsheet_evidence,test_spreadsheet_citations}.py` | feature tests |
| `tests/Unit/Domain/Evidence/test_evidence_structure_contract.py` | **replaces**: checks both contracts |

## Step 3: Change (add to the ING file, do not replace it)

1. **`Data/structured_document.py`** (the order matters, it avoids a circular import):
   - import `SpreadsheetDocumentData` from `spreadsheet_document.py` at the top;
   - `AttachmentLocationData`: add `sheet: Optional[str] = None` and `anchor: Optional[str] = None`;
   - `AttachmentData.document`: type `Optional["EvidenceDocument"]`;
   - after `StructuredDocumentData`, add `_schema_of()` and `EvidenceDocument` (the union by
     `schema`), then the three `model_rebuild()` calls; copy this block from the ZIP
     (`grep -n "EvidenceDocument\|_schema_of\|model_rebuild" $Z/app/Domain/Evidence/Data/structured_document.py`);
   - `ParsedEvidenceData.document`: type `EvidenceDocument`.
2. **`Data/parse_result.py`**: `document: EvidenceDocument` (import it instead of `StructuredDocumentData`).
3. **`Data/citation_check.py`**: add `cell: Optional[str] = None`.
4. **`Data/evidence_map.py`**: `describe()` starts with `if isinstance(document, SpreadsheetDocumentData): return _describe_workbook(document)`; copy `_describe_workbook` from the ZIP.
5. **`Enums/attachment_location_kind.py`**: values `SPREADSHEET_EMBEDDED`, `SPREADSHEET_LINKED`,
   their labels ("embedded in", "linked from"), and the property `is_link`.
6. **`Services/attachment_resolver.py`**: `found.location.kind.is_link` instead of
   `== AttachmentLocationKind.WORD_LINKED`; `_where()` adds `_place(found.location)`;
   `_describe()` uses `getattr(document, "email", None)`. Copy `_place` from the ZIP.
7. **`Services/document_summariser.py`**: `part_count=_part_count(document)`, `field_count`
   with `getattr(d, "form_fields", [])`, `email = getattr(document, "email", None)`; copy `_part_count`.
8. **`Services/bigquery_parse_result_repository.py`**: `READ_SCHEMAS = [SCHEMA, SPREADSHEET_SCHEMA]`;
   in `for_case()` the filter is `` `schema` IN UNNEST(@schemas) `` with
   `bigquery.ArrayQueryParameter("schemas", "STRING", READ_SCHEMAS)`.
9. **`Services/evidence_units.py`**: constructor with `sheets: SheetUnits = None`; `find()`
   gets `rows=None` and, after the attachment lookup, sends workbooks to `_sheet_unit()`;
   `FoundUnit` gets `cell`. Copy `__init__`, `find` and `_sheet_unit` from the ZIP.
10. **`Services/locator_labels.py`**: constructor with `sheets`; `label()` sends workbooks to
    `self.sheets.label(document, locator)`.
11. **`Services/citation_resolver.py`**: `check(..., rows=None)` passes `rows` to `units.find`
    and sets `cell=found.cell`.
12. **`Services/anchored_text_renderer.py`**: `_content()` sends workbooks to `_workbook()`;
    copy `_workbook`, `_sheet_block`, `_sheet_address`, `_look` from the ZIP.
13. **`Data/locator.py`**: the patterns `SHEET_BLOCK_UNIT`, `SHEET_UNIT`, the check in
    `parse()`, the properties `sheet` and `cells`, and `block_id` for `s1.b6`. Copy them from
    the ZIP (`grep -n "SHEET" ...`).
14. **`Queries/evidence_queries.py`**: in `resolve()`, pass
    `rows=lambda relative: self.output_file(result, relative)` to `citations.check`.
15. **`app/Providers/evidence_service_provider.py`**: add `SpreadsheetEvidenceInputParser()`
    to the parsers list.
16. **`app/Presentation/structure_viewer.py`**: `summary()` starts with the workbook branch
    from the ZIP.
17. **Agent**: the words "Excel" in `prompts/kct_parsing_agent.md` (lines 2-3) and in the
    docstrings of `case_status` / `case_map` in `parsing_agent_tools.py`.
18. **Notebooks 01 and 02**: notebook 01 writes a fake workbook (`XlsxFactory`) and has a cell
    that parses it; in both, the "read values" cell has a workbook branch. Copy those cells
    only if ING did not change the notebooks.
19. **Tests that change**: `test_storage_drivers.py` (the `IN UNNEST(@schemas)` assertion),
    `test_api.py` (the 415 case uses `x.pptx`, because `.xlsx` is parsed now),
    `test_locator.py` (sheet tests).
20. **`docs/contracts/README.md`**: the row for the spreadsheet contract and
    `python scripts/write_contracts.py`.

## Step 4: Check

```bash
python scripts/write_contracts.py              # only if the contract test fails after Step 3
python -m unittest discover tests 2>&1 | tail -3
python scripts/run_notebooks.py 2>&1 | tail -3
```

Then on the Workbench, with a real case that holds Excel evidence:

```text
$ ./kct.sh agent
[user]: show cases of IAM
[user]: parse KC-0472
[agent]: ✅ EV-12.xlsx  spreadsheet  ...
```

And the coverage of every parsed workbook, so gaps show without opening any file:

```sql
SELECT file, JSON_VALUE(document, '$.coverage.cells') AS cells,
       JSON_VALUE(document, '$.coverage.captured') AS captured,
       JSON_VALUE(document, '$.coverage.unreadable_images') AS emf_wmf,
       JSON_QUERY(document, '$.coverage.not_understood') AS not_understood
FROM <dataset>.evidences WHERE schema = 'kct.spreadsheet-structure/1'
```

`captured` lower than `cells`, or anything in `not_understood`, is worth a look: tell the
developers what kind of object it was (never send the file).

## Errors

| Error | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: openpyxl` | Step 0 not done | `pip install openpyxl==3.1.5 defusedxml==0.7.1` |
| `ImportError` / `PydanticUndefinedAnnotation: EvidenceDocument` | circular import in Step 3.1 | `spreadsheet_document.py` must not import `structured_document.py`; `structured_document.py` imports it at the top and calls the `model_rebuild()` lines at the end |
| `.xlsx` still gives 415 / "no parser" | provider not updated | Step 3.15 |
| `InvalidEvidenceError: ... protected with a password` | the workbook is encrypted | expected: listed as not readable |
| a picture has `readable: false` | it is EMF or WMF (pasted from another Office program) | expected: saved, counted in coverage; a model cannot read it |
| `ZeroDivisionError` in `WmfImagePlugin` | openpyxl was given the original file | the parser must load `package.for_openpyxl()`, not the original bytes |
| contract test fails | DTOs changed at ING | `python scripts/write_contracts.py` |
