"""The JSON Schema file of the evidence structure stays equal to StructuredDocumentData."""
from __future__ import annotations

import json
import unittest

from app.Domain.Evidence.Data.structured_document import StructuredDocumentData
from tests.support import ROOT


class EvidenceStructureContractTest(unittest.TestCase):
    def test_json_schema_file_is_up_to_date(self) -> None:
        path = ROOT / "docs" / "contracts" / "evidence_structure.v1.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                         StructuredDocumentData.model_json_schema(by_alias=True),
                         "StructuredDocumentData changed: regenerate docs/contracts/evidence_structure.v1.json "
                         "(see docs/contracts/README.md)")


if __name__ == "__main__":
    unittest.main()
