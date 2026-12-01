"""The bench app in Jupyter, driven from code (the buttons call the same methods)."""
from __future__ import annotations

import importlib.util
import json
import unittest

if importlib.util.find_spec("ipywidgets") is None or importlib.util.find_spec("IPython") is None:
    raise unittest.SkipTest("ipywidgets is not installed (Step 3 of 01_setup installs it)")

from factories import BenchCaseFactory  # noqa: E402
from services.app import App  # noqa: E402
from services.presentation.bench_app import NEW_CASE, BenchApp  # noqa: E402
from tests.test_bench import FakeAiTest, case_data, pdf  # noqa: E402


class BenchAppTest(FakeAiTest):
    def app(self) -> BenchApp:
        cases, runs = self.services()
        kct = App.__new__(App)
        object.__setattr__(kct, "bench_cases", cases)
        object.__setattr__(kct, "bench_runs", runs)
        from services.playground.ask_service import AskService

        object.__setattr__(kct, "ask", AskService())
        return BenchApp(kct)

    def test_tabs(self) -> None:
        app = self.app()
        self.assertEqual(app.titles, ["1 Test steps", "2 Run history", "3 Evidence", "4 New run"])
        views = lambda: (app.case_view.layout.display, app.io_panel.layout.display)   # noqa: E731
        self.assertEqual(views(), ("", "none"))          # import / export: all cases, its own view
        app.toggle_io()
        self.assertEqual(views(), ("none", ""))          # never both on screen
        app.toggle_io(False)
        self.assertEqual(views(), ("", "none"))

    def test_settings_view(self) -> None:
        app = self.app()
        app.settings_button.click()
        self.assertEqual([k for k, v in app.views.items() if v.layout.display != "none"], ["settings"])
        self.assertEqual(app.setting_widgets["KCT_AI_PROVIDER"].value, "fake")
        app.setting_widgets["KCT_AI_PROVIDER"].value = "gemini"            # the model list follows the provider
        self.assertIn("gemini-2.5-flash", [v for _, v in app.setting_widgets["KCT_AI_MODEL"].options])
        self.assertEqual(app.setting_widgets["KCT_AI_MODEL"].options[0], ("the provider's default", ""))
        app.setting_widgets["KCT_AI_PROVIDER"].value = "fake"
        app.setting_widgets["KCT_DOCX_ENGINE"].value = "builtin"
        self.assertIn("Needs nothing", app.engine_note.value)              # what the engine needs
        if "python" in app.setting_widgets["KCT_DOCX_ENGINE"].options:
            app.setting_widgets["KCT_DOCX_ENGINE"].value = "python"
            self.assertIn("python-docx and reportlab", app.engine_note.value)
        app.load_settings()
        app.setting_widgets["KCT_PDF_MAX_PAGES"].value = "25"
        self.assertEqual(app.apply_settings(), {"KCT_PDF_MAX_PAGES": "25"})
        self.assertIn("PDF parts of 25 pages", app.run_info.value)
        app.setting_widgets["KCT_PDF_MAX_PAGES"].value = "lots"
        with self.assertLogs("kct", "ERROR"):
            app._safe(app.settings_out, app.apply_settings)
        self.assertIn("whole number", app.settings_out.value)
        app.setting_widgets["KCT_PDF_MAX_PAGES"].value = "25"
        result = app.ping()                                                # the AI smoke test
        self.assertEqual(result.answer.strip(), "5 + 2 = 7.")
        self.assertIn("AI answered: 5 + 2 = 7.", app.settings_out.value)
        app.settings_back.click()
        self.assertEqual(app.case_view.layout.display, "")

    def test_new_case_and_edit(self) -> None:
        app = self.app()
        app.case_picker.value = NEW_CASE                         # "+ New case" opens the editor
        self.assertEqual(app.editor.layout.display, "")
        self.assertEqual(len(app.step_rows), 1)
        app.f_reference.value, app.f_title.value = "KC-1", "Sample"
        row = app.step_rows[0].fields
        row["description"].value, row["result"].value = "Check A", "fail"
        row["evidence"].value = "EV-01 tickets.docx | table, row 3\nEV-02.pdf"
        app.add_step()
        app.step_rows[1].fields["description"].value = "Check B"
        case = app.save_case()
        self.assertEqual((case.reference, [s.ref for s in case.steps]), ("KC-1", ["01", "02"]))
        self.assertEqual([e.model_dump() for e in case.steps[0].desired_evidence],
                         [{"file": "EV-01 tickets.docx", "location": "table, row 3"}, {"file": "EV-02.pdf", "location": ""}])
        self.assertEqual((app.case, app.case_picker.value), ("KC-1", "KC-1"))
        self.assertEqual(app.editor.layout.display, "none")

        app.edit_case()                                          # the form is filled with the case
        self.assertTrue(app.f_reference.disabled)
        self.assertEqual(app.editor_data()["steps"][0]["desired_evidence"][0]["location"], "table, row 3")
        app.remove_step(app.step_rows[1])
        self.assertEqual([s.ref for s in app.save_case().steps], ["01"])


    def test_evidence_run_and_results(self) -> None:
        app = self.app()
        app.import_json(json.dumps(BenchCaseFactory().data()))
        self.assertEqual(app.case, BenchCaseFactory.reference)
        with self.assertRaisesRegex(ValueError, "Choose files"):
            app.upload_evidence([])
        app.upload_evidence(BenchCaseFactory().evidence())
        first = app.run("poc-1")
        second = app.run("poc-2")
        self.assertEqual(app.tabs.selected_index, 1)                # Run history
        self.assertIn("poc-1", app.history_out.value)
        self.assertIn("Step 01", app.result_out.value)
        self.assertEqual(app.run_picker.value, second.metadata.run_id)
        self.assertEqual(len(app.run_picker.options), 2)
        app.run_picker.value = first.metadata.run_id               # an older run, shown step by step
        self.assertIn("poc-1", app.result_out.value)
        self.assertEqual(first.score.steps_matched, 3)

    def test_import_and_export(self) -> None:
        app = self.app()
        self.assertIn("bench_cases_SAMPLE.json", app.io_panel.children[1].value)   # the link to the sample
        app.load_sample()
        self.assertEqual([o.reference for o in app.import_json(app.json_text.value)], ["KC-0472-SAMPLE", "KC-0815-SAMPLE"])
        with self.assertRaisesRegex(ValueError, "Nothing to import"):
            app.import_json("  ")
        outcomes = app.import_json(json.dumps({"cases": [case_data("KC-1"), case_data("KC-2")]}).encode())
        self.assertEqual([o.action for o in outcomes], ["created", "created"])
        path = app.export_json()
        self.assertEqual([c["reference"] for c in json.loads(path.read_text())["cases"]],
                         ["KC-0472-SAMPLE", "KC-0815-SAMPLE", "KC-1", "KC-2"])
        self.assertIn('"KC-2"', app.json_text.value)
        self.assertIn(f"download='{path.name}'", app.io_out.value)          # a link to download the export

    def test_everything_is_shown_once(self) -> None:
        app = self.app()
        app.import_json({"cases": [case_data()]})
        app.refresh_cases(select="KC-1")                          # as the notebook cell does after the app is made
        self.assertEqual(app.case_out.value.count("Check A"), 1)
        self.assertEqual(app.widget.children[1].value.count("KCT Bench"), 1)

    def test_errors_are_shown_not_raised(self) -> None:
        app = self.app()
        with self.assertLogs("kct", "ERROR"):
            self.assertIsNone(app._safe(app.case_out, app.run, ""))   # no case chosen
        self.assertIn("No case chosen", app.case_out.value)
        app.import_json({"cases": [case_data()]})
        app.upload_evidence([("a.pdf", pdf(["text"]))])
        self.assertIsNotNone(app.run(""))


if __name__ == "__main__":
    unittest.main()
