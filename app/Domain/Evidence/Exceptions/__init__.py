from __future__ import annotations


class InvalidEvidenceError(ValueError):
    """An evidence file cannot be read (for example a broken PDF)."""


class UnsupportedEvidence(ValueError):
    """No parser reads this kind of file yet."""


class EvidenceNotFound(LookupError):
    """No file at this path in the evidence storage."""


class StorageConfigurationError(RuntimeError):
    """The bucket or BigQuery settings are missing or wrong."""
