"""CaseController: bench cases over HTTP. Only calls kct.bench actions and queries."""
from __future__ import annotations

from typing import List

from fastapi import File, UploadFile

from app.Domain.Bench.Data.case import Case, CaseInput
from app.Domain.Bench.Data.evidence_info import EvidenceInfo
from app.Domain.Bench.Data.import_outcome import ImportOutcome
from app.Domain.Evidence.Data.uploaded_file import UploadedFile
from bootstrap.app import boot


class CaseController:
    def index(self, include_archived: bool = False) -> List[Case]:
        return boot().bench.cases.list(include_archived=include_archived)

    def show(self, reference: str) -> Case:
        return boot().bench.cases.find(reference)

    def store(self, data: CaseInput) -> Case:
        return boot().bench.create_case.execute(data)

    def update(self, reference: str, data: CaseInput) -> Case:
        return boot().bench.update_case.execute(reference, data)

    def import_cases(self, payload: dict) -> List[ImportOutcome]:
        """The bench JSON format ({"cases": [...]}): creates new cases, updates changed ones."""
        return boot().bench.import_cases.execute(payload)

    def export_cases(self, include_archived: bool = False) -> dict:
        return boot().bench.export_cases.execute(include_archived=include_archived)

    async def upload_evidence(self, reference: str, files: List[UploadFile] = File(...)) -> List[EvidenceInfo]:
        uploads = [UploadedFile(name=f.filename or "evidence", data=await f.read()) for f in files]
        bench = boot().bench
        bench.upload_case_evidence.execute(reference, uploads)
        return bench.cases.evidence_files(reference)

    def evidence(self, reference: str) -> List[EvidenceInfo]:
        return boot().bench.cases.evidence_files(reference)
