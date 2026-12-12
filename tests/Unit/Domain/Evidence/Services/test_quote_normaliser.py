"""QuoteNormaliser: small copy differences are forgiven, changed words are not."""
from __future__ import annotations

import unittest

from app.Domain.Evidence.Services.quote_normaliser import QuoteNormaliser


class QuoteNormaliserTest(unittest.TestCase):
    def setUp(self) -> None:
        self.normaliser = QuoteNormaliser()

    def test_white_space_quote_marks_dashes_and_separators(self) -> None:
        text = "Exception “EXC-2026-031”\napproved by CISO – until 31.12.2026"
        self.assertTrue(self.normaliser.contains(text, 'Exception "EXC-2026-031" approved by CISO - until'))
        self.assertTrue(self.normaliser.contains("jdoe | Admin | Disabled", "jdoe|Admin|Disabled"))

    def test_changed_words_and_empty_quotes_are_not_found(self) -> None:
        self.assertFalse(self.normaliser.contains("jdoe | Admin | Disabled", "jdoe | Viewer"))
        self.assertFalse(self.normaliser.contains("Approved", "approved"))         # case is kept
        self.assertFalse(self.normaliser.contains("Approved", "   "))


if __name__ == "__main__":
    unittest.main()
