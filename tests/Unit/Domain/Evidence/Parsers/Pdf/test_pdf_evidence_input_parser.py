"""PdfEvidenceInputParser on the fake evidence PDF (StructuredPdfFactory): every part of the JSON."""
from __future__ import annotations
import importlib.util
import json
import sys
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest import mock
from factories.pdf_factory import save_bytes
from factories.structured_pdf_factory import (ACTIONS, APPROVED_BOX, CHECKS, EXPORT_HEADER, EXPORT_ROWS, FORM_FIELDS,
                                              GRID_HEADER, GRID_ROWS, SIGN_OFF, TICKET, TICKET_URL,
                                              StructuredPdfFactory)
from app.Support.Pdf.simple_pdf import SimplePdf
from app.Domain.Evidence.Data.structured_document import SCHEMA
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Domain.Evidence.Parsers.Pdf.Steps.parse_lists import marker_of
from app.Domain.Evidence.Parsers.Pdf.Tables.table_rules import has_header
from app.Providers import evidence_service_provider
from app.Support.text import slug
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
from tests.support import hidden  # noqa: E402


class StructureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = StructuredPdfFactory().make()
        cls.result = parse(cls.data, "EV-07.pdf")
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
        document = parse(StructuredPdfFactory(bookmarks=False).make(), "EV-07.pdf").document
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
        again = parse(self.data, "EV-07.pdf")
        self.assertEqual(json.dumps(again.document), json.dumps(self.document))
        self.assertEqual(again.assets, self.result.assets)

    def test_without_any_package(self) -> None:
        with mock.patch.dict(sys.modules, hidden()):
            document = parse(StructuredPdfFactory().make(), "EV-07.pdf").document
        self.assertEqual(json.dumps(document), json.dumps(self.document))

    def test_bulleted_and_numbered_lists(self) -> None:
        bullets, numbered = blocks(self.document, "list")
        self.assertFalse(bullets["ordered"])
        self.assertEqual([i["text"] for i in bullets["items"]], CHECKS)      # the wrapped item is one item
        self.assertEqual({(i["marker"], i["level"]) for i in bullets["items"]}, {("•", 1)})
        self.assertTrue(numbered["ordered"])
        self.assertEqual([(i["marker"], i["text"]) for i in numbered["items"]], [("1.", ACTIONS[0]), ("2.", ACTIONS[1])])
        texts = " ".join(b.get("text", "") for b in blocks(self.document, "paragraph"))
        self.assertNotIn(ACTIONS[0], texts)                                  # not read twice

    def test_web_links_with_their_text_section_and_block(self) -> None:
        [link] = self.document["links"]
        self.assertEqual((link["uri"], link["text"], link["page"], link["section"]), (TICKET_URL, TICKET, 3, "4_sign_off"))
        [block] = [b for b in blocks(self.document) if b["id"] == link["block"]]
        self.assertIn(TICKET, block["text"])

    def test_form_fields_and_what_was_filled_in(self) -> None:
        fields = {f["name"]: f for f in self.document["form_fields"]}
        values = dict(SIGN_OFF)
        for name, label in FORM_FIELDS:
            self.assertEqual((fields[name]["type"], fields[name]["value"]), ("text", values[label]))
        box = fields[APPROVED_BOX]
        self.assertEqual((box["type"], box["checked"], box["page"], box["section"]), ("checkbox", True, 3, "4_sign_off"))

    def test_a_page_without_headings_is_its_own_section(self) -> None:
        pdf = SimplePdf()
        for n in (1, 2):
            pdf.new_page()
            pdf.text(56, pdf.height - 80, f"Plain text on page {n}.", size=10)
        document = parse(save_bytes(pdf), "plain.pdf").document
        self.assertEqual(document["sections_from"], "pages")
        self.assertEqual(list(document["sections"]), ["page_1", "page_2"])
        self.assertEqual(document["sections"]["page_2"]["blocks"][0]["text"], "Plain text on page 2.")


class HelperTest(unittest.TestCase):
    def test_slug(self) -> None:
        self.assertEqual(slug("3.1 Přehľad účtov / Accounts"), "3_1_prehlad_uctov_accounts")
        self.assertEqual(slug("***"), "section")

    def test_list_markers(self) -> None:
        def line(text):
            return SimpleNamespace(text=text)
        self.assertEqual(marker_of(line("• Item")), ("•", False))
        self.assertEqual(marker_of(line("- Item")), ("-", False))
        self.assertEqual(marker_of(line("12. Item")), ("12.", True))
        self.assertEqual(marker_of(line("(b) Item")), ("(b)", True))
        self.assertEqual(marker_of(line("iv) Item")), ("iv)", True))
        self.assertIsNone(marker_of(line("2026-10-03 Item")))
        self.assertIsNone(marker_of(line("Item - with a dash")))
        self.assertIsNone(marker_of(line("•")))                             # a marker alone is no item

    def test_a_single_numbered_line_is_not_a_list(self) -> None:
        pdf = SimplePdf()
        pdf.new_page()
        pdf.text(56, pdf.height - 80, "1. Only one point here.", size=10)
        pdf.text(56, pdf.height - 120, "Some more text.", size=10)
        document = parse(save_bytes(pdf), "one.pdf").document
        self.assertEqual(blocks(document, "list"), [])

    def test_header_guess(self) -> None:
        self.assertTrue(has_header({"rows": [["User", "Date"], ["a", "2026-01-01"]], "bold_rows": [True, False]}))
        self.assertTrue(has_header({"rows": [["User", "Date"], ["a", "2026-01-01"]], "bold_rows": [False, False]}))
        self.assertFalse(has_header({"rows": [["Reviewer", "M. Smith"]], "bold_rows": [False]}))   # one row
        self.assertFalse(has_header({"rows": [["Control", "KC-0472"], ["Date", "x"]], "bold_rows": [False, False]}))



