"""ParseResultData: one parsed evidence file of a case, as recorded (one row in BigQuery)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.Domain.Evidence.Data.structured_document import StructuredDocumentData


class ParseResultData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str
    file: str                          # path in the storage: "KC-0472/EV-07.pdf"
    file_uri: str                      # gs://bucket/KC-0472/EV-07.pdf
    output_uri: str                    # gs://bucket/KC-0472/EV-07.structure/structure.json
    sha256: str                        # of the PDF
    parsed_at: str                     # UTC, ISO 8601
    document: StructuredDocumentData
