from __future__ import annotations

from pydantic import BaseModel


class ImportOutcome(BaseModel):
    """What importing did to one case of a seed file."""
    reference: str
    action: str          # created | updated | unchanged
