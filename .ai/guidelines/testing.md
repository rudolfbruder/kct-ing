# Testing

## What must pass

Before every commit and push:

```bash
python -m unittest discover tests        # no cloud, no cost
python scripts/run_notebooks.py          # every notebook, on a temporary folder, results in memory
```

Use the project's `.venv` (`.venv/bin/python`). A change is not done while either fails;
report failures with their output, never hide them.

## Where tests go

Tests mirror `app/`, Laravel style:

```
tests/
  support.py                         evidence_domain(folder), clean_settings(folder), ROOT
  sample_pdf.py                      the sample PDF (reportlab + pypdf); fake data only
  factories/                         fake Word (DocxFactory), Outlook (MsgFactory), .eml (EmlFactory) and Excel
                                     (XlsxFactory) files, with pictures, tables, fields and files inside; fake data only
  Unit/Domain/Evidence/
    Parsers/Pdf/test_pdf_evidence_input_parser.py
    Parsers/Spreadsheet/test_spreadsheet_evidence_input_parser.py   the fake workbook, cell by cell
    test_storage_drivers.py          bucket and BigQuery with fake Google clients
    test_evidence_structure_contract.py   the JSON Schema files match the DTOs (python scripts/write_contracts.py)
  Feature/
    Evidence/test_parse_evidence.py  the action on a temporary folder
    Http/test_api.py                 the API (FastAPI TestClient)
    Presentation/test_structure_viewer.py   the app, driven by its methods
    test_repository_hygiene.py       no secrets, documents or notebook outputs in git
```

A new module gets a test in the mirrored folder; a new action also gets a Feature test. Every
test folder has an `__init__.py` (unittest discovery needs it).

## Rules

- **Never call Google in tests.** Use `LocalEvidenceStorage` and `MemoryParseResultRepository`
  (`tests.support.evidence_domain`), or pass a `mock.MagicMock()` client to the Google drivers.
- **Never use the developer's settings.** Wrap code that reads `settings()` or `boot()` in
  `clean_settings(tmp)`, and clear `boot` (`boot.cache_clear()`) when the test boots the app.
- **Only fake evidence.** Add what a test needs to `tests/sample_pdf.py` or `tests/factories/`;
  no PDF, Word, email or Excel files in git. Every fake file is made in code when the test runs.
- Assert on values from `tests/sample_pdf.py` (`GRID_ROWS`, `TICKET_URL`, ...), not on copies.
