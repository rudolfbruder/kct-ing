"""MsgReader: an Outlook .msg file read with extract-msg.

    content = MsgReader().read(data, "EV-21.msg")

An email attached to the email (an Outlook item) is given back as a .msg file of its own, so it
is saved and parsed like any other attachment.
"""
from __future__ import annotations

from email.utils import getaddresses
from typing import List, Optional

import extract_msg
from extract_msg.attachments import AttachmentBase
from extract_msg.msg_classes import MessageBase

from app.Domain.Evidence.Contracts.email_reader import EmailReader
from app.Domain.Evidence.Data.email_content import EmailContentData, EmailFileData
from app.Domain.Evidence.Data.structured_document import EmailHeaderData, PersonData
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Support.dates import utc_iso

ENCRYPTED_CLASS = "IPM.Note.SMIME"
SIGNED_CLASS = "IPM.Note.SMIME.MultipartSigned"


class MsgReader(EmailReader):
    def read(self, data: bytes, file_name: str) -> EmailContentData:
        try:
            message = extract_msg.openMsg(data)
        except Exception as exc:
            raise InvalidEvidenceError(f"{file_name}: not a readable Outlook email ({exc})") from exc

        try:
            return self._content(message)
        finally:
            message.close()

    def _content(self, message: MessageBase) -> EmailContentData:
        content = EmailContentData(header=self._header(message))
        class_type = (message.classType or "").strip()
        if class_type.startswith(ENCRYPTED_CLASS) and not class_type.startswith(SIGNED_CLASS):
            content.warnings.append("the body is encrypted (S/MIME): only the header can be read")
            return content

        content.text = message.body or None
        content.html = _html(message, content.warnings)
        content.files = [file for file in (self._file(a) for a in message.attachments) if file is not None]
        return content

    @staticmethod
    def _header(message: MessageBase) -> EmailHeaderData:
        senders = _people(message.sender)
        importance = str(message.importance.name).lower() if message.importance is not None else ""
        return EmailHeaderData(
            sender=senders[0] if senders else None,
            to=_people(message.to),
            cc=_people(message.cc),
            bcc=_people(message.bcc),
            subject=message.subject or "",
            sent_at=utc_iso(message.date),
            received_at=utc_iso(message.receivedTime),
            message_id=message.messageId or None,
            in_reply_to=message.inReplyTo or None,
            importance=importance if importance in ("high", "low") else None,
        )

    @staticmethod
    def _file(attachment: AttachmentBase) -> Optional[EmailFileData]:
        # An attached Outlook item is a message object: it is written back to .msg bytes.
        if isinstance(attachment.data, MessageBase):
            inner = attachment.data
            name = f"{(inner.subject or 'email').strip()}.msg".replace("/", "_").replace("\\", "_")
            return EmailFileData(name=name, data=inner.exportBytes())
        if not isinstance(attachment.data, bytes):
            return None                                # a link or a deleted attachment: nothing to save
        name = attachment.longFilename or attachment.shortFilename or attachment.displayName or "attachment"
        return EmailFileData(name=name, data=attachment.data, content_id=(attachment.cid or None))


def _html(message: MessageBase, warnings: List[str]) -> Optional[str]:
    # extract-msg makes HTML from an RTF-only body itself; when even that fails, only the text is read.
    try:
        html = message.htmlBody
    except Exception as exc:
        warnings.append(f"the formatted body could not be read ({exc}); the plain text is used")
        return None
    if not html:
        return None
    return html.decode("utf-8", errors="replace") if isinstance(html, bytes) else str(html)


def _people(value: Optional[str]) -> List[PersonData]:
    # Outlook separates people with ";", the internet format with ",".
    if not value:
        return []
    return [PersonData(name=name, address=address) for name, address in getaddresses([value.replace(";", ",")])
            if name or address]
