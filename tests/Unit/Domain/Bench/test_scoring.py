"""Scoring: desired results against the AI's results."""
from __future__ import annotations
import importlib.util
import unittest
for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from app.Domain.Bench.Data.run_result import Citation, RunResult, StepOutcome  # noqa: E402
from app.Domain.Bench.Data.case import CaseInput  # noqa: E402
from app.Domain.Bench.Services.scoring import score  # noqa: E402
from tests.support import case_data  # noqa: E402


class ScoringTest(unittest.TestCase):
    def test_mismatches_and_evidence(self) -> None:
        case = CaseInput(**case_data())
        citation = Citation(id="p1.c1", file="EV-01_tickets.docx", part="EV-01_tickets.pdf", check="verified")
        result = RunResult(run_id="r", case_reference="KC-1", status="completed", started_at="t", provider="fake",
                           model="fake", prompt_hash="h", verdict="effective", steps=[
                               StepOutcome(ref="01", result="pass", reason=""),
                               StepOutcome(ref="02", result="pass", reason="", citations=[citation])])
        scored = score(result, case)
        self.assertEqual((scored.verdict_match, scored.steps_matched, scored.steps_total), (False, 1, 2))
        self.assertEqual([s.match for s in scored.steps], [True, False])
        self.assertEqual([s.evidence_match for s in scored.steps], [None, True])   # "EV-01 tickets" = "EV-01_tickets"
        self.assertEqual((scored.evidence_matched, scored.evidence_total), (1, 1))


if __name__ == "__main__":
    unittest.main()

