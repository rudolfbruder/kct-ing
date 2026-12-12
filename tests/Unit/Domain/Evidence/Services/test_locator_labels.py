"""LocatorLabels: where a unit is, in words a tester understands."""
from __future__ import annotations

import io
import unittest

from docx import Document

from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Domain.Evidence.Parsers.Word.word_evidence_input_parser import WordEvidenceInputParser
from app.Domain.Evidence.Services.locator_labels import LocatorLabels
from tests.factories import MsgFactory
from app.Domain.Evidence.Parsers.Email.email_evidence_input_parser import EmailEvidenceInputParser
from tests.sample_pdf import sample_pdf


def steps_document() -> bytes:
    """A Word file with nested headings: 2. Steps > 2.1 Access."""
    document = Document()
    document.add_heading("1. Scope", level=1)
    document.add_paragraph("All users.")
    document.add_heading("2. Steps", level=1)
    document.add_heading("2.1 Access", level=2)
    document.add_paragraph("The access of jdoe was removed.")
    stream = io.BytesIO()
    document.save(stream)
    return stream.getvalue()


class LocatorLabelsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.labels = LocatorLabels()

    def test_cell_of_a_pdf_table_named_by_its_heading(self) -> None:
        document = PdfEvidenceInputParser().parse(sample_pdf(), "EV-07.pdf").document
        self.assertEqual(self.labels.label(document, "p1.b8.r4.c4"),
                         'page 1, table "2. Access list", row 4, column "Comment"')
        self.assertEqual(self.labels.label(document, "p1.b8.r0"), 'page 1, table "2. Access list", header row')
        self.assertEqual(self.labels.label(document, "p1.b6"), "page 1, paragraph 6")

    def test_paragraph_in_a_word_section(self) -> None:
        document = WordEvidenceInputParser().parse(steps_document(), "EV-14.docx").document
        self.assertEqual(self.labels.label(document, "body.b5"), 'section "2. Steps › 2.1 Access", paragraph 5')
        self.assertEqual(self.labels.label(document, "body.b3"), 'section "2. Steps", heading 3')

    def test_email_header_field(self) -> None:
        document = EmailEvidenceInputParser().parse(MsgFactory().make(), "EV-21.msg").document
        self.assertEqual(self.labels.label(document, "email.from"), 'email header "From"')


if __name__ == "__main__":
    unittest.main()
