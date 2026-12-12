"""PartKind: the parts a document is split into. Every block belongs to one part."""
from __future__ import annotations

from enum import Enum


class PartKind(str, Enum):
    PAGE = "page"          # a PDF page: p1, p2, ...
    BODY = "body"          # the text of a Word document or an email
    HEADER = "header"      # the running header of a Word document
    FOOTER = "footer"      # the running footer of a Word document

    def label(self) -> str:
        return {PartKind.PAGE: "page", PartKind.BODY: "body", PartKind.HEADER: "header",
                PartKind.FOOTER: "footer"}[self]
