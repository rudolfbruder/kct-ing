"""HtmlToBlocks: an HTML email body as blocks."""
from __future__ import annotations

import unittest

from app.Domain.Evidence.Data.structured_document import ImageBlockData
from app.Domain.Evidence.Services.html_to_blocks import HtmlToBlocks


def read(html: str, pictures=None):
    return HtmlToBlocks().read(html, pictures or {})


class HtmlToBlocksTest(unittest.TestCase):
    def test_outlook_style_paragraphs_and_line_breaks(self) -> None:
        blocks, _ = read("<html><head><style>p {color: red}</style></head><body>"
                         "<div><p class=MsoNormal>Kind\n regards,<br>Anna</p><p>&nbsp;</p></div></body></html>")
        self.assertEqual([(b.type, b.text) for b in blocks], [("paragraph", "Kind regards,\nAnna")])

    def test_nested_lists_have_levels(self) -> None:
        blocks, _ = read("<ul><li>one<ul><li>one a</li></ul></li><li>two</li></ul>")
        self.assertEqual([(b.text, b.level) for b in blocks], [("one", 1), ("one a", 2), ("two", 1)])

    def test_table_with_a_table_inside_a_cell(self) -> None:
        blocks, _ = read("<table><tr><th>User</th><th>Note</th></tr>"
                         "<tr><td>jdoe</td><td><table><tr><td>inner</td></tr></table></td></tr></table>")
        self.assertEqual([r.cells for r in blocks[0].rows], [["User", "Note"], ["jdoe", "inner"]])

    def test_pictures_by_content_id_only(self) -> None:
        picture = ImageBlockData(id="", file="images/body_1.png", sha256="abc")
        blocks, _ = read("<p>Before</p><img src='cid:IMAGE001.png@X' alt='User list'>"
                         "<img src='https://tracker.example.com/pixel.gif'>", {"image001.png@x": picture})
        self.assertEqual([b.type for b in blocks], ["paragraph", "image"])
        self.assertEqual((blocks[1].file, blocks[1].alt_text), ("images/body_1.png", "User list"))

    def test_links_but_not_mail_or_anchor_links(self) -> None:
        _, links = read("<p><a href='https://x.example.com/CHG-881'>CHG-881</a> <a href='mailto:a@b.c'>mail</a></p>")
        self.assertEqual([(l.uri, l.text) for l in links], [("https://x.example.com/CHG-881", "CHG-881")])


if __name__ == "__main__":
    unittest.main()
