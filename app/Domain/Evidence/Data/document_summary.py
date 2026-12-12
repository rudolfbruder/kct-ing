"""DocumentSummaryData: facts about one parsed evidence file that people and queries read without the JSON.

Counted by code from the JSON (DocumentSummariser), never by AI. In BigQuery these are columns
of the `evidences` table next to the JSON, so a question like "which files of KC-0472 hold an
email?" is a plain WHERE on `attachment_kinds`.

The counts cover the file and everything inside it (its attachments, at every level), except
`part_count`, which is about the file itself (the pages of a PDF).
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DocumentSummaryData(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    domain: Optional[str] = None             # "IAM" for IAM/KC-0472/EV-07.pdf
    kind: str                                # pdf, word, email
    file_name: str
    size_bytes: int
    title: Optional[str] = None              # the email subject, the document title, or its first heading
    sender: Optional[str] = None             # emails: "Anna Bak <anna.bak@example.com>"
    sent_at: Optional[str] = None            # emails: UTC, ISO 8601
    part_count: int                          # pages of a PDF; 1 body (+ header, footer) for Word and email
    table_count: int
    image_count: int                         # pictures; icons of embedded files are not counted
    field_count: int                         # form fields and content controls
    warning_count: int
    has_attachments: bool
    attachment_count: int                    # every file found inside, at every level
    attachment_kinds: List[str]              # distinct kinds of those files, sorted: ["email", "pdf"]
    not_parsed_count: int                    # how many of those could not be read
    schema_: str = Field(alias="schema")     # the JSON's schema: kct.evidence-structure/3
