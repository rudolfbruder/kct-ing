"""PdfEvidenceInputParser on the sample PDF (tests/sample_pdf.py)."""
from __future__ import annotations

import json
import unittest

from app.Domain.Evidence.Data.structured_document import SCHEMA
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from tests.sample_pdf import (EXPORT_HEADER, EXPORT_ROWS, GRID_HEADER, GRID_ROWS, GRID_ROWS_PAGE_1, NOTE, TICKET,
                              TICKET_URL, plain_pdf, sample_pdf)


def parse(data: bytes, name: str = "EV-07.pdf"):
    return PdfEvidenceInputParser().parse(data, name)


class PdfEvidenceInputParserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = sample_pdf()
        cls.result = parse(cls.data)
        cls.document = cls.result.document

    def section_blocks(self, key: str) -> list:
        return [self.document.block(i) for i in self.document.sections[key].blocks]

    def test_file_facts(self) -> None:
        d = self.document
        self.assertEqual((d.schema_, d.file, d.page_count), (SCHEMA, "EV-07.pdf", 4))
        self.assertEqual(d.metadata["title"], "User access review Q3 2026 (SAMPLE)")
        self.assertEqual([(e.title, e.level, e.page) for e in d.outline][:2],
                         [("User Access Review Q3 2026", 1, 1), ("1. Scope", 2, 1)])

    def test_sections_from_bookmarks(self) -> None:
        d = self.document
        self.assertEqual(d.sections_from, "bookmarks")
        self.assertEqual(list(d.sections), ["front_matter", "user_access_review_q3_2026", "1_scope",
                                            "2_access_list", "3_system_export", "4_sign_off"])
        self.assertEqual(self.section_blocks("1_scope")[1].text,
                         "All 8 accounts with the roles Admin, Operator or Read only on 30 September 2026.")

    def test_sections_from_headings_without_bookmarks(self) -> None:
        d = parse(sample_pdf(bookmarks=False)).document
        self.assertEqual(d.sections_from, "headings")
        self.assertEqual(d.sections["user_access_review_q3_2026"].level, 1)
        self.assertEqual(d.sections["4_sign_off"].level, 2)

    def test_one_section_per_page_without_headings(self) -> None:
        d = parse(plain_pdf(["Plain text on page 1.", "Plain text on page 2."]), "plain.pdf").document
        self.assertEqual(d.sections_from, "pages")
        self.assertEqual(list(d.sections), ["page_1", "page_2"])
        self.assertEqual(d.block(d.sections["page_2"].blocks[0]).text, "Plain text on page 2.")

    def test_headings_and_paragraphs(self) -> None:
        page = self.document.pages[0]
        headings = [(b.text, b.level) for b in page.blocks if b.type == "heading"]
        self.assertEqual(headings, [("User Access Review Q3 2026", 1), ("1. Scope", 2), ("2. Access list", 2)])

    def test_ruled_table_on_each_page(self) -> None:
        first, second = self.document.blocks("table")
        self.assertEqual(first.rows, [GRID_HEADER] + GRID_ROWS[:GRID_ROWS_PAGE_1])     # wrapped cell joined
        self.assertEqual(second.rows, [GRID_HEADER] + GRID_ROWS[GRID_ROWS_PAGE_1:])
        texts = " ".join(b.text for b in self.document.blocks("paragraph"))
        self.assertNotIn("bvos", texts)                                                  # not read twice

    def test_a_table_without_borders_is_text(self) -> None:
        texts = [b.text for b in self.document.blocks() if b.type in ("heading", "paragraph")]
        self.assertIn(" ".join(EXPORT_HEADER), texts)
        self.assertTrue(any(" ".join(EXPORT_ROWS[0]) in t for t in texts))

    def test_pictures_and_the_scan(self) -> None:
        images = self.document.blocks("image")
        self.assertEqual(len(images), 6)                       # a logo on every page, a screenshot, a scan
        for image in images:
            self.assertTrue(self.result.assets[image.file].startswith(b"\x89PNG"))
        self.assertEqual([p.scanned for p in self.document.pages], [False, False, False, True])
        self.assertEqual(self.document.warnings, ["page 4: no text, only a picture (a scan?)"])

    def test_links(self) -> None:
        [link] = self.document.pages[2].links
        self.assertEqual((link.uri, link.text), (TICKET_URL, TICKET))

    def test_form_fields(self) -> None:
        fields = {f.name: (f.type, f.value) for f in self.document.form_fields}
        self.assertEqual(fields, {"reviewer": ("text", "M. Smith"), "review_date": ("text", "2026-10-03"),
                                  "approved": ("button", "Yes")})

    def test_embedded_files(self) -> None:
        pdf, note = self.document.attachments
        self.assertEqual(pdf.name, "approval_SAMPLE.pdf")
        self.assertIn("EXC-2026-031", pdf.document.blocks("paragraph")[0].text)
        self.assertEqual((note.name, note.document), ("note_SAMPLE.txt", None))
        self.assertEqual(self.result.assets[note.file], NOTE)

    def test_block_ids_are_unique(self) -> None:
        ids = [b.id for b in self.document.blocks()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids[:2], ["p1.b1", "p1.b2"])

    def test_same_file_same_json(self) -> None:
        again = parse(self.data)
        self.assertEqual(json.dumps(again.document.to_json()), json.dumps(self.document.to_json()))

    def test_a_broken_file(self) -> None:
        with self.assertRaises(InvalidEvidenceError):
            parse(b"not a pdf")


if __name__ == "__main__":
    unittest.main()
