"""Date helpers."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional


def utc_iso(moment: Optional[datetime]) -> Optional[str]:
    """2026-03-31 16:50 CEST -> "2026-03-31T14:50:00Z". A time without a zone is taken as UTC."""
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
