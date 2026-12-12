"""kct.evidence.parse_evidence: read from the storage, write the JSON next to the file, record the result."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.Domain.Evidence.Exceptions import EvidenceNotFound, UnsupportedEvidence
from tests.sample_pdf import sample_pdf
from tests.support import clean_settings, evidence_domain


class ParseEvidenceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        settings = clean_settings(self.folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        self.evidence = evidence_domain(self.folder)
        self.evidence.storage.write("KC-0472/EV-07.pdf", sample_pdf())
        self.evidence.storage.write("KC-0472/notes.txt", b"not evidence")

    def test_files_lists_the_pdfs_but_not_the_output(self) -> None:
        self.assertEqual(self.evidence.queries.files("KC-0472/"), ["KC-0472/EV-07.pdf"])
        self.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
        self.assertEqual(self.evidence.queries.files("KC-0472/"), ["KC-0472/EV-07.pdf"])

    def test_parse_writes_json_and_files_next_to_the_pdf_and_records_it(self) -> None:
        result = self.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
        output = self.folder / "KC-0472" / "EV-07.structure"
        self.assertEqual(result.output_uri, str((output / "structure.json").resolve()))
        self.assertEqual(json.loads((output / "structure.json").read_text())["file"], "EV-07.pdf")
        for image in result.document.blocks("image"):
            self.assertTrue((output / image.file).is_file())
        self.assertTrue((output / "attachments" / "a1_approval_SAMPLE.pdf").is_file())
        self.assertTrue((output / "attachments" / "a2_note_SAMPLE.txt").is_file())
        approval = result.document.attachments[0]
        self.assertIn("EXC-2026-031", approval.document.blocks("paragraph")[0].text)
        self.assertEqual(self.evidence.queries.results("KC-0472"), [result])
        self.assertEqual(self.evidence.queries.results("KC-1"), [])

    def test_parse_again_leaves_nothing_old_behind(self) -> None:
        self.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
        stale = self.folder / "KC-0472" / "EV-07.structure" / "images" / "old.png"
        stale.write_bytes(b"old")
        self.evidence.parse_evidence.execute("KC-0472", "KC-0472/EV-07.pdf")
        self.assertFalse(stale.exists())

    def test_errors(self) -> None:
        with self.assertRaises(UnsupportedEvidence):
            self.evidence.parse_evidence.execute("KC-0472", "KC-0472/notes.txt")
        with self.assertRaises(EvidenceNotFound):
            self.evidence.parse_evidence.execute("KC-0472", "KC-0472/missing.pdf")


if __name__ == "__main__":
    unittest.main()
