"""EmlReader: an .eml file (internet message format) read with Python's own `email` package.

    content = EmlReader().read(data, "EV-20.eml")
"""
from __future__ import annotations

from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import getaddresses, parsedate_to_datetime
from typing import Iterator, List, Optional

from app.Domain.Evidence.Contracts.email_reader import EmailReader
from app.Domain.Evidence.Data.email_content import EmailContentData, EmailFileData
from app.Domain.Evidence.Data.structured_document import EmailHeaderData, PersonData
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Support.dates import utc_iso

ENCRYPTED_TYPES = ("application/pkcs7-mime", "application/x-pkcs7-mime")
PRIORITY = {"1": "high", "2": "high", "4": "low", "5": "low"}          # X-Priority: 3 is normal


class EmlReader(EmailReader):
    def read(self, data: bytes, file_name: str) -> EmailContentData:
        try:
            message = BytesParser(policy=policy.default).parsebytes(data)
        except Exception as exc:
            raise InvalidEvidenceError(f"{file_name}: not a readable email ({exc})") from exc

        content = EmailContentData(header=self._header(message))
        if message.get_content_type() in ENCRYPTED_TYPES:
            content.warnings.append("the body is encrypted (S/MIME): only the header can be read")
            return content

        text_part = message.get_body(("plain",))
        html_part = message.get_body(("html",))
        content.text = _text(text_part)
        content.html = _text(html_part)
        content.files = list(self._files(message, skip=[text_part, html_part]))
        return content

    @staticmethod
    def _header(message: EmailMessage) -> EmailHeaderData:
        senders = _people(message.get_all("from", []))
        return EmailHeaderData(
            sender=senders[0] if senders else None,
            to=_people(message.get_all("to", [])),
            cc=_people(message.get_all("cc", [])),
            bcc=_people(message.get_all("bcc", [])),
            subject=str(message.get("subject", "")),
            sent_at=_date(message.get("date")),
            received_at=_received(message.get_all("received", [])),
            message_id=_value(message.get("message-id")),
            in_reply_to=_value(message.get("in-reply-to")),
            importance=_importance(message),
        )

    def _files(self, part: EmailMessage, skip: List[Optional[EmailMessage]]) -> Iterator[EmailFileData]:
        """Every file of the email: attachments, pictures of the body, attached emails (not opened here)."""
        if part.get_content_type() == "message/rfc822":
            attached = part.get_payload(0)
            name = f"{attached.get('subject', 'email')}.eml"
            yield EmailFileData(name=_safe_name(name), data=bytes(attached))
            return
        if part.is_multipart():
            for child in part.iter_parts():
                yield from self._files(child, skip)
            return
        if any(part is body for body in skip):
            return                                        # the plain or HTML body itself
        if part.get_content_maintype() == "text" and not part.get_filename() and not part.get("content-id"):
            return                                        # another version of the body text
        data = part.get_payload(decode=True) or b""
        content_id = _value(part.get("content-id"))
        name = part.get_filename() or (content_id or "attachment")
        yield EmailFileData(name=name, data=data, content_id=content_id.strip("<>") if content_id else None)


def _text(part: Optional[EmailMessage]) -> Optional[str]:
    if part is None:
        return None
    try:
        return part.get_content()
    except Exception:                                     # an unknown character set: read what can be read
        return (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace")


def _people(values: List[str]) -> List[PersonData]:
    return [PersonData(name=name, address=address) for name, address in getaddresses([str(v) for v in values])
            if name or address]


def _date(value) -> Optional[str]:
    if not value:
        return None
    try:
        return utc_iso(parsedate_to_datetime(str(value)))
    except (TypeError, ValueError):
        return None


def _received(values: List[str]) -> Optional[str]:
    # The newest Received header comes first; its date is after the last ";".
    if not values:
        return None
    return _date(str(values[0]).rsplit(";", 1)[-1].strip())


def _importance(message: EmailMessage) -> Optional[str]:
    importance = str(message.get("importance", "")).strip().lower()
    if importance in ("high", "low"):
        return importance
    return PRIORITY.get(str(message.get("x-priority", "")).strip()[:1])


def _value(value) -> Optional[str]:
    return str(value).strip() if value else None


def _safe_name(name: str) -> str:
    return " ".join(name.replace("/", "_").replace("\\", "_").split())
