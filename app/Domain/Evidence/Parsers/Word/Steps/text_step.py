"""TextStep: the text of a paragraph as a heading, a list item or a paragraph block.

Headings come from the paragraph style ("Title", "Heading 1" .. "Heading 9") or from an outline
level set on the paragraph; list items from list numbering or a "List ..." style.
"""
from __future__ import annotations

import re
from typing import Optional

from app.Domain.Evidence.Data.structured_document import TextBlockData
from app.Domain.Evidence.Parsers.Word.word_xml import attribute, find, text_of

HEADING_STYLE = re.compile(r"^heading (\d)$", re.IGNORECASE)


class TextStep:
    def read(self, paragraph, style_name: str) -> Optional[TextBlockData]:
        text = text_of(paragraph)
        if not text:
            return None

        level = self._heading_level(paragraph, style_name)
        if level:
            return TextBlockData(id="", type="heading", text=text, level=level)

        list_level = self._list_level(paragraph, style_name)
        if list_level:
            return TextBlockData(id="", type="list_item", text=text, level=list_level)
        return TextBlockData(id="", type="paragraph", text=text)

    @staticmethod
    def _heading_level(paragraph, style_name: str) -> Optional[int]:
        if style_name.lower() in ("title", "subtitle"):
            return 1
        match = HEADING_STYLE.match(style_name.strip())
        if match:
            return int(match.group(1))
        outline = attribute(find(paragraph, "./w:pPr/w:outlineLvl"), "w:val")
        if outline is not None and int(outline) < 9:          # 9 means "body text"
            return int(outline) + 1
        return None

    @staticmethod
    def _list_level(paragraph, style_name: str) -> Optional[int]:
        numbering = find(paragraph, "./w:pPr/w:numPr")
        if numbering is not None:
            return int(attribute(find(numbering, "./w:ilvl"), "w:val") or 0) + 1
        if style_name.lower().startswith("list"):
            return 1
        return None
