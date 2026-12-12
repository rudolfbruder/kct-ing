"""Write the JSON Schema files of the contracts again, after a change of their classes.

    python scripts/write_contracts.py

A test (tests/Unit/Domain/Evidence/test_evidence_structure_contract.py) fails until they match.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.Domain.Evidence.Data.structured_document import (SpreadsheetDocumentData,  # noqa: E402
                                                          StructuredDocumentData)

CONTRACTS = {
    "evidence_structure.v3.json": StructuredDocumentData,
    "spreadsheet_structure.v1.json": SpreadsheetDocumentData,
}


def main() -> None:
    for name, model in CONTRACTS.items():
        schema = model.model_json_schema(by_alias=True)
        (ROOT / "docs" / "contracts" / name).write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n",
                                                        encoding="utf-8")
        print("written:", name)


if __name__ == "__main__":
    main()
