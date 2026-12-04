"""EvidenceServiceProvider: builds the evidence domain once (converters, parsers, actions)."""
from __future__ import annotations

from dataclasses import dataclass

from app.Domain.Evidence.Actions.parse_evidence import ParseEvidence
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Domain.Evidence.Queries.parsed_evidence_queries import ParsedEvidenceQueries
from app.Domain.Evidence.Services.docx_converter import DocxConverter
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers
from app.Domain.Evidence.Services.excel_converter import ExcelConverter
from app.Domain.Evidence.Services.msg_converter import MsgConverter
from app.Support.config import Settings


@dataclass(frozen=True)
class EvidenceDomain:
    docx_converter: DocxConverter    # Word to PDF (engine from KCT_DOCX_ENGINE)
    excel_converter: ExcelConverter
    msg_converter: MsgConverter
    parsers: EvidenceParsers         # one EvidenceInputParser per kind of file
    parsed: ParsedEvidenceQueries    # where parsed evidence is saved; load it back
    parse_evidence: ParseEvidence    # kct.evidence.parse_evidence.execute(Path("EV-07.pdf"))


def register(config: Settings) -> EvidenceDomain:
    docx = DocxConverter(config.docx_engine)
    excel = ExcelConverter()
    parsers = EvidenceParsers([PdfEvidenceInputParser()])
    parsed = ParsedEvidenceQueries(config.storage_root / "structure")
    return EvidenceDomain(docx_converter=docx, excel_converter=excel, msg_converter=MsgConverter(docx, excel),
                          parsers=parsers, parsed=parsed, parse_evidence=ParseEvidence(parsers, parsed))
