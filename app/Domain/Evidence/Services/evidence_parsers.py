"""EvidenceParsers: the parser for a file, picked by its extension.

    parsers = EvidenceParsers([PdfEvidenceInputParser()])      built once in app/Providers/
    parsers.for_file("EV-07.pdf")                                 the parser, or UnsupportedEvidence

A new kind of file (Word, Excel, email) gets its own EvidenceInputParser, added to the list
in app/Providers/evidence_service_provider.py.
"""
from __future__ import annotations

from typing import List

from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Exceptions import UnsupportedEvidence


class EvidenceParsers:
    def __init__(self, parsers: List[EvidenceInputParser]) -> None:
        self.parsers = list(parsers)

    def supports(self, file_name: str) -> bool:
        return any(p.supports(file_name) for p in self.parsers)

    def for_file(self, file_name: str) -> EvidenceInputParser:
        for parser in self.parsers:
            if parser.supports(file_name):
                return parser
        kinds = ", ".join(sorted({e for p in self.parsers for e in p.extensions}))
        raise UnsupportedEvidence(f"{file_name}: no parser for this kind of file yet (parsed: {kinds})")
