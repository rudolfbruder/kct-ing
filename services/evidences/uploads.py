"""UploadedFile: a file given to KCT (its name and its bytes), from the API, an app or a test."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UploadedFile:
    name: str
    data: bytes
