"""kct.evidence.parse_evidence: parse, save structure.json with its files, load it back."""
from __future__ import annotations
import importlib.util
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from factories.structured_pdf_factory import (StructuredPdfFactory)
from app.Domain.Evidence.Data.structured_document import StructuredDocumentData
from app.Domain.Evidence.Exceptions import UnsupportedEvidence
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Providers import evidence_service_provider
from app.Domain.Evidence.Data.uploaded_file import UploadedFile
HAS_WIDGETS = importlib.util.find_spec("ipywidgets") is not None

def parse(data: bytes, name: str):
    """The parser's result, with the document as the JSON dict."""
    result = PdfEvidenceInputParser().parse(data, name)
    return SimpleNamespace(document=result.document.to_json(), assets=result.assets)

def domain(root: Path):
    return evidence_service_provider.register(SimpleNamespace(docx_engine="auto", storage_root=root))

def blocks(document: dict, kind: str = None) -> list:
    found = [b for s in document["sections"].values() for b in s["blocks"]]
    return [b for b in found if kind is None or b["type"] == kind]


class ServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        self.evidence = domain(self.folder)
        self.pdf = StructuredPdfFactory().create(self.folder)

    def extract(self) -> Path:
        self.evidence.parse_evidence.execute(self.pdf)
        return self.evidence.parsed.json_path(self.pdf.name)

    def test_parse_evidence_writes_json_pictures_and_files(self) -> None:
        document = self.evidence.parse_evidence.execute(self.pdf)
        self.assertIsInstance(document, StructuredDocumentData)
        json_path = self.evidence.parsed.json_path(self.pdf.name)
        self.assertEqual(json_path, self.folder / "structure" / "EV-07_user_access_review_SAMPLE" / "structure.json")
        self.assertEqual(self.evidence.parsed.load(json_path), document)
        for image in document.blocks("image"):
            self.assertTrue((json_path.parent / image.file).is_file())
        for attachment in document.attachments:
            self.assertTrue((json_path.parent / attachment.file).is_file())
        self.assertEqual(self.evidence.parsed.list(), [json_path])

    def test_extract_again_leaves_nothing_old_behind(self) -> None:
        json_path = self.extract()
        stale = json_path.parent / "images" / "old.png"
        stale.write_bytes(b"old")
        first = json_path.read_bytes()
        self.extract()
        self.assertFalse(stale.exists())
        self.assertEqual(json_path.read_bytes(), first)

    def test_only_pdf_for_now(self) -> None:
        with self.assertRaises(UnsupportedEvidence):
            self.evidence.parse_evidence.execute(UploadedFile(name="list.xlsx", data=b"x"))



