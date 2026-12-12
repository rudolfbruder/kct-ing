# Contracts

JSON that KCT hands to other applications.

| File | Model | What |
|---|---|---|
| `evidence_structure.v3.md`, `.json` | `StructuredDocumentData` (`app/Domain/Evidence/Data/structured_document.py`) | One evidence file (PDF, Word, email) as JSON: parts with headings, paragraphs, lists, tables, pictures and fields; sections; the email header; attachments parsed inline |
| `spreadsheet_structure.v1.md`, `.json` | `SpreadsheetDocumentData` (`app/Domain/Evidence/Data/spreadsheet_document.py`) | One Excel workbook as JSON: sheets with headings, grids of cells, tables, pictures, text boxes and fields; coverage; attachments parsed inline. Same header as the evidence structure; an attachment's `document` may be either |
| `evidence_structure.v2.md`, `.json` | (earlier) | The PDF-only version, for JSON written before version 3 |

After changing `StructuredDocumentData`, `SpreadsheetDocumentData` (or a class they use),
write the JSON Schema files again (a test fails until they match):

```bash
python scripts/write_contracts.py
```

The BigQuery tables are defined in `database/migrations/` (README: "BigQuery tables"). The
parsed documents go into `test_plans`, `control_details` and `evidences`, one row per parse,
with this JSON in the column `document`.
