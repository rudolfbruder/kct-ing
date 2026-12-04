"""The HTTP API, end to end with the fake AI: routes, controllers, error codes."""
from __future__ import annotations

import importlib.util
import unittest

if importlib.util.find_spec("fastapi") is None or importlib.util.find_spec("httpx") is None:
    raise unittest.SkipTest("fastapi and httpx are needed for the API tests")

from fastapi.testclient import TestClient  # noqa: E402

from bootstrap.app import boot  # noqa: E402
from factories import BenchCaseFactory  # noqa: E402
from factories.bench_case_factory import REFERENCE  # noqa: E402
from factories.structured_pdf_factory import StructuredPdfFactory  # noqa: E402
from tests.support import FakeAiTest, case_data  # noqa: E402


class ApiTest(FakeAiTest):
    def setUp(self) -> None:
        super().setUp()
        boot.cache_clear()
        self.addCleanup(boot.cache_clear)
        from main import app

        self.client = TestClient(app)

    def test_health(self) -> None:
        self.assertEqual(self.client.get("/api/v1/health").json(), {"status": "ok"})
        answer = self.client.post("/api/v1/ask", json={"question": "What is 5+2?"})
        self.assertEqual(answer.status_code, 200, answer.text)
        self.assertEqual(answer.json()["provider"], "fake")

    def test_cases_evidence_and_a_run(self) -> None:
        factory = BenchCaseFactory()
        imported = self.client.post("/api/v1/cases/import", json=factory.data()).json()
        self.assertEqual([o["action"] for o in imported], ["created"])
        self.assertEqual(self.client.post("/api/v1/cases", json=case_data(REFERENCE)).status_code, 409)
        self.assertEqual(self.client.get(f"/api/v1/cases/{REFERENCE}").json()["reference"], REFERENCE)
        self.assertEqual(self.client.get("/api/v1/cases/KC-404").status_code, 404)

        files = [("files", (name, data, "application/octet-stream")) for name, data in factory.evidence()]
        stored = self.client.post(f"/api/v1/cases/{REFERENCE}/evidence", files=files)
        self.assertEqual(stored.status_code, 200, stored.text)
        self.assertTrue(stored.json())

        run = self.client.post(f"/api/v1/cases/{REFERENCE}/runs", json={"label": "api"})
        self.assertEqual(run.status_code, 201, run.text)
        run_id = run.json()["metadata"]["run_id"]
        self.assertEqual([s["result"] for s in run.json()["result"]["steps"]], ["fail", "fail", "pass"])
        self.assertEqual(self.client.get(f"/api/v1/runs/{run_id}").json()["metadata"]["label"], "api")
        self.assertEqual([r["run_id"] for r in self.client.get("/api/v1/runs", params={"reference": REFERENCE}).json()],
                         [run_id])

    def test_parse_evidence(self) -> None:
        pdf = StructuredPdfFactory().make()
        response = self.client.post("/api/v1/evidence/parse", files={"file": ("EV-07.pdf", pdf, "application/pdf")})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["schema"], "kct.evidence-structure/1")
        self.assertIn("2_access_list", response.json()["sections"])
        other = self.client.post("/api/v1/evidence/parse", files={"file": ("list.xlsx", b"x", "application/octet-stream")})
        self.assertEqual(other.status_code, 415)


if __name__ == "__main__":
    unittest.main()
