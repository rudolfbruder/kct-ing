"""Text helpers: keys made from titles."""
from __future__ import annotations

import re
import unicodedata
from typing import Dict


def slug(title: str) -> str:
    plain = unicodedata.normalize("NFKD", title)
    plain = "".join(c for c in plain if not unicodedata.combining(c)).lower()
    plain = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")
    return plain[:60].rstrip("_") or "section"


def unique(key: str, used: Dict[str, int]) -> str:
    if key not in used:
        used[key] = 1
        return key
    used[key] += 1
    candidate = f"{key}_{used[key]}"
    while candidate in used:
        used[key] += 1
        candidate = f"{key}_{used[key]}"
    used[candidate] = 1
    return candidate
