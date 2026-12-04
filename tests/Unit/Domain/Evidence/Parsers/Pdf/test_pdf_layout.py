"""pdf_layout: letters with positions, sizes and fonts; lines; bookmarks; embedded files."""
from __future__ import annotations
import importlib.util
import unittest
from types import SimpleNamespace
from pathlib import Path
from factories.pdf_factory import save_bytes
from app.Support.Pdf.simple_pdf import SimplePdf
from app.Domain.Evidence.Parsers.Pdf.pdf_layout import read_layout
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


class LayoutTest(unittest.TestCase):
    def test_words_have_positions_sizes_and_boldness(self) -> None:
        pdf = SimplePdf()
        pdf.new_page()
        pdf.text(100, pdf.height - 100, "Hello world", font="bold", size=12)
        pdf.text(100, pdf.height - 200, "plain", size=10)
        pdf.line(50, pdf.height - 300, 300, pdf.height - 300)
        page = read_layout(save_bytes(pdf)).pages[0]
        hello, world, plain = page.words
        self.assertEqual((hello.text, world.text, plain.text), ("Hello", "world", "plain"))
        self.assertEqual(hello.x0, 100.0)
        self.assertAlmostEqual(hello.bottom, 100 + 0.2 * 12, delta=0.2)     # from the top of the page
        self.assertTrue(hello.bold)
        self.assertFalse(plain.bold)
        self.assertEqual((hello.size, plain.size), (12.0, 10.0))
        self.assertGreater(world.x0, hello.x1)
        self.assertEqual(len(page.rules), 1)
        self.assertTrue(page.rules[0].horizontal)
        self.assertAlmostEqual(page.rules[0].top, 300, delta=0.2)

    def test_links_and_form_fields(self) -> None:
        pdf = SimplePdf()
        pdf.new_page()
        pdf.link(100, pdf.height - 110, 80, 12, "https://example.com/a")
        pdf.text_field("reviewer", 100, pdf.height - 210, 150, 14, "M. Smith")
        pdf.checkbox("approved", 100, pdf.height - 310, 10, checked=False)
        layout = read_layout(save_bytes(pdf))
        [link] = layout.pages[0].links
        self.assertEqual((link.uri, link.x0, link.top, link.x1, link.bottom), ("https://example.com/a", 100.0, 98.0, 180.0, 110.0))
        self.assertEqual([(f.name, f.kind, f.value, f.checked, f.page) for f in layout.form_fields],
                         [("reviewer", "text", "M. Smith", None, 1), ("approved", "checkbox", "Off", False, 1)])
        self.assertEqual(layout.form_fields[0].box, (100.0, 196.0, 250.0, 210.0))

    def test_bookmarks_and_embedded_files(self) -> None:
        pdf = SimplePdf()
        pdf.new_page()
        pdf.bookmark("Chapter", pdf.height - 50)
        pdf.bookmark("Part", pdf.height - 400, level=2)
        pdf.new_page()
        pdf.bookmark("Second chapter", pdf.height - 50)
        pdf.attach("note.txt", b"hello", "a note")
        layout = read_layout(save_bytes(pdf))
        self.assertEqual([(b.title, b.level, b.page, b.top) for b in layout.outline],
                         [("Chapter", 1, 1, 50.0), ("Part", 2, 1, 400.0), ("Second chapter", 1, 2, 50.0)])
        self.assertEqual([(a.name, a.data, a.description) for a in layout.attachments], [("note.txt", b"hello", "a note")])



