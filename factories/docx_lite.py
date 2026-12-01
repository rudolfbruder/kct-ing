"""docx_lite: write simple Word documents with nothing but Python itself (stand-in for python-docx).

The ING machine has no python-docx and nothing can be installed there. The fake evidence
factories use docx_document() and docx_cm(): python-docx when it is installed, this module
when it is not.

    from factories.docx_lite import docx_cm, docx_document
    doc = docx_document()
    doc.add_heading("Title", level=0)
    paragraph = doc.add_paragraph()
    paragraph.add_run("Control: ").bold = True
    doc.add_paragraph("an item", style="List Bullet")
    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.rows[0].cells[0].text = "Ticket"
    table.add_row().cells[1].text = "SD-1"
    doc.add_picture(png_stream, width=docx_cm(16))
    doc.save(buffer)

Only what the factories use, with python-docx's names: headings (levels 0-3), paragraphs with
bold / italic runs, bulleted and numbered lists, tables with grid lines, PNG and JPEG
pictures, page breaks. Fake data only: this is not a general Word writer.
"""
from __future__ import annotations

import io
import struct
import zipfile
from pathlib import Path
from typing import List, Optional, Union
from xml.sax.saxutils import escape

EMU_PER_CM = 360000
TEXT_WIDTH_EMU = 16 * EMU_PER_CM


def docx_document():
    """A new document: python-docx's Document when installed, else this module's."""
    try:
        from docx import Document as Real

        return Real()
    except ImportError:
        return Document()


def docx_cm(value: float):
    """A length in centimetres, for add_picture(width=...)."""
    try:
        from docx.shared import Cm

        return Cm(value)
    except ImportError:
        return int(value * EMU_PER_CM)


class Run:
    def __init__(self, text: str = "") -> None:
        self.text = text
        self.bold: Optional[bool] = None
        self.italic: Optional[bool] = None

    def _xml(self) -> str:
        props = ("<w:b/>" if self.bold else "") + ("<w:i/>" if self.italic else "")
        props = f"<w:rPr>{props}</w:rPr>" if props else ""
        return f'<w:r>{props}<w:t xml:space="preserve">{escape(self.text)}</w:t></w:r>'


class Paragraph:
    def __init__(self, text: str = "", style: Optional[str] = None) -> None:
        self.style = style
        self.runs: List[Run] = []
        if text:
            self.add_run(text)

    def add_run(self, text: str = "") -> Run:
        run = Run(text)
        self.runs.append(run)
        return run

    @property
    def text(self) -> str:
        return "".join(r.text for r in self.runs)

    def _xml(self) -> str:
        props = ""
        if self.style:
            style_id = self.style.replace(" ", "")
            numbering = {"ListBullet": 1, "ListNumber": 2}.get(style_id)
            props = f'<w:pStyle w:val="{style_id}"/>'
            if numbering:
                props += f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{numbering}"/></w:numPr>'
            props = f"<w:pPr>{props}</w:pPr>"
        return f"<w:p>{props}{''.join(r._xml() for r in self.runs)}</w:p>"


class _Cell:
    def __init__(self) -> None:
        self.paragraphs = [Paragraph()]

    @property
    def text(self) -> str:
        return "\n".join(p.text for p in self.paragraphs)

    @text.setter
    def text(self, value: str) -> None:
        self.paragraphs = [Paragraph(value)]

    def _xml(self) -> str:
        return f"<w:tc>{''.join(p._xml() for p in self.paragraphs)}</w:tc>"


class _Row:
    def __init__(self, cols: int) -> None:
        self.cells = [_Cell() for _ in range(cols)]


class Table:
    def __init__(self, rows: int, cols: int) -> None:
        self.cols = cols
        self.rows = [_Row(cols) for _ in range(rows)]
        self.style: Optional[str] = None

    def add_row(self) -> _Row:
        row = _Row(self.cols)
        self.rows.append(row)
        return row

    def cell(self, row: int, col: int) -> _Cell:
        return self.rows[row].cells[col]

    def _xml(self) -> str:
        borders = ""
        if self.style:
            borders = "<w:tblBorders>" + "".join(
                f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
                for side in ("top", "left", "bottom", "right", "insideH", "insideV")) + "</w:tblBorders>"
        grid = "".join(f'<w:gridCol w:w="{9000 // max(1, self.cols)}"/>' for _ in range(self.cols))
        rows = "".join(f"<w:tr>{''.join(c._xml() for c in r.cells)}</w:tr>" for r in self.rows)
        return (f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/>{borders}</w:tblPr>'
                f"<w:tblGrid>{grid}</w:tblGrid>{rows}</w:tbl>")


