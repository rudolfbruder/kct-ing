# Notebooks and Jupyter apps

The ING machine has Jupyter but cannot open a web page, so every user interface runs inside a
notebook with `ipywidgets`: no web server, no open port.

## Notebooks (`notebooks/`, numbered in demo order)

- 00 cleanup, 01 setup, 02 hello, 03 SQLite, 04-06 interpretation and database, 07-10
  evidence, 11 assessment, 12 SharePoint import, 13 bench. Root: `DEMO.ipynb` (management
  story), `KCT_App.ipynb`, `KCT_Converter.ipynb`.
- The first cell is Markdown: **What it does**, **Why**, **How to use**.
- The setup cell finds the project folder, `os.chdir` to it, puts it on `sys.path`, then
  `kct = boot()`.
- Settings the user may change are plain variables at the top of a step cell
  (`SEED_FAKE = True`, `REFERENCE = ""`).
- Must run top to bottom with the fake AI (`scripts/run_notebooks.py`).
- Commit without outputs.
- A new notebook gets a row in the README table "Demo: the notebooks in order".

## Apps

| App | Class | Notebook |
|---|---|---|
| Control testing (case, steps, evidence, assess, result, history) | `KctApp`, `services/presentation/app.py` | `KCT_App.ipynb` |
| Bench (test steps, run history, evidence, new run; import/export) | `BenchApp`, `services/presentation/bench_app.py` | `notebooks/13_bench.ipynb` (last cell) |
| Converter (documents to PDF buckets) | `services/presentation/converter_app.py` | `KCT_Converter.ipynb` |
| Evidence structure (PDF to JSON tree) | `services/presentation/structure_viewer.py` (`StructureApp`, `show_structure`) | `notebooks/14_evidence_structure.ipynb` |

Rules for app code:

- Every button calls a plain public method; the method does the work through services.
  Tests drive the methods, not clicks.
- No logic in the app beyond showing things: the services decide.
- Wrap button actions in `_safe(out, action, ...)`: a readable red note, the traceback to the
  log.
- Show content in `ipywidgets.HTML` widgets and replace their value. Displaying into
  `Output` widgets shows content twice in VS Code; use an `Output` only where a live display
  handle is needed (the progress bar).
- Settings screen (`BenchApp`, button at the top): `services/settings_service.py`. Only fields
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
- Look: `STYLE` from `app.py` (Flowbite-like CSS scoped to `.kct-app`), blocks from
  `services/presentation/notebook.py` (`banner`, `notice`, `Progress`, badges), ING colours.
- `KctApp` shows tabs that are not ready yet greyed out, marked "soon".
- After changing app code, the user must restart the kernel; say so.
