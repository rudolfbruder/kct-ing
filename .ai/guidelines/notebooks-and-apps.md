# Notebooks and Jupyter apps

The ING machine has Jupyter but cannot open a web page, so every user interface runs inside a
notebook with `ipywidgets`: no web server, no open port.

## Notebooks (`notebooks/`, numbered in demo order)

- `01_setup` (packages, settings, the AI smoke test, SQLite), `02_evidence_structure` (a PDF
  into structured JSON, shown as a tree; an app to parse any PDF), `03_bench` (cases with
  desired results, runs, scores; the bench app in the last cell).
- The first cell is Markdown: **What it does**, **Why**, **How to use**.
- The setup cell finds the project folder, `os.chdir` to it, puts it on `sys.path`, then
  `kct = boot()`. Cells then call actions and queries (`kct.bench.launch_run.execute(...)`,
  `kct.evidence.parse_evidence.execute(...)`), never build services themselves.
- Settings the user may change are plain variables at the top of a step cell
  (`SEED_FAKE = True`, `REFERENCE = ""`).
- Must run top to bottom with the fake AI (`scripts/run_notebooks.py`).
- Commit without outputs.
- A new notebook gets a row in the README table "Demo: the notebooks in order".

## Apps

| App | Class | Notebook |
|---|---|---|
| Bench (test steps, run history, evidence, new run; import/export; settings) | `BenchApp(kct)`, `app/Presentation/bench_app.py` | `notebooks/03_bench.ipynb` (last cell) |
| Evidence structure (PDF to JSON tree) | `StructureApp(kct.evidence, folder)`, `show_structure(json_path)` in `app/Presentation/structure_viewer.py` | `notebooks/02_evidence_structure.ipynb` |

Rules for app code:

- Every button calls a plain public method; the method does the work through the domain's
  actions and queries (`self.kct.bench.*`, `self.evidence.*`). Tests drive the methods, not clicks.
- No logic in the app beyond showing things: the actions decide.
- Wrap button actions in `_safe(out, action, ...)`: a readable red note, the traceback to the
  log.
- Show content in `ipywidgets.HTML` widgets and replace their value. Displaying into
  `Output` widgets shows content twice in VS Code; use an `Output` only where a live display
  handle is needed (the progress bar).
- Settings screen (`BenchApp`, button at the top): `app/Support/settings_service.py`. Only fields
  in `FIELDS` can change; secrets never; what needs a restart (database, folders) is read-only.
  `apply()` sets the environment, clears the `settings()` cache, rebuilds AI providers and the
  objects `boot()` made (Word engine, splitters), and puts everything back when a value is refused.
- Offer only what works where the app runs: providers `fake` and `gemini`; Gemini models
  listed from Vertex AI for the chosen region (`gemini_models`; a built-in list when that fails,
  with the reason; models follow the region); EU regions prefilled (`REGIONS`, evidence stays in
  the EU); the project from the Google login when
  `KCT_PROJECT_ID` is empty (`detected_gcp_project`); Word engines that are installed (`docx_engines`: LibreOffice only
  when its binary is found). Never offer an option the ING machine cannot use.
- Space cards apart (`CARD_GAP`); the HTML widget has no gap of its own.
- Downloads: `data:` links (`_download_link`), they work in JupyterLab and VS Code.
- Look: `APP_STYLE` from `app/Presentation/widgets.py` (Flowbite-like CSS scoped to `.kct-app`), blocks from
  `app/Presentation/notebook.py` (`banner`, `notice`, `Progress`, badges), ING colours.
- After changing app code, the user must restart the kernel; say so.
