"""Enums of the evidence domain (Laravel: backed enums in Enums/). Their values are what the JSON holds."""
from app.Domain.Evidence.Enums.attachment_location_kind import AttachmentLocationKind
from app.Domain.Evidence.Enums.block_type import BlockType
from app.Domain.Evidence.Enums.citation_status import CitationStatus
from app.Domain.Evidence.Enums.evidence_kind import EvidenceKind
from app.Domain.Evidence.Enums.field_control import FieldControl
from app.Domain.Evidence.Enums.not_parsed_reason import NotParsedReason
from app.Domain.Evidence.Enums.part_kind import PartKind

__all__ = ["AttachmentLocationKind", "BlockType", "CitationStatus", "EvidenceKind", "FieldControl", "NotParsedReason", "PartKind"]
