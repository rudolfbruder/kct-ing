"""HtmlToBlocks: an HTML email body as headings, paragraphs, list items, tables and pictures.

    blocks, links = HtmlToBlocks().read("<h2>Changes</h2><p>jdoe removed</p>", pictures={})

Uses the standard library's html.parser: it reads the tags one by one and this class decides
where a block starts and ends:
    h1 .. h6                 a heading (level 1 .. 6)
    p, div, blockquote, ...  a paragraph; <br> is a line break inside it
    li                       a list item; its level is how deep the list is nested
    table                    a table; a table inside a cell becomes text of that cell
    img src="cid:..."        the picture shown there (a picture from the internet is left out)
    a href                   a link
Text in <head>, <style> and <script> is not part of the body. Empty paragraphs are left out.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple

from app.Domain.Evidence.Contracts.html_block_reader import HtmlBlockReader
from app.Domain.Evidence.Data.structured_document import (
    BlockData, ImageBlockData, LinkData, TableBlockData, TableRowData, TextBlockData)

HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
PARAGRAPHS = {"p", "div", "blockquote", "pre", "address", "section", "article", "header", "footer", "center", "dd", "dt"}
LISTS = {"ul", "ol"}
HIDDEN = {"head", "style", "script", "title", "xml"}


class HtmlToBlocks(HtmlBlockReader):
    def read(self, html: str, pictures: Dict[str, ImageBlockData]) -> Tuple[List[BlockData], List[LinkData]]:
        reader = _BodyReader(pictures)
        reader.feed(html)
        reader.close()
        reader.flush()
        return reader.blocks, reader.links


class _BodyReader(HTMLParser):
    def __init__(self, pictures: Dict[str, ImageBlockData]) -> None:
        super().__init__(convert_charrefs=True)
        self.pictures = pictures
        self.blocks: List[BlockData] = []
        self.links: List[LinkData] = []

        self.text: List[str] = []              # the text of the block being read
        self.heading: Optional[int] = None     # level of the heading being read
        self.list_depth = 0
        self.in_item = False
        self.hidden = 0                        # inside <head>, <style>, ...: text is skipped

        self.table_depth = 0                   # tables inside tables are read as text of the outer cell
        self.rows: List[List[str]] = []        # rows of the table being read
        self.cell: Optional[List[str]] = None  # text of the cell being read
        self.cell_pictures: List[ImageBlockData] = []   # pictures in cells, added after the table

        self.link_href: Optional[str] = None
        self.link_text: List[str] = []

    # --- tags ------------------------------------------------------------------------------

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        if tag in HIDDEN:
            self.hidden += 1
            return
        if tag == "table":
            self._start_table()
            return
        if self.table_depth:
            self._inside_table(tag, attributes)
            return

        if tag == "br":
            self.text.append("\n")
        elif tag in HEADINGS:
            self.flush()
            self.heading = HEADINGS[tag]
        elif tag in LISTS:
            self.flush()
            self.list_depth += 1
        elif tag == "li":
            self.flush()
            self.in_item = True
        elif tag in PARAGRAPHS:
            self.flush()
        elif tag == "img":
            self._picture(attributes)
        elif tag == "a":
            self.link_href, self.link_text = attributes.get("href"), []

    def handle_endtag(self, tag: str) -> None:
        if tag in HIDDEN:
            self.hidden = max(0, self.hidden - 1)
            return
        if tag == "table":
            self._end_table()
            return
        if self.table_depth:
            self._inside_table_end(tag)
            return

        if tag in HEADINGS or tag in PARAGRAPHS:
            self.flush()
        elif tag == "li":
            self.flush()
            self.in_item = False
        elif tag in LISTS:
            self.flush()
            self.list_depth = max(0, self.list_depth - 1)
        elif tag == "a":
            self._end_link()

    def handle_data(self, data: str) -> None:
        if self.hidden:
            return
        # A line break in the HTML source is only a space; <br> makes the real line breaks.
        data = data.replace("\r", " ").replace("\n", " ")
        if self.cell is not None:
            self.cell.append(data)
        else:
            self.text.append(data)
        if self.link_href is not None:
            self.link_text.append(data)

    # --- blocks ----------------------------------------------------------------------------

    def flush(self) -> None:
        """End the block being read: a heading, a list item or a paragraph; nothing when it is empty."""
        text = _clean("".join(self.text))
        self.text = []
        heading, self.heading = self.heading, None
        if not text:
            return
        if heading:
            self.blocks.append(TextBlockData(id="", type="heading", text=text, level=heading))
        elif self.in_item:
            self.blocks.append(TextBlockData(id="", type="list_item", text=text, level=max(1, self.list_depth)))
        else:
            self.blocks.append(TextBlockData(id="", type="paragraph", text=text))

    def _picture(self, attributes: dict) -> None:
        source = (attributes.get("src") or "").strip()
        if not source.lower().startswith("cid:"):
            return                             # pictures from the internet are not part of the evidence
        picture = self.pictures.get(source[4:].strip("<>").lower())
        if picture is None:
            return
        self.flush()
        alt = attributes.get("alt") or picture.alt_text
        self.blocks.append(picture.model_copy(update={"alt_text": alt or None}))

    def _end_link(self) -> None:
        href, text = self.link_href, _clean("".join(self.link_text))
        self.link_href, self.link_text = None, []
        if href and not href.lower().startswith(("cid:", "#", "mailto:")):
            self.links.append(LinkData(uri=href, text=text))

    # --- tables ----------------------------------------------------------------------------

    def _start_table(self) -> None:
        self.table_depth += 1
        if self.table_depth == 1:
            self.flush()
            self.rows, self.cell = [], None

    def _end_table(self) -> None:
        self.table_depth = max(0, self.table_depth - 1)
        if self.table_depth:
            return
        rows = [row for row in self.rows if any(cell for cell in row)]
        self.rows = []
        if rows:
            self.blocks.append(TableBlockData(id="", rows=[TableRowData(id="", cells=row) for row in rows]))
        self.blocks += self.cell_pictures
        self.cell_pictures = []

    def _inside_table(self, tag: str, attributes: dict) -> None:
        if tag == "tr" and self.table_depth == 1:
            self.rows.append([])
        elif tag in ("td", "th") and self.table_depth == 1:
            if not self.rows:
                self.rows.append([])
            self.cell = []
        elif tag == "br" and self.cell is not None:
            self.cell.append("\n")
        elif tag == "img":
            self._picture_in_cell(attributes)
        elif tag == "a":
            self.link_href, self.link_text = attributes.get("href"), []

    def _inside_table_end(self, tag: str) -> None:
        if tag in ("td", "th") and self.table_depth == 1 and self.cell is not None:
            self.rows[-1].append(_clean("".join(self.cell)).replace("\n", " "))
            self.cell = None
        elif tag == "a":
            self._end_link()

    def _picture_in_cell(self, attributes: dict) -> None:
        # A picture inside a table cell: the cell says "[picture]", the picture is a block after the table.
        source = (attributes.get("src") or "").strip()
        picture = self.pictures.get(source[4:].strip("<>").lower()) if source.lower().startswith("cid:") else None
        if picture is None or self.cell is None:
            return
        self.cell.append(" [picture] ")
        self.cell_pictures.append(picture)


def _clean(text: str) -> str:
    """Spaces and tabs become one space; line breaks from <br> stay; empty lines are removed."""
    text = text.replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)
