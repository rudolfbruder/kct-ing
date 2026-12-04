"""The apps carry the brand: logo when the file is there, wordmark otherwise."""
from __future__ import annotations

import dataclasses
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.Support.branding import brand
from app.Support.config import settings


def placeholder_logo() -> Path:
    from PIL import Image

    path = Path(tempfile.mkdtemp(prefix="kct-brand-")) / "logo.png"
    Image.new("RGBA", (300, 90), (255, 98, 0, 255)).save(path)
    return path


class BrandingTest(unittest.TestCase):
    def with_logo(self, logo: Path):
        config = dataclasses.replace(settings(), brand_logo=logo)
        return mock.patch("app.Support.branding.settings", return_value=config)

    def test_brand_colours_and_missing_logo(self) -> None:
        with self.with_logo(Path("/nowhere/logo.png")):
            b = brand()
        self.assertEqual((b.orange, b.navy), ("#FF6200", "#000066"))
        self.assertIsNone(b.logo)

    @unittest.skipUnless(importlib.util.find_spec("IPython"), "IPython is not installed (it comes with Jupyter)")
    def test_dashboard_banner_shows_logo_or_wordmark(self) -> None:
        from app.Presentation import notebook as show

        with self.with_logo(Path("/nowhere/logo.png")):
            self.assertIn(">ING</span>", show.banner("Title").data)
        with self.with_logo(placeholder_logo()):
            self.assertIn("data:image/png;base64,", show.banner("Title").data)


if __name__ == "__main__":
    unittest.main()
