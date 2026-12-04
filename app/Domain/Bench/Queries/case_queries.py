"""CaseQueries: read bench cases and their evidence (no changes; changes are Actions).

    kct.bench.cases.find("KC-0472")              Case (RecordNotFoundError when missing)
    kct.bench.cases.list(include_archived=False)
    kct.bench.cases.exists("KC-0472")
    kct.bench.cases.evidence("KC-0472")          the EvidenceService of the case's folder
    kct.bench.cases.evidence_files("KC-0472")    [EvidenceInfo(file, size, sha256)]
"""
from __future__ import annotations

import hashlib
from typing import List

from app.Domain.Bench.Data.case import Case
from app.Domain.Bench.Data.evidence_info import EvidenceInfo
from app.Domain.Evidence.Services.evidence_service import EvidenceService
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Domain.Storage.Exceptions import RecordNotFoundError


class CaseQueries:
    def __init__(self, database: BenchRepository, evidences: EvidenceService) -> None:
        self.database = database
        self.evidences = evidences     # the root of all bench evidence; one folder per case

    def find(self, reference: str) -> Case:
        return self.database.find_case(reference)

    def list(self, include_archived: bool = False) -> List[Case]:
        return self.database.cases(include_archived)

    def exists(self, reference: str) -> bool:
        try:
            self.find(reference)
            return True
        except RecordNotFoundError:
            return False

    def evidence(self, reference: str) -> EvidenceService:
        """The evidence folder of one case (the case must exist)."""
        self.find(reference)
        return self.evidences.case(reference)

    def evidence_files(self, reference: str) -> List[EvidenceInfo]:
        evidence = self.evidence(reference)
        infos = []
        for relative in evidence.evidence_files():
            data = evidence.path(relative).read_bytes()
            infos.append(EvidenceInfo(file=relative.as_posix(), size=len(data),
                                      sha256=hashlib.sha256(data).hexdigest()))
        return infos
