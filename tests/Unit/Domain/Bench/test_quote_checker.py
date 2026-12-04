"""QuoteChecker: every quote of the AI is looked up on its page."""
from __future__ import annotations
import importlib.util
import unittest
for _package in ("docx", "pypdf", "reportlab"):
    if importlib.util.find_spec(_package) is None:
        raise unittest.SkipTest(f"{_package} is not installed (needed for the fake evidence)")

from app.Domain.Ai.Data.attachments import Document  # noqa: E402
from app.Domain.Bench.Services.quote_checker import QuoteChecker, normalise  # noqa: E402
from tests.support import pdf  # noqa: E402


class QuoteCheckerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.log = Document(pdf(["SD-1 verified_by=AGT-1 status=Closed", "SD-2 status=Open"]),
                            "log.pdf (pages 49-50 of 120)")
        self.sheet = Document(b"| 14 | SD-3 | RESET_PASSWORD | AGT-0193 |\n", "users.xlsx.md", "text/plain")
        self.picture = Document(b"\x89PNG", "scan.png", "image/png")
        self.checker = QuoteChecker([self.log, self.sheet, self.picture])

    def test_pdf_pages_with_real_page_numbers(self) -> None:
        self.assertEqual(self.checker.check("log.pdf (pages 49-50 of 120)", 49, "SD-1  verified_by=AGT-1")[:2],
                         ("verified", 49))
        self.assertEqual(self.checker.check("log.pdf", 49, "SD-2 status=Open")[:2], ("wrong_page", 50))
        self.assertEqual(self.checker.check("log.pdf", None, "SD-2 status=Open")[:2], ("verified", 50))
        self.assertEqual(self.checker.check("log.pdf", 50, "SD-2 status=Closed")[0], "not_found")

    def test_text_images_and_unknown_documents(self) -> None:
        self.assertEqual(self.checker.check("users.xlsx.md", None, "SD-3 RESET_PASSWORD AGT-0193")[0], "verified")
        self.assertEqual(self.checker.check("scan.png", None, "a screenshot of the log")[0], "unverifiable")
        check, _, note = self.checker.check("other.pdf", 1, "anything")
        self.assertEqual(check, "not_found")
        self.assertIn("not one of the documents sent", note)

    def test_normalise(self) -> None:
        self.assertEqual(normalise("  A–B |\n “x”  "), 'a-b "x"')


if __name__ == "__main__":
    unittest.main()

