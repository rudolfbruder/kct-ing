"""The structure app in Jupyter, driven from code: list, pick, parse, see the summary."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tests.sample_pdf import sample_pdf
from tests.support import clean_settings, evidence_domain


class StructureAppTest(unittest.TestCase):
    def test_list_parse_and_show(self) -> None:
        from app.Presentation.structure_viewer import StructureApp

        folder = Path(tempfile.mkdtemp())
        with clean_settings(folder):
            evidence = evidence_domain(folder)
        evidence.storage.write("KC-0472/EV-07.pdf", sample_pdf())
        app = StructureApp(evidence, show=False)

        app.prefix.value = "KC-0472/"
        self.assertEqual(app.list_files(), ["KC-0472/EV-07.pdf"])
        self.assertEqual(app.case_id.value, "KC-0472")
        app.picker.value = ("KC-0472/EV-07.pdf",)
        [result] = app.parse_selected()

        self.assertIn("EV-07.structure/structure.json", app.status.value)
        self.assertIn("EV-07.pdf: PDF, 4 pages", app.summary.value)
        self.assertEqual(evidence.queries.results("KC-0472"), [result])

    def test_nothing_picked(self) -> None:
        from app.Presentation.structure_viewer import StructureApp

        folder = Path(tempfile.mkdtemp())
        with clean_settings(folder):
            app = StructureApp(evidence_domain(folder), show=False)
        self.assertEqual(app.parse_selected(), [])
        self.assertIn("Pick files", app.status.value)


if __name__ == "__main__":
    unittest.main()
