"""Bench runs end to end with the fake AI: launch, store, score, failures."""
from __future__ import annotations
import importlib.util
import sqlite3
import unittest
from types import SimpleNamespace
from unittest import mock
for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from factories import BenchCaseFactory  # noqa: E402
from tests.support import FakeAiTest, case_data  # noqa: E402


class RunActionsTest(FakeAiTest):
    def seeded(self, driver: str = "sqlite"):
        bench = self.services(driver)
        return BenchCaseFactory().seed(SimpleNamespace(bench=bench)), bench

    def test_run_reproduces_the_desired_results(self) -> None:
        reference, bench = self.seeded()
        messages = []
        run = bench.launch_run.execute(reference, label="poc-1", progress=messages.append)
        result = run.result

        self.assertEqual(run.metadata.status, "completed")
        self.assertEqual(run.metadata.parts_total, 4)                        # Word + the PDF in 3 parts
        self.assertEqual((result.verdict, [s.result for s in result.steps]), ("not_effective", ["fail", "fail", "pass"]))
        self.assertEqual([e.file for e in result.evidence],
                         ["EV-01_password_reset_tickets_SAMPLE.docx", "EV-05_service_desk_log_export_SAMPLE.pdf"])
        checks = {c.id: (c.check, c.found_page) for s in result.steps for c in s.citations}
        self.assertEqual(checks, {"p1.c1": ("verified", 1), "p1.c2": ("verified", 1), "p1.c3": ("verified", 1),
                                  "p2.c1": ("verified", 1), "p2.c2": ("wrong_page", 12), "p2.c3": ("not_found", None)})
        self.assertEqual(result.checks.model_dump(), {"verified": 4, "wrong_page": 1, "not_found": 1, "unverifiable": 0})
        self.assertFalse(result.needs_review)                                # every step has a found quote
        self.assertEqual(result.steps[0].citations[0].file, "EV-01_password_reset_tickets_SAMPLE.docx")
        self.assertEqual(result.steps[0].citations[0].part, "EV-01_password_reset_tickets_SAMPLE.pdf")

        self.assertEqual((run.score.verdict_match, run.score.steps_matched, run.score.evidence_matched),
                         (True, 3, 3))
        self.assertEqual(run.metadata.steps_matched, 3)
        self.assertEqual(len(run.prompts), 2)
        self.assertEqual(len(run.metadata.prompt_hash), 12)
        self.assertTrue(messages[-1].startswith("✅"))

    def test_the_desired_results_never_reach_the_ai(self) -> None:
        from app.Domain.Ai.Agents.agent import Agent

        reference, bench = self.seeded()
        sent = []
        original = Agent.prompt

        def spy(agent, text, attachments=None, **kwargs):
            sent.append(text)
            return original(agent, text, attachments, **kwargs)

        with mock.patch.object(Agent, "prompt", spy):
            bench.launch_run.execute(reference)
        case = bench.cases.find(reference)
        secrets = [case.desired_reason] + [s.desired_reason for s in case.steps] + ['"desired']
        self.assertEqual(len(sent), 5)                                       # 4 parts + the verdict
        for text in sent:
            for secret in secrets:
                self.assertNotIn(secret, text)

    def test_flat_tables_for_sql(self) -> None:
        reference, bench = self.seeded()
        run_id = bench.launch_run.execute(reference).metadata.run_id
        with sqlite3.connect(self.tmp / "bench.sqlite") as con:
            missing = con.execute('SELECT step_ref, quote FROM bench_citations WHERE run_id = ? AND "check" = ?',
                                  (run_id, "not_found")).fetchall()
            matched = con.execute('SELECT step_ref, "match" FROM bench_run_steps WHERE run_id = ? ORDER BY position',
                                  (run_id,)).fetchall()
        self.assertEqual([m[0] for m in missing], ["03"])
        self.assertEqual(matched, [("01", 1), ("02", 1), ("03", 1)])

    def test_runs_keep_the_case_as_it_was(self) -> None:
        reference, bench = self.seeded("memory")
        first = bench.launch_run.execute(reference)
        data = bench.cases.find(reference).as_input().model_dump()
        data["steps"][2]["desired_result"] = "fail"
        bench.update_case.execute(reference, data)
        self.assertEqual(bench.runs.find(first.metadata.run_id).case.steps[2].desired_result, "pass")
        self.assertTrue(bench.runs.score(first.metadata.run_id).case_changed)
        self.assertEqual(bench.runs.score(first.metadata.run_id).steps_matched, 3)    # scored against its own copy
        second = bench.launch_run.execute(reference)
        self.assertEqual(second.score.steps_matched, 2)
        self.assertFalse(bench.runs.score(second.metadata.run_id).case_changed)
        self.assertEqual([r.run_id for r in bench.runs.list(reference)], [second.metadata.run_id, first.metadata.run_id])

    def test_without_evidence_every_step_needs_review(self) -> None:
        bench = self.services()
        bench.create_case.execute(case_data())
        run = bench.launch_run.execute("KC-1")
        self.assertIsNone(run.result.verdict)
        self.assertEqual([s.result for s in run.result.steps], ["no_evidence", "no_evidence"])
        self.assertTrue(run.result.needs_review)
        self.assertIn("No evidence files", run.result.reason)
        self.assertFalse(run.score.verdict_match)

    def test_a_failed_run_is_stored_as_failed(self) -> None:
        reference, bench = self.seeded()
        with mock.patch("app.Domain.Bench.Actions.execute_run.BenchVerdictAgent.prompt", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError), self.assertLogs("kct", "ERROR"):
                bench.launch_run.execute(reference)
        [meta] = bench.runs.list(reference)
        self.assertEqual((meta.status, meta.error), ("failed", "RuntimeError: boom"))


if __name__ == "__main__":
    unittest.main()

