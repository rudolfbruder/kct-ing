"""CitationCheckData: the result of checking one citation of the assessment.

    check = kct.evidence.queries.resolve("KC-0472", "EV-07.pdf › p3.b5.r3", "jdoe | Admin | Disabled")
    check.status        CitationStatus.VERIFIED
    check.label         'page 3, table "2. Access list", row 3'
    check.bbox          [56.0, 248.0, 539.0, 268.0]   (where to highlight it on page 3)
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.Domain.Evidence.Enums import CitationStatus


class CitationCheckData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ref: str                             # the address as cited
    quote: str                           # the quote as cited
    status: CitationStatus
    reason: Optional[str] = None         # unresolvable: what does not exist
    label: Optional[str] = None          # the place for people: 'page 3, table "Users", row 3'
    source: Optional[str] = None         # in a nested file: where that file was found
    part: Optional[str] = None           # "p3", "body"
    block: Optional[str] = None          # "p3.b5"
    bbox: Optional[List[float]] = None   # PDF only: the box on the page, to highlight it
    cell: Optional[str] = None           # Excel only: the cell or range, "Review!C11"
    text: Optional[str] = None           # the unit's text, so a tester sees why a quote was not found
