"""The bench: cases with desired results, runs with checked quotes, scores (fake AI)."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from factories import BenchCaseFactory  # noqa: E402
from app.Domain.Ai.Data.attachments import Document  # noqa: E402
from app.Domain.Bench.Services.case_service import CaseExistsError, CaseService  # noqa: E402
from app.Domain.Bench.Data.run_result import Citation, RunResult, StepOutcome  # noqa: E402
from app.Domain.Bench.Data.case import CaseInput  # noqa: E402
from app.Domain.Bench.Services.quote_checker import QuoteChecker, normalise  # noqa: E402
from app.Domain.Bench.Services.run_service import RunService  # noqa: E402
from app.Domain.Bench.Services.scoring import score  # noqa: E402
from app.Support.config import settings  # noqa: E402
from app.Domain.Storage.Drivers.memory_bench_repository import MemoryBenchRepository  # noqa: E402
from app.Domain.Storage.Drivers.sqlite_bench_repository import SqliteBenchRepository  # noqa: E402
from app.Domain.Storage.Exceptions import DatabaseConfigurationError, RecordNotFoundError  # noqa: E402
from app.Domain.Evidence.Services.evidence_service import EvidenceService  # noqa: E402
from app.Domain.Evidence.Data.uploaded_file import UploadedFile  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def case_data(reference: str = "KC-1", **changes) -> dict:
    data = {"reference": reference, "title": "Sample", "steps": [
        {"ref": "01", "description": "Check A", "desired_result": "pass"},
        {"ref": "02", "description": "Check B", "desired_result": "fail", "desired_reason": "B is missing",
         "desired_evidence": [{"file": "EV-01 tickets.docx", "location": "page 1"}]},
    ]}
    data.update(changes)
    return data


def pdf(pages) -> bytes:
    """A small PDF with one line of text per page."""
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    for text in pages:
        page.drawString(72, 720, text)
        page.showPage()
    page.save()
    return buffer.getvalue()


class FakeAiTest(unittest.TestCase):
    """Runs with the fake AI and a temporary storage folder, whatever the developer's settings."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="kct-bench-"))
        env = {k: v for k, v in os.environ.items() if not k.startswith("KCT_")}
        # NO_GCE_CHECK: google.auth does not wait for a Workbench metadata server that is not there.
        env.update(NO_GCE_CHECK="True", KCT_ENV_FILE="", KCT_AI_PROVIDER="fake", KCT_STORAGE_ROOT=str(self.tmp))
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        # settings() is cached: read this test's environment, and give the next test its own again.
        settings.cache_clear()
        self.addCleanup(settings.cache_clear)

    def services(self, driver: str = "sqlite"):
        database = SqliteBenchRepository(self.tmp / "bench.sqlite") if driver == "sqlite" else MemoryBenchRepository()
        cases = CaseService(database, EvidenceService(self.tmp / "evidences"))
        return cases, RunService(database, cases)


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


