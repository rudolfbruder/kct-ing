"""UploadCaseEvidence: store evidence files in a case's folder (same name replaces the file).

    kct.bench.upload_case_evidence.execute("KC-0472", [UploadedFile(name, data)])
"""
from __future__ import annotations

from typing import List

from app.Domain.Bench.Queries.case_queries import CaseQueries
from app.Domain.Evidence.Data.uploaded_file import UploadedFile
from app.Domain.Evidence.Services.evidence_service import StoredEvidence


class UploadCaseEvidence:
    def __init__(self, cases: CaseQueries) -> None:
        self.cases = cases

    def execute(self, reference: str, uploads: List[UploadedFile]) -> List[StoredEvidence]:
        return self.cases.evidence(reference).store(uploads)
