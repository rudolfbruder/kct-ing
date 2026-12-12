"""EvidenceParsers: the parser for a kind of file (Laravel: a factory that picks a strategy).

    parsers = EvidenceParsers([PdfEvidenceInputParser(), WordEvidenceInputParser(), ...])
    parsers.supports("EV-07.pdf")                 can an evidence file with this name be parsed?
    parsers.for_kind(EvidenceKind.EMAIL)          the email parser, or UnsupportedEvidence

Built once in app/Providers/evidence_service_provider.py. A new kind of file gets its own
EvidenceInputParser, added to the list there.
"""
from __future__ import annotations

from typing import List, Optional

from app.Domain.Evidence.Contracts.evidence_input_parser import EvidenceInputParser
from app.Domain.Evidence.Enums import EvidenceKind
from app.Domain.Evidence.Exceptions import UnsupportedEvidence


class EvidenceParsers:
    def __init__(self, parsers: List[EvidenceInputParser]) -> None:
        self.parsers = list(parsers)

    def extensions(self) -> List[str]:
        return sorted({extension for parser in self.parsers for extension in parser.extensions})

    def supports(self, file_name: str) -> bool:
        return any(parser.supports(file_name) for parser in self.parsers)

    def find(self, kind: EvidenceKind) -> Optional[EvidenceInputParser]:
        for parser in self.parsers:
            if parser.kind == kind:
                return parser
        return None

    def for_kind(self, kind: EvidenceKind, file_name: str = "") -> EvidenceInputParser:
        parser = self.find(kind)
        if parser is None:
            raise UnsupportedEvidence(f"{file_name or kind.label()}: no parser for a {kind.label()} yet "
                                      f"(parsed: {', '.join(self.extensions())})")
        return parser
