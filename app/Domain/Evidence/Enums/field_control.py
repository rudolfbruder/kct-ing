"""FieldControl: the kind of form control a field block comes from."""
from __future__ import annotations

from enum import Enum


class FieldControl(str, Enum):
    CHECKBOX = "checkbox"
    DROPDOWN = "dropdown"
    DATE = "date"
    TEXT = "text"
