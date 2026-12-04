"""CaseInput: validation of a case and its desired verdict."""
from __future__ import annotations
import importlib.util
import unittest
for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from app.Domain.Bench.Data.case import CaseInput  # noqa: E402
from tests.support import case_data  # noqa: E402


class CaseInputTest(unittest.TestCase):
    def test_validation(self) -> None:
        with self.assertRaisesRegex(ValueError, "unique"):
            CaseInput(**case_data(steps=[{"ref": "01", "description": "a", "desired_result": "pass"}] * 2))
        with self.assertRaisesRegex(ValueError, "at least one"):
            CaseInput(**case_data(steps=[]))
        with self.assertRaisesRegex(ValueError, "letters, digits"):
            CaseInput(**case_data(reference="../x"))
        with self.assertRaises(ValueError):
            CaseInput(**case_data(steps=[{"ref": "01", "description": "a", "desired_result": "maybe"}]))

    def test_desired_verdict_given_or_derived(self) -> None:
        self.assertEqual(CaseInput(**case_data()).expected_verdict, "not_effective")       # a step fails
        passing = case_data(steps=[{"ref": "01", "description": "a", "desired_result": "pass"}])
        self.assertEqual(CaseInput(**passing).expected_verdict, "effective")
        self.assertEqual(CaseInput(**passing, desired_verdict="not_effective").expected_verdict, "not_effective")


if __name__ == "__main__":
    unittest.main()

