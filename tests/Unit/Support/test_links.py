"""Browser links to bucket files: login links only, nothing for a local folder."""
from __future__ import annotations

import unittest

from app.Support.links import browser_link, folder_link


class LinksTest(unittest.TestCase):
    def test_bucket_file_and_folder(self) -> None:
        self.assertEqual(browser_link("gs://kct/KC-1/EV 07.pdf"), "https://storage.cloud.google.com/kct/KC-1/EV%2007.pdf")
        self.assertEqual(folder_link("gs://kct/KC-1/EV.structure/"),
                         "https://console.cloud.google.com/storage/browser/kct/KC-1/EV.structure/")

    def test_local_folder_has_no_link(self) -> None:
        self.assertEqual(browser_link("/tmp/KC-1/EV.pdf"), "")
        self.assertEqual(folder_link("/tmp/KC-1/"), "")


if __name__ == "__main__":
    unittest.main()
