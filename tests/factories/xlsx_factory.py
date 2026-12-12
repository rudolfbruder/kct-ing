"""XlsxFactory: a fake Excel workbook that looks like real evidence (fake data only).

    data = XlsxFactory().make()                 # bytes of EV-12_access_review_SAMPLE.xlsx

Sheets:
    Review   a form: a merged title, labels and values (a merged value, a date, a percent), a
             section heading, a formula with a saved value and one never calculated, a red cell
             with a comment, a link, a dropdown, a checkbox, a pasted screenshot, a text box,
             an EMF picture, an embedded email shown as an icon, and a picture inside a cell
    Users    an Excel table (Insert > Table) "Users" and a chart
    Export   a data export of 300 rows under one header row
    Lookup   hidden: the values of the dropdown

openpyxl writes the cells, styles, comments, validations, the table, the screenshot and the
chart. What openpyxl cannot write (checkbox, text box, EMF picture, embedded file, picture in a
cell, a saved formula value) is added to the package XML afterwards, the way Excel writes it.
"""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date
from typing import Dict, Optional

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.comments import Comment
from openpyxl.drawing.image import Image
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table

from tests.factories.fake_email import FakeEmail, approval_email
from tests.factories.images import png
from tests.factories.msg_factory import MsgFactory
from tests.factories.ole import ole_package

USERS = [["User", "Role", "Status", "Disabled on"],
         ["jdoe", "Admin", "Disabled", "31.03.2026"],
         ["cnaa", "Operator", "Active", ""],
         ["akim", "Read only", "Active", ""],
         ["bvos", "Operator", "Active", ""],
         ["dpet", "Read only", "Disabled", "02.04.2026"]]
EXPORT_ROWS = 300

# A tiny EMF file: the header record with the " EMF" signature at byte 40. Not a real drawing.
EMF = (b"\x01\x00\x00\x00\x6c\x00\x00\x00" + b"\x00" * 32 + b" EMF" + b"\x00\x00\x01\x00" + b"\x00" * 64)

R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
XDR = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