class _Picture:
    def __init__(self, rel_id: str, number: int, width: int, height: int) -> None:
        self.rel_id, self.number, self.width, self.height = rel_id, number, width, height

    def _xml(self) -> str:
        return (
            f'<w:p><w:r><w:drawing><wp:inline><wp:extent cx="{self.width}" cy="{self.height}"/>'
            f'<wp:docPr id="{self.number}" name="Picture {self.number}"/>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{self.number}" name="image{self.number}"/><pic:cNvPicPr/>'
            f'</pic:nvPicPr><pic:blipFill><a:blip r:embed="{self.rel_id}"/><a:stretch><a:fillRect/></a:stretch>'
            f'</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{self.width}" cy="{self.height}"/>'
            '</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
            "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>")


class _PageBreak:
    def _xml(self) -> str:
        return '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'


class Document:
    def __init__(self) -> None:
        self.blocks: list = []
        self.media: List[tuple] = []          # (name, bytes)

    def add_heading(self, text: str = "", level: int = 1) -> Paragraph:
        return self._add(Paragraph(text, "Title" if level == 0 else f"Heading {min(max(level, 1), 3)}"))

    def add_paragraph(self, text: str = "", style: Optional[str] = None) -> Paragraph:
        return self._add(Paragraph(text, style))

    def add_table(self, rows: int, cols: int) -> Table:
        return self._add(Table(rows, cols))

    def add_page_break(self) -> None:
        self._add(_PageBreak())

    def add_picture(self, image: Union[str, Path, io.IOBase], width: Optional[int] = None) -> None:
        data = Path(image).read_bytes() if isinstance(image, (str, Path)) else image.read()
        kind, pixels = _image_size(data)
        number = len(self.media) + 1
        self.media.append((f"image{number}.{kind}", data))
        width = int(width or min(TEXT_WIDTH_EMU, pixels[0] * 9525))
        height = int(width * pixels[1] / max(1, pixels[0]))
        self._add(_Picture(f"rIdImage{number}", number, width, height))

    def _add(self, block):
        self.blocks.append(block)
        return block

    def save(self, target: Union[str, Path, io.IOBase]) -> None:
        data = self._zip()
        if isinstance(target, (str, Path)):
            Path(target).write_bytes(data)
        else:
            target.write(data)

    def _zip(self) -> bytes:
        body = "".join(b._xml() for b in self.blocks)
        document = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<w:body>{body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="0" w:footer="0" w:gutter="0"/>'
            "</w:sectPr></w:body></w:document>")
        media_rels = "".join(
            f'<Relationship Id="rIdImage{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            f'relationships/image" Target="media/{name}"/>' for i, (name, _) in enumerate(self.media, start=1))
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", CONTENT_TYPES)
            z.writestr("_rels/.rels", ROOT_RELS)
            z.writestr("word/document.xml", document)
            z.writestr("word/styles.xml", STYLES)
            z.writestr("word/numbering.xml", NUMBERING)
            z.writestr("word/_rels/document.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                       '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                       'relationships/styles" Target="styles.xml"/>'
                       '<Relationship Id="rIdNumbering" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                       'relationships/numbering" Target="numbering.xml"/>' + media_rels + "</Relationships>")
            for name, data in self.media:
                z.writestr(f"word/media/{name}", data)
        return buffer.getvalue()


def to_bytes(document: Document) -> bytes:
    return document._zip()


def _image_size(data: bytes):
    """("png" | "jpeg", (width, height)) of a PNG or JPEG."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        pos = 2
        while pos < len(data):
            marker, length = data[pos + 1], struct.unpack(">H", data[pos + 2:pos + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2):
                height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
                return "jpeg", (width, height)
            pos += 2 + length
    raise ValueError("docx_lite: pictures must be PNG or JPEG")


CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Default Extension="png" ContentType="image/png"/>'
    '<Default Extension="jpeg" ContentType="image/jpeg"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
    'wordprocessingml.document.main+xml"/>'
    '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
    'wordprocessingml.styles+xml"/>'
    '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.'
    'wordprocessingml.numbering+xml"/>'
    "</Types>")

ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    'officeDocument" Target="word/document.xml"/></Relationships>')


def _style(style_id: str, name: str, size: int = 0, bold: bool = False) -> str:
    run = ("<w:b/>" if bold else "") + (f'<w:sz w:val="{size}"/>' if size else "")
    return (f'<w:style w:type="paragraph" w:styleId="{style_id}"><w:name w:val="{name}"/>'
            f'<w:basedOn w:val="Normal"/><w:rPr>{run}</w:rPr></w:style>')


STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
    '<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="22"/></w:rPr></w:style>'
    + _style("Title", "Title", 52) + _style("Heading1", "heading 1", 32, True)
    + _style("Heading2", "heading 2", 26, True) + _style("Heading3", "heading 3", 24, True)
    + _style("ListBullet", "List Bullet") + _style("ListNumber", "List Number")
    + "</w:styles>")

NUMBERING = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/>'
    '<w:lvlText w:val="•"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
    '<w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/>'
    '<w:lvlText w:val="%1."/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
    '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
    '<w:num w:numId="2"><w:abstractNumId w:val="1"/></w:num>'
    "</w:numbering>")
