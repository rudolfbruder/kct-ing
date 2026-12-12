"""EmailEvidenceInputParser on fake emails (tests/factories): .msg and .eml give the same JSON."""
from __future__ import annotations

import hashlib
import unittest
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Domain.Evidence.Parsers.Email.email_evidence_input_parser import EmailEvidenceInputParser
from tests.factories import EmlFactory, FakeEmail, MsgFactory
from tests.factories.fake_email import ANNA, AUDITOR


def parse(data: bytes, name: str):
    return EmailEvidenceInputParser().parse(data, name)


class EmailEvidenceInputParserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.msg = parse(MsgFactory().make(), "EV-21.msg")
        cls.eml = parse(EmlFactory().make(), "EV-20.eml")

    def test_header_fields(self) -> None:
        for parsed in (self.msg, self.eml):
            email = parsed.document.email
            self.assertEqual((email.sender.name, email.sender.address), ANNA)
            self.assertEqual([(p.name, p.address) for p in email.to], [AUDITOR])
            self.assertEqual([p.name for p in email.cc], ["IAM Operations"])
            self.assertEqual(email.sent_at, "2026-03-31T14:05:00Z")
            self.assertEqual(email.message_id, "<202603311405.sample@example.com>")
            self.assertEqual(parsed.document.title, "RE: Evidence request KC-0472 (SAMPLE)")
            self.assertEqual(parsed.document.kind, EvidenceKind.EMAIL)

    def test_time_is_stored_in_utc(self) -> None:
        # Sent at 16:50 summer time in Bratislava is 14:50 UTC.
        cest = timezone(timedelta(hours=2))
        email = FakeEmail(subject="Approval", sender=ANNA, to=[AUDITOR], cc=[],
                          sent_at=datetime(2026, 3, 31, 16, 50, tzinfo=cest), text="Approved.")
        for data, name in ((MsgFactory().make(email), "a.msg"), (EmlFactory().make(email), "a.eml")):
            self.assertEqual(parse(data, name).document.email.sent_at, "2026-03-31T14:50:00Z")

    def test_html_body_as_blocks(self) -> None:
        for parsed in (self.msg, self.eml):
            blocks = parsed.document.blocks()
            self.assertEqual([b.type for b in blocks],
                             ["paragraph", "paragraph", "heading", "list_item", "list_item", "table", "paragraph",
                              "image", "paragraph", "paragraph"])
            table = parsed.document.block("body.b6")
            self.assertEqual([r.cells for r in table.rows][1], ["jdoe", "Disabled", "31.03.2026"])
            self.assertEqual(table.rows[1].id, "body.b6.r1")

    def test_screenshot_in_the_body_is_an_image_block_not_an_attachment(self) -> None:
        image = self.msg.document.block("body.b8")
        self.assertEqual(image.file, "images/body_1.png")
        self.assertEqual(image.sha256, hashlib.sha256(self.msg.assets[image.file]).hexdigest())
        self.assertEqual((image.width, image.height), (320, 120))
        self.assertNotIn("image001.png", [f.name for f in self.msg.found])

    def test_html_body_is_saved(self) -> None:
        self.assertIn(b"<table", self.msg.assets["body.html"])

    def test_attachments_are_found_with_their_place(self) -> None:
        for parsed in (self.msg, self.eml):
            names = [f.name for f in parsed.found]
            self.assertEqual(names[0], "CHG-881_SAMPLE.pdf")
            self.assertTrue(names[1].startswith("Approval: remove access of jdoe"))
            self.assertEqual([f.location.index for f in parsed.found], [1, 2])
            self.assertTrue(all(f.location.kind == AttachmentLocationKind.EMAIL_ATTACHMENT for f in parsed.found))

    def test_plain_text_only(self) -> None:
        email = FakeEmail(subject="Note", sender=ANNA, to=[AUDITOR], cc=[], sent_at=datetime.now(timezone.utc),
                          text="Hi,\n\nThe review is done.\nNo findings.\n\n- jdoe removed\n- cnaa reduced\n")
        blocks = parse(EmlFactory().make(email), "note.eml").document.blocks()
        self.assertEqual([(b.type, b.text) for b in blocks],
                         [("paragraph", "Hi,"), ("paragraph", "The review is done.\nNo findings."),
                          ("list_item", "jdoe removed"), ("list_item", "cnaa reduced")])

    def test_encrypted_email_gives_its_header_and_a_warning(self) -> None:
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = "Anna Bak <anna.bak@example.com>", "a@example.com", "Secret"
        message.set_content(b"encrypted bytes", maintype="application", subtype="pkcs7-mime", filename="smime.p7m")
        document = parse(bytes(message), "secret.eml").document
        self.assertEqual((document.email.subject, document.blocks()), ("Secret", []))
        self.assertEqual(document.warnings, ["the body is encrypted (S/MIME): only the header can be read"])

    def test_a_broken_msg(self) -> None:
        with self.assertRaises(InvalidEvidenceError):
            parse(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 broken", "broken.msg")


if __name__ == "__main__":
    unittest.main()
