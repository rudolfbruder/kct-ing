"""Buckets: a Word document's PDF plus every file embedded in it (also nested)."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from app.Domain.Evidence.Services.bucket import BucketConverter
from app.Domain.Evidence.Services.docx_attachments import embedded_files, make_ole10native, parse_ole10native
from app.Domain.Evidence.Services.docx_converter import DocxConverter

HAS_FACTORY = all(importlib.util.find_spec(m) for m in ("docx", "openpyxl", "PIL", "extract_msg", "reportlab"))


class Ole10NativeTest(unittest.TestCase):
    def test_round_trip(self) -> None:
        self.assertEqual(parse_ole10native(make_ole10native("Signed review.pdf", b"%PDF-1.4 x")),
                         ("Signed review.pdf", b"%PDF-1.4 x"))

    def test_broken(self) -> None:
        self.assertIsNone(parse_ole10native(b"\x00\x01"))

    def test_name_without_suffix_gets_one_from_the_content(self) -> None:
        self.assertEqual(parse_ole10native(make_ole10native("Signed review", b"%PDF-1.4 x"))[0], "Signed review.pdf")


@unittest.skipUnless(HAS_FACTORY, "the fake document needs python-docx, openpyxl, Pillow, extract-msg, reportlab")
class UnknownObjectTest(unittest.TestCase):
    """An embedded object that is not a file (an equation) is listed as skipped: no .bin is saved."""

    def test_skipped_not_saved(self) -> None:
        import struct
        from io import BytesIO
        from extract_msg.ole_writer import OleWriter
        from factories.docx_attachments_factory import OLE, word_with

        user_type = b"Microsoft Equation 3.0\0"
        compobj = b"\x01\x00\xfe\xff" + bytes(24) + struct.pack("<I", len(user_type)) + user_type
        writer = OleWriter()
        writer.addEntry(["\x01CompObj"], data=compobj)
        writer.addEntry(["Equation Native"], data=b"\x1c\x00" + bytes(40))
        buffer = BytesIO()
        writer.write(buffer)
        document = word_with("Formula", ["See the formula:"], [("formula", "oleObject1.bin", OLE, buffer.getvalue(), "ole")])
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "f.docx"
            source.write_bytes(document)
            item = BucketConverter(DocxConverter("builtin")).convert(source, Path(folder) / "out")
            self.assertEqual([(c.name, c.status) for c in item.children], [("Microsoft Equation 3.0", "skipped")])
            self.assertEqual(list(item.folder.rglob("*.bin")), [])
            self.assertFalse((item.folder / "attachments").exists())
            manifest = json.loads((item.folder / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["attachments"][0]["status"], "skipped")


@unittest.skipUnless(HAS_FACTORY, "the fake document needs python-docx, openpyxl, Pillow, extract-msg, reportlab")
class BucketTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from factories.docx_attachments_factory import DocxAttachmentsFactory
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.source = DocxAttachmentsFactory().create(cls.root / "in")
        cls.item = BucketConverter(DocxConverter("builtin"), use_libreoffice=False).convert(cls.source, cls.root / "out")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_embedded_files_in_document_order(self) -> None:
        files = embedded_files(self.source)
        self.assertEqual([f.name for f in files], ["Microsoft_Excel_Worksheet.xlsx", "Signed review Q1.pdf",
                                                   "Approval access review.msg", "Microsoft_Word_Document.docx"])
        self.assertEqual([f.kind for f in files], ["package", "ole-native", "ole-native", "package"])
        self.assertTrue(files[1].data.startswith(b"%PDF"))
        self.assertTrue(files[2].data.startswith(b"\xd0\xcf\x11\xe0"))

    def test_bucket_holds_only_pdfs_and_pictures(self) -> None:
        folder = self.item.folder
        self.assertEqual(folder.name, self.source.stem)
        self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted([
            f"{self.source.stem}.pdf", "01_Microsoft_Excel_Worksheet.pdf", "02_Signed review Q1.pdf",
            "03_Approval access review.pdf", "03.01_EV-01_password_reset_tickets_SAMPLE.pdf",
            "03.02_EV-03_ADX_audit_log_extract_SAMPLE.pdf", "03.03_Approval_ emergency password reset SD-105112.pdf",
            "03.04_image001.png", "04_Microsoft_Word_Document.pdf", "04.01_checklist.pdf", "manifest.json"]))
        for path in folder.iterdir():
            if path.suffix == ".pdf":
                self.assertTrue(path.read_bytes().startswith(b"%PDF"), path.name)
        self.assertEqual([c.status for c in self.item.children], ["converted", "pdf", "converted", "converted"])
        self.assertEqual(self.item.children[2].children[3].status, "image")

    def test_email_and_excel_text(self) -> None:
        from pypdf import PdfReader
        email = "\n".join(p.extract_text() for p in PdfReader(str(self.item.children[2].output)).pages)
        self.assertIn("From:", email)
        self.assertIn("Approval_ emergency password reset SD-105112.msg", email)   # listed as attachment
        excel = PdfReader(str(self.item.children[0].output)).pages[0].extract_text()
        self.assertIn("Sheet: Reset events", excel)
        self.assertIn("EVT-90000", excel)

    def test_manifest(self) -> None:
        manifest = json.loads((self.item.folder / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "converted")
        self.assertEqual(manifest["inside"][1]["file"], "02_Signed review Q1.pdf")
        self.assertEqual(manifest["inside"][3]["inside"][0]["label"], "04.01")


class FormatsTest(unittest.TestCase):
    def test_what_becomes_what(self) -> None:
        converter = BucketConverter(DocxConverter("builtin"), use_libreoffice=False)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            csv_item = converter.convert_bytes("users.csv", b"user;role\nanna;admin\n", root)
            self.assertEqual((csv_item.status, csv_item.output.name), ("converted", "users.pdf"))
            png = converter.convert_bytes("shot.png", b"\x89PNG\r\n\x1a\n...", root)
            self.assertEqual((png.status, png.output.name), ("image", "shot.png"))
            old = converter.convert_bytes("old.doc", b"x", root)
            self.assertEqual(old.status, "skipped")
            self.assertIn("LibreOffice", old.error)
            self.assertEqual(sorted(p.name for p in (root / "old").iterdir()), ["manifest.json"])
            self.assertFalse(converter.supported("old.xls"))
            self.assertTrue(converter.supported("mail.msg"))
            self.assertFalse(converter.supported("tool.exe"))


@unittest.skipUnless(HAS_FACTORY, "the fake document needs python-docx, openpyxl, Pillow, extract-msg, reportlab")
class UnknownObjectTest(unittest.TestCase):
    """An embedded object that is not a file (an equation) is listed as skipped: no .bin is saved."""

    def test_skipped_not_saved(self) -> None:
        import struct
        from io import BytesIO
        from extract_msg.ole_writer import OleWriter
        from factories.docx_attachments_factory import OLE, word_with

        user_type = b"Microsoft Equation 3.0\0"
        compobj = b"\x01\x00\xfe\xff" + bytes(24) + struct.pack("<I", len(user_type)) + user_type
        writer = OleWriter()
        writer.addEntry(["\x01CompObj"], data=compobj)
        writer.addEntry(["Equation Native"], data=b"\x1c\x00" + bytes(40))
        buffer = BytesIO()
        writer.write(buffer)
        document = word_with("Formula", ["See the formula:"], [("formula", "oleObject1.bin", OLE, buffer.getvalue(), "ole")])
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "f.docx"
            source.write_bytes(document)
            item = BucketConverter(DocxConverter("builtin")).convert(source, Path(folder) / "out")
            self.assertEqual([(c.name, c.status) for c in item.children], [("Microsoft Equation 3.0", "skipped")])
            self.assertEqual(sorted(p.name for p in item.folder.iterdir()), ["f.pdf", "manifest.json"])
            manifest = json.loads((item.folder / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["inside"][0]["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