class CaseServiceTest(FakeAiTest):
    def test_crud_on_every_driver(self) -> None:
        for driver in ("memory", "sqlite"):
            with self.subTest(driver=driver):
                cases, _ = self.services(driver)
                created = cases.create(case_data())
                self.assertEqual([s.ref for s in created.steps], ["01", "02"])
                self.assertEqual(created.steps[1].desired_evidence[0].file, "EV-01 tickets.docx")
                with self.assertRaises(CaseExistsError):
                    cases.create(case_data())

                updated = cases.update("KC-1", case_data(title="New title", steps=[
                    {"ref": "03", "description": "Check C", "desired_result": "fail"}]))
                self.assertEqual((updated.id, updated.title, [s.ref for s in updated.steps]),
                                 (created.id, "New title", ["03"]))
                with self.assertRaisesRegex(ValueError, "reference cannot change"):
                    cases.update("KC-1", case_data(reference="KC-2"))

                cases.archive("KC-1")
                self.assertEqual(cases.list(), [])
                self.assertEqual([c.reference for c in cases.list(include_archived=True)], ["KC-1"])
                self.assertEqual(cases.restore("KC-1").archived, False)
                with self.assertRaises(RecordNotFoundError):
                    cases.find("KC-404")

    def test_import_creates_updates_and_never_deletes(self) -> None:
        cases, _ = self.services()
        cases.create(case_data("KC-OLD"))
        seed = {"cases": [case_data("KC-1"), case_data("KC-2")]}
        self.assertEqual([o.action for o in cases.import_json(seed)], ["created", "created"])
        self.assertEqual([o.action for o in cases.import_json(json.dumps(seed))], ["unchanged", "unchanged"])
        seed["cases"][1]["title"] = "Changed"
        path = self.tmp / "cases.json"
        path.write_text(json.dumps(seed), encoding="utf-8")
        self.assertEqual([o.action for o in cases.import_json(path)], ["unchanged", "updated"])
        self.assertEqual([c.reference for c in cases.list()], ["KC-1", "KC-2", "KC-OLD"])

    def test_a_bad_case_in_the_file_changes_nothing(self) -> None:
        cases, _ = self.services()
        with self.assertRaises(ValueError):
            cases.import_json({"cases": [case_data("KC-1"), case_data("KC-2", steps=[])]})
        self.assertEqual(cases.list(), [])

    def test_export_is_the_import_format(self) -> None:
        cases, _ = self.services()
        cases.import_json(BenchCaseFactory().data())
        exported = cases.export_json()
        self.assertEqual(exported, json.loads(json.dumps(BenchCaseFactory().data())))

    def test_evidence_needs_the_case(self) -> None:
        cases, _ = self.services()
        with self.assertRaises(RecordNotFoundError):
            cases.upload_evidence("KC-1", [UploadedFile(name="a.pdf", data=pdf(["x"]))])
        cases.create(case_data())
        cases.upload_evidence("KC-1", [UploadedFile(name="a.pdf", data=pdf(["x"]))])
        [info] = cases.evidence_files("KC-1")
        self.assertEqual((info.file, len(info.sha256)), ("a.pdf", 64))


class QuoteCheckerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.log = Document(pdf(["SD-1 verified_by=AGT-1 status=Closed", "SD-2 status=Open"]),
                            "log.pdf (pages 49-50 of 120)")
        self.sheet = Document(b"| 14 | SD-3 | RESET_PASSWORD | AGT-0193 |\n", "users.xlsx.md", "text/plain")
        self.picture = Document(b"\x89PNG", "scan.png", "image/png")
        self.checker = QuoteChecker([self.log, self.sheet, self.picture])

    def test_pdf_pages_with_real_page_numbers(self) -> None:
        self.assertEqual(self.checker.check("log.pdf (pages 49-50 of 120)", 49, "SD-1  verified_by=AGT-1")[:2],
                         ("verified", 49))
        self.assertEqual(self.checker.check("log.pdf", 49, "SD-2 status=Open")[:2], ("wrong_page", 50))
        self.assertEqual(self.checker.check("log.pdf", None, "SD-2 status=Open")[:2], ("verified", 50))
        self.assertEqual(self.checker.check("log.pdf", 50, "SD-2 status=Closed")[0], "not_found")

    def test_text_images_and_unknown_documents(self) -> None:
        self.assertEqual(self.checker.check("users.xlsx.md", None, "SD-3 RESET_PASSWORD AGT-0193")[0], "verified")
        self.assertEqual(self.checker.check("scan.png", None, "a screenshot of the log")[0], "unverifiable")
        check, _, note = self.checker.check("other.pdf", 1, "anything")
        self.assertEqual(check, "not_found")
        self.assertIn("not one of the documents sent", note)

    def test_normalise(self) -> None:
        self.assertEqual(normalise("  A–B |\n “x”  "), 'a-b "x"')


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


