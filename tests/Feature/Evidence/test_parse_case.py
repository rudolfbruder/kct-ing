"""kct.evidence.queries.domains/cases/case, parse_case and download_evidence (<domain>/<case>/<files>)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.Support.config import settings
from tests.sample_pdf import sample_pdf
from tests.support import clean_settings, evidence_domain


class ParseCaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        context = clean_settings(self.folder)
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        self.evidence = evidence_domain(self.folder / "bucket")
        self.evidence.storage.write("IAM/KC-1/EV-07.pdf", sample_pdf())
        self.evidence.storage.write("IAM/KC-1/EV-08.pdf", sample_pdf())
        self.evidence.storage.write("IAM/KC-1/broken.pdf", b"not a pdf")
        self.evidence.storage.write("IAM/KC-2/EV-01.pdf", sample_pdf())
        self.evidence.storage.write("CHG/KC-9/EV-01.pdf", sample_pdf())
        self.evidence.storage.write("IAM/loose.pdf", sample_pdf())           # in a domain, but in no case
        self.evidence.storage.write("top.pdf", sample_pdf())                 # in no domain

    def test_domains_hold_cases_with_parsed_counts(self) -> None:
        self.evidence.parse_evidence.execute("KC-1", "IAM/KC-1/EV-07.pdf")
        domains = {d.domain: d for d in self.evidence.queries.domains()}
        self.assertEqual(sorted(domains), ["CHG", "IAM"])
        self.assertEqual([c.case_id for c in domains["IAM"].cases], ["KC-1", "KC-2"])
        self.assertEqual(len(domains["IAM"].files), 4)
        kc1 = domains["IAM"].cases[0]
        self.assertEqual(([f.file for f in kc1.parsed], len(kc1.not_parsed)), (["IAM/KC-1/EV-07.pdf"], 2))

    def test_cases_of_one_domain(self) -> None:
        self.assertEqual([c.case_id for c in self.evidence.queries.cases("CHG")], ["KC-9"])
        self.assertEqual(self.evidence.queries.cases("NONE"), [])

    def test_case_shows_when_and_where_a_file_was_parsed(self) -> None:
        result = self.evidence.parse_evidence.execute("KC-1", "IAM/KC-1/EV-07.pdf")
        case = self.evidence.queries.case("IAM", "KC-1")
        self.assertEqual(case.folder, "IAM/KC-1/")
        status = {f.file: f for f in case.files}
        self.assertEqual(status["IAM/KC-1/EV-07.pdf"].parsed_at, result.parsed_at)
        self.assertEqual(status["IAM/KC-1/EV-07.pdf"].output_uri, result.output_uri)
        self.assertIsNone(status["IAM/KC-1/EV-08.pdf"].parsed_at)
        self.assertEqual(self.evidence.queries.case("IAM", "KC-404").files, [])

    def test_parse_case_parses_only_new_files_and_goes_on_after_a_failure(self) -> None:
        self.evidence.parse_evidence.execute("KC-1", "IAM/KC-1/EV-07.pdf")
        outcomes = {o.file: o for o in self.evidence.parse_case.execute("IAM", "KC-1")}
        self.assertEqual(sorted(outcomes), ["IAM/KC-1/EV-08.pdf", "IAM/KC-1/broken.pdf"])
        self.assertTrue(outcomes["IAM/KC-1/EV-08.pdf"].ok)
        self.assertFalse(outcomes["IAM/KC-1/broken.pdf"].ok)
        self.assertTrue(outcomes["IAM/KC-1/broken.pdf"].error)
        self.assertEqual([r.case_id for r in self.evidence.queries.results("KC-1")], ["KC-1", "KC-1"])

    def test_parse_case_again_parses_every_file(self) -> None:
        self.evidence.parse_case.execute("IAM", "KC-1")
        self.assertEqual(len(self.evidence.parse_case.execute("IAM", "KC-1", only_new=False)), 3)

    def test_download_copies_the_pdf_and_its_output(self) -> None:
        self.evidence.parse_evidence.execute("KC-1", "IAM/KC-1/EV-07.pdf")
        copied = self.evidence.download_evidence.execute("IAM/KC-1/EV-07.pdf")
        downloads = settings().downloads_dir
        self.assertEqual(copied[0], (downloads / "IAM" / "KC-1" / "EV-07.pdf").resolve())
        self.assertIn((downloads / "IAM" / "KC-1" / "EV-07.structure" / "structure.json").resolve(), copied)
        self.assertTrue(all(p.is_file() for p in copied))


if __name__ == "__main__":
    unittest.main()
