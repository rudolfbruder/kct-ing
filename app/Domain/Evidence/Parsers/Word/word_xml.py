"""Names of the XML elements in a Word document, and small helpers to read them.

A .docx is a ZIP of XML files; python-docx gives the parsed XML (lxml) of each part. The steps
in Steps/ read the elements python-docx has no class for: content controls, text boxes,
embedded objects. python-docx parses with entity resolving switched off, so the XML attacks
that defusedxml guards against cannot happen here.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List, Optional

from docx.oxml.ns import qn
from lxml import etree

NAMESPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "w14": "http://schemas.microsoft.com/office/word/2010/wordml",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "v": "urn:schemas-microsoft-com:vml",
    "o": "urn:schemas-microsoft-com:office:office",
}

P, TBL, SDT, ALT_CHUNK = qn("w:p"), qn("w:tbl"), qn("w:sdt"), qn("w:altChunk")
R_ID = f"{{{NAMESPACES['r']}}}id"
R_EMBED = f"{{{NAMESPACES['r']}}}embed"


def find(element, path: str):
    """The first element on the path (XPath with the prefixes above), or None."""
    found = find_all(element, path)
    return found[0] if found else None


def find_all(element, path: str) -> List:
    return _xpath(path)(element)


@lru_cache(maxsize=None)
def _xpath(path: str) -> etree.XPath:
    # Compiled once per path. python-docx's own element.xpath() knows fewer prefixes (no v:, o:).
    return etree.XPath(path, namespaces=NAMESPACES)


def attribute(element, name: str) -> Optional[str]:
    """An attribute like "w:val", or None."""
    if element is None:
        return None
    prefix, local = name.split(":")
    return element.get(f"{{{NAMESPACES[prefix]}}}{local}")


def text_of(element) -> str:
    """The text of the element's runs: text, tabs and line breaks, without fields and text boxes.

    Content controls and text boxes inside the element are left out: they are blocks of their own.
    """
    pieces = []
    for node in element.iter(qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:sdt"), qn("w:txbxContent")):
        if _inside(node, element, (qn("w:sdt"), qn("w:txbxContent"))):
            continue
        if node.tag == qn("w:t"):
            pieces.append(node.text or "")
        elif node.tag == qn("w:tab"):
            pieces.append("\t")
        elif node.tag == qn("w:br"):
            pieces.append("\n")
    return "".join(pieces).strip()


def _inside(node, top, tags) -> bool:
    """Is the node (or its parent chain up to `top`) one of the tags? The node itself counts."""
    current = node
    while current is not None and current is not top:
        if current.tag in tags:
            return True
        current = current.getparent()
    return False
