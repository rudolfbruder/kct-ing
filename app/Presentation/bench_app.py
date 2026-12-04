"""BenchApp: the bench as a clickable app inside Jupyter (no web server, no open port).

    from bootstrap.app import boot
    from app.Presentation.bench_app import BenchApp
    BenchApp(boot())            # last line of a cell: shows the app

One case at a time (chosen at the top):

    1 Test steps      the steps with their desired results, and the last run's result;
                      + New case, Edit
    2 Run history     every run of the case; pick one: result vs desired per step, checked
                      quotes
    3 Evidence        the case's evidence files; add more
    4 New run         a new run with a live progress bar

Import / export (a button in the header, for all cases, not one) is a view of its own: it
replaces the case view until "Back to cases". Cases as JSON (the seed format), in and out.

What the app shows is written into HTML widgets (replaced, never appended), so nothing is
shown twice; only the progress bar of a run uses an Output.

Every button calls a plain method (open_case, save_case, upload_evidence, run, show_run,
import_json, export_json), so the same work can be done from code and is tested without a
screen. The work is done by the bench actions and queries (kct.bench.*), as everywhere else.
"""
from __future__ import annotations

import json
from datetime import datetime
from html import escape
from pathlib import Path
from typing import List, Optional

from app.Presentation import notebook as show
from app.Presentation.widgets import APP_STYLE, uploads
from app.Presentation.notebook import (
    AMBER, AMBER_BG, BLUE, CARD, GREEN, GREEN_BG, GREY, GREY_BG, RED, RED_BG, _badge, _html,
)

NEW_CASE = "+new"
SAMPLE = Path(__file__).resolve().parents[2] / "docs" / "samples" / "bench_cases_SAMPLE.json"
# Cards shown one after another keep apart (in VS Code the HTML widget has no gap of its own).
CARD_GAP = CARD + "margin-bottom:16px;"
CHECK_BADGE = {
    "verified": ("✅ verified", GREEN, GREEN_BG),
    "wrong_page": ("↪ other page", AMBER, AMBER_BG),
    "not_found": ("❌ not found", RED, RED_BG),
    "unverifiable": ("👁 check by eye", GREY, GREY_BG),
}


def _result_badge(result: Optional[str]) -> str:
    if result is None:
        return _badge("-", GREY, GREY_BG)
    color, background = {"pass": (GREEN, GREEN_BG), "fail": (RED, RED_BG)}.get(result, (AMBER, AMBER_BG))
    return _badge(result.replace("_", " ").upper(), color, background)


def _match_badge(match: Optional[bool]) -> str:
    if match is None:
        return ""
    return _badge("✓ as desired", GREEN, GREEN_BG) if match else _badge("✗ differs", RED, RED_BG)


def _table(header: List[str], rows: List[List[str]]) -> str:
    """Cells are HTML already (escape text before)."""
    head = "".join(f"<th style='border-bottom:1px solid #E5E7EB'>{escape(h)}</th>" for h in header)
    body = "".join("<tr>" + "".join(f"<td style='border-bottom:1px solid #F3F4F6'>{c}</td>" for c in row) + "</tr>"
                   for row in rows)
    return f"<table style='border-collapse:collapse;width:100%'><tr>{head}</tr>{body}</table>"


