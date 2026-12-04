"""EvidenceController: an evidence file in, its structured JSON out (kct.evidence.parse_evidence)."""
from __future__ import annotations

from fastapi import File, UploadFile

from app.Domain.Evidence.Data.uploaded_file import UploadedFile
from bootstrap.app import boot


class EvidenceController:
    async def parse(self, file: UploadFile = File(...)) -> dict:
        """The JSON of kct.evidence-structure/1. Pictures and attachments stay on the server,
        under <storage>/structure/<file name>/ (their paths are in the JSON)."""
        upload = UploadedFile(name=file.filename or "evidence.pdf", data=await file.read())
        return boot().evidence.parse_evidence.execute(upload).to_json()
