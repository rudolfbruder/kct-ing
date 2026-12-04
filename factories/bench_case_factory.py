"""BenchCaseFactory: a fake bench case with its desired results and evidence (made-up data).

    BenchCaseFactory().data()            the seed JSON as a dict: {"cases": [...]}
    BenchCaseFactory().evidence()        the evidence files: [(name, bytes), ...]
    BenchCaseFactory().create(folder)    writes folder/cases.json and folder/KC-0472-SAMPLE/<evidence>
    BenchCaseFactory().seed(kct)         imports the case into the app and uploads its evidence

The case is control CTL-IAM-0472 (password resets of privileged accounts), with:
    EV-01 (Word, DocxFactory)   3 sampled tickets; SD-105112 is reset before it is verified,
                                by another agent than the one who verified
    EV-05 (PDF, PdfFactory)     120 pages of service desk log, every reset verified and closed

The fake AI answers in tests/fixtures/fake_ai/bench_findings.json and bench_verdict.json
fit this case: some quotes are in the evidence, one is on another page, one is made up.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Tuple, Union

from factories.docx_factory import DocxFactory
from factories.pdf_factory import PdfFactory

REFERENCE = "KC-0472-SAMPLE"


class BenchCaseFactory:
    reference = REFERENCE

    def data(self) -> dict:
        return {"cases": [{
            "reference": REFERENCE,
            "title": "Privileged password resets, 2026 Q1 (SAMPLE)",
            "control": "CTL-IAM-0472",
            "desired_verdict": "not_effective",
            "desired_reason": "Emergency reset SD-105112 was executed before the identity was verified, "
                              "by another agent than the one who verified.",
            "steps": [
                {
                    "ref": "01",
                    "description": "For every sampled ticket, check that the identity of the user was verified "
                                   "before the password was reset.",
                    "desired_result": "fail",
                    "desired_reason": "SD-105112 was reset at 08:04, one minute before the verification at 08:05.",
                    "desired_evidence": [{"file": DocxFactory.name, "location": "table 'Sampled tickets', SD-105112"}],
                },
                {
                    "ref": "02",
                    "description": "For every sampled ticket, check that the same agent verified the identity "
                                   "and executed the reset.",
                    "desired_result": "fail",
                    "desired_reason": "SD-105112 was verified by AGT-0193 but executed by AGT-0211.",
                    "desired_evidence": [{"file": DocxFactory.name, "location": "table 'Sampled tickets', SD-105112"}],
                },
                {
                    "ref": "03",
                    "description": "Check that every password reset in the service desk log of 2026 Q1 was "
                                   "verified by an agent and is closed.",
                    "desired_result": "pass",
                    "desired_reason": "Every RESET_PASSWORD entry in the log has verified_by and status=Closed.",
                    "desired_evidence": [{"file": PdfFactory.name, "location": "all pages"}],
                },
            ],
        }]}

    def evidence(self) -> List[Tuple[str, bytes]]:
        return [(DocxFactory.name, DocxFactory().make()), (PdfFactory.name, PdfFactory().make())]

    def create(self, target: Union[str, Path]) -> Path:
        folder = Path(target)
        (folder / REFERENCE).mkdir(parents=True, exist_ok=True)
        for name, data in self.evidence():
            (folder / REFERENCE / name).write_bytes(data)
        path = folder / "cases.json"
        path.write_text(json.dumps(self.data(), indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def seed(self, kct) -> str:
        """Import the case into the app (create or update) and upload its evidence. Returns the reference."""
        from app.Domain.Evidence.Data.uploaded_file import UploadedFile

        kct.bench.import_cases.execute(self.data())
        kct.bench.upload_case_evidence.execute(REFERENCE, [UploadedFile(name=n, data=d) for n, d in self.evidence()])
        return REFERENCE
