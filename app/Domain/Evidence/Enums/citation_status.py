"""CitationStatus: what checking a citation (an address plus a quote) found."""
from __future__ import annotations

from enum import Enum


class CitationStatus(str, Enum):
    VERIFIED = "verified"                # the address exists and the quote is in it
    NOT_FOUND = "not_found"              # the address exists, the quote is not in it
    UNRESOLVABLE = "unresolvable"        # no such address (wrong file, attachment, page or block)

    def label(self) -> str:
        return {
            CitationStatus.VERIFIED: "quote found at this place",
            CitationStatus.NOT_FOUND: "the place exists, but the quote is not in it",
            CitationStatus.UNRESOLVABLE: "no such place in the evidence",
        }[self]
