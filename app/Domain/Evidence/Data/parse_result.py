"""ParseResultData: one parsed evidence file of a case, as recorded (one row in BigQuery)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.Domain.Evidence.Data.document_summary import DocumentSummaryData
from app.Domain.Evidence.Data.structured_document import EvidenceDocument


class ParseResultData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    file: str                          # path in the storage: "KC-0472/EV-07.pdf"
    file_uri: str                      # gs://bucket/KC-0472/EV-07.pdf
    output_uri: str                    # gs://bucket/KC-0472/EV-07.structure/structure.json
    sha256: str                        # of the evidence file
    parsed_at: str                     # UTC, ISO 8601
    document: EvidenceDocument         # kct.evidence-structure/3, or kct.spreadsheet-structure/1 for Excel
    summary: Optional[DocumentSummaryData] = None    # counted from the document; columns in BigQuery
