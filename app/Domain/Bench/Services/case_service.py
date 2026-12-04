"""CaseService: create, read, update and archive bench cases; import and export them as JSON.

    cases = kct.bench_cases
    cases.create({"reference": "KC-0472", "steps": [...]})    a new case (CaseInput or dict)
    cases.update("KC-0472", {...})                             replace title, steps, desired results
    cases.archive("KC-0472")                                   hidden from the list; its runs stay
    cases.find("KC-0472"), cases.list()
    cases.import_json("cases.json")                            create or update by reference, never delete
    cases.export_json()                                        the same format, for sharing or seeding
    cases.upload_evidence("KC-0472", [UploadedFile(...)])      evidence files of the case
    cases.evidence_files("KC-0472")                            what is uploaded, with SHA-256

Editing a case is allowed: every run keeps a copy of the case as it was when it ran, and
is scored against that copy (app/Domain/Bench/Services/run_service.py).
"""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Union

from pydantic import BaseModel

from app.Domain.Bench.Data.case import Case, CaseFile, CaseInput
from app.Domain.Storage.Contracts.bench_repository import BenchRepository
from app.Domain.Storage.Exceptions import RecordNotFoundError
from app.Domain.Evidence.Services.evidence_service import EvidenceService, StoredEvidence
from app.Domain.Evidence.Data.uploaded_file import UploadedFile

CaseLike = Union[CaseInput, dict]


class CaseExistsError(ValueError):
    pass


class ImportOutcome(BaseModel):
    reference: str
    action: str          # created | updated | unchanged


class EvidenceInfo(BaseModel):
    file: str
    size: int
    sha256: str


class CaseService:
    def __init__(self, database: BenchRepository, evidences: EvidenceService) -> None:
        self.database = database
        self.evidences = evidences     # the root of all bench evidence; one folder per case

    # --- cases -----------------------------------------------------------------------

    def create(self, data: CaseLike) -> Case:
        given = _input(data)
        if self._exists(given.reference):
            raise CaseExistsError(f"A case {given.reference} already exists; update it instead")
        now = _now()
        case = Case(**given.model_dump(), id=str(uuid.uuid4()), created_at=now, updated_at=now)
        self.database.save_case(case)
        return self.find(case.reference)

    def update(self, reference: str, data: CaseLike) -> Case:
        """Replace everything but the reference: title, control, desired results, the steps."""
        current = self.find(reference)
        given = _input(data)
        if given.reference != reference:
            raise ValueError(f"The reference cannot change ({reference} -> {given.reference}); create a new case")
        case = Case(**given.model_dump(), id=current.id, archived=current.archived,
                    created_at=current.created_at, updated_at=_now())
        self.database.save_case(case)
        return self.find(reference)

    def archive(self, reference: str, archived: bool = True) -> Case:
        case = self.find(reference)
        self.database.save_case(case.model_copy(update={"archived": archived, "updated_at": _now()}))
        return self.find(reference)

    def restore(self, reference: str) -> Case:
        return self.archive(reference, archived=False)

    def find(self, reference: str) -> Case:
        return self.database.find_case(reference)

    def list(self, include_archived: bool = False) -> List[Case]:
        return self.database.cases(include_archived)

    # --- JSON ------------------------------------------------------------------------

    def import_json(self, source: Union[str, Path, dict]) -> List[ImportOutcome]:
        """Create or update the cases of a seed file (path, JSON text or dict). Never deletes.

        The whole file is checked first, so a mistake in one case changes nothing.
        """
        if isinstance(source, dict):
            data = source
        elif isinstance(source, Path) or (isinstance(source, str) and not source.lstrip().startswith("{")):
            data = json.loads(Path(source).read_text(encoding="utf-8"))
        else:
            data = json.loads(source)
        file = CaseFile.model_validate(data)
        outcomes = []
        for given in file.cases:
            if not self._exists(given.reference):
                self.create(given)
                outcomes.append(ImportOutcome(reference=given.reference, action="created"))
            elif self.find(given.reference).as_input() == given:
                outcomes.append(ImportOutcome(reference=given.reference, action="unchanged"))
            else:
                self.update(given.reference, given)
                outcomes.append(ImportOutcome(reference=given.reference, action="updated"))
        return outcomes

    def export_json(self, references: Optional[List[str]] = None, include_archived: bool = False) -> dict:
        cases = [self.find(r) for r in references] if references else self.list(include_archived)
        return CaseFile(cases=[c.as_input() for c in cases]).model_dump(mode="json")

    # --- evidence --------------------------------------------------------------------

    def evidence(self, reference: str) -> EvidenceService:
        """The evidence folder of one case (the case must exist)."""
        self.find(reference)
        return self.evidences.case(reference)

    def upload_evidence(self, reference: str, uploads: List[UploadedFile]) -> List[StoredEvidence]:
        return self.evidence(reference).store(uploads)

    def evidence_files(self, reference: str) -> List[EvidenceInfo]:
        evidence = self.evidence(reference)
        infos = []
        for relative in evidence.evidence_files():
            data = evidence.path(relative).read_bytes()
            infos.append(EvidenceInfo(file=relative.as_posix(), size=len(data),
                                      sha256=hashlib.sha256(data).hexdigest()))
        return infos

    def _exists(self, reference: str) -> bool:
        try:
            self.find(reference)
            return True
        except RecordNotFoundError:
            return False


def _input(data: CaseLike) -> CaseInput:
    return data.as_input() if isinstance(data, CaseInput) else CaseInput.model_validate(data)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")
