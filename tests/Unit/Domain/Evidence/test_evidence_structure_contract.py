"""The JSON Schema files of the contracts stay equal to their classes."""
from __future__ import annotations

import json
import unittest

from scripts.write_contracts import CONTRACTS
from tests.support import ROOT


class EvidenceStructureContractTest(unittest.TestCase):
    def test_json_schema_files_are_up_to_date(self) -> None:
        for name, model in CONTRACTS.items():
            with self.subTest(name):
                path = ROOT / "docs" / "contracts" / name
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), model.model_json_schema(by_alias=True),
                                 f"{model.__name__} changed: run python scripts/write_contracts.py")


if __name__ == "__main__":
    unittest.main()
