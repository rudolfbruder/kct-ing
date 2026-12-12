"""The content of a fake evidence email, shared by EmlFactory and MsgFactory.

Both factories write the same email, one as .eml (internet format) and one as .msg (Outlook),
so the tests can check that both readers give the same result.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from tests.factories.images import png
from tests.sample_pdf import plain_pdf

Person = Tuple[str, str]                      # (name, address)

ANNA = ("Anna Bak", "anna.bak@example.com")
MARK = ("Mark Kral", "mark.kral@example.com")
AUDITOR = ("Auditor", "auditor@example.com")
OPS = ("IAM Operations", "iam.ops@example.com")


@dataclass
class Attachment:
    """One attached file, or an attached email when `message` is set."""

    name: str = ""
    mime: str = "application/octet-stream"
    data: bytes = b""
    content_id: Optional[str] = None          # set for a picture shown inside the HTML body
    message: Optional["FakeEmail"] = None     # set for an email attached as an email


@dataclass
class FakeEmail:
    subject: str
    sender: Person
    to: List[Person]
    cc: List[Person]
    sent_at: datetime
    text: str                                  # the plain-text body
    html: Optional[str] = None                 # the HTML body, when the email has one
    attachments: List[Attachment] = field(default_factory=list)


def approval_email() -> FakeEmail:
    """A short plain-text approval, attached to the main email."""
    return FakeEmail(
        subject="Approval: remove access of jdoe (CHG-881)",
        sender=MARK, to=[OPS], cc=[],
        sent_at=datetime(2026, 3, 30, 9, 12, tzinfo=timezone.utc),
        text="Hi,\n\nApproved. Please remove the SAP access of jdoe.\n\nMark Kral\nHead of IAM",
    )


def evidence_email(attachments: bool = True) -> FakeEmail:
    """The main fake evidence email: HTML body with a heading, a list, a table and an inline
    screenshot; a PDF and an approval email attached."""
    html = (
        "<html><body>"
        "<p>Hi,</p>"
        "<p>As requested for control <b>KC-0472</b>, the access of <b>jdoe</b> was removed.</p>"
        "<h2>Changes</h2>"
        "<ul><li>jdoe: access removed</li><li>cnaa: role reduced to Operator</li></ul>"
        "<table border='1'>"
        "<tr><th>User</th><th>Status</th><th>Changed on</th></tr>"
        "<tr><td>jdoe</td><td>Disabled</td><td>31.03.2026</td></tr>"
        "<tr><td>cnaa</td><td>Operator</td><td>31.03.2026</td></tr>"
        "</table>"
        "<p>Screenshot of the user administration:</p>"
        "<p><img src='cid:image001.png@SAMPLE'></p>"
        "<p>Ticket: <a href='https://servicedesk.example.com/ticket/CHG-881'>CHG-881</a></p>"
        "<p>Kind regards,<br>Anna Bak</p>"
        "</body></html>"
    )
    text = (
        "Hi,\n\nAs requested for control KC-0472, the access of jdoe was removed.\n\n"
        "Changes\n- jdoe: access removed\n- cnaa: role reduced to Operator\n\n"
        "Ticket: CHG-881 <https://servicedesk.example.com/ticket/CHG-881>\n\nKind regards,\nAnna Bak\n"
    )
    email = FakeEmail(
        subject="RE: Evidence request KC-0472 (SAMPLE)",
        sender=ANNA, to=[AUDITOR], cc=[OPS],
        sent_at=datetime(2026, 3, 31, 14, 5, tzinfo=timezone.utc),
        text=text, html=html,
        attachments=[Attachment("image001.png", "image/png", png(text="User JDOE locked"),
                                content_id="image001.png@SAMPLE")],
    )
    if attachments:
        email.attachments += [
            Attachment("CHG-881_SAMPLE.pdf", "application/pdf",
                       plain_pdf(["Change CHG-881: remove SAP access of jdoe. Closed 31.03.2026."],
                                 title="Change CHG-881")),
            Attachment(message=approval_email()),
        ]
    return email
