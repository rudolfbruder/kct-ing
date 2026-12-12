"""EmailContentData: what an email reader found in one email, before it is turned into the JSON.

Both readers (.eml and .msg) give this same shape, so the email parser does not care which
format the email came in. Not part of the JSON.
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field

from app.Domain.Evidence.Data.structured_document import EmailHeaderData


class EmailFileData(BaseModel):
    """A file of the email: an attachment, a picture shown in the body, or an attached email."""
    name: str
    data: bytes
    content_id: Optional[str] = None         # set when the HTML body shows it with <img src="cid:...">


class EmailContentData(BaseModel):
    header: EmailHeaderData
    text: Optional[str] = None               # the plain-text body
    html: Optional[str] = None               # the HTML body
    files: List[EmailFileData] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
