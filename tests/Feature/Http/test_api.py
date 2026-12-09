"""The HTTP API end to end, on a temporary evidence folder with results in memory."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from bootstrap.app import boot
from tests.sample_pdf import sample_pdf
from tests.support import clean_settings


class ApiTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = Path(tempfile.mkdtemp())
        settings = clean_settings(folder)
        settings.__enter__()
        self.addCleanup(settings.__exit__, None, None, None)
        boot.cache_clear()
        self.addCleanup(boot.cache_clear)
        boot().evidence.storage.write("KC-0472/EV-07.pdf", sample_pdf())
        from main import app

        self.client = TestClient(app)

    def test_list_parse_and_read_results(self) -> None:
        self.assertEqual(self.client.get("/api/v1/health").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/api/v1/evidence/files", params={"prefix": "KC-0472/"}).json(),
                         ["KC-0472/EV-07.pdf"])
        parsed = self.client.post("/api/v1/evidence/parse", json={"case_id": "KC-0472", "path": "KC-0472/EV-07.pdf"})
        self.assertEqual(parsed.status_code, 200, parsed.text)
        self.assertEqual(parsed.json()["document"]["schema"], "kct.evidence-structure/2")
        results = self.client.get("/api/v1/evidence/results/KC-0472").json()
        self.assertEqual([r["file"] for r in results], ["KC-0472/EV-07.pdf"])

    def test_error_codes(self) -> None:
        missing = self.client.post("/api/v1/evidence/parse", json={"case_id": "KC-1", "path": "KC-1/x.pdf"})
        self.assertEqual(missing.status_code, 404)
        other = self.client.post("/api/v1/evidence/parse", json={"case_id": "KC-1", "path": "KC-1/x.xlsx"})
        self.assertEqual(other.status_code, 415)


if __name__ == "__main__":
    unittest.main()
