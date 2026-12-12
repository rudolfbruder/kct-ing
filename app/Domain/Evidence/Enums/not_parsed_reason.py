"""NotParsedReason: why an attachment was saved but not parsed. Never a failure of the parent."""
from __future__ import annotations

from enum import Enum


class NotParsedReason(str, Enum):
    NO_PARSER = "no_parser"              # a kind of file we cannot read yet (Visio, Excel until its change)
    PICTURE = "picture"                  # pictures are read by the image analysis, not by a parser
    TOO_DEEP = "too_deep"                # deeper than KCT_MAX_ATTACHMENT_DEPTH
    TOO_BIG = "too_big"                  # bigger than KCT_MAX_ATTACHMENT_BYTES
    SEEN_BEFORE = "seen_before"          # the same file is already one of its parents (a loop)
    ENCRYPTED = "encrypted"              # protected with a password
    OLD_OFFICE = "old_office"            # Word 97 / Excel 97 format
    LINKED = "linked"                    # only a path, the file is not inside the document
    BROKEN = "broken"                    # the parser could not read it

    def label(self) -> str:
        return {
            NotParsedReason.NO_PARSER: "no parser for this kind of file",
            NotParsedReason.PICTURE: "a picture: read by the image analysis",
            NotParsedReason.TOO_DEEP: "too deep: files inside attachments of attachments are not opened",
            NotParsedReason.TOO_BIG: "too big to parse",
            NotParsedReason.SEEN_BEFORE: "the same file as one of its parents",
            NotParsedReason.ENCRYPTED: "protected with a password",
            NotParsedReason.OLD_OFFICE: "old Office format",
            NotParsedReason.LINKED: "linked file, not inside the document",
            NotParsedReason.BROKEN: "could not be read",
        }[self]
