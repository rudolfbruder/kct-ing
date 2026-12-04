from __future__ import annotations

from pydantic import BaseModel


class EvidenceInfo(BaseModel):
    """One uploaded evidence file of a case."""
    file: str
    size: int
    sha256: str
