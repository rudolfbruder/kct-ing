"""The settings screen's service: change KCT_* settings while running, optionally save to .env."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from app.Support.config import settings
from app.Domain.Evidence.Services.docx_converter import DocxConverter
from app.Domain.Evidence.Services.evidence_service import EvidenceService
from app.Support.settings_service import FIELDS, SettingsService, docx_engines, gemini_models, self_env_file


class SettingsServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="kct-settings-"))
        env = {k: v for k, v in os.environ.items() if not k.startswith("KCT_")}
        # NO_GCE_CHECK: google.auth does not wait for a Workbench metadata server that is not there.
        env.update(NO_GCE_CHECK="True", KCT_ENV_FILE="", KCT_AI_PROVIDER="fake", KCT_STORAGE_ROOT=str(self.tmp))
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        settings.cache_clear()
        self.addCleanup(settings.cache_clear)
        self.service = SettingsService()

    def test_values_have_every_field(self) -> None:
        values = self.service.values()
        self.assertEqual(set(values), {f.key for f in FIELDS})
        self.assertEqual(values["KCT_AI_PROVIDER"], "fake")
        self.assertEqual(values["KCT_DOCX_ENGINE"], docx_engines()[0])     # "auto" shown as what it picks

    def test_apply_changes_settings_and_the_built_objects(self) -> None:
        docx = DocxConverter()
        evidences = EvidenceService(self.tmp / "e", docx)
        kct = SimpleNamespace(docx_converter=docx, evidences=evidences,
                              bench_cases=SimpleNamespace(evidences=EvidenceService(self.tmp / "b", docx)))
        changed = self.service.apply({"KCT_AI_PROVIDER": "gemini", "KCT_AI_MODEL": "gemini-2.5-flash",
                                      "KCT_DOCX_ENGINE": "builtin", "KCT_PDF_MAX_PAGES": "20"}, kct)
        self.assertEqual(set(changed), {"KCT_AI_PROVIDER", "KCT_AI_MODEL", "KCT_DOCX_ENGINE", "KCT_PDF_MAX_PAGES"})
        config = settings()
        self.assertEqual((config.ai_provider, config.ai_model, config.pdf_max_pages), ("gemini", "gemini-2.5-flash", 20))
        self.assertEqual(docx.engine, "builtin")
        self.assertEqual((evidences.splitter.max_pages, kct.bench_cases.evidences.splitter.max_pages), (20, 20))
        self.service.apply({"KCT_AI_MODEL": ""})
        self.assertEqual(settings().ai_model, "gemini-2.5-pro")             # empty = the provider's default

    def test_bad_values_change_nothing(self) -> None:
        for values, message in [({"KCT_PDF_MAX_PAGES": "many"}, "whole number"),
                                ({"KCT_PDF_MAX_MB": "big"}, "a number"),
                                ({"KCT_DOCX_ENGINE": "word"}, "not installed"),
                                ({"KCT_AI_PROVIDER": "anthropic"}, "one of"),
                                ({"KCT_TEMPERATURE": "0.5"}, "cannot be changed"),
                                ({"KCT_DB_DRIVER": "sqlite"}, "cannot be changed"),
                                ({"ANTHROPIC_API_KEY": "x"}, "cannot be changed")]:
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, message):
                self.service.apply(values)
        self.assertEqual(settings().ai_provider, "fake")
        with self.assertRaisesRegex(ValueError, "split|max_pages"):   # accepted alone, refused by the splitter rules
            self.service.apply({"KCT_PDF_MAX_PAGES": "0"}, SimpleNamespace(docx_converter=DocxConverter()))
        self.assertEqual(settings().pdf_max_pages, 50)                    # put back

    def test_engines_offered_are_installed(self) -> None:
        with mock.patch("app.Domain.Evidence.Services.libreoffice.binary", return_value=None):
            self.assertNotIn("libreoffice", docx_engines())
            self.assertEqual(docx_engines()[-1], "builtin")             # always works

    def test_gemini_models_of_the_region(self) -> None:
        listed = [SimpleNamespace(name="publishers/google/models/gemini-2.5-flash", supported_actions=None),
                  SimpleNamespace(name="publishers/google/models/gemini-2.5-pro", supported_actions=["generateContent"]),
                  SimpleNamespace(name="publishers/google/models/imagen-4", supported_actions=None),
                  SimpleNamespace(name="publishers/google/models/gemini-embedding", supported_actions=["embedContent"])]
        client = mock.Mock()
        client.models.list.return_value = listed
        with mock.patch("google.genai.Client", return_value=client) as made:
            names, note = gemini_models("demo-project", "europe-west4", refresh=True)
        made.assert_called_once_with(vertexai=True, project="demo-project", location="europe-west4")
        self.assertEqual(names, ["gemini-2.5-pro", "gemini-2.5-flash"])
        self.assertIn("europe-west4", note)
        with mock.patch("google.genai.Client", side_effect=RuntimeError("no login")):
            names, note = gemini_models("demo-project", "us-central1", refresh=True)
        self.assertEqual(names, ["gemini-2.5-pro", "gemini-2.5-flash"])   # the built-in list
        self.assertIn("no login", note)
        self.assertIn("set the Google Cloud project", gemini_models("", "europe-west4")[1])

    def test_project_from_the_google_login(self) -> None:
        from app.Support.config import detected_gcp_project

        detected_gcp_project.cache_clear()
        self.addCleanup(detected_gcp_project.cache_clear)
        with mock.patch("google.auth.default", return_value=(object(), "login-project")):
            self.assertEqual(self.service.values()["KCT_PROJECT_ID"], "login-project")
        detected_gcp_project.cache_clear()
        with mock.patch("google.auth.default", side_effect=RuntimeError("no login")):
            self.assertEqual(self.service.values()["KCT_PROJECT_ID"], "")

    def test_save_env_keeps_other_lines(self) -> None:
        env = self.tmp / ".env"
        env.write_text("# my settings\nKCT_AI_PROVIDER=fake\nKCT_PROJECT_ID=my-project\nexport KCT_LOCATION=us-central1\n")
        SettingsService(env).save_env({"KCT_AI_PROVIDER": "gemini", "KCT_LOCATION": "europe-west4", "KCT_PDF_MAX_PAGES": "30"})
        self.assertEqual(env.read_text().splitlines(), [
            "# my settings", "KCT_AI_PROVIDER=gemini", "KCT_PROJECT_ID=my-project", "KCT_LOCATION=europe-west4",
            "", "# Saved from the settings screen", "KCT_PDF_MAX_PAGES=30"])

    def test_no_env_file_when_it_is_switched_off(self) -> None:
        self.assertIsNone(self_env_file())                               # KCT_ENV_FILE="" (as in tests)
        with self.assertRaisesRegex(ValueError, "No settings file"):
            self.service.save_env({"KCT_AI_PROVIDER": "fake"})


if __name__ == "__main__":
    unittest.main()
