# Contracts

JSON Schemas of what KCT hands to other applications.

| File | Model | What |
|---|---|---|
| `run_result.v1.json` | `RunResult` (`app/Domain/Bench/Data/run_result.py`) | The answer of one bench run: verdict, steps, checked citations, evidence hashes |
| `evidence_structure.v1.json`, `.md` | `StructuredDocumentData` (`app/Domain/Evidence/Data/structured_document.py`) | One evidence file as structured JSON: sections, paragraphs, tables, pictures, attachments |

Versioning: adding a field raises the minor version (`SCHEMA_VERSION` 1.0 to 1.1); renaming
or removing one raises the major version and gets a new file (`run_result.v2.json`).

After changing `RunResult`, write the file again (a test fails until it matches):

```bash
python -c "import json; from app.Domain.Bench.Data.run_result import RunResult; open('docs/contracts/run_result.v1.json', 'w').write(json.dumps(RunResult.model_json_schema(), indent=2) + '\n')"
```

After changing `StructuredDocumentData` (or a class it uses), write its file again:

```bash
python -c "import json; from app.Domain.Evidence.Data.structured_document import StructuredDocumentData as D; open('docs/contracts/evidence_structure.v1.json', 'w').write(json.dumps(D.model_json_schema(by_alias=True), indent=2) + '\n')"
```
