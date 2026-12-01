"""KCT on a machine without python-docx, pypdf and Pillow (as the ING machine): the stand-ins.

Each test hides the packages (sys.modules[name] = None makes "import name" fail), then checks
that the work still gets done by services/evidences/pdf_lite.py and factories/docx_lite.py.
Where the real package is installed here, its result is the yardstick.
"""
from __future__ import annotations

import importlib.util
import io
import re
import sys
import unittest
from unittest import mock

from services.evidences.pdf_lite import PdfReader as LiteReader, PdfWriter as LiteWriter, pdf_classes
from tests.test_bench import FakeAiTest

HIDDEN = {"docx": None, "pypdf": None, "PIL": None}
HAS_PYPDF = importlib.util.find_spec("pypdf") is not None
HAS_REPORTLAB = importlib.util.find_spec("reportlab") is not None


def words(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class PdfLiteTest(unittest.TestCase):
    def test_pdf_classes_fall_back(self) -> None:
        with mock.patch.dict(sys.modules, HIDDEN):
            self.assertEqual(pdf_classes(), (LiteReader, LiteWriter))

    @unittest.skipUnless(HAS_PYPDF and HAS_REPORTLAB, "needs pypdf and reportlab as the yardstick")
    def test_reads_and_splits_like_pypdf(self) -> None:
        from pypdf import PdfReader

        from factories import PdfFactory

        data = PdfFactory().make()
        real, lite = PdfReader(io.BytesIO(data)), LiteReader(io.BytesIO(data))
        self.assertEqual(len(lite.pages), len(real.pages))
        for index in (0, 11, 119):
            self.assertEqual(words(lite.pages[index].extract_text()), words(real.pages[index].extract_text()))
        writer = LiteWriter()
        for page in lite.pages[48:50]:
            writer.add_page(page)
        buffer = io.BytesIO()
        writer.write(buffer)
        copy = PdfReader(io.BytesIO(buffer.getvalue()))                     # a valid PDF for pypdf too
        self.assertEqual(len(copy.pages), 2)
        self.assertEqual(words(copy.pages[0].extract_text()), words(real.pages[48].extract_text()))

    def test_own_pdfs_round_trip(self) -> None:
        import tempfile
        from pathlib import Path

        from services.evidences.simple_pdf import SimplePdf

        pdf = SimplePdf(title="t")
        for line in ("First page: SD-105112 verified 08:05", "Second page: Tretí riadok"):
            pdf.new_page()
            pdf.text(56, 780, line)
        path = pdf.save(Path(tempfile.mkdtemp()) / "own.pdf")
        reader = LiteReader(path)
        self.assertEqual([words(p.extract_text()) for p in reader.pages],
                         ["First page: SD-105112 verified 08:05", "Second page: Tretí riadok"])

    def test_not_a_pdf(self) -> None:
        with self.assertRaises(ValueError):
            LiteReader(b"hello")


class WithoutPackagesTest(FakeAiTest):
    def setUp(self) -> None:
        super().setUp()
        if HAS_REPORTLAB:
            # The fake 120-page log is drawn by reportlab with Pillow pictures: make it while they are
            # there. On the ING machine such a PDF simply arrives as evidence.
            from factories import PdfFactory

            data = _log_pdf()
            make = mock.patch.object(PdfFactory, "make", lambda self: data)
            make.start()
            self.addCleanup(make.stop)
        patcher = mock.patch.dict(sys.modules, HIDDEN)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_fake_word_evidence_without_python_docx(self) -> None:
        from factories import DocxFactory
        from services.evidences.docx_converter import DocxConverter

        path = self.tmp / DocxFactory.name
        path.write_bytes(DocxFactory().make())
        result = DocxConverter().convert(path)                               # auto: builtin here
        self.assertEqual(result.engine, "builtin")
        text = words(LiteReader(result.pdf.read_bytes()).pages[0].extract_text())
        self.assertIn("EV-01 Service desk tickets", text)
        self.assertIn("SD-105112 2026-02-19 08:05 2026-02-19 08:04 AGT-0193 AGT-0211", text)
        self.assertIn("• Source system: ServiceNow SD", text)

    def test_splitting_without_pypdf(self) -> None:
        if not HAS_REPORTLAB:
            self.skipTest("the fake 120-page PDF is made with reportlab")
        from factories import PdfFactory
        from services.ai.attachments import Document
        from services.evidences.evidence_splitter import EvidenceSplitter
        from services.evidences.units import EvidenceUnit

        unit = EvidenceUnit(path=__import__("pathlib").Path(PdfFactory.name), kind="pdf")
        unit.groups = [[Document(PdfFactory().make(), PdfFactory.name)]]
        parts = EvidenceSplitter().split(unit)
        self.assertEqual([p.documents[0].title.split("(")[1] for p in parts],
                         ["pages 1-50 of 120)", "pages 49-98 of 120)", "pages 97-120 of 120)"])
        self.assertEqual(len(LiteReader(parts[1].documents[0].data).pages), 50)

    def test_a_bench_run_without_the_packages(self) -> None:
        if not HAS_REPORTLAB:
            self.skipTest("the fake evidence PDF is made with reportlab")
        from factories import BenchCaseFactory

        cases, runs = self.services()

        class Kct:
            bench_cases = cases

        reference = BenchCaseFactory().seed(Kct)
        run = runs.launch(reference)
        self.assertEqual([s.result for s in run.result.steps], ["fail", "fail", "pass"])
        checks = {c.id: c.check for s in run.result.steps for c in s.citations}
        self.assertEqual(checks, {"p1.c1": "verified", "p1.c2": "verified", "p1.c3": "verified",
                                  "p2.c1": "verified", "p2.c2": "wrong_page", "p2.c3": "not_found"})


_LOG = {}


def _log_pdf() -> bytes:
    if "pdf" not in _LOG:
        from factories import PdfFactory

        _LOG["pdf"] = PdfFactory().make()
    return _LOG["pdf"]


@unittest.skipUnless(importlib.util.find_spec("docx"), "python-docx is the yardstick")
class DocxLiteTest(unittest.TestCase):
    def test_python_docx_reads_what_docx_lite_writes(self) -> None:
        import docx

        from factories.docx_lite import Document
        from factories.images import plain_png

        doc = Document()
        doc.add_heading("Title (SAMPLE)", level=0)
        paragraph = doc.add_paragraph()
        paragraph.add_run("Control: ").bold = True
        paragraph.add_run("CTL-1 & <more>")
        doc.add_paragraph("an item", style="List Bullet")
        table = doc.add_table(rows=1, cols=2)
        table.style = "Table Grid"
        table.rows[0].cells[0].paragraphs[0].add_run("Ticket").bold = True
        table.add_row().cells[1].text = "SD-1"
        doc.add_picture(io.BytesIO(plain_png(90, 60, (0, 0, 102), 1)), width=16 * 360000)
        buffer = io.BytesIO()
        doc.save(buffer)

        real = docx.Document(io.BytesIO(buffer.getvalue()))
        self.assertEqual([p.text for p in real.paragraphs][:3], ["Title (SAMPLE)", "Control: CTL-1 & <more>", "an item"])
        self.assertEqual(real.paragraphs[0].style.name, "Title")
        self.assertEqual(real.tables[0].cell(1, 1).text, "SD-1")
        self.assertEqual(len(real.inline_shapes), 1)


if __name__ == "__main__":
    unittest.main()
