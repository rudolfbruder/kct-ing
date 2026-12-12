"""WordEvidenceInputParser on the fake Word document (tests/factories/docx_factory.py)."""
from __future__ import annotations

import json
import unittest

from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, FieldControl, PartKind
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Domain.Evidence.Parsers.Word.word_evidence_input_parser import WordEvidenceInputParser
from tests.factories import DocxFactory


def parse(data: bytes, name: str = "EV-14.docx"):
    return WordEvidenceInputParser().parse(data, name)


class WordEvidenceInputParserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = DocxFactory().make()
        cls.result = parse(cls.data)
        cls.document = cls.result.document

    def blocks(self, type: str):
        return self.document.blocks(type)

    def test_document_facts_and_parts(self) -> None:
        d = self.document
        self.assertEqual((d.kind, d.file, d.title), (EvidenceKind.WORD, "EV-14.docx", "Access review KC-0472"))
        self.assertEqual([(p.id, p.kind) for p in d.parts],
                         [("body", PartKind.BODY), ("header", PartKind.HEADER), ("footer", PartKind.FOOTER)])
        self.assertEqual(d.block("header.b1").text, "KC-0472 access review (SAMPLE)")

    def test_headings_paragraphs_and_lists(self) -> None:
        self.assertEqual([(b.text, b.level) for b in self.blocks("heading")][:3],
                         [("Access review KC-0472", 1), ("1. Scope", 1), ("2. Users", 1)])
        self.assertEqual([b.text for b in self.blocks("list_item")], ["jdoe was removed", "cnaa was reduced to Operator"])
        self.assertEqual(self.document.block("body.b3").text,
                         "All users with access to SAP P01 were reviewed on 31.03.2026.")

    def test_table_with_a_merged_title_row(self) -> None:
        [table] = self.blocks("table")
        self.assertEqual(table.title, "SAP P01 users")
        self.assertEqual([r.cells for r in table.rows][:2], [["User", "Role", "Status"], ["jdoe", "Admin", "Disabled"]])
        self.assertEqual(table.rows[1].id, f"{table.id}.r1")

    def test_form_fields(self) -> None:
        fields = {f.label: f for f in self.blocks("field")}
        self.assertEqual((fields["Review complete"].control, fields["Review complete"].checked),
                         (FieldControl.CHECKBOX, True))
        self.assertEqual(fields["Result"].value, "Effective")
        self.assertEqual((fields["Signed on"].control, fields["Signed on"].value), (FieldControl.DATE, "2026-03-31"))
        texts = [b.text for b in self.blocks("paragraph")]
        self.assertNotIn("Result:", texts)                      # the label is part of the field, not a paragraph

    def test_comment_is_kept_with_its_block(self) -> None:
        [comment] = self.document.comments
        self.assertEqual((comment.author, comment.text, comment.block), ("M. Kral", "Please also attach the ticket.", "body.b3"))

    def test_text_box_is_a_paragraph(self) -> None:
        self.assertIn("Approved by CISO", [b.text for b in self.blocks("paragraph")])

    def test_pictures_and_icons(self) -> None:
        images = self.blocks("image")
        screenshot = images[0]
        self.assertEqual((screenshot.icon, screenshot.width), (False, 320))
        self.assertTrue(self.result.assets[screenshot.file].startswith(b"\x89PNG"))
        self.assertTrue(all(image.icon for image in images[1:]))          # the icons of the embedded files

    def test_imported_html_is_read_in_place(self) -> None:
        self.assertEqual(self.document.parts[0].blocks[-1].text, "Imported note: review done with the CISO office.")

    def test_embedded_and_linked_files_with_their_block(self) -> None:
        found = {f.name: f for f in self.result.found}
        self.assertEqual(sorted(found), ["Microsoft_Word_Document1.docx", "access_policy.pdf", "approval_SAMPLE.msg",
                                         "oleObject2.pdf", "oleObject3.xls"])
        email = found["approval_SAMPLE.msg"]                              # unwrapped from its OLE package
        self.assertEqual((email.location.kind, email.location.block), (AttachmentLocationKind.WORD_EMBEDDED, "body.b16"))
        self.assertEqual(self.document.block("body.b16").text, "Approval email:")
        self.assertTrue(found["oleObject2.pdf"].data.startswith(b"%PDF"))      # taken out of the Acrobat object
        linked = found["access_policy.pdf"]
        self.assertEqual((linked.location.kind, linked.data, linked.location.target),
                         (AttachmentLocationKind.WORD_LINKED, b"", "\\\\fileserver\\policies\\access_policy.pdf"))

    def test_same_file_same_json(self) -> None:
        again = parse(self.data)
        self.assertEqual(json.dumps(again.document.to_json()), json.dumps(self.document.to_json()))

    def test_a_broken_file(self) -> None:
        with self.assertRaises(InvalidEvidenceError):
            parse(b"PK\x03\x04 not really a docx")


if __name__ == "__main__":
    unittest.main()