class RunServiceTest(FakeAiTest):
    def seeded(self, driver: str = "sqlite"):
        cases, runs = self.services(driver)

        class Kct:
            bench_cases = cases

        return BenchCaseFactory().seed(Kct), cases, runs

    def test_run_reproduces_the_desired_results(self) -> None:
        reference, cases, runs = self.seeded()
        messages = []
        run = runs.launch(reference, label="poc-1", progress=messages.append)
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

        reference, cases, runs = self.seeded()
        sent = []
        original = Agent.prompt

        def spy(agent, text, attachments=None, **kwargs):
            sent.append(text)
            return original(agent, text, attachments, **kwargs)

        with mock.patch.object(Agent, "prompt", spy):
            runs.launch(reference)
        case = cases.find(reference)
        secrets = [case.desired_reason] + [s.desired_reason for s in case.steps] + ['"desired']
        self.assertEqual(len(sent), 5)                                       # 4 parts + the verdict
        for text in sent:
            for secret in secrets:
                self.assertNotIn(secret, text)

    def test_flat_tables_for_sql(self) -> None:
        reference, _, runs = self.seeded()
        run_id = runs.launch(reference).metadata.run_id
        with sqlite3.connect(self.tmp / "bench.sqlite") as con:
            missing = con.execute('SELECT step_ref, quote FROM bench_citations WHERE run_id = ? AND "check" = ?',
                                  (run_id, "not_found")).fetchall()
            matched = con.execute('SELECT step_ref, "match" FROM bench_run_steps WHERE run_id = ? ORDER BY position',
                                  (run_id,)).fetchall()
        self.assertEqual([m[0] for m in missing], ["03"])
        self.assertEqual(matched, [("01", 1), ("02", 1), ("03", 1)])

    def test_runs_keep_the_case_as_it_was(self) -> None:
        reference, cases, runs = self.seeded("memory")
        first = runs.launch(reference)
        data = cases.find(reference).as_input().model_dump()
        data["steps"][2]["desired_result"] = "fail"
        cases.update(reference, data)
        self.assertEqual(runs.find(first.metadata.run_id).case.steps[2].desired_result, "pass")
        self.assertTrue(runs.score(first.metadata.run_id).case_changed)
        self.assertEqual(runs.score(first.metadata.run_id).steps_matched, 3)    # scored against its own copy
        second = runs.launch(reference)
        self.assertEqual(second.score.steps_matched, 2)
        self.assertFalse(runs.score(second.metadata.run_id).case_changed)
        self.assertEqual([r.run_id for r in runs.list(reference)], [second.metadata.run_id, first.metadata.run_id])

    def test_without_evidence_every_step_needs_review(self) -> None:
        cases, runs = self.services()
        cases.create(case_data())
        run = runs.launch("KC-1")
        self.assertIsNone(run.result.verdict)
        self.assertEqual([s.result for s in run.result.steps], ["no_evidence", "no_evidence"])
        self.assertTrue(run.result.needs_review)
        self.assertIn("No evidence files", run.result.reason)
        self.assertFalse(run.score.verdict_match)

    def test_a_failed_run_is_stored_as_failed(self) -> None:
        reference, _, runs = self.seeded()
        with mock.patch("app.Domain.Bench.Services.run_service.BenchVerdictAgent.prompt", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError), self.assertLogs("kct", "ERROR"):
                runs.launch(reference)
        [meta] = runs.list(reference)
        self.assertEqual((meta.status, meta.error), ("failed", "RuntimeError: boom"))


class SampleFileTest(FakeAiTest):
    def test_the_sample_seed_file_imports(self) -> None:
        cases, _ = self.services()
        outcomes = cases.import_json(ROOT / "docs" / "samples" / "bench_cases_SAMPLE.json")
        self.assertEqual([o.action for o in outcomes], ["created", "created"])
        self.assertEqual(cases.find("KC-0815-SAMPLE").expected_verdict, "not_effective")   # derived: step 02 fails


class ContractTest(unittest.TestCase):
    def test_json_schema_file_is_up_to_date(self) -> None:
        path = ROOT / "docs" / "contracts" / "run_result.v1.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), RunResult.model_json_schema(),
                         "RunResult changed: regenerate docs/contracts/run_result.v1.json (see its README) "
                         "and raise SCHEMA_VERSION when the change is not only an addition")


class BootTest(FakeAiTest):
    def test_bigquery_boots_but_the_bench_says_not_yet(self) -> None:
        from app.Domain.Storage.Services.database_manager import bench_repository

        with mock.patch.dict(os.environ, {"KCT_DB_DRIVER": "bigquery"}):
            settings.cache_clear()
            repository = bench_repository(settings())
        with self.assertRaisesRegex(DatabaseConfigurationError, "no BigQuery tables yet"):
            repository.cases()


if __name__ == "__main__":
    unittest.main()
