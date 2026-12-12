"""The tools of the parsing agent: plain dicts with icons and links, nothing parsed without
confirmed=True, errors as text."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.Domain.Evidence.Agents.parsing_agent_tools import ParsingAgentTools
from app.Support.config import settings
from tests.factories import MsgFactory
from tests.sample_pdf import sample_pdf
from tests.support import clean_settings, evidence_domain


class ParsingAgentToolsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp())
        context = clean_settings(self.folder)
        context.__enter__()
        self.addCleanup(context.__exit__, None, None, None)
        self.evidence = evidence_domain(self.folder / "bucket")
        self.evidence.storage.write("IAM/KC-1/EV-07.pdf", sample_pdf())
        self.evidence.storage.write("IAM/KC-1/broken.pdf", b"not a pdf")
        self.evidence.storage.write("IAM/KC-2/EV-01.pdf", sample_pdf())
        self.tools = ParsingAgentTools(self.evidence)

    def test_domains_cases_and_case_status(self) -> None:
        self.assertEqual(self.tools.list_domains(), {"domains": [
            {"domain": "IAM", "cases": 2, "files": 3, "summary": "0 ✅ parsed, 3 ⬜ not parsed"}]})
        self.assertEqual([c["case_id"] for c in self.tools.list_cases("IAM")["cases"]], ["KC-1", "KC-2"])
        status = self.tools.case_status("IAM", "KC-1")
        self.assertEqual(status["summary"], "0 ✅ parsed, 2 ⬜ not parsed")
        self.assertEqual([(f["icon"], f["file"]) for f in status["files"]],
                         [("⬜", "IAM/KC-1/EV-07.pdf"), ("⬜", "IAM/KC-1/broken.pdf")])
        self.assertIn("error", self.tools.list_cases("NONE"))
        self.assertIn("error", self.tools.case_status("IAM", "KC-404"))

    def test_parse_case_needs_confirmation(self) -> None:
        answer = self.tools.parse_case("IAM", "KC-1")
        self.assertEqual(answer["to_parse"], ["IAM/KC-1/EV-07.pdf", "IAM/KC-1/broken.pdf"])
        self.assertEqual(self.evidence.queries.results("KC-1"), [])            # nothing parsed yet

        answer = self.tools.parse_case("IAM", "KC-1", confirmed=True)
        self.assertEqual(answer["summary"], "1 ✅ parsed, 1 ❌ failed")
        ok, failed = answer["files"]
        self.assertEqual(ok["icon"], "✅")
        self.assertTrue(ok["json_link"].endswith("EV-07.structure/structure.json"))   # a path, locally
        self.assertEqual((failed["icon"], bool(failed["error"])), ("❌", True))
        self.assertEqual(answer["case_now"], "1 ✅ parsed, 1 ⬜ not parsed")

    def test_links_in_a_bucket_need_a_login(self) -> None:
        self.tools.parse_case("IAM", "KC-1", confirmed=True)
        with mock.patch.object(self.evidence.storage, "uri", lambda path: f"gs://kct/{path}"):
            status = self.tools.case_status("IAM", "KC-1")
        self.assertEqual(status["folder_link"], "https://console.cloud.google.com/storage/browser/kct/IAM/KC-1/")
        self.assertEqual(status["files"][0]["file_link"], "https://storage.cloud.google.com/kct/IAM/KC-1/EV-07.pdf")

    def test_case_status_and_map_show_what_is_inside(self) -> None:
        self.evidence.storage.write("IAM/KC-3/EV-21.msg", MsgFactory().make())
        self.tools.parse_case("IAM", "KC-3", confirmed=True)
        [email] = self.tools.case_status("IAM", "KC-3")["files"]
        self.assertEqual((email["icon"], email["kind"], email["title"]),
                         ("✅", "email", "RE: Evidence request KC-0472 (SAMPLE)"))
        self.assertEqual((email["files_inside"], email["not_readable_inside"]), (2, 0))
        tree = self.tools.case_map("IAM", "KC-3")["map"]
        self.assertIn("a1  CHG-881_SAMPLE.pdf", tree)
        self.assertIn("a2  Approval: remove access of jdoe (CHG-881).msg", tree)

    def test_download_by_file_name(self) -> None:
        self.tools.parse_case("IAM", "KC-1", confirmed=True)
        answer = self.tools.download("IAM", "KC-1", "EV-07.pdf")
        self.assertEqual(Path(answer["folder"]), (settings().downloads_dir / "IAM" / "KC-1").resolve())
        self.assertTrue(all(Path(p).is_file() for p in answer["copied"]))

    def test_errors_become_text(self) -> None:
        with self.assertLogs("app.Domain.Evidence.Agents.parsing_agent_tools", "ERROR"):
            answer = self.tools.download("IAM", "KC-1", "missing.pdf")
        self.assertTrue(answer["error"].startswith("EvidenceNotFound"))


@unittest.skipUnless(importlib.util.find_spec("google.adk"), "google-adk is not installed")
class ParsingAgentTest(unittest.TestCase):
    def test_the_agent_offers_the_six_tools(self) -> None:
        from google.adk.tools import FunctionTool

        from app.Domain.Evidence.Agents.parsing_agent import parsing_agent

        with clean_settings(Path(tempfile.mkdtemp())):
            agent = parsing_agent(evidence_domain(Path(tempfile.mkdtemp())), settings())
        declarations = {}
        for tool in agent.tools:
            declaration = FunctionTool(tool)._get_declaration()
            declarations[declaration.name] = declaration
        self.assertEqual(sorted(declarations), ["case_map", "case_status", "download", "list_cases", "list_domains",
                                               "parse_case"])
        schema = declarations["parse_case"].parameters_json_schema
        self.assertEqual(schema["required"], ["domain", "case_id"])              # self is not a parameter
        self.assertIn("confirmed", schema["properties"])


if __name__ == "__main__":
    unittest.main()
