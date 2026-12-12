"""DocxFactory: a fake Word evidence document (.docx), written with python-docx.

    DocxFactory().make()                     bytes of the document described below
    DocxFactory(embedded=False).make()       the same without any embedded or linked files
    DocxFactory(email=some_fake_email)       another email embedded as the "approval email"

What is inside (made-up data):
    header / footer   "KC-0472 access review (SAMPLE)" / "Internal"
    body              a title, headings, a paragraph, a bulleted list, a table with a merged
                      header cell, a picture, a text box, a comment, and content controls:
                      a ticked checkbox, a dropdown and a date
    embedded files    one of each way Word stores an inserted file:
                      - an email wrapped in an OLE package (Insert > Object > From file)
                      - a PDF as an Acrobat object (stream CONTENTS)
                      - a Word document stored as it is (.docx inside the .docx)
                      - an old Excel 97 object (.xls storage)
                      - a linked file: only a network path, no file inside
                      - an imported HTML part (altChunk)
"""
from __future__ import annotations

import io
from typing import Optional
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Cm

from tests.factories.images import png
from tests.factories.msg_factory import MsgFactory
from tests.factories.fake_email import FakeEmail, approval_email
from tests.factories.ole import ole_file, ole_package
from tests.sample_pdf import plain_pdf

# Namespaces of the old drawing format (VML) and of Office objects, not declared by python-docx.
VML = 'xmlns:v="urn:schemas-microsoft-com:vml" xmlns:o="urn:schemas-microsoft-com:office:office"'
OLE_OBJECT = "application/vnd.openxmlformats-officedocument.oleObject"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

USERS = [("jdoe", "Admin", "Disabled"), ("cnaa", "Operator", "Active"), ("akim", "Read only", "Active")]


