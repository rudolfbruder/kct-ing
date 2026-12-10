# Deployment manuals

For an AI coding assistant that works on the KCT copy at ING and gets a ZIP of this repository.

The ING copy has moved on from this repository: the application code is under `src/` there,
and some bugs were fixed there that are not here. So **never copy the ZIP over the ING
project**. Each manual says which files to copy as they are, which files to change by hand
(merge the intent into the ING version), and how to check the result.

## Save tokens: the rules

- **Copy files with the shell, never by reading and retyping them.** Unzip once, then
  `cp` each file the manual lists. Reading a file into the chat and writing it back costs its
  size twice; `cp` costs nothing. Open a copied file only to fix its imports, and only with a
  search (`grep -n "^from\|^import" <file>`), not by reading it all.
- **Read only this README and the one manual.** Do not read the ZIP's `README.md`, `AGENTS.md`,
  `.ai/guidelines/`, `openspec/` or tests to "understand the project": the manual has what you need.
- **Edit existing files with small, exact edits** (the code blocks in the manual), not by
  rewriting the file.
- **Find files with `find` / `grep -rn`**, not by listing and opening folders.
- **Run the full checks once at the end.** While working, run only the new tests
  (`python -m unittest tests.Feature.Evidence.test_parse_case`).
- **Show only the last lines of long output** (`| tail -20`).
- **Do not explain or summarise** what you changed beyond one line per file at the end.

## How to use a manual

1. Read only the manual of the feature, not the whole ZIP. It lists every file you need.
2. Find out where things live in the ING copy, once, before you start:
   ```bash
   ls src/ && find src -name "evidence_service_provider.py" -o -name "config.py" -o -name "evidence_queries.py"
   ```
   Then map each path of the manual: `app/...` here is usually `src/app/...` or `src/...` at ING.
   Fix the imports to match (`from app.Domain...` may be `from src.app.Domain...` at ING;
   copy the import style of the files next to it).
3. "Copy" files: `cp` them from the unzipped ZIP (for example to `/tmp/kct-zip/`), then fix
   only the imports and paths.
4. "Change" files: open the ING file, add what the manual shows. Do not replace the file;
   it may hold ING fixes.
5. Run the checks at the end of the manual. Do not commit if they fail.
6. Never copy `.env`, `storage/`, evidence, keys or logs from anywhere.

## Manuals

| Manual | What it adds |
|---|---|
| [01-parsing-agent.md](01-parsing-agent.md) | The parsing agent (ADK) in the terminal: domains > cases > PDFs, ✅/❌/⬜ status, parse a case after confirmation, bucket links, downloads; plus notebook `02_evidence_results` |
