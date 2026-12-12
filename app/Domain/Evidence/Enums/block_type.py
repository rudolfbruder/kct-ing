"""BlockType: what a block of a document is."""
from __future__ import annotations

from enum import Enum


class BlockType(str, Enum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"      # one item of a bulleted or numbered list
    TABLE = "table"
    IMAGE = "image"
    FIELD = "field"              # a form control with a value: checkbox, dropdown, date, text

    def label(self) -> str:
        return {BlockType.HEADING: "heading", BlockType.PARAGRAPH: "paragraph", BlockType.LIST_ITEM: "list item",
                BlockType.TABLE: "table", BlockType.IMAGE: "picture", BlockType.FIELD: "field"}[self]
