# Contracts

JSON that KCT hands to other applications.

| File | Model | What |
|---|---|---|
| `evidence_structure.v2.md`, `.json` | `StructuredDocumentData` (`app/Domain/Evidence/Data/structured_document.py`) | One evidence file as JSON: pages with headings, paragraphs, tables and pictures; sections; links, form fields, attachments |

After changing `StructuredDocumentData` (or a class it uses), write the JSON Schema again
(a test fails until it matches):

```bash
python -c "import json; from app.Domain.Evidence.Data.structured_document import StructuredDocumentData as D; open('docs/contracts/evidence_structure.v2.json', 'w').write(json.dumps(D.model_json_schema(by_alias=True), indent=2, ensure_ascii=False) + '\n')"
```

The BigQuery tables are defined in `database/migrations/` (README: "BigQuery tables"). The
parsed documents go into `test_plans`, `control_details` and `evidences`, one row per parse,
with this JSON in the column `document`.
