"""AttachmentResolver: parses the files found inside a document, each by the parser of its kind.

    resolved = AttachmentResolver(parsers, detector).resolve(parser.parse(data, "EV-14.docx"))
    resolved.document.attachments[0].document          the parsed email embedded in the Word file
    resolved.assets["attachments/a1_approval.msg"]     the email itself, saved next to the JSON

How deep it goes (KCT_MAX_ATTACHMENT_DEPTH, default 2):
    level 0  the evidence file                         parsed by ParseEvidence
    level 1  its attachments                           parsed
    level 2  the files and pictures of those           parsed
    level 3  anything inside level 2                   saved and listed, not opened

A file is never a failure of its parent: when it cannot be parsed it is still saved and listed
with `parsed: false` and the reason (no parser, a picture, too deep, too big, a loop, password,
old Office format, linked, broken).

Every attachment gets an id ("a1", "a1.a2"), the chain of file names down to it (`path`) and a
sentence on where it was found (`source`), so a finding can always be traced back to its file.
"""
from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime
from typing import Dict, List, Optional, Set

from app.Domain.Evidence.Contracts.file_type_detector import FileTypeDetector
from app.Domain.Evidence.Data.structured_document import (
    AttachmentData, FoundAttachmentData, ParsedEvidenceData)
from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, NotParsedReason
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers

log = logging.getLogger(__name__)

ATTACHMENTS = "attachments/"
DEFAULT_MAX_DEPTH = 2
DEFAULT_MAX_BYTES = 200 * 1024 * 1024

# Kinds that are saved but never given to a parser, and why.
NOT_PARSED_KINDS = {
    EvidenceKind.IMAGE: NotParsedReason.PICTURE,
    EvidenceKind.ENCRYPTED: NotParsedReason.ENCRYPTED,
    EvidenceKind.OLD_OFFICE: NotParsedReason.OLD_OFFICE,
}


class AttachmentResolver:
    def __init__(self, parsers: EvidenceParsers, detector: FileTypeDetector,
                 max_depth: int = DEFAULT_MAX_DEPTH, max_bytes: int = DEFAULT_MAX_BYTES) -> None:
        self.parsers = parsers
        self.detector = detector
        self.max_depth = max_depth
        self.max_bytes = max_bytes

    def resolve(self, parsed: ParsedEvidenceData) -> ParsedEvidenceData:
        """The document with its attachments filled in; the assets include every attachment's files."""
        assets = dict(parsed.assets)
        document = parsed.document
        attachments = self._attachments(parsed, parent_id="", parent_context="", chain=[document.file],
                                        seen={document.sha256}, depth=1, assets=assets)
        return ParsedEvidenceData(document=document.model_copy(update={"attachments": attachments}), assets=assets)

    def _attachments(self, parsed: ParsedEvidenceData, parent_id: str, parent_context: str, chain: List[str],
                     seen: Set[str], depth: int, assets: Dict[str, bytes]) -> List[AttachmentData]:
        attachments = []
        for found in parsed.found:
            attachment_id = f"{parent_id}a{found.location.index}"
            where = self._where(found, parsed.document) + parent_context
            attachments.append(self._attachment(found, attachment_id, where, chain, seen, depth, assets))
        return attachments

    def _attachment(self, found: FoundAttachmentData, attachment_id: str, where: str, chain: List[str],
                    seen: Set[str], depth: int, assets: Dict[str, bytes]) -> AttachmentData:
        name = found.name or f"attachment_{found.location.index}"
        facts = dict(id=attachment_id, name=name, location=found.location, path=chain + [name])

        # A linked file is only a path: there is nothing to save or parse.
        if found.location.kind.is_link:
            kind = self.detector.detect(b"", name)
            return AttachmentData(**facts, kind=kind, file=None, size_bytes=0, sha256=None,
                                  source=f"{_capital(kind.label())} '{name}' {where}",
                                  **_not_parsed(NotParsedReason.LINKED, found.location.target))

        # Every other file is saved next to the JSON, whatever happens next.
        sha256 = hashlib.sha256(found.data).hexdigest()
        file = f"{ATTACHMENTS}{attachment_id}_{_safe(name)}"
        assets[file] = found.data
        kind = self.detector.detect(found.data, name)
        facts.update(kind=kind, file=file, size_bytes=len(found.data), sha256=sha256,
                     source=f"{_capital(kind.label())} '{name}' {where}")

        reason = self._why_not_parsed(kind, depth, len(found.data), sha256 in seen)
        if reason is not None:
            return AttachmentData(**facts, **_not_parsed(reason))

        parser = self.parsers.find(kind)
        try:
            child = parser.parse(found.data, name, folder=f"{ATTACHMENTS}{attachment_id}/")
        except Exception as exc:
            # One broken attachment must not stop the evidence file; the error is kept as the reason.
            log.warning("attachment %s (%s) could not be parsed: %s", attachment_id, name, exc)
            return AttachmentData(**facts, **_not_parsed(NotParsedReason.BROKEN, str(exc)))

        assets.update(child.assets)
        children = self._attachments(child, parent_id=f"{attachment_id}.", parent_context=", which is " + where,
                                     chain=facts["path"], seen=seen | {sha256}, depth=depth + 1, assets=assets)
        document = child.document.model_copy(update={"attachments": children})
        return AttachmentData(**facts, parsed=True, document=document)

    def _why_not_parsed(self, kind: EvidenceKind, depth: int, size: int, seen_before: bool) -> Optional[NotParsedReason]:
        if depth > self.max_depth:
            return NotParsedReason.TOO_DEEP
        if seen_before:
            return NotParsedReason.SEEN_BEFORE
        if size > self.max_bytes:
            return NotParsedReason.TOO_BIG
        if kind in NOT_PARSED_KINDS:
            return NOT_PARSED_KINDS[kind]
        if self.parsers.find(kind) is None:
            return NotParsedReason.NO_PARSER
        return None

    @staticmethod
    def _where(found: FoundAttachmentData, parent) -> str:
        """For example "attached to the email 'RE: CHG-881' (Mark Kral, 31.03.2026)", or
        "embedded in EV-12.xlsx (sheet Review, cells H11:I13)"."""
        verb = found.location.kind.label()
        return f"{verb} {_describe(parent)}{_place(found.location)}"


def _place(location) -> str:
    """The sheet and cells of an object on an Excel sheet; nothing for other parents."""
    if not location.sheet:
        return ""
    if not location.anchor:
        return f" (sheet {location.sheet})"
    cells = "cells" if ":" in location.anchor else "cell"
    return f" (sheet {location.sheet}, {cells} {location.anchor})"


def _describe(document) -> str:
    """How a parent document (any schema) is named in a source sentence."""
    email = getattr(document, "email", None)
    if email is None:
        return document.file

    details = []
    if email.sender is not None:
        details.append(email.sender.name or email.sender.address)
    if email.sent_at:
        details.append(datetime.fromisoformat(email.sent_at).strftime("%d.%m.%Y"))
    if not details:
        return f"the email '{email.subject}'"
    return f"the email '{email.subject}' ({', '.join(details)})"


def _not_parsed(reason: NotParsedReason, detail: Optional[str] = None) -> dict:
    text = reason.label() if not detail else f"{reason.label()}: {detail}"
    return dict(parsed=False, reason_code=reason, reason=text)


def _safe(name: str) -> str:
    """A file name that is safe as one part of a storage path."""
    return re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", name).strip() or "file"


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]
