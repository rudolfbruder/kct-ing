"""The RunResult JSON Schema file stays equal to the class."""
from __future__ import annotations
import importlib.util
import json
import unittest
for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from app.Domain.Bench.Data.run_result import RunResult  # noqa: E402
from tests.support import ROOT  # noqa: E402


class ContractTest(unittest.TestCase):
    def test_json_schema_file_is_up_to_date(self) -> None:
        path = ROOT / "docs" / "contracts" / "run_result.v1.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), RunResult.model_json_schema(),
                         "RunResult changed: regenerate docs/contracts/run_result.v1.json (see its README) "
                         "and raise SCHEMA_VERSION when the change is not only an addition")


if __name__ == "__main__":
    unittest.main()

