"""Bench case actions and queries (create, update, archive, import, export, evidence), fake AI."""
from __future__ import annotations
import importlib.util
import json
import unittest
for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from factories import BenchCaseFactory  # noqa: E402
from app.Domain.Bench.Exceptions import CaseExistsError  # noqa: E402
from app.Domain.Storage.Exceptions import RecordNotFoundError  # noqa: E402
from app.Domain.Evidence.Data.uploaded_file import UploadedFile  # noqa: E402
from tests.support import FakeAiTest, ROOT, case_data, pdf  # noqa: E402


class CaseActionsTest(FakeAiTest):
    def test_crud_on_every_driver(self) -> None:
        for driver in ("memory", "sqlite"):
            with self.subTest(driver=driver):
                bench = self.services(driver)
                created = bench.create_case.execute(case_data())
                self.assertEqual([s.ref for s in created.steps], ["01", "02"])
                self.assertEqual(created.steps[1].desired_evidence[0].file, "EV-01 tickets.docx")
                with self.assertRaises(CaseExistsError):
                    bench.create_case.execute(case_data())

                updated = bench.update_case.execute("KC-1", case_data(title="New title", steps=[
                    {"ref": "03", "description": "Check C", "desired_result": "fail"}]))
                self.assertEqual((updated.id, updated.title, [s.ref for s in updated.steps]),
                                 (created.id, "New title", ["03"]))
                with self.assertRaisesRegex(ValueError, "reference cannot change"):
                    bench.update_case.execute("KC-1", case_data(reference="KC-2"))

                bench.archive_case.execute("KC-1")
                self.assertEqual(bench.cases.list(), [])
                self.assertEqual([c.reference for c in bench.cases.list(include_archived=True)], ["KC-1"])
                self.assertEqual(bench.archive_case.execute("KC-1", archived=False).archived, False)
                with self.assertRaises(RecordNotFoundError):
                    bench.cases.find("KC-404")

    def test_import_creates_updates_and_never_deletes(self) -> None:
        bench = self.services()
        bench.create_case.execute(case_data("KC-OLD"))
        seed = {"cases": [case_data("KC-1"), case_data("KC-2")]}
        self.assertEqual([o.action for o in bench.import_cases.execute(seed)], ["created", "created"])
        self.assertEqual([o.action for o in bench.import_cases.execute(json.dumps(seed))], ["unchanged", "unchanged"])
        seed["cases"][1]["title"] = "Changed"
        path = self.tmp / "cases.json"
        path.write_text(json.dumps(seed), encoding="utf-8")
        self.assertEqual([o.action for o in bench.import_cases.execute(path)], ["unchanged", "updated"])
        self.assertEqual([c.reference for c in bench.cases.list()], ["KC-1", "KC-2", "KC-OLD"])

    def test_a_bad_case_in_the_file_changes_nothing(self) -> None:
        bench = self.services()
        with self.assertRaises(ValueError):
            bench.import_cases.execute({"cases": [case_data("KC-1"), case_data("KC-2", steps=[])]})
        self.assertEqual(bench.cases.list(), [])

    def test_export_is_the_import_format(self) -> None:
        bench = self.services()
        bench.import_cases.execute(BenchCaseFactory().data())
        exported = bench.export_cases.execute()
        self.assertEqual(exported, json.loads(json.dumps(BenchCaseFactory().data())))

    def test_evidence_needs_the_case(self) -> None:
        bench = self.services()
        with self.assertRaises(RecordNotFoundError):
            bench.upload_case_evidence.execute("KC-1", [UploadedFile(name="a.pdf", data=pdf(["x"]))])
        bench.create_case.execute(case_data())
        bench.upload_case_evidence.execute("KC-1", [UploadedFile(name="a.pdf", data=pdf(["x"]))])
        [info] = bench.cases.evidence_files("KC-1")
        self.assertEqual((info.file, len(info.sha256)), ("a.pdf", 64))


class SampleFileTest(FakeAiTest):
    def test_the_sample_seed_file_imports(self) -> None:
        bench = self.services()
        outcomes = bench.import_cases.execute(ROOT / "docs" / "samples" / "bench_cases_SAMPLE.json")
        self.assertEqual([o.action for o in outcomes], ["created", "created"])
        self.assertEqual(bench.cases.find("KC-0815-SAMPLE").expected_verdict, "not_effective")   # derived: step 02 fails


if __name__ == "__main__":
    unittest.main()

