"""EmlFactory: a fake email as an .eml file (internet message format), with the standard library.

    EmlFactory().make()                  bytes of the evidence email (see fake_email.py)
    EmlFactory().make(some_fake_email)   bytes of another FakeEmail
"""
from __future__ import annotations

from email.message import EmailMessage
from email.utils import format_datetime, formataddr
from typing import Optional

from tests.factories.fake_email import FakeEmail, evidence_email


class EmlFactory:
    name = "EV-20_evidence_email_SAMPLE.eml"

    def make(self, email: Optional[FakeEmail] = None) -> bytes:
        return bytes(self.message(email or evidence_email()))

    def message(self, email: FakeEmail) -> EmailMessage:
        message = EmailMessage()
        message["Subject"] = email.subject
        message["From"] = formataddr(email.sender)
        message["To"] = ", ".join(formataddr(person) for person in email.to)
        if email.cc:
            message["Cc"] = ", ".join(formataddr(person) for person in email.cc)
        message["Date"] = format_datetime(email.sent_at)
        message["Message-ID"] = f"<{email.sent_at:%Y%m%d%H%M}.sample@example.com>"
        message.set_content(email.text)
        if email.html:
            message.add_alternative(email.html, subtype="html")

        for attachment in email.attachments:
            self._attach(message, attachment)
        return message

    def _attach(self, message: EmailMessage, attachment) -> None:
        # An attached email goes in as message/rfc822, the way mail programs forward "as attachment".
        if attachment.message is not None:
            message.add_attachment(self.message(attachment.message))
            return

        # A picture shown in the HTML body is a related part of the HTML, found by its Content-ID.
        if attachment.content_id:
            html_part = message.get_body(("html",))
            maintype, subtype = attachment.mime.split("/")
            html_part.add_related(attachment.data, maintype, subtype,
                                  cid=f"<{attachment.content_id}>", filename=attachment.name)
            return

        maintype, subtype = attachment.mime.split("/")
        message.add_attachment(attachment.data, maintype, subtype, filename=attachment.name)
