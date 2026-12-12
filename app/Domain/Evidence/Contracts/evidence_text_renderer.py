"""EvidenceTextRenderer: turns a parsed evidence file into the text the assessment reads.

Behind a contract so other views (Markdown, HTML) can be compared on the bench later, without
changing the code that uses it.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.Domain.Evidence.Data.structured_document import StructuredDocumentData


class EvidenceTextRenderer(ABC):
    @abstractmethod
    def render(self, document: StructuredDocumentData) -> str:
        """The document and every file found inside it, as text. Every unit the assessment may cite
        starts with its address, relative to the evidence file: "[p3.b2]", "[a1 › body.b4]"."""
