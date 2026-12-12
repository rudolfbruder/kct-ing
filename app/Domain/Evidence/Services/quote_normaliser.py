"""QuoteNormaliser: makes a quote and the evidence text comparable.

A model copying a quote often changes small things: curly quotes become straight ones, a long
dash a short one, a line break a space. These are not real differences, so both sides are
normalised before comparing. Nothing else is forgiven (no fuzzy matching): a changed word or
number is a different quote.
"""
from __future__ import annotations

import re
import unicodedata

QUOTE_MARKS = str.maketrans({"‘": "'", "’": "'", "‚": "'", "‛": "'", "“": '"', "”": '"', "„": '"', "«": '"',
                             "»": '"'})
DASHES = str.maketrans({"‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-", "−": "-"})


class QuoteNormaliser:
    def normalise(self, text: str) -> str:
        text = unicodedata.normalize("NFKC", text)        # no-break spaces, ligatures and similar become plain
        text = text.translate(QUOTE_MARKS).translate(DASHES)
        text = re.sub(r"\s*\|\s*", " | ", text)            # cell separators with or without spaces
        return " ".join(text.split())                      # every run of white space, line breaks included

    def contains(self, text: str, quote: str) -> bool:
        wanted = self.normalise(quote)
        return bool(wanted) and wanted in self.normalise(text)
