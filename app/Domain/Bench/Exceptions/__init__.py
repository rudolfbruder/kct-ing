"""Errors of the bench domain."""
from __future__ import annotations


class CaseExistsError(ValueError):
    """A case with this reference already exists: update it instead."""