class BenchApp:
    def __init__(self, kct, title: str = "KCT Bench") -> None:
        import ipywidgets as w

        self.kct = kct
        self.w = w
        self.case: Optional[str] = None
        self.editing: Optional[str] = None      # reference being edited, NEW_CASE for a new one
        self._listing = False
        self.step_rows: List = []

        # header
        self.case_picker = w.Dropdown(description="Case", layout=w.Layout(width="60%"),
                                      style={"description_width": "initial"})
        self.case_picker.observe(lambda change: self._picked(change["new"]), names="value")
        self.refresh_button = w.Button(description="Refresh", icon="refresh")
        self.refresh_button.on_click(lambda _: self.refresh_cases())
        self._style(self.case_picker, self.refresh_button)

        # 1 Case
        self.case_out = w.HTML()
        self.edit_button = w.Button(description="Edit", icon="pencil")
        self.edit_button.on_click(lambda _: self._safe(self.case_out, self.edit_case))
        self.case_actions = w.HBox([self.edit_button])
        self._style(self.edit_button)

        self.f_reference = w.Text(description="Reference", placeholder="e.g. KC-0472", style={"description_width": "120px"})
        self.f_title = w.Text(description="Title", layout=w.Layout(width="70%"), style={"description_width": "120px"})
        self.f_control = w.Text(description="Control", style={"description_width": "120px"})
        self.f_verdict = w.Dropdown(description="Desired verdict", style={"description_width": "120px"},
                                    options=[("From the steps (any fail = not effective)", ""),
                                             ("Effective", "effective"), ("Not effective", "not_effective")])
        self.f_reason = w.Textarea(description="Desired reason", layout=w.Layout(width="70%", height="60px"),
                                   style={"description_width": "120px"})
        self.steps_box = w.VBox()
        self.add_step_button = w.Button(description="Add step", icon="plus")
        self.add_step_button.on_click(lambda _: self.add_step())
        self.save_button = w.Button(description="Save case", icon="save")
        self.save_button.on_click(lambda _: self._safe(self.editor_out, self.save_case))
        self.cancel_button = w.Button(description="Cancel", icon="times")
        self.cancel_button.on_click(lambda _: self.close_editor())
        self.editor_out = w.HTML()
        self._style(self.f_reference, self.f_title, self.f_control, self.f_verdict, self.f_reason,
                    self.add_step_button, self.cancel_button, primary=[self.save_button])
        self.editor = w.VBox([
            _widget_html(w, "<div class='kct-section'>Case</div>"),
            self.f_reference, self.f_title, self.f_control, self.f_verdict, self.f_reason,
            _widget_html(w, "<div class='kct-section'>Test steps and desired results</div>"
                            f"<div style='color:{GREY};font-size:12px'>Evidence: one per line, "
                            "<code>file | where</code>, e.g. <code>EV-01_tickets.docx | table, row SD-105112</code></div>"),
            self.steps_box, self.add_step_button,
            w.HBox([self.save_button, self.cancel_button]), self.editor_out,
        ], layout=w.Layout(display="none"))
        self.editor.add_class("kct-panel")
        case_panel = w.VBox([self.case_actions, self.case_out, self.editor])

        # 2 Evidence
        self.evidence_out = w.HTML()
        self.evidence_upload = w.FileUpload(multiple=True, description="Add files")
        self.upload_button = w.Button(description="Upload", icon="upload")
        self.upload_button.on_click(lambda _: self._safe(self.evidence_out, self._upload_clicked))
        self._style(self.evidence_upload, primary=[self.upload_button])
        evidence_panel = w.VBox([w.HBox([self.evidence_upload, self.upload_button]), self.evidence_out])

        # 3 Run
        self.label_input = w.Text(description="Label", placeholder="e.g. poc-2 (the prompt version you try)",
                                  layout=w.Layout(width="60%"), style={"description_width": "initial"})
        self.run_button = w.Button(description="Run", icon="play")
        self.run_button.on_click(lambda _: self._safe(self.run_out, self.run, self.label_input.value))
        self.run_out = w.Output()
        self.run_info = w.HTML()
        self._style(self.label_input, primary=[self.run_button])
        run_panel = w.VBox([self.run_info, w.HBox([self.label_input, self.run_button]), self.run_out])

        # 4 Results
        self.run_picker = w.Dropdown(description="Run", layout=w.Layout(width="70%"), style={"description_width": "initial"})
        self.run_picker.observe(lambda _: self._runs_picked(), names="value")
        self.result_out = w.HTML()
        self.history_out = w.HTML()
        self._style(self.run_picker)
        history_panel = w.VBox([self.history_out, self.run_picker, self.result_out])

        # Import / export
        self.json_upload = w.FileUpload(accept=".json", multiple=False, description="Choose JSON")
        self.import_button = w.Button(description="Import file", icon="upload")
        self.import_button.on_click(lambda _: self._safe(self.io_out, self._import_clicked))
        self.json_text = w.Textarea(placeholder='{"cases": [ ... ]}  (paste here, or export to see the format)',
                                    layout=w.Layout(width="100%", height="220px"))
        self.import_text_button = w.Button(description="Import pasted JSON", icon="paste")
        self.import_text_button.on_click(lambda _: self._safe(self.io_out, self.import_json, self.json_text.value))
        self.export_button = w.Button(description="Export all cases", icon="download")
        self.export_button.on_click(lambda _: self._safe(self.io_out, self.export_json))
        self.io_out = w.HTML()
        self._style(self.json_upload, self.json_text, self.import_text_button, self.export_button,
                    primary=[self.import_button])
        self.sample_button = w.Button(description="Load the sample", icon="file-code-o",
                                      tooltip="Put the sample file in the box below, to read or change before importing")
        self.sample_button.on_click(lambda _: self._safe(self.io_out, self.load_sample))
        self._style(self.sample_button)
        self.io_close_button = w.Button(description="Back to cases", icon="arrow-left")
        self.io_close_button.on_click(lambda _: self.show_view("cases"))
        self._style(self.io_close_button)
        self.io_panel = w.VBox([
            w.HTML("<div class='kct-section'>Import / export: all cases as JSON (the seed format)</div>"
                   f"<div style='color:{GREY};font-size:12px'>Import creates new cases and updates those with the "
                   "same reference; it never deletes. Export writes every case to storage/bench/exports/.</div>"),
            w.HTML(_sample_link()),
            w.HBox([self.json_upload, self.import_button, self.sample_button]), self.json_text,
            w.HBox([self.import_text_button, self.export_button, self.io_close_button]), self.io_out,
        ], layout=w.Layout(display="none", border="1px solid #E5E7EB", padding="16px"))
        self.io_panel.add_class("kct-panel")
        self.io_button = w.Button(description="Import / export", icon="exchange")
        self.io_button.on_click(lambda _: self.toggle_io())
        self._style(self.io_button)

        # Settings (its own view): what the next run uses
        self._build_settings()
        self.settings_button = w.Button(description="Settings", icon="cog")
        self.settings_button.on_click(lambda _: self.show_view("settings"))
        self._style(self.settings_button)

        self.titles = ["1 Test steps", "2 Run history", "3 Evidence", "4 New run"]
        self.tabs = w.Tab(children=[case_panel, history_panel, evidence_panel, run_panel])
        for index, name in enumerate(self.titles):
            self.tabs.set_title(index, name)
        self.tabs.add_class("kct-tabs")
        for panel in self.tabs.children:
            panel.add_class("kct-panel")

        banner = w.HTML(show.banner(title, "Cases with the business's desired results; can the AI reproduce them?").data)
        # Views, one on screen at a time: the work on one case, Import / export (all cases), Settings.
        self.case_view = w.VBox([w.HBox([self.case_picker, self.refresh_button, self.io_button,
                                         self.settings_button]), self.tabs])
        self.case_view.layout.display = ""
        self.case_view.add_class("kct-panel")
        self.views = {"cases": self.case_view, "io": self.io_panel, "settings": self.settings_panel}
        self.widget = w.VBox([w.HTML(APP_STYLE), banner, self.case_view, self.io_panel, self.settings_panel])
        self.widget.add_class("kct-app")
        self._show_run_info()
        self.refresh_cases()

    def _ipython_display_(self) -> None:
        from IPython.display import display

        display(self.widget)

    # --- cases ---------------------------------------------------------------------------

    def refresh_cases(self, select: Optional[str] = None) -> List[str]:
        cases = self.kct.bench.cases.list()
        options = [(f"{c.reference}  {c.title}", c.reference) for c in cases]
        self._listing = True
        try:
            self.case_picker.options = [("Select a case …", None), ("+ New case", NEW_CASE)] + options
        finally:
            self._listing = False
        references = [c.reference for c in cases]
        wanted = select or self.case
        self.case_picker.value = wanted if wanted in references else None
        if self.case_picker.value is None:
            self._picked(None)
        return references

    def open_case(self, reference: Optional[str]) -> None:
        """Show a case in every tab (None: nothing chosen)."""
        self.case = reference
        self.close_editor()
        for out in (self.case_out, self.evidence_out, self.result_out, self.history_out):
            out.value = ""
        self.run_out.clear_output()
        self.case_actions.layout.display = "" if reference else "none"
        if not reference:
            self._show(self.case_out, show.notice("Select a case at the top, or '+ New case'.", "info"))
            self.run_picker.options = [("No case", None)]
            return
        self._safe(self.case_out, self.show_case)
        self._safe(self.evidence_out, self.show_evidence)
        self._safe(self.result_out, self.list_runs)

    def show_case(self) -> None:
        case = self.kct.bench.cases.find(self._need_case())
        last = next(iter(self.kct.bench.runs.list(case.reference)), None)
        last_steps = {}
        if last and last.status == "completed":
            result = self.kct.bench.runs.result(last.run_id)
            last_steps = {s.ref: s.result for s in result.steps} if result else {}
        rows = []
        for s in case.steps:
            got = last_steps.get(s.ref)
            evidence = "<br>".join(escape(f"{e.file}" + (f" ({e.location})" if e.location else ""))
                                   for e in s.desired_evidence)
            rows.append([f"<b>{escape(s.ref)}</b>", escape(s.description), _result_badge(s.desired_result),
                         escape(s.desired_reason), evidence,
                         (_result_badge(got) + " " + _match_badge(got == s.desired_result)) if got else
                         f"<span style='color:{GREY}'>no run yet</span>"])
        verdict = "derived from the steps" if not case.desired_verdict else "given"
        head = (f"<div style='font-size:16px;font-weight:700;color:{BLUE}'>{escape(case.reference)} "
                f"{escape(case.title)}</div>"
                f"<div style='color:{GREY}'>{escape(case.control)}</div>"
                f"<div style='margin:8px 0'>Desired verdict: "
                f"{_badge(case.expected_verdict.replace('_', ' ').upper(), BLUE, '#E6E6F5')} "
                f"<span style='color:{GREY}'>({verdict})</span> {escape(case.desired_reason)}</div>")
        if last:
            head += (f"<div style='color:{GREY}'>Last run: {escape(last.created_at[:16].replace('T', ' '))} "
                     f"{escape(last.label)} · {escape(last.status)}</div>")
        self._show(self.case_out, _html(f"<div style='{CARD_GAP}'>{head}"
                                        + _table(["Step", "What to check", "Desired", "Desired reason",
                                                  "Desired evidence", "Last run"], rows) + "</div>"))

    def new_case(self) -> None:
        self._open_editor(None)

    def edit_case(self) -> None:
        self._open_editor(self.kct.bench.cases.find(self._need_case()))

    def add_step(self, step: Optional[dict] = None) -> None:
        w = self.w
        step = step or {}
        ref = w.Text(value=step.get("ref", f"{len(self.step_rows) + 1:02d}"), description="Step",
                     layout=w.Layout(width="180px"), style={"description_width": "40px"})
        result = w.Dropdown(options=[("Desired: PASS", "pass"), ("Desired: FAIL", "fail")],
                            value=step.get("desired_result", "pass"), layout=w.Layout(width="180px"))
        remove = w.Button(description="Remove", icon="trash")
        description = w.Textarea(value=step.get("description", ""), placeholder="What the tester checks",
                                 layout=w.Layout(width="95%", height="54px"))
        reason = w.Textarea(value=step.get("desired_reason", ""), placeholder="Desired reason",
                            layout=w.Layout(width="95%", height="44px"))
        evidence = w.Textarea(value="\n".join(f"{e['file']} | {e.get('location', '')}".rstrip(" |")
                                              for e in step.get("desired_evidence", [])),
                              placeholder="Desired evidence: file | where (one per line)",
                              layout=w.Layout(width="95%", height="44px"))
        self._style(ref, result, remove, description, reason, evidence)
        row = w.VBox([w.HBox([ref, result, remove]), description, reason, evidence],
                     layout=w.Layout(border="1px solid #E5E7EB", padding="8px", margin="0 0 6px 0"))
        row.fields = dict(ref=ref, result=result, description=description, reason=reason, evidence=evidence)
        remove.on_click(lambda _: self.remove_step(row))
        self.step_rows.append(row)
        self.steps_box.children = tuple(self.step_rows)

    def remove_step(self, row) -> None:
        self.step_rows = [r for r in self.step_rows if r is not row]
        self.steps_box.children = tuple(self.step_rows)

    def editor_data(self) -> dict:
        steps = []
        for row in self.step_rows:
            f = row.fields
            evidence = []
            for line in f["evidence"].value.splitlines():
                if line.strip():
                    file, _, where = line.partition("|")
                    evidence.append({"file": file.strip(), "location": where.strip()})
            steps.append({"ref": f["ref"].value, "description": f["description"].value,
                          "desired_result": f["result"].value, "desired_reason": f["reason"].value.strip(),
                          "desired_evidence": evidence})
        return {"reference": self.f_reference.value.strip(), "title": self.f_title.value.strip(),
                "control": self.f_control.value.strip(), "desired_verdict": self.f_verdict.value or None,
                "desired_reason": self.f_reason.value.strip(), "steps": steps}

    def save_case(self):
        data = self.editor_data()
        if self.editing == NEW_CASE:
            case = self.kct.bench.create_case.execute(data)
        else:
            case = self.kct.bench.update_case.execute(self.editing, data)
        self.refresh_cases(select=case.reference)
        self.open_case(case.reference)
        return case

    def close_editor(self) -> None:
        self.editing = None
        self.editor.layout.display = "none"
        self.case_out.layout.display = ""
        self.editor_out.value = ""
        if self.case_picker.value == NEW_CASE:
            self.case_picker.value = self.case if self.case else None

    # --- evidence ------------------------------------------------------------------------

    def upload_evidence(self, files: List[tuple]) -> list:
        """Files as (name, bytes)."""
        from app.Domain.Evidence.Data.uploaded_file import UploadedFile

        if not files:
            raise ValueError("Choose files first (Add files).")
        stored = self.kct.bench.upload_case_evidence.execute(self._need_case(),
                                                      [UploadedFile(name=n, data=d) for n, d in files])
        self.show_evidence(f"{len(stored)} file(s) uploaded.")
        return stored

    def show_evidence(self, note: str = "") -> None:
        files = self.kct.bench.cases.evidence_files(self._need_case())
        rows = [[escape(f.file), f"{f.size:,} bytes", f"<code>{f.sha256[:16]}…</code>"] for f in files]
        body = _table(["File", "Size", "SHA-256"], rows) if rows else \
            f"<div style='color:{GREY}'>No evidence yet: Add files, then Upload.</div>"
        message = f"<div style='color:{GREEN};margin-bottom:6px'>{escape(note)}</div>" if note else ""
        self._show(self.evidence_out, _html(f"<div style='{CARD_GAP}'>{message}{body}</div>"))

    # --- runs ----------------------------------------------------------------------------

    def run(self, label: str = ""):
        reference = self._need_case()
        icon = self.run_button.icon
        self.run_button.disabled, self.run_button.icon = True, "spinner spin"
        try:
            with self.run_out:
                self.run_out.clear_output()
                progress = show.Progress(f"Run of {reference}")
                run = self.kct.bench.launch_run.execute(reference, label=label.strip(), progress=progress)
        finally:
            self.run_button.disabled, self.run_button.icon = False, icon
        self.list_runs(select=run.metadata.run_id)
        self.show_case()
        self.tabs.selected_index = 1
        return run

    def list_runs(self, select: Optional[str] = None) -> list:
        runs = self.kct.bench.runs.list(self._need_case())
        options = [(self._run_name(r), r.run_id) for r in runs]
        self._listing = True
        try:
            self.run_picker.options = options or [("No run yet: start one in tab 4 New run", None)]
            ids = [run_id for _, run_id in options]
            self.run_picker.value = select if select in ids else (ids[0] if ids else None)
        finally:
            self._listing = False
        self._show(self.history_out, self._history(runs))
        self._runs_picked()
        return runs

    def _history(self, runs):
        if not runs:
            return show.notice("No run yet: start one in tab 4 New run.", "info")
        rows = []
        for r in runs:
            result = self.kct.bench.runs.result(r.run_id) if r.status == "completed" else None
            quotes = (f"{result.checks.verified} ✅ · {result.checks.wrong_page} ↪ · {result.checks.not_found} ❌ · "
                      f"{result.checks.unverifiable} 👁") if result else ""
            rows.append([
                escape(r.created_at[:16].replace("T", " ")), escape(r.label or "-"), f"<code>{escape(r.prompt_hash)}</code>",
                escape(f"{r.provider}/{r.model}"), escape(r.status),
                f"<b>{r.steps_matched}/{r.steps_total}</b>" if r.steps_total else "-",
                _match_badge(r.verdict_match),
                _badge("YES", AMBER, AMBER_BG) if r.needs_review else ("no" if r.needs_review is False else "-"),
                quotes, f"{r.input_tokens + r.output_tokens:,}",
            ])
        return _html(f"<div style='{CARD_GAP}'>" + _table(
            ["When", "Label", "Prompts", "Model", "Status", "Steps as desired", "Verdict", "Needs review",
             "Quotes", "Tokens"], rows)
            + f"<div style='color:{GREY};margin-top:8px'>Pick a run below to see it step by step.</div></div>")

    def show_run(self, run_id: str) -> None:
        runs = self.kct.bench.runs
        run = runs.find(run_id)
        meta = run.metadata
        if run.result is None:
            text = f"Run {meta.status}" + (f": {meta.error}" if meta.error else "")
            self._show(self.result_out, show.notice(text, "error" if meta.status == "failed" else "info"))
            return
        result, score = run.result, runs.score(run_id)
        desired = {s.ref: s for s in run.case.steps}

        kpis = (f"<div style='display:flex;gap:18px;flex-wrap:wrap;margin-bottom:8px'>"
                f"<div>Verdict {show._verdict_badge(result.verdict) if result.verdict else _result_badge(None)} "
                f"· desired {show._verdict_badge(score.desired_verdict)} {_match_badge(score.verdict_match)}</div>"
                f"<div><b>{score.steps_matched}/{score.steps_total}</b> steps as desired</div>"
                f"<div>Quotes: {result.checks.verified} ✅ · {result.checks.wrong_page} ↪ · "
                f"{result.checks.not_found} ❌ · {result.checks.unverifiable} 👁</div>"
                + (f"<div>{_badge('NEEDS REVIEW', AMBER, AMBER_BG)}</div>" if result.needs_review else "")
                + "</div>"
                f"<div style='color:{GREY}'>{escape(meta.label or 'no label')} · prompts {escape(meta.prompt_hash)} · "
                f"{escape(meta.provider)}/{escape(meta.model)} · {meta.input_tokens + meta.output_tokens:,} tokens · "
                f"{meta.duration_seconds or 0:.0f} s</div>"
                f"<div style='margin-top:6px'>{escape(result.reason)}</div>")
        if score.case_changed:
            kpis += (f"<div style='margin-top:6px'>{_badge('CASE CHANGED', AMBER, AMBER_BG)} The case was edited after "
                     "this run; it is scored against the case as it was then.</div>")
        cards = [f"<div style='{CARD_GAP}'>{kpis}</div>"]
        for step, scored in zip(result.steps, score.steps):
            want = desired.get(step.ref)
            citations = "".join(
                f"<li>{_badge(*CHECK_BADGE[c.check])} <code>{escape(c.id)}</code> {escape(c.file)}"
                + (f" › {escape(c.part)}" if c.part and c.part != c.file else "")
                + (f" p.{c.page}" if c.page else "") + (f" ({escape(c.location)})" if c.location else "")
                + f": “{escape(c.quote)}”" + (f" <span style='color:{GREY}'>{escape(c.note)}</span>" if c.note else "")
                + "</li>" for c in step.citations)
            cards.append(
                f"<div style='{CARD_GAP}'><div style='display:flex;gap:8px;align-items:center'>"
                f"<b>Step {escape(step.ref)}</b> desired {_result_badge(scored.desired_result)} "
                f"AI {_result_badge(step.result)} {_match_badge(scored.match)}"
                + (f" {_badge('evidence ✓', GREEN, GREEN_BG) if scored.evidence_match else _badge('other evidence', AMBER, AMBER_BG)}"
                   if scored.evidence_match is not None else "")
                + "</div>"
                f"<div style='color:{GREY};margin-top:4px'>{escape(want.description if want else '')}</div>"
                f"<div style='margin-top:6px'><b>Desired:</b> {escape(want.desired_reason if want else '')}</div>"
                f"<div><b>AI:</b> {escape(step.reason)}</div>"
                + (f"<ul>{citations}</ul>" if citations else f"<div style='color:{GREY}'>No citations.</div>")
                + "</div>")
        self._show(self.result_out, _html("".join(cards)))

    # --- import / export -----------------------------------------------------------------

    def show_view(self, name: str) -> None:
        """Show one view: "cases", "io" (Import / export) or "settings"; hide the others."""
        if name not in self.views:
            raise ValueError(f"No view {name!r}")
        for key, view in self.views.items():
            view.layout.display = "" if key == name else "none"
        if name == "settings":
            self.load_settings()

    def toggle_io(self, show_it: Optional[bool] = None) -> None:
        """Switch between the case view and the Import / export view."""
        visible = self.io_panel.layout.display != "none"
        self.show_view("io" if (not visible if show_it is None else show_it) else "cases")

    # --- settings ------------------------------------------------------------------------

    def _build_settings(self) -> None:
        from app.Support.settings_service import FIELDS, SettingsService

        w = self.w
        self.settings_service = SettingsService()
        self.setting_widgets = {}
        rows, group = [], None
        for field in FIELDS:
            if field.group != group:
                group = field.group
                rows.append(w.HTML(f"<div class='kct-section' style='margin-top:10px'>{escape(group)}</div>"))
            common = dict(description=field.label, style={"description_width": "260px"}, layout=w.Layout(width="70%"))
            if field.kind == "choice":
                widget = w.Dropdown(options=list(field.choices), **common)
            elif field.kind == "model":
                widget = w.Dropdown(options=[("the provider's default", "")], **common)
            elif field.kind == "engine":
                from app.Support.settings_service import docx_engines

                widget = w.Dropdown(options=docx_engines(), **common)
            elif field.kind == "region":
                widget = w.Dropdown(options=list(field.choices), **common)
            else:
                widget = w.Text(**common)
            self._style(widget)
            self.setting_widgets[field.key] = widget
            rows.append(widget)
            if field.kind == "model":
                self.models_button = w.Button(description="Find models", icon="search",
                                              tooltip="Ask Vertex AI which Gemini models the chosen region offers")
                self.models_button.on_click(lambda _: self._safe(self.settings_out, self.find_models))
                self.models_note = w.HTML()
                self._style(self.models_button)
                rows.append(w.HBox([w.HTML("", layout=w.Layout(width="266px")), self.models_button, self.models_note]))
            if field.help:
                rows.append(w.HTML(f"<div style='color:{GREY};font-size:12px;margin:-4px 0 4px 266px'>"
                                   f"{escape(field.help)}</div>"))
            if field.kind == "engine":                 # what the chosen engine needs, updated on change
                from app.Support.settings_service import ENGINE_NOTES

                self.engine_note = w.HTML()
                show_note = lambda name: setattr(self.engine_note, "value", (   # noqa: E731
                    f"<div style='font-size:12px;margin:0 0 4px 266px;padding:6px 10px;background:{GREY_BG};"
                    f"border-radius:6px'><b>{escape(name or '')}</b>: {escape(ENGINE_NOTES.get(name, ''))}</div>"))
                widget.observe(lambda change: show_note(change["new"]), names="value")
                show_note(widget.value)
                rows.append(self.engine_note)
        self.setting_widgets["KCT_AI_PROVIDER"].observe(lambda change: self._provider_changed(change["new"]),
                                                       names="value")
        self.setting_widgets["KCT_LOCATION"].observe(lambda change: self._region_changed(change["new"]),
                                                    names="value")
        self.apply_button = w.Button(description="Apply", icon="check",
                                     tooltip="Use these settings from now on, in this session")
        self.apply_button.on_click(lambda _: self._safe(self.settings_out, self.apply_settings))
        self.save_button_env = w.Button(description="Apply and save to .env", icon="save",
                                        tooltip="Also keep them for next time (other lines of .env stay)")
        self.save_button_env.on_click(lambda _: self._safe(self.settings_out, self.apply_settings, True))
        self.ping_button = w.Button(description="Test AI: What is 5+2?", icon="bolt",
                                    tooltip="Apply the settings on the screen, then ask the AI one small question")
        self.ping_button.on_click(lambda _: self._safe(self.settings_out, self.ping))
        self.settings_back = w.Button(description="Back to cases", icon="arrow-left")
        self.settings_back.on_click(lambda _: self.show_view("cases"))
        self.settings_out = w.HTML()
        self.settings_info = w.HTML()
        self._style(self.save_button_env, self.ping_button, self.settings_back, primary=[self.apply_button])
        self.settings_panel = w.VBox(
            [w.HTML("<div class='kct-section'>Settings: what the next run uses</div>"
                    f"<div style='color:{GREY};font-size:12px'>Apply works right away, in this session. "
                    "'Apply and save to .env' also keeps them for next time. API keys are never shown or "
                    "saved here.</div>")]
            + rows + [w.HBox([self.apply_button, self.save_button_env, self.ping_button, self.settings_back]),
                      self.settings_out, self.settings_info],
            layout=w.Layout(display="none", border="1px solid #E5E7EB", padding="16px"))
        self.settings_panel.add_class("kct-panel")

    def load_settings(self) -> dict:
        """Fill the settings screen with the values in use."""
        values = self.settings_service.values()
        provider = self.setting_widgets["KCT_AI_PROVIDER"]
        for key in ("KCT_AI_PROVIDER", "KCT_DOCX_ENGINE", "KCT_LOCATION"):   # set in .env, not offered here
            widget = self.setting_widgets[key]
            if values[key] not in widget.options:
                widget.options = list(widget.options) + [values[key]]
        self._provider_changed(values["KCT_AI_PROVIDER"], keep=True, model=values["KCT_AI_MODEL"])
        for key, widget in self.setting_widgets.items():
            widget.value = values[key]
        self.settings_out.value = ""
        rows = [[escape(k), f"<code>{escape(v)}</code>"] for k, v in self.settings_service.info().items()]
        self._show(self.settings_info, _html(
            f"<div style='{CARD_GAP}'><div style='font-weight:600;margin-bottom:6px'>Needs a restart to change "
            "(set in .env)</div>" + _table(["", ""], rows) + "</div>"))
        return values

    def apply_settings(self, save: bool = False) -> dict:
        """Use the values on the screen (and save them to .env when `save`). Returns what changed."""
        values = {key: widget.value for key, widget in self.setting_widgets.items()}
        if save:
            before = self.settings_service.values()
            path = self.settings_service.save_env(values, self.kct)
            changed = {k: v for k, v in values.items() if before.get(k) != str(v).strip()}
            note = f"Saved to {path}. "
        else:
            changed = self.settings_service.apply(values, self.kct)
            note = "Applied for this session. "
        text = note + (("Changed: " + ", ".join(f"{k}={v or '(default)'}" for k, v in changed.items()))
                       if changed else "Nothing changed.")
        self._show(self.settings_out, show.notice(text, "ok"))
        self._show_run_info()
        return changed

    def ping(self):
        """Apply the settings on the screen, then ask "What is 5+2?" (the AI smoke test)."""
        self.settings_service.apply({k: wd.value for k, wd in self.setting_widgets.items()}, self.kct)
        self._show_run_info()
        icon = self.ping_button.icon
        self.ping_button.disabled, self.ping_button.icon = True, "spinner spin"
        try:
            result = self.kct.ai.ask.execute("What is 5+2?")
        finally:
            self.ping_button.disabled, self.ping_button.icon = False, icon
        self._show(self.settings_out, show.notice(
            f"AI answered: {result.answer.strip()}  ·  {result.provider} / {result.model} · "
            f"{result.input_tokens + result.output_tokens} tokens · {result.duration_ms} ms", "ok"))
        return result

    def find_models(self) -> list:
        """Ask Vertex AI for the Gemini models of the chosen region."""
        from app.Support.settings_service import gemini_models

        project = self.setting_widgets["KCT_PROJECT_ID"].value.strip()
        names, note = gemini_models(project, self.setting_widgets["KCT_LOCATION"].value.strip(), refresh=True)
        self._set_models(names, note)
        return names

    def _region_changed(self, region: str) -> None:
        """Models depend on the region: list them again when a listed region is picked."""
        widget = self.setting_widgets["KCT_LOCATION"]
        if self.setting_widgets["KCT_AI_PROVIDER"].value != "gemini" or region not in widget.options:
            return                                   # still typing, or not Gemini
        from app.Support.settings_service import gemini_models

        names, note = gemini_models(self.setting_widgets["KCT_PROJECT_ID"].value.strip(), region)
        self._set_models(names, note)

    def _set_models(self, names: list, note: str, keep: str = "") -> None:
        """The model list: the provider's default first, then the names; `keep` stays listed
        (a model set in .env that the list does not have)."""
        widget = self.setting_widgets["KCT_AI_MODEL"]
        current = keep or widget.value
        options = [("the provider's default", "")] + [(n, n) for n in names]
        if current and current not in names:
            options.append((f"{current} (set in .env)", current))
        widget.options = options
        widget.value = current if any(v == current for _, v in options) else ""
        self.models_note.value = f"<span style='color:{GREY};font-size:12px'>{escape(note)}</span>"

    def _provider_changed(self, provider: str, keep: bool = False, model: str = "") -> None:
        gemini = provider == "gemini"
        self.models_button.layout.display = "" if gemini else "none"
        if gemini:
            names, note = self.settings_service.models("gemini")     # cached after the first time
        else:
            names, note = [], "Not used by the fake AI."
        if not keep:
            self.setting_widgets["KCT_AI_MODEL"].value = ""          # the new provider's default
        self._set_models(names, note, keep=model)

    def _show_run_info(self) -> None:
        from app.Support.config import settings

        config = settings()
        mode = "fake answers, no AI called" if config.ai_provider == "fake" else f"{config.ai_provider} / {config.ai_model}"
        self.run_info.value = (f"<div style='color:{GREY}'>The run uses: <b>{escape(mode)}</b> · "
                               f"Word engine {escape(config.docx_engine)} · PDF parts of "
                               f"{config.pdf_max_pages} pages. Change it in Settings (top).</div>")

    def import_json(self, source) -> list:
        """JSON text, bytes or a dict in the seed format: creates or updates cases, never deletes."""
        if isinstance(source, bytes):
            source = source.decode("utf-8-sig")
        if isinstance(source, str):
            if not source.strip():
                raise ValueError("Nothing to import: paste JSON or choose a file.")
            source = json.loads(source)
        outcomes = self.kct.bench.import_cases.execute(source)
        lines = ", ".join(f"{o.reference} {o.action}" for o in outcomes)
        self._show(self.io_out, show.notice(f"Imported: {lines}", "ok"))
        self.refresh_cases(select=outcomes[0].reference if outcomes else None)
        return outcomes

    def load_sample(self) -> str:
        """The sample seed file (docs/samples/bench_cases_SAMPLE.json) into the text box."""
        self.json_text.value = SAMPLE.read_text(encoding="utf-8")
        self._show(self.io_out, show.notice("Sample loaded in the box: change it if you like, then "
                                            "'Import pasted JSON'.", "info"))
        return self.json_text.value

    def export_json(self) -> Path:
        """All cases to storage/bench/exports/cases-<time>.json."""
        from app.Support.config import settings

        data = self.kct.bench.export_cases.execute()
        folder = settings().storage_root / "bench" / "exports"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"cases-{datetime.now():%Y%m%d-%H%M%S}.json"
        text = json.dumps(data, indent=2, ensure_ascii=False)
        path.write_text(text, encoding="utf-8")
        self.json_text.value = text
        self._show(self.io_out, _html(
            f"<div style='{CARD_GAP}border-left:5px solid {GREEN};background:{GREEN_BG}'>"
            f"{len(data['cases'])} case(s) exported: {_download_link(path.name, text.encode('utf-8'))} "
            f"<span style='color:{GREY}'>(also saved as {escape(str(path))})</span></div>"))
        return path

    # --- internals -----------------------------------------------------------------------

    def _picked(self, value) -> None:
        if self._listing:
            return
        if value == NEW_CASE:
            self.tabs.selected_index = 0
            self._open_editor(None)
            return
        self.open_case(value)

    def _open_editor(self, case) -> None:
        self.editing = case.reference if case else NEW_CASE
        self.f_reference.value = case.reference if case else ""
        self.f_reference.disabled = case is not None          # the reference names the evidence folder
        self.f_title.value = case.title if case else ""
        self.f_control.value = case.control if case else ""
        self.f_verdict.value = (case.desired_verdict or "") if case else ""
        self.f_reason.value = case.desired_reason if case else ""
        self.step_rows = []
        self.steps_box.children = ()
        for step in (case.steps if case else [None]):
            self.add_step(step.model_dump() if step else None)
        self.editor_out.value = ""
        self.case_out.layout.display = "none"
        self.case_actions.layout.display = "none"
        self.editor.layout.display = ""

    def _upload_clicked(self) -> None:
        self.upload_evidence(uploads(self.evidence_upload.value))
        self.evidence_upload.value = ()

    def _import_clicked(self) -> None:
        files = uploads(self.json_upload.value)
        if not files:
            raise ValueError("Choose a JSON file first.")
        self.import_json(files[0][1])
        self.json_upload.value = ()

    def _runs_picked(self) -> None:
        if self._listing:
            return
        if self.run_picker.value:
            self._safe(self.result_out, self.show_run, self.run_picker.value)
        else:
            self.result_out.value = ""

    @staticmethod
    def _run_name(r) -> str:
        when = r.created_at[:16].replace("T", " ")
        steps = f"{r.steps_matched}/{r.steps_total} steps" if r.steps_total else r.status
        verdict = {True: "verdict ✓", False: "verdict ✗"}.get(r.verdict_match, "")
        return f"{when}  {r.label or '(no label)'}  ·  {steps}  {verdict}  ·  prompts {r.prompt_hash}"

    def _need_case(self) -> str:
        if not self.case:
            raise ValueError("No case chosen: pick one at the top.")
        return self.case

    def _show(self, out, block) -> None:
        """Replace what an HTML widget shows (block: an IPython HTML object, or markup)."""
        if isinstance(out, self.w.HTML):
            out.value = getattr(block, "data", block)
            return
        from IPython.display import display

        with out:
            out.clear_output()
            display(block)

    def _safe(self, out, action, *args):
        """Run an action; show a readable error instead of a traceback when it fails."""
        try:
            return action(*args)
        except Exception as exc:
            import logging
            import traceback

            logging.getLogger("kct").error("bench app: %s failed: %s\n%s", getattr(action, "__name__", action), exc,
                                           traceback.format_exc())
            self._show(out, show.notice(f"{type(exc).__name__}: {exc}", "error"))
            return None

    def _style(self, *widgets, primary=()) -> None:
        w = self.w
        for widget in widgets:
            if isinstance(widget, (w.Button, w.FileUpload)):
                widget.add_class("kct-btn")
            elif isinstance(widget, w.Dropdown):
                widget.add_class("kct-select")
            else:
                widget.add_class("kct-input")
        for widget in primary:
            widget.add_class("kct-btn")
            widget.add_class("kct-btn-primary")


def _download_link(name: str, data: bytes) -> str:
    """A link that downloads `data` as a file: the bytes are in the link, so it works wherever the
    notebook runs (JupyterLab, VS Code), without a server or a path to the file."""
    import base64

    encoded = base64.b64encode(data).decode("ascii")
    return (f"<a download='{escape(name)}' href='data:application/json;base64,{encoded}' "
            f"style='color:#FF6200;font-weight:600'>⬇ {escape(name)}</a>")


def _sample_link() -> str:
    """A download link to the sample seed file, and where it is in the project."""
    if not SAMPLE.is_file():
        return ""
    return (f"<div style='font-size:13px'>Format: see the sample "
            f"{_download_link(SAMPLE.name, SAMPLE.read_bytes())} "
            f"<span style='color:{GREY}'>(in the project: docs/samples/{SAMPLE.name}; two made-up cases)</span></div>")


def _widget_html(w, markup: str):
    return w.HTML(markup)