class DocxFactory:
    name = "EV-14_procedure_SAMPLE.docx"

    def __init__(self, embedded: bool = True, email: Optional[FakeEmail] = None) -> None:
        self.embedded = embedded
        self.email = email or approval_email()

    def make(self) -> bytes:
        document = Document()
        section = document.sections[0]
        section.header.paragraphs[0].text = "KC-0472 access review (SAMPLE)"
        section.footer.paragraphs[0].text = "Internal"

        document.add_heading("Access review KC-0472", level=0)
        document.add_heading("1. Scope", level=1)
        intro = document.add_paragraph("All users with access to SAP P01 were reviewed on 31.03.2026.")
        document.add_comment(intro.runs, text="Please also attach the ticket.", author="M. Kral", initials="MK")
        document.add_paragraph("jdoe was removed", style="List Bullet")
        document.add_paragraph("cnaa was reduced to Operator", style="List Bullet")

        document.add_heading("2. Users", level=1)
        self._users_table(document)
        document.add_paragraph("Screenshot of the user administration:")
        document.add_picture(io.BytesIO(png(text="User JDOE locked")), width=Cm(8))
        self._text_box(document, "Approved by CISO")

        document.add_heading("3. Sign-off", level=1)
        self._checkbox(document, "Review complete", checked=True)
        self._dropdown(document, "Result", ["Effective", "Not effective"], chosen="Effective")
        self._date(document, "Signed on", "2026-03-31")

        if self.embedded:
            document.add_heading("4. Attachments", level=1)
            self._embedded_files(document)

        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    # --- body ---------------------------------------------------------------------

    @staticmethod
    def _users_table(document) -> None:
        # Row 0 is a title merged over all columns, row 1 the column names, then the users.
        table = document.add_table(rows=2 + len(USERS), cols=3)
        table.style = "Table Grid"
        title = table.cell(0, 0).merge(table.cell(0, 2))
        title.text = "SAP P01 users"
        for column, name in enumerate(["User", "Role", "Status"]):
            table.cell(1, column).text = name
        for row, values in enumerate(USERS, start=2):
            for column, value in enumerate(values):
                table.cell(row, column).text = value

    @staticmethod
    def _text_box(document, text: str) -> None:
        paragraph = document.add_paragraph()
        paragraph._p.append(parse_xml(
            f'<w:r {nsdecls("w")} {VML}><w:pict>'
            f'<v:shape style="width:150pt;height:30pt"><v:textbox><w:txbxContent>'
            f'<w:p><w:r><w:t>{text}</w:t></w:r></w:p>'
            f'</w:txbxContent></v:textbox></v:shape></w:pict></w:r>'))

    @staticmethod
    def _content_control(document, label: str, properties: str, shown: str) -> None:
        """A paragraph "label: [control]"; Word keeps the chosen value as the control's text."""
        paragraph = document.add_paragraph(f"{label}: ")
        paragraph._p.append(parse_xml(
            f'<w:sdt {nsdecls("w", "w14")}><w:sdtPr><w:alias w:val="{label}"/>{properties}</w:sdtPr>'
            f'<w:sdtContent><w:r><w:t>{shown}</w:t></w:r></w:sdtContent></w:sdt>'))

    def _checkbox(self, document, label: str, checked: bool) -> None:
        value = "1" if checked else "0"
        self._content_control(document, label, f'<w14:checkbox><w14:checked w14:val="{value}"/></w14:checkbox>',
                              "☒" if checked else "☐")

    def _dropdown(self, document, label: str, options, chosen: str) -> None:
        items = "".join(f'<w:listItem w:displayText="{o}" w:value="{o}"/>' for o in options)
        self._content_control(document, label, f"<w:dropDownList>{items}</w:dropDownList>", chosen)

    def _date(self, document, label: str, iso_date: str) -> None:
        self._content_control(document, label,
                              f'<w:date w:fullDate="{iso_date}T00:00:00Z"><w:dateFormat w:val="dd.MM.yyyy"/></w:date>',
                              "31.03.2026")

    # --- embedded files -----------------------------------------------------------

    def _embedded_files(self, document) -> None:
        email = MsgFactory().make(self.email)
        pdf = plain_pdf(["Change CHG-881 closed on 31.03.2026."], title="Change CHG-881")
        inner_docx = DocxFactory(embedded=False).make()
        old_excel = ole_file({"Workbook": b"\x09\x08 fake BIFF8 workbook"})

        document.add_paragraph("Approval email:")
        self._ole_object(document, "Package", "oleObject1.bin", ole_package("approval_SAMPLE.msg", email))
        document.add_paragraph("Change ticket:")
        self._ole_object(document, "AcroExch.Document.DC", "oleObject2.bin", ole_file({"CONTENTS": pdf}))
        document.add_paragraph("Procedure (Word):")
        self._ole_object(document, "Word.Document.12", "Microsoft_Word_Document1.docx", inner_docx,
                         content_type=DOCX, relationship=RT.PACKAGE)
        document.add_paragraph("Old user list (Excel 97):")
        self._ole_object(document, "Excel.Sheet.8", "oleObject3.bin", old_excel)
        document.add_paragraph("Policy (linked):")
        self._linked_object(document, "file:///\\\\fileserver\\policies\\access_policy.pdf")
        self._alt_chunk(document, "<html><body><p>Imported note: review done with the CISO office.</p></body></html>")

    def _ole_object(self, document, prog_id: str, file_name: str, data: bytes,
                    content_type: str = OLE_OBJECT, relationship: str = RT.OLE_OBJECT) -> None:
        """An embedded object as Word writes it: an icon picture plus the object's own part."""
        part = Part(PackURI(f"/word/embeddings/{file_name}"), content_type, data, document.part.package)
        object_id = document.part.relate_to(part, relationship)
        icon_id, _ = document.part.get_or_add_image(io.BytesIO(png(64, 64, (200, 200, 200), "icon")))
        shape_id = f"_x0000_i_{object_id}"
        self._object_run(document, shape_id, icon_id,
                         f'<o:OLEObject Type="Embed" ProgID="{prog_id}" ShapeID="{shape_id}" '
                         f'DrawAspect="Icon" ObjectID="_{object_id}" r:id="{object_id}"/>')

    def _linked_object(self, document, target: str) -> None:
        """A linked object: Word keeps only the path; the file itself is not in the document."""
        link_id = document.part.relate_to(target, RT.OLE_OBJECT, is_external=True)
        icon_id, _ = document.part.get_or_add_image(io.BytesIO(png(64, 64, (210, 210, 210), "link")))
        shape_id = f"_x0000_i_{link_id}"
        self._object_run(document, shape_id, icon_id,
                         f'<o:OLEObject Type="Link" ProgID="AcroExch.Document.DC" ShapeID="{shape_id}" '
                         f'DrawAspect="Icon" r:id="{link_id}"><o:LinkType>EnhancedMetaFile</o:LinkType></o:OLEObject>')

    @staticmethod
    def _object_run(document, shape_id: str, icon_id: str, ole_xml: str) -> None:
        """A paragraph with the object: the icon shape Word shows, then the object itself."""
        paragraph = document.add_paragraph()
        paragraph._p.append(parse_xml(
            f'<w:r {nsdecls("w", "r")} {VML}><w:object>'
            f'<v:shape id="{shape_id}" style="width:48pt;height:48pt"><v:imagedata r:id="{icon_id}"/></v:shape>'
            f'{ole_xml}</w:object></w:r>'))

    @staticmethod
    def _alt_chunk(document, html: str) -> None:
        """An imported part: Word shows its content as if it were part of the document."""
        part = Part(PackURI("/word/afchunk1.htm"), "text/html", html.encode("utf-8"), document.part.package)
        chunk_id = document.part.relate_to(part, RT.A_F_CHUNK)
        # It goes before the section settings, which Word expects as the last element of the body.
        document.element.body.sectPr.addprevious(parse_xml(f'<w:altChunk {nsdecls("w", "r")} r:id="{chunk_id}"/>'))

