"""ParseCase: parse the PDFs of a case, one by one; a file that fails does not stop the others.

    outcomes = kct.evidence.parse_case.execute("IAM", "KC-0472")                  only the files not parsed yet
    outcomes = kct.evidence.parse_case.execute("IAM", "KC-0472", only_new=False)  every file again
    for o in outcomes: print(o.file, "OK" if o.ok else o.error)

Each file goes through ParseEvidence, so the JSON is saved next to it and the result is recorded.
"""
from __future__ import annotations

from typing import List

from app.Domain.Evidence.Actions.parse_evidence import ParseEvidence
from app.Domain.Evidence.Data.evidence_status import FileParseOutcomeData
from app.Domain.Evidence.Exceptions import EvidenceNotFound, InvalidEvidenceError, UnsupportedEvidence
from app.Domain.Evidence.Queries.evidence_queries import EvidenceQueries

# Errors of one file. Anything else (no access to the bucket, BigQuery down) stops the whole run.
FILE_ERRORS = (InvalidEvidenceError, UnsupportedEvidence, EvidenceNotFound)


class ParseCase:
    def __init__(self, queries: EvidenceQueries, parse_evidence: ParseEvidence) -> None:
        self.queries = queries
        self.parse_evidence = parse_evidence

    def files_to_parse(self, domain: str, case_id: str, only_new: bool = True) -> List[str]:
        files = self.queries.case(domain, case_id).files
        if only_new:
            files = [f for f in files if not f.parsed]
        return [f.file for f in files]

    def execute(self, domain: str, case_id: str, only_new: bool = True) -> List[FileParseOutcomeData]:
        # The result is recorded under the case id (the case folder), as for a single file.
        return [self._parse(case_id, path) for path in self.files_to_parse(domain, case_id, only_new)]

    def _parse(self, case_id: str, path: str) -> FileParseOutcomeData:
        try:
            result = self.parse_evidence.execute(case_id, path)
        except FILE_ERRORS as exc:
            return FileParseOutcomeData(file=path, ok=False, error=str(exc))
        return FileParseOutcomeData(file=path, ok=True, output_uri=result.output_uri)
