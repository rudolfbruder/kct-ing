"""The structure viewer and app in Jupyter, driven from code."""
from __future__ import annotations
import importlib.util
import json
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from factories.structured_pdf_factory import (StructuredPdfFactory)
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Providers import evidence_service_provider
HAS_WIDGETS = importlib.util.find_spec("ipywidgets") is not None

def parse(data: bytes, name: str):
    """The parser's result, with the document as the JSON dict."""
    result = PdfEvidenceInputParser().parse(data, name)
    return SimpleNamespace(document=result.document.to_json(), assets=result.assets)

def domain(root: Path):
    return evidence_service_provider.register(SimpleNamespace(docx_engine="auto", storage_root=root))

def blocks(document: dict, kind: str = None) -> list:
    found = [b for s in document["sections"].values() for b in s["blocks"]]
    return [b for b in found if kind is None or b["type"] == kind]


@unittest.skipUnless(HAS_WIDGETS, "needs ipywidgets")
class ViewerTest(unittest.TestCase):
    def test_tree_and_app(self) -> None:
        from app.Presentation.structure_viewer import StructureApp, tree_html

        folder = Path(tempfile.mkdtemp())
        StructuredPdfFactory().create(folder / "evidence")
        evidence = domain(folder)
        app = StructureApp(evidence, folder / "evidence", show=False)
        self.assertEqual(len(app.picker.options), 1)
        json_path = app.parse_selected()
        self.assertTrue(json_path.is_file())
        self.assertIn("2_access_list", app.tree.value)
        self.assertIn("<table class='grid'>", app.tree.value)
        self.assertIn("data:image/png;base64,", app.tree.value)
        self.assertIn("4 pages", app.summary.value)
        self.assertIn("2 lists", app.summary.value)
        self.assertIn("3 form fields", app.summary.value)
        self.assertIn("servicedesk.example.com", app.tree.value)
        self.assertIn("<ul class='items'>", app.tree.value)
        self.assertIn("&quot;schema&quot;", app.raw.value)
        html = tree_html(json.loads(json_path.read_text()))
        self.assertIn("SD-104471", html)



