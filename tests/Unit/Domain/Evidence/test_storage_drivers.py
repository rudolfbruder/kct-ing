"""The bucket and BigQuery drivers, with fake Google clients (no cloud needed)."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Exceptions import EvidenceNotFound, StorageConfigurationError
from app.Domain.Evidence.Parsers.Pdf.pdf_evidence_input_parser import PdfEvidenceInputParser
from app.Domain.Evidence.Services.bigquery_parse_result_repository import BigQueryParseResultRepository
from app.Domain.Evidence.Services.gcs_evidence_storage import GcsEvidenceStorage
from app.Domain.Evidence.Services.local_evidence_storage import LocalEvidenceStorage
from app.Domain.Evidence.Services.document_summariser import DocumentSummariser
from tests.sample_pdf import plain_pdf


def result(case_id: str = "KC-1") -> ParseResultData:
    document = PdfEvidenceInputParser().parse(plain_pdf(["Hello."]), "a.pdf").document
    return ParseResultData(case_id=case_id, file="KC-1/a.pdf", file_uri="gs://b/KC-1/a.pdf",
                           output_uri="gs://b/KC-1/a.structure/structure.json", sha256=document.sha256,
                           parsed_at="2026-12-09T10:00:00+00:00", document=document,
                           summary=DocumentSummariser().summarise(document, "KC-1/a.pdf"))


class GcsEvidenceStorageTest(unittest.TestCase):
    def test_list_read_write_delete(self) -> None:
        client = mock.MagicMock()
        blobs = [mock.MagicMock(), mock.MagicMock()]
        blobs[0].name, blobs[1].name = "KC-1/b.pdf", "KC-1/a.pdf"
        client.list_blobs.return_value = blobs
        storage = GcsEvidenceStorage("evidence", client=client)

        self.assertEqual(storage.list("KC-1/"), ["KC-1/a.pdf", "KC-1/b.pdf"])
        client.list_blobs.assert_called_with("evidence", prefix="KC-1/")
        client.bucket.return_value.blob.return_value.download_as_bytes.return_value = b"%PDF"
        self.assertEqual(storage.read("KC-1/a.pdf"), b"%PDF")
        storage.write("KC-1/a.structure/structure.json", b"{}")
        client.bucket.return_value.blob.return_value.upload_from_string.assert_called_with(
            b"{}", content_type="application/json")
        storage.delete_folder("KC-1/")
        blobs[0].delete.assert_called_once()
        self.assertEqual(storage.uri("KC-1/a.pdf"), "gs://evidence/KC-1/a.pdf")

    def test_missing_file_and_missing_bucket(self) -> None:
        from google.api_core.exceptions import NotFound

        client = mock.MagicMock()
        client.bucket.return_value.blob.return_value.download_as_bytes.side_effect = NotFound("no")
        with self.assertRaises(EvidenceNotFound):
            GcsEvidenceStorage("evidence", client=client).read("x.pdf")
        with self.assertRaises(StorageConfigurationError):
            GcsEvidenceStorage("")


class LocalEvidenceStorageTest(unittest.TestCase):
    def test_paths_stay_inside_the_folder(self) -> None:
        storage = LocalEvidenceStorage(Path(tempfile.mkdtemp()))
        with self.assertRaises(EvidenceNotFound):
            storage.read("../secret.txt")


class BigQueryParseResultRepositoryTest(unittest.TestCase):
    def test_inserts_one_row(self) -> None:
        client = mock.MagicMock()
        client.insert_rows_json.return_value = []
        BigQueryParseResultRepository("project.kct", "evidences", client=client).save(result())
        client.create_table.assert_not_called()                     # tables come from the migrations
        table_id, [row] = client.insert_rows_json.call_args.args
        self.assertEqual((table_id, row["case_id"], row["file"]), ("project.kct.evidences", "KC-1", "KC-1/a.pdf"))
        self.assertEqual(json.loads(row["document"])["file"], "a.pdf")
        # The summary is columns of the row, not a nested object.
        self.assertEqual((row["kind"], row["file_name"], row["has_attachments"], row["schema"]),
                         ("pdf", "a.pdf", False, "kct.evidence-structure/3"))
        self.assertNotIn("summary", row)

    def test_reads_the_rows_of_a_case(self) -> None:
        saved = result()
        row = saved.model_dump(mode="json", by_alias=True, exclude={"summary"})
        row.update(parsed_at=datetime(2026, 12, 9, 10, tzinfo=timezone.utc), document=json.dumps(row["document"]))
        row.update(saved.summary.model_dump(mode="json", by_alias=True))
        client = mock.MagicMock()
        client.query.return_value.result.return_value = [row]
        repository = BigQueryParseResultRepository("project.kct", "evidences", client=client)
        self.assertEqual(repository.for_case("KC-1"), [saved])
        self.assertIn("@case_id", client.query.call_args.args[0])
        # Only documents of version 3 and workbooks are read; rows of version 2 are not.
        self.assertIn("`schema` IN UNNEST(@schemas)", client.query.call_args.args[0])
        parameters = client.query.call_args.kwargs["job_config"].query_parameters
        self.assertEqual(next(p.values for p in parameters if p.name == "schemas"),
                         ["kct.evidence-structure/3", "kct.spreadsheet-structure/1"])

    def test_reads_the_newest_parse_of_every_file_without_the_json(self) -> None:
        row = {"case_id": "KC-1", "file": "KC-1/a.pdf", "output_uri": "gs://b/KC-1/a.structure/structure.json",
               "parsed_at": datetime(2026, 12, 9, 10, tzinfo=timezone.utc)}
        client = mock.MagicMock()
        client.query.return_value.result.return_value = [row]
        [parsed] = BigQueryParseResultRepository("project.kct", "evidences", client=client).parsed_files()
        self.assertEqual((parsed.file, parsed.parsed_at), ("KC-1/a.pdf", "2026-12-09T10:00:00+00:00"))
        sql = client.query.call_args.args[0]
        self.assertNotIn("document", sql)                           # the big column is never read
        self.assertIn("PARTITION BY file", sql)

    def test_refused_row_and_missing_dataset(self) -> None:
        client = mock.MagicMock()
        client.insert_rows_json.return_value = [{"errors": ["bad"]}]
        with self.assertRaises(StorageConfigurationError):
            BigQueryParseResultRepository("project.kct", "t", client=client).save(result())
        with self.assertRaises(StorageConfigurationError):
            BigQueryParseResultRepository("", "t")


if __name__ == "__main__":
    unittest.main()
