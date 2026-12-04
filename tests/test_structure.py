"""Evidence structure: PDF into JSON with sections, paragraphs, tables, pictures and attachments.

The fake evidence is factories/structured_pdf_factory.py (StructuredPdfFactory); its values
(GRID_ROWS, EXPORT_ROWS, SIGN_OFF) are what the tables must give back, word for word.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from factories.pdf_factory import save_bytes
from factories.structured_pdf_factory import (EXPORT_HEADER, EXPORT_ROWS, GRID_HEADER, GRID_ROWS, SIGN_OFF,
                                              StructuredPdfFactory)
from app.Support.Pdf.simple_pdf import SimplePdf
from app.Domain.Evidence.Parsers.Pdf.pdf_layout import read_layout
from app.Domain.Evidence.Parsers.Pdf.pdf_structure import SCHEMA, PdfStructure, has_header, slug
from app.Domain.Evidence.Services.evidence_structure_service import EvidenceStructureService, UnsupportedEvidence
from tests.test_without_packages import hidden

HAS_WIDGETS = importlib.util.find_spec("ipywidgets") is not None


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


class StructureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = StructuredPdfFactory().make()
        cls.result = PdfStructure().parse(cls.data, "EV-07.pdf")
        cls.document = cls.result.document

    def test_the_document_header(self) -> None:
        d = self.document
        self.assertEqual(d["schema"], SCHEMA)
        self.assertEqual((d["file"], d["kind"], d["page_count"]), ("EV-07.pdf", "pdf", 4))
        self.assertTrue(d["text_layer"])
        self.assertEqual(d["metadata"]["title"], "User access review Q3 2026 (SAMPLE)")

    def test_sections_come_from_bookmarks(self) -> None:
        d = self.document
        self.assertEqual(d["sections_from"], "bookmarks")
        self.assertEqual(list(d["sections"]), ["user_access_review_q3_2026", "1_scope", "2_access_list",
                                               "3_system_export", "4_sign_off"])
        scope = d["sections"]["1_scope"]
        self.assertEqual((scope["title"], scope["level"], scope["parent"]), ("1. Scope", 2, "user_access_review_q3_2026"))
        self.assertEqual(scope["blocks"][0]["text"],
                         "All 8 accounts with the roles Admin, Operator or Read only on 30 September 2026.")

    def test_sections_from_headings_without_bookmarks(self) -> None:
        document = PdfStructure().parse(StructuredPdfFactory(bookmarks=False).make(), "EV-07.pdf").document
        self.assertEqual(document["sections_from"], "headings")
        self.assertEqual(list(document["sections"]), list(self.document["sections"]))
        self.assertEqual(document["sections"]["user_access_review_q3_2026"]["level"], 1)
        self.assertEqual(document["sections"]["4_sign_off"]["level"], 2)
        self.assertEqual(blocks(document, "table"), blocks(self.document, "table"))

    def test_ruled_table_over_two_pages_with_wrapped_cells(self) -> None:
        table = self.document["sections"]["2_access_list"]["blocks"][0]
        self.assertEqual((table["type"], table["detected_by"], table["pages"]), ("table", "ruled_grid", [1, 2]))
        self.assertEqual(table["header"], GRID_HEADER)
        self.assertEqual(table["rows"], GRID_ROWS)          # the header on page 2 is not a row

    def test_table_without_borders_with_wrapped_cells(self) -> None:
        table = self.document["sections"]["3_system_export"]["blocks"][1]
        self.assertEqual((table["detected_by"], table["columns"], table["pages"]), ("aligned_columns", 4, [2]))
        self.assertEqual(table["header"], EXPORT_HEADER)
        self.assertEqual(table["rows"], EXPORT_ROWS)

    def test_a_form_is_a_table_without_header(self) -> None:
        form = self.document["sections"]["4_sign_off"]["blocks"][0]
        self.assertIsNone(form["header"])
        self.assertEqual(form["rows"], [list(pair) for pair in SIGN_OFF])

    def test_running_header_footer_and_logo_are_listed_once(self) -> None:
        d = self.document
        self.assertEqual([(r["position"], r["pages"]) for r in d["repeated_lines"]],
                         [("top", [1, 2, 3, 4]), ("bottom", [1, 2, 3, 4])])
        self.assertEqual(d["repeated_images"][0]["pages"], [1, 2, 3, 4])
        texts = " ".join(b.get("text", "") for b in blocks(d))
        self.assertNotIn("Page 2 of 4", texts)
        self.assertNotIn("Identity and Access Management", texts)

    def test_pictures_and_the_scanned_page(self) -> None:
        d = self.document
        self.assertEqual(d["scanned_pages"], [4])
        self.assertFalse(d["pages"][3]["text_layer"])
        images = blocks(d, "image")
        self.assertEqual([(i["page"], i["scan"]) for i in images], [(3, False), (4, True)])
        for image in images:
            self.assertTrue(self.result.assets[image["file"]].startswith(b"\x89PNG"))
        self.assertTrue(any("page 4" in w for w in d["warnings"]))

    def test_embedded_files_are_listed_and_pdfs_parsed(self) -> None:
        pdf, note = self.document["attachments"]
        self.assertEqual((pdf["name"], pdf["status"]), ("approval_SAMPLE.pdf", "parsed"))
        inner = pdf["document"]
        self.assertEqual(list(inner["sections"]), ["exception_approval"])
        self.assertIn("EXC-2026-031", inner["sections"]["exception_approval"]["blocks"][0]["text"])
        self.assertEqual((note["kind"], note["status"], note["document"]), ("txt", "not_parsed", None))
        self.assertEqual(self.result.assets[note["file"]], b"Reviewed together with the CISO office on 2026-10-03.\n")

    def test_block_ids_are_unique_and_per_page(self) -> None:
        ids = [b["id"] for b in blocks(self.document)]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids[:3], ["p1.b1", "p1.b2", "p1.b3"])

    def test_same_file_same_json(self) -> None:
        again = PdfStructure().parse(self.data, "EV-07.pdf")
        self.assertEqual(json.dumps(again.document), json.dumps(self.document))
        self.assertEqual(again.assets, self.result.assets)

    def test_without_any_package(self) -> None:
        with mock.patch.dict(sys.modules, hidden()):
            document = PdfStructure().parse(StructuredPdfFactory().make(), "EV-07.pdf").document
        self.assertEqual(json.dumps(document), json.dumps(self.document))

    def test_a_page_without_headings_is_its_own_section(self) -> None:
        pdf = SimplePdf()
        for n in (1, 2):
            pdf.new_page()
            pdf.text(56, pdf.height - 80, f"Plain text on page {n}.", size=10)
        document = PdfStructure().parse(save_bytes(pdf), "plain.pdf").document
        self.assertEqual(document["sections_from"], "pages")
        self.assertEqual(list(document["sections"]), ["page_1", "page_2"])
        self.assertEqual(document["sections"]["page_2"]["blocks"][0]["text"], "Plain text on page 2.")


class HelperTest(unittest.TestCase):
    def test_slug(self) -> None:
        self.assertEqual(slug("3.1 Přehľad účtov / Accounts"), "3_1_prehlad_uctov_accounts")
        self.assertEqual(slug("***"), "section")

    def test_header_guess(self) -> None:
        self.assertTrue(has_header({"rows": [["User", "Date"], ["a", "2026-01-01"]], "bold_rows": [True, False]}))
        self.assertTrue(has_header({"rows": [["User", "Date"], ["a", "2026-01-01"]], "bold_rows": [False, False]}))
        self.assertFalse(has_header({"rows": [["Reviewer", "M. Smith"]], "bold_rows": [False]}))   # one row
        self.assertFalse(has_header({"rows": [["Control", "KC-0472"], ["Date", "x"]], "bold_rows": [False, False]}))


class ServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        self.service = EvidenceStructureService(self.folder / "structure")
        self.pdf = StructuredPdfFactory().create(self.folder)

    def test_extract_writes_json_pictures_and_files(self) -> None:
        json_path = self.service.extract(self.pdf)
        self.assertEqual(json_path, self.folder / "structure" / "EV-07_user_access_review_SAMPLE" / "structure.json")
        document = self.service.load(json_path)
        for image in blocks(document, "image"):
            self.assertTrue((json_path.parent / image["file"]).is_file())
        for attachment in document["attachments"]:
            self.assertTrue((json_path.parent / attachment["file"]).is_file())
        self.assertEqual(self.service.outputs(), [json_path])

    def test_extract_again_leaves_nothing_old_behind(self) -> None:
        json_path = self.service.extract(self.pdf)
        stale = json_path.parent / "images" / "old.png"
        stale.write_bytes(b"old")
        first = json_path.read_bytes()
        self.service.extract(self.pdf)
        self.assertFalse(stale.exists())
        self.assertEqual(json_path.read_bytes(), first)

    def test_only_pdf_for_now(self) -> None:
        with self.assertRaises(UnsupportedEvidence):
            self.service.parse(b"x", "list.xlsx")


@unittest.skipUnless(HAS_WIDGETS, "needs ipywidgets")
class ViewerTest(unittest.TestCase):
    def test_tree_and_app(self) -> None:
        from app.Presentation.structure_viewer import StructureApp, tree_html

        folder = Path(tempfile.mkdtemp())
        StructuredPdfFactory().create(folder / "evidence")
        service = EvidenceStructureService(folder / "structure")
        app = StructureApp(service, folder / "evidence", show=False)
        self.assertEqual(len(app.picker.options), 1)
        json_path = app.parse_selected()
        self.assertTrue(json_path.is_file())
        self.assertIn("2_access_list", app.tree.value)
        self.assertIn("<table class='grid'>", app.tree.value)
        self.assertIn("data:image/png;base64,", app.tree.value)
        self.assertIn("4 pages", app.summary.value)
        self.assertIn("&quot;schema&quot;", app.raw.value)
        html = tree_html(service.load(json_path))
        self.assertIn("SD-104471", html)
