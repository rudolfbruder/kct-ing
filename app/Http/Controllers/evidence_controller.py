"""EvidenceController: list evidence files, parse one, read the results of a case."""
from __future__ import annotations

from typing import List

from pydantic import BaseModel

from bootstrap.app import boot


class ParseRequest(BaseModel):
    case_id: str
    path: str                  # in the bucket: "KC-0472/EV-07.pdf"


class EvidenceController:
    def files(self, prefix: str = "") -> List[str]:
        return boot().evidence.queries.files(prefix)

    def parse(self, request: ParseRequest) -> dict:
        return boot().evidence.parse_evidence.execute(request.case_id, request.path).model_dump(mode="json", by_alias=True)

    def results(self, case_id: str) -> List[dict]:
        return [r.model_dump(mode="json", by_alias=True) for r in boot().evidence.queries.results(case_id)]
