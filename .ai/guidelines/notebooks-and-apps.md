# Notebooks and the Jupyter app

The ING machine has Jupyter but cannot open a web page, so the user interface runs inside a
notebook with `ipywidgets`.

## Notebooks (`notebooks/`, numbered)

- `01_evidence_to_json`: list a case's PDFs, parse one, look at the JSON tree, the results of
  the case, and the app (`StructureApp`) in the last cell.
- `02_evidence_results`: read what was parsed for a case (BigQuery `evidences`, through
  `kct.evidence.queries`): every parse, the newest JSON of each file, its tables and pictures.
  Read only.
- The first cell is Markdown: **What it does**, **Why**, **How to use**.
- The setup cell finds the project folder, `os.chdir` to it, puts it on `sys.path`, then
  `kct = boot()`. Cells call actions and queries; they never build services themselves.
- Settings the user may change are plain variables at the top of a cell (`CASE_ID`, `FOLDER`).
- Must run top to bottom on a temporary local folder (`scripts/run_notebooks.py`).
- Commit without outputs.

## The app (`app/Presentation/structure_viewer.py`)

`StructureApp(kct.evidence)`: folder, **List files**, pick files, case id, **Parse selected**;
shows a one-line summary and the JSON with Jupyter's own viewer (`IPython.display.JSON`).
No hand-made HTML: if Jupyter or a package can show it, use that.

- Every button calls a plain public method (`list_files`, `parse_selected`); tests drive the
  methods, not clicks.
- No logic in the app beyond showing things: the action decides.
- Errors are shown in the app in red, never as a crash of the notebook; one bad file does not
  stop the others.
- After changing app code, the user must restart the kernel; say so.
