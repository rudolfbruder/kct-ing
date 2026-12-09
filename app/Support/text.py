"""Text helpers: keys made from titles."""
from __future__ import annotations

import re
import unicodedata
from typing import Dict


def slug(title: str) -> str:
    """"3.1 Přehľad účtov" -> "3_1_prehlad_uctov" (at most 60 characters)."""
    plain = unicodedata.normalize("NFKD", title)
    plain = "".join(c for c in plain if not unicodedata.combining(c)).lower()
    plain = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")
    return plain[:60].rstrip("_") or "section"


def unique(key: str, used: Dict[str, int]) -> str:
    """The key the first time; key_2, key_3, ... when the same key comes again."""
    used[key] = used.get(key, 0) + 1
    if used[key] == 1:
        return key
    return f"{key}_{used[key]}"