class XlsxFactory:
    name = "EV-12_access_review_SAMPLE.xlsx"

    def __init__(self, email: Optional[FakeEmail] = None, embedded: bool = True) -> None:
        self.email = email or approval_email()
        self.embedded = embedded          # False: no checkbox, text box, EMF, embedded file, in-cell picture

    def make(self) -> bytes:
        data = self._workbook()
        if not self.embedded:
            return data
        return self._add_xml_parts(data)

    # --- What openpyxl writes ----------------------------------------------------------------

    def _workbook(self) -> bytes:
        workbook = Workbook()
        review = workbook.active
        review.title = "Review"
        self._review(review)
        self._users(workbook.create_sheet("Users"))
        self._export(workbook.create_sheet("Export"))
        lookup = workbook.create_sheet("Lookup")
        for row in [["Result"], ["Effective"], ["Not effective"]]:
            lookup.append(row)
        lookup.sheet_state = "hidden"
        workbook.properties.title = "Access review KC-0472 (SAMPLE)"

        buffer = io.BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    @staticmethod
    def _review(sheet) -> None:
        sheet["A1"] = "Access review KC-0472 (SAMPLE)"
        sheet["A1"].font = Font(bold=True, size=14)
        sheet.merge_cells("A1:F1")

        sheet["A3"], sheet["C3"] = "Control owner:", "J. Novak"
        sheet.merge_cells("C3:F3")
        sheet["A4"], sheet["C4"] = "Control:", "KC-0472 User access review"
        sheet["A5"], sheet["C5"] = "Review date:", date(2026, 3, 31)
        sheet["C5"].number_format = "dd.mm.yyyy"
        sheet["A6"], sheet["C6"] = "Coverage:", 0.25
        sheet["C6"].number_format = "0%"

        sheet["A8"] = "2. Results"
        sheet["A8"].font = Font(bold=True)
        sheet["A9"], sheet["C9"] = "Users reviewed:", 8
        sheet["A10"], sheet["C10"] = "Exceptions approved:", "=C9-7"       # its saved value is added later
        sheet["A11"], sheet["C11"] = "Result:", "1 exception"
        sheet["C11"].fill = PatternFill("solid", fgColor="FF0000")
        sheet["C11"].comment = Comment("See the approval email.", "M. Kral")
        sheet["A12"], sheet["C12"] = "Ticket:", "CHG-881"
        sheet["C12"].hyperlink = "https://tickets.example.com/CHG-881"
        sheet["A13"], sheet["C13"] = "Effective?", "Effective"
        validation = DataValidation(type="list", formula1="Lookup!$A$2:$A$3")
        sheet.add_data_validation(validation)
        validation.add("C13")
        sheet["A14"] = "Review complete"                                   # the checkbox at B14 is added later
        sheet["A15"], sheet["C15"] = "Never calculated:", "=SUM(C9:C10)"
        sheet["A20"] = "Photo in a cell:"                                  # the picture at E20 is added later

        screenshot = Image(io.BytesIO(png(1920, 1080, text="SU01 user JDOE locked (SAMPLE)")))
        sheet.add_image(screenshot, "B17")

    @staticmethod
    def _users(sheet) -> None:
        for row in USERS:
            sheet.append(row)
        sheet.add_table(Table(displayName="Users", ref=f"A1:D{len(USERS)}"))
        chart = BarChart()
        chart.add_data(Reference(sheet, min_col=1, min_row=1, max_row=len(USERS)))
        sheet.add_chart(chart, "G2")

    @staticmethod
    def _export(sheet) -> None:
        sheet.append(["Account", "Last login", "Status"])
        for number in range(1, EXPORT_ROWS + 1):
            sheet.append([f"user{number:03d}", f"2026-09-{number % 28 + 1:02d}", "Active" if number % 7 else "Locked"])

    # --- What Excel writes and openpyxl cannot ------------------------------------------------

    def _add_xml_parts(self, data: bytes) -> bytes:
        with zipfile.ZipFile(io.BytesIO(data)) as source:
            parts: Dict[str, bytes] = {name: source.read(name) for name in source.namelist()}

        sheet = parts["xl/worksheets/sheet1.xml"].decode()
        sheet = self._saved_value(sheet, "C10", "1")
        sheet = self._in_cell_picture(sheet)
        sheet = sheet.replace("</worksheet>", self._ole_objects() + self._controls() + "</worksheet>")
        parts["xl/worksheets/sheet1.xml"] = sheet.encode()

        rels = parts["xl/worksheets/_rels/sheet1.xml.rels"].decode()
        rels = rels.replace("</Relationships>",
                            f'<Relationship Id="rIdOle1" Type="{RELS}/oleObject" Target="../embeddings/oleObject1.bin"/>'
                            f'<Relationship Id="rIdIcon1" Type="{RELS}/image" Target="../media/icon1.emf"/>'
                            f'<Relationship Id="rIdCtrl1" Type="{RELS}/ctrlProp" Target="../ctrlProps/ctrlProp1.xml"/>'
                            "</Relationships>")
        parts["xl/worksheets/_rels/sheet1.xml.rels"] = rels.encode()

        message = MsgFactory().make(self.email)
        parts["xl/embeddings/oleObject1.bin"] = ole_package("approval_SAMPLE.msg", message)
        parts["xl/media/icon1.emf"] = EMF
        parts["xl/ctrlProps/ctrlProp1.xml"] = (
            b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            b'<formControlPr xmlns="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main" '
            b'objectType="CheckBox" checked="Checked" lockText="1"/>')

        drawing = parts["xl/drawings/drawing1.xml"].decode()
        drawing = drawing.replace("</wsDr>", self._text_box() + self._emf_picture() + "</wsDr>")
        parts["xl/drawings/drawing1.xml"] = drawing.encode()
        drawing_rels = parts["xl/drawings/_rels/drawing1.xml.rels"].decode()
        drawing_rels = drawing_rels.replace(
            "</Relationships>",
            f'<Relationship Id="rIdEmf1" Type="{RELS}/image" Target="../media/image_emf1.emf"/></Relationships>')
        parts["xl/drawings/_rels/drawing1.xml.rels"] = drawing_rels.encode()
        parts["xl/media/image_emf1.emf"] = EMF

        parts.update(self._rich_data())

        types = parts["[Content_Types].xml"].decode()
        types = types.replace("</Types>",
                              '<Default Extension="bin" ContentType="application/vnd.openxmlformats-officedocument.oleObject"/>'
                              '<Default Extension="emf" ContentType="image/x-emf"/></Types>')
        parts["[Content_Types].xml"] = types.encode()

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
            for name, content in parts.items():
                target.writestr(name, content)
        return buffer.getvalue()

    @staticmethod
    def _saved_value(sheet: str, ref: str, value: str) -> str:
        """openpyxl saves formulas without their result; Excel saves the result as <v>."""
        return re.sub(rf'(<c r="{ref}"[^>]*>)<f>([^<]*)</f>(<v>\s*</v>|<v/>)?',
                      rf"\1<f>\2</f><v>{value}</v>", sheet, count=1)

    @staticmethod
    def _in_cell_picture(sheet: str) -> str:
        """A picture inside cell E20 (Excel 365: Place in Cell): the cell points to rich value 1."""
        cell = '<c r="E20" t="e" vm="1"><v>#VALUE!</v></c>'
        return re.sub(r'(<row r="20"[^>]*>.*?)(</row>)', rf"\1{cell}\2", sheet, count=1, flags=re.S)

    @staticmethod
    def _anchor(col_from: int, row_from: int, col_to: int, row_to: int) -> str:
        """from / to cells, zero-based, as Excel writes them."""
        def point(tag, col, row):
            return (f"<xdr:{tag}><xdr:col>{col}</xdr:col><xdr:colOff>0</xdr:colOff>"
                    f"<xdr:row>{row}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:{tag}>")
        return point("from", col_from, row_from) + point("to", col_to, row_to)

    def _ole_objects(self) -> str:
        """The email embedded as an icon over H11:I13 (Insert > Object > From file)."""
        return (f'<mc:AlternateContent xmlns:mc="{MC}"><mc:Choice Requires="x14">'
                f'<oleObjects><oleObject xmlns:r="{R}" progId="Package" shapeId="1025" r:id="rIdOle1">'
                f'<objectPr xmlns:xdr="{XDR}" defaultSize="0" r:id="rIdIcon1"><anchor moveWithCells="1">'
                f'{self._anchor(7, 10, 8, 12)}</anchor></objectPr></oleObject></oleObjects>'
                f'</mc:Choice></mc:AlternateContent>')

    def _controls(self) -> str:
        """A checkbox over B14 (Developer > Insert > Check Box)."""
        return (f'<mc:AlternateContent xmlns:mc="{MC}"><mc:Choice Requires="x14">'
                f'<controls><control xmlns:r="{R}" shapeId="1026" r:id="rIdCtrl1" name="Check Box 1">'
                f'<controlPr xmlns:xdr="{XDR}" defaultSize="0"><anchor moveWithCells="1">'
                f'{self._anchor(1, 13, 1, 13)}</anchor></controlPr></control></controls>'
                f'</mc:Choice></mc:AlternateContent>')

    def _text_box(self) -> str:
        """A text box over G10:I12 saying "Approved by CISO"."""
        return (f'<xdr:twoCellAnchor xmlns:xdr="{XDR}" xmlns:a="{A}">{self._anchor(6, 9, 8, 11)}'
                f'<xdr:sp><xdr:nvSpPr><xdr:cNvPr id="3" name="TextBox 2"/><xdr:cNvSpPr txBox="1"/></xdr:nvSpPr>'
                f'<xdr:spPr/><xdr:txBody><a:bodyPr/><a:p><a:r><a:t>Approved by CISO</a:t></a:r></a:p>'
                f'<a:p><a:r><a:t>on 31.03.2026</a:t></a:r></a:p></xdr:txBody></xdr:sp><xdr:clientData/>'
                f'</xdr:twoCellAnchor>')

    def _emf_picture(self) -> str:
        """An EMF picture over J2:K4 (pasted from another Office program)."""
        return (f'<xdr:twoCellAnchor xmlns:xdr="{XDR}" xmlns:a="{A}" xmlns:r="{R}">{self._anchor(9, 1, 10, 3)}'
                f'<xdr:pic><xdr:nvPicPr><xdr:cNvPr id="4" name="Picture 3" descr="Org chart"/><xdr:cNvPicPr/>'
                f'</xdr:nvPicPr><xdr:blipFill><a:blip r:embed="rIdEmf1"/></xdr:blipFill><xdr:spPr/></xdr:pic>'
                f'<xdr:clientData/></xdr:twoCellAnchor>')

    @staticmethod
    def _rich_data() -> Dict[str, bytes]:
        """The parts Excel 365 writes for a picture placed in a cell."""
        rich = "http://schemas.microsoft.com/office/spreadsheetml/2017/richdata"
        rel = "http://schemas.microsoft.com/office/spreadsheetml/2022/richvaluerel"
        return {
            "xl/richData/rdrichvaluestructure.xml": (
                f'<rvStructures xmlns="{rich}" count="1"><s t="_localImage">'
                f'<k n="_rvRel:LocalImageIdentifier" t="i"/><k n="CalcOrigin" t="i"/></s></rvStructures>').encode(),
            "xl/richData/rdrichvalue.xml": (
                f'<rvData xmlns="{rich}" count="1"><rv s="0"><v>0</v><v>5</v></rv></rvData>').encode(),
            "xl/richData/richValueRel.xml": (
                f'<richValueRels xmlns="{rel}" xmlns:r="{R}"><rel r:id="rId1"/></richValueRels>').encode(),
            "xl/richData/_rels/richValueRel.xml.rels": (
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                f'<Relationship Id="rId1" Type="{RELS}/image" Target="../media/in_cell1.png"/></Relationships>').encode(),
            # metadata.xml links the cell's vm="1" to rich value 0 (Excel always writes it).
            "xl/metadata.xml": (
                '<metadata xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                f'xmlns:xlrd="{rich}"><metadataTypes count="1"><metadataType name="XLRICHVALUE" minSupportedVersion="120000"/>'
                '</metadataTypes><futureMetadata name="XLRICHVALUE" count="1"><bk><extLst><ext uri="{3e2802c4-a4d2-4d8b-9148-e3be6c30e623}">'
                '<xlrd:rvb i="0"/></ext></extLst></bk></futureMetadata>'
                '<valueMetadata count="1"><bk><rc t="1" v="0"/></bk></valueMetadata></metadata>').encode(),
            "xl/media/in_cell1.png": png(400, 300, text="Badge photo (SAMPLE)"),
        }
