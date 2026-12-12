"""WorkbookPackage: the parts of an .xlsx file that openpyxl does not read for us.

An .xlsx is a ZIP of XML files ("parts"). openpyxl reads cells, styles and validations; the
steps read pictures, text boxes, checkboxes and embedded files from the parts themselves.

    package = WorkbookPackage(data)
    package.sheet_parts()                       {"Review": "xl/worksheets/sheet1.xml", ...}
    package.related("xl/worksheets/sheet1.xml") {"rId1": ("http://.../drawing", "xl/drawings/drawing1.xml")}
    package.xml("xl/drawings/drawing1.xml")     the parsed XML (lxml)
    package.for_openpyxl()                      a copy openpyxl can always load (see below)

XML is parsed without resolving entities and without the network, so a hostile file cannot read
local files or call out (the attacks defusedxml guards against).
"""
from __future__ import annotations

import io
import posixpath
import re
import zipfile
from typing import Dict, List, Optional, Tuple

from lxml import etree

R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
SAFE_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, remove_blank_text=True)
DRAWING_LINK = re.compile(rb'<Relationship\b[^>]*Type="[^"]*/drawing"[^>]*/>')


class WorkbookPackage:
    def __init__(self, data: bytes) -> None:
        self.zip = zipfile.ZipFile(io.BytesIO(data))       # raises BadZipFile for a file that is not a ZIP
        self.names = set(self.zip.namelist())

    def has(self, part: str) -> bool:
        return part in self.names

    def read(self, part: str) -> bytes:
        return self.zip.read(part)

    def xml(self, part: str):
        return etree.fromstring(self.zip.read(part), SAFE_PARSER)

    def related(self, part: str) -> Dict[str, Tuple[str, str]]:
        """The relationships of a part: id -> (type, target part), targets resolved to full part names."""
        folder, name = posixpath.split(part)
        rels_part = posixpath.join(folder, "_rels", name + ".rels")
        if rels_part not in self.names:
            return {}
        related = {}
        for rel in self.xml(rels_part):
            if rel.get("TargetMode") == "External":
                related[rel.get("Id")] = (rel.get("Type", ""), rel.get("Target", ""))
                continue
            related[rel.get("Id")] = (rel.get("Type", ""), _resolve(folder, rel.get("Target", "")))
        return related

    def sheet_parts(self) -> Dict[str, str]:
        """Sheet name -> its part, in workbook order (chart sheets are left out: they have no cells)."""
        workbook = self.xml("xl/workbook.xml")
        related = self.related("xl/workbook.xml")
        parts = {}
        for sheet in descendants(workbook, "sheet"):
            rel_type, target = related.get(sheet.get(f"{{{R}}}id"), ("", ""))
            if rel_type.endswith("/worksheet"):
                parts[sheet.get("name")] = target
        return parts

    def for_openpyxl(self) -> bytes:
        """A copy without the sheets' links to their drawings.

        openpyxl opens every picture with Pillow while loading, and one broken picture (an EMF,
        for example) stops the whole load. The steps read the drawings themselves, so openpyxl
        does not need them.
        """
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as copy:
            # By name, not by ZipInfo: writing a ZipInfo changes it, and the original ZIP would break.
            for name in self.zip.namelist():
                content = self.zip.read(name)
                if name.startswith("xl/worksheets/_rels/"):
                    content = DRAWING_LINK.sub(b"", content)
                copy.writestr(name, content)
        return buffer.getvalue()


def _resolve(folder: str, target: str) -> str:
    """"../media/image1.png" from "xl/drawings" -> "xl/media/image1.png"; "/xl/media/x.png" -> "xl/media/x.png"."""
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(folder, target))


# --- Small XML helpers: elements by their local name, whatever their namespace --------------------
# Excel writes the same element under different namespaces and prefixes (and inside
# mc:AlternateContent), so the steps look elements up by their name only.

def descendants(element, name: str) -> List:
    return element.xpath(f".//*[local-name()='{name}']")


def children(element, name: str) -> List:
    return element.xpath(f"./*[local-name()='{name}']")


def first(element, name: str):
    found = descendants(element, name)
    return found[0] if found else None


def relationship_id(element, attribute: str = "id") -> Optional[str]:
    """An r:id or r:embed attribute."""
    return element.get(f"{{{R}}}{attribute}")


def text_of(element) -> str:
    """The text of a drawing's paragraphs (a:p / a:t), one line per paragraph."""
    lines = []
    for paragraph in descendants(element, "p"):
        lines.append("".join(t.text or "" for t in descendants(paragraph, "t")))
    return "\n".join(line for line in lines if line.strip())
