"""What is parsed and what is not, per domain, case and file; and how parsing one file went.

The bucket holds domains, each domain holds cases, each case holds its evidence files:

    <domain>/<case>/EV-07.pdf            for example  IAM/KC-0472/EV-07.pdf

    kct.evidence.queries.domains()                      [DomainStatusData, ...]
    kct.evidence.queries.cases("IAM")                   [CaseStatusData, ...]
    kct.evidence.queries.case("IAM", "KC-0472")         CaseStatusData
    kct.evidence.parse_case.execute("IAM", "KC-0472")   [FileParseOutcomeData, ...]
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class ParsedFileData(BaseModel):
    """The newest parse of one file, without its JSON (a small row of the results table)."""
    model_config = ConfigDict(extra="forbid")

    case_id: str
    file: str                          # "KC-0472/EV-07.pdf"
    output_uri: str                    # gs://bucket/KC-0472/EV-07.structure/structure.json
    parsed_at: str                     # UTC, ISO 8601
    # From the summary; empty for files parsed before the summary existed.
    kind: Optional[str] = None         # pdf, word, email
    title: Optional[str] = None
    attachment_count: Optional[int] = None
    not_parsed_count: Optional[int] = None


class FileStatusData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str                          # "KC-0472/EV-07.pdf"
    file_uri: str                      # gs://bucket/KC-0472/EV-07.pdf
    parsed_at: Optional[str] = None    # None: never parsed
    output_uri: Optional[str] = None
    kind: Optional[str] = None         # what the last parse found: pdf, word, email
    title: Optional[str] = None
    attachment_count: Optional[int] = None
    not_parsed_count: Optional[int] = None

    @property
    def parsed(self) -> bool:
        return self.parsed_at is not None


class CaseStatusData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str                        # the first folder: "IAM"
    case_id: str                       # the second folder: "KC-0472"
    files: List[FileStatusData]

    @property
    def folder(self) -> str:
        return f"{self.domain}/{self.case_id}/"

    @property
    def parsed(self) -> List[FileStatusData]:
        return [f for f in self.files if f.parsed]

    @property
    def not_parsed(self) -> List[FileStatusData]:
        return [f for f in self.files if not f.parsed]


class DomainStatusData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str
    cases: List[CaseStatusData]

    @property
    def files(self) -> List[FileStatusData]:
        return [f for case in self.cases for f in case.files]


class FileParseOutcomeData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str                          # "KC-0472/EV-07.pdf"
    ok: bool
    error: str = ""                    # why it failed, when ok is False
    output_uri: str = ""               # where the JSON is, when ok is True
