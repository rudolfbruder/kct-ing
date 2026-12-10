# 01: The parsing agent and the results notebook

**What it adds**
- A chat agent (Google ADK) over the bucket's `<domain>/<case>/<files>`: it lists the domains,
  then the cases of a domain, shows per case which PDFs are parsed (✅ parsed, ⬜ not parsed),
  parses a case after the user agrees, shows a summary with ✅ / ❌ per file and links to the
  bucket (login needed), and copies files to the machine on request.
  `./kct.sh agent` (console) and `./kct.sh agent-web` (browser, 127.0.0.1 only).
- Two actions, two queries and one repository method behind it, usable without the agent.
- Notebook `02_evidence_results.ipynb`: reads what was parsed from BigQuery.

**What it does not change:** the parser, the JSON contract, the BigQuery tables (no migration).

**Needs at ING:** `google-adk` installed (`pip install google-adk==2.16.0`), Vertex AI usable
from the Workbench, the bucket and BigQuery already working.

Paths below are as in the ZIP. Map `app/` to where it is at ING (see README step 2).

## Step 0: Unzip once

```bash
mkdir -p /tmp/kct-zip && unzip -q <the zip> -d /tmp/kct-zip
Z=/tmp/kct-zip/<top folder of the zip>            # the folder that has kct.sh
```
Every "copy" below is `cp "$Z/<path>" <ING path>` (make the folder first with `mkdir -p`).

## Step 1: Copy these files (new, nothing to merge)

| From the ZIP | What it is |
|---|---|
| `app/Domain/Evidence/Data/evidence_status.py` | DTOs: `ParsedFileData`, `FileStatusData`, `CaseStatusData`, `DomainStatusData`, `FileParseOutcomeData` |
| `app/Domain/Evidence/Actions/parse_case.py` | `ParseCase.execute(domain, case_id, only_new)`: one failure does not stop the rest |
| `app/Domain/Evidence/Actions/download_evidence.py` | `DownloadEvidence`: copy a PDF + its `.structure/` folder to `<storage>/downloads/` |
| `app/Domain/Evidence/Agents/__init__.py` | empty |
| `app/Domain/Evidence/Agents/parsing_agent_tools.py` | the 5 tools (`list_domains`, `list_cases`, `case_status`, `parse_case`, `download`), plain methods returning dicts with icons and links |
| `app/Domain/Evidence/Agents/parsing_agent.py` | builds the ADK `Agent` |
| `app/Support/links.py` | browser links that need a Google login (no signed URLs) |
| `agents/kct_parsing/__init__.py`, `agents/kct_parsing/agent.py` | the folder ADK loads (`root_agent`); keep it at the project root, next to `kct.sh` |
| `prompts/kct_parsing_agent.md` | the agent's instruction; keep at the project root |
| `notebooks/02_evidence_results.ipynb` | read results from BigQuery |
| `tests/Feature/Evidence/test_parse_case.py` | tests |
| `tests/Feature/Evidence/Agents/__init__.py`, `.../test_parsing_agent_tools.py` | tests |
| `tests/Unit/Support/test_links.py` | tests |
| `openspec/changes/parsing-agent/` (whole folder) | the spec of this change |

After copying, fix in each copied file:
- **Imports** to the ING layout.
- **`agents/kct_parsing/agent.py`**: `ROOT = Path(__file__).resolve().parents[2]` must be the
  project root (the folder with `kct.sh`). If the code is imported as `src.app...`, also make
  sure `ROOT` (or `ROOT / "src"`) is on `sys.path`, as the other entry points at ING do.
- **`app/Domain/Evidence/Agents/parsing_agent.py`**: `PROMPT = Path(__file__).resolve().parents[4] / "prompts" / ...`
  counts folders up to the project root. With an extra `src/` it is `parents[5]`. Check:
  `python -c "from <path>.parsing_agent import PROMPT; print(PROMPT.is_file())"` prints `True`.

## Step 2: Change these files (merge into the ING version)

### 2.1 `app/Domain/Evidence/Contracts/parse_result_repository.py`
Add the import and one abstract method:
```python
from app.Domain.Evidence.Data.evidence_status import ParsedFileData

    @abstractmethod
    def parsed_files(self) -> List[ParsedFileData]:
        """The newest parse of every file, without the JSON, sorted by file."""
```

### 2.2 `app/Domain/Evidence/Services/memory_parse_result_repository.py`
```python
from app.Domain.Evidence.Data.evidence_status import ParsedFileData

    def parsed_files(self) -> List[ParsedFileData]:
        newest = {}
        for r in self.results:              # saved oldest first, so the last one of each file stays
            newest[r.file] = ParsedFileData(case_id=r.case_id, file=r.file, output_uri=r.output_uri,
                                            parsed_at=r.parsed_at)
        return [newest[file] for file in sorted(newest)]
```

### 2.3 `app/Domain/Evidence/Services/bigquery_parse_result_repository.py`
Reads only the small columns (BigQuery bills by columns read; never read `document` here).
```python
from app.Domain.Evidence.Data.evidence_status import ParsedFileData

    def parsed_files(self) -> List[ParsedFileData]:
        # Only the small columns: BigQuery charges by the columns read, and the JSON is the big one.
        query = (f"SELECT case_id, file, output_uri, parsed_at FROM `{self.table_id}` WHERE TRUE "
                 f"QUALIFY ROW_NUMBER() OVER (PARTITION BY file ORDER BY parsed_at DESC) = 1 ORDER BY file")
        return [ParsedFileData(case_id=row["case_id"], file=row["file"], output_uri=row["output_uri"],
                               parsed_at=row["parsed_at"].isoformat())
                for row in self.client.query(query).result()]
```
If ING renamed the table property or the client, use theirs. If ING has more implementations
of `ParseResultRepository`, each needs `parsed_files()`.

### 2.4 `app/Domain/Evidence/Queries/evidence_queries.py`
Imports: `from typing import Dict, List` and
`from app.Domain.Evidence.Data.evidence_status import CaseStatusData, DomainStatusData, FileStatusData, ParsedFileData`.
Add these methods to `EvidenceQueries` (they use the existing `files(prefix)`, `self.storage`,
`self.repository`; use the ING names if they differ). The bucket is read as
`<domain>/<case>/<files>`; if the real bucket has another depth, change only `_tree()`.
```python
    def domains(self) -> List[DomainStatusData]:
        parsed = self._parsed_by_file()
        return [DomainStatusData(domain=domain, cases=self._cases(domain, cases, parsed))
                for domain, cases in sorted(self._tree("").items())]

    def cases(self, domain: str) -> List[CaseStatusData]:
        domain = domain.strip("/")
        cases = self._tree(domain + "/").get(domain, {})
        return self._cases(domain, cases, self._parsed_by_file())

    def case(self, domain: str, case_id: str) -> CaseStatusData:
        domain, case_id = domain.strip("/"), case_id.strip("/")
        paths = self._tree(f"{domain}/{case_id}/").get(domain, {}).get(case_id, [])
        parsed = self._parsed_by_file()
        return CaseStatusData(domain=domain, case_id=case_id, files=[self._status(p, parsed) for p in paths])

    def _tree(self, prefix: str) -> Dict[str, Dict[str, List[str]]]:
        """{domain: {case: [paths]}} of the parseable files under the prefix."""
        tree: Dict[str, Dict[str, List[str]]] = {}
        for path in self.files(prefix):
            parts = path.split("/")
            if len(parts) < 3:
                continue                    # a case file is <domain>/<case>/<file>; others belong to no case
            tree.setdefault(parts[0], {}).setdefault(parts[1], []).append(path)
        return tree

    def _cases(self, domain: str, cases: Dict[str, List[str]],
               parsed: Dict[str, ParsedFileData]) -> List[CaseStatusData]:
        return [CaseStatusData(domain=domain, case_id=case_id, files=[self._status(p, parsed) for p in paths])
                for case_id, paths in sorted(cases.items())]

    def _parsed_by_file(self) -> Dict[str, ParsedFileData]:
        return {p.file: p for p in self.repository.parsed_files()}

    def _status(self, path: str, parsed: Dict[str, ParsedFileData]) -> FileStatusData:
        status = FileStatusData(file=path, file_uri=self.storage.uri(path))
        last = parsed.get(path)
        if last is None:
            return status
        return status.model_copy(update={"parsed_at": last.parsed_at, "output_uri": last.output_uri})
```
Add to the module docstring: `domains()`, `cases("IAM")`, `case("IAM", "KC-0472")`.

### 2.5 `app/Support/config.py`
Two fields on `Settings`, one property, two lines in `settings()`:
```python
    # The parsing agent (agents/kct_parsing): which Gemini model, and the Vertex AI region.
    agent_model: str
    vertex_location: str

    @property
    def downloads_dir(self) -> Path:
        return self.storage_root / "downloads"

        agent_model=env("KCT_AGENT_MODEL", "gemini-2.5-flash"),
        vertex_location=env("KCT_VERTEX_LOCATION", "europe-west4"),
```
If anything else builds `Settings(...)` directly (search `Settings(`), add the two fields there too.

### 2.6 `app/Providers/evidence_service_provider.py`
Imports `DownloadEvidence`, `ParseCase`; two fields on `EvidenceDomain`; build them in `register()`:
```python
    parse_case: ParseCase              # kct.evidence.parse_case.execute("IAM", "KC-0472")
    download_evidence: DownloadEvidence  # kct.evidence.download_evidence.execute("IAM/KC-0472/EV-07.pdf")

    queries = EvidenceQueries(parsers, storage, results)
    parse_evidence = ParseEvidence(parsers, storage, results)
    return EvidenceDomain(storage=storage, results=results, parsers=parsers, queries=queries,
                          parse_evidence=parse_evidence,
                          parse_case=ParseCase(queries, parse_evidence),
                          download_evidence=DownloadEvidence(storage, config.downloads_dir))
```
Keep any other fields ING added to `EvidenceDomain`.

### 2.7 `kct.sh`
Two commands in the `case`, two lines in the help comment at the top (and widen the `sed -n` range
that prints the help by 2 lines):
```bash
#   ./kct.sh agent         chat with the parsing agent in the console (adk run)
#   ./kct.sh agent-web [port]  the same agent in the browser, on this machine only (adk web, port 8001)

  agent)
    # Sessions, artifacts and memory stay in this process: nothing of the chat is stored.
    adk run --session_service_uri memory:// --artifact_service_uri memory:// \
      --memory_service_uri memory:// agents/kct_parsing ;;
  agent-web)
    # adk web has no login: it listens on this machine only (127.0.0.1), never on the network.
    adk web --host 127.0.0.1 --port "${2:-8001}" --session_service_uri memory:// \
      --artifact_service_uri memory:// --memory_service_uri memory:// agents ;;
```
Keep `memory://` and `127.0.0.1`: without them ADK may store chats or try Vertex AI sessions,
and `adk web` has no login.

### 2.8 `requirements.txt`
```
google-adk==2.16.0             # the parsing agent: ./kct.sh agent (brings google-genai; Apache-2.0)
```

### 2.9 `.env.example`
```
# The parsing agent (./kct.sh agent): the Gemini model and the Vertex AI region (EU)
# KCT_AGENT_MODEL=gemini-2.5-flash
# KCT_VERTEX_LOCATION=europe-west4
# Without Vertex AI (for example on your own computer), a Gemini API key instead:
# GOOGLE_GENAI_USE_VERTEXAI=FALSE
# GOOGLE_API_KEY=
```
And note that downloads go to `<storage>/downloads`. `storage/` must stay in `.gitignore`.

### 2.10 Tests: `tests/Unit/Domain/Evidence/test_storage_drivers.py`
Add to the BigQuery repository test class (needs `datetime`, `timezone`, `mock` already imported there):
```python
    def test_reads_the_newest_parse_of_every_file_without_the_json(self) -> None:
        row = {"case_id": "KC-1", "file": "KC-1/a.pdf", "output_uri": "gs://b/KC-1/a.structure/structure.json",
               "parsed_at": datetime(2026, 12, 9, 10, tzinfo=timezone.utc)}
        client = mock.MagicMock()
        client.query.return_value.result.return_value = [row]
        [parsed] = BigQueryParseResultRepository("project.kct", "evidences", client=client).parsed_files()
        self.assertEqual((parsed.file, parsed.parsed_at), ("KC-1/a.pdf", "2026-12-09T10:00:00+00:00"))
        sql = client.query.call_args.args[0]
        self.assertNotIn("document", sql)
        self.assertIn("PARTITION BY file", sql)
```
The copied tests use `tests/support.py` (`clean_settings`, `evidence_domain`) and
`tests/sample_pdf.py` (`sample_pdf`); use the ING equivalents if they were renamed.

## Step 3: Docs (short)

- `README.md`: under "Use it", the two `./kct.sh agent` commands, the `<domain>/<case>/<files>`
  layout, the icons, that links need a Google login and `download` copies to
  `storage/downloads/`; the notebook `02_evidence_results`; and in the code example
  `queries.domains()`, `parse_case.execute("IAM", "KC-0472")`, `download_evidence.execute("IAM/KC-0472/EV-07.pdf")`.
- `AGENTS.md` layout: `Agents/` (the parsing agent and its tools), `agents/kct_parsing/`, the new actions and queries.
- `.ai/guidelines/architecture.md`: `Agents/` folder; `agents/<name>/agent.py` is the folder ADK
  loads; `prompts/<agent name>.md` is the instruction.
- `.ai/guidelines/notebooks-and-apps.md`: notebook `02_evidence_results` (read only, via `kct.evidence.queries`).

## Step 4: Check

```bash
python -m unittest discover tests            # all green; the agent test is skipped without google-adk
python scripts/run_notebooks.py              # every notebook, incl. 02_evidence_results
openspec validate --all --strict             # if openspec is installed
python -c "import agents.kct_parsing.agent as a; print([t.__name__ for t in a.root_agent.tools])"
# -> ['list_domains', 'list_cases', 'case_status', 'parse_case', 'download']
```

Then on the Workbench with the real `.env` (bucket, BigQuery, Vertex AI):
```bash
./kct.sh agent
[user]: hi                             # numbered domains: cases, "2 ✅ parsed, 5 ⬜ not parsed"
[user]: 1                              # numbered cases of that domain
[user]: 3                              # files of the case: ✅ / ⬜, date; asks what to parse
[user]: the new ones                   # lists the files and asks; nothing parsed yet
[user]: yes                            # summary "4 ✅ parsed, 1 ❌ failed", per file icon + links
[user]: download EV-07.pdf             # path under storage/downloads/, open in JupyterLab
```
Check in BigQuery that new rows are in `evidences`, and that `.structure/` folders appeared in the bucket.

## If something fails

| Error | Cause and fix |
|---|---|
| `No module named google.adk` | `pip install google-adk==2.16.0` |
| `Model ... not found` / 404 from Vertex | the model is not offered in that region: set `KCT_AGENT_MODEL` / `KCT_VERTEX_LOCATION` |
| `Permission denied` / 403 on Vertex | the Workbench service account needs `Vertex AI User` (`roles/aiplatform.user`) |
| `Project ... not set` | set `KCT_PROJECT_ID` in `.env` |
| `TypeError: __init__() missing ... agent_model` | something builds `Settings(...)` directly: add the two fields (2.5) |
| `Can't instantiate abstract class ... parsed_files` | an ING repository implementation lacks `parsed_files()` (2.3) |
| ADK asks about or writes `.adk/` | `kct.sh` lost the `memory://` flags (2.7) |
| Prompt file not found | `PROMPT` in `parsing_agent.py` counts the wrong number of folders (Step 1) |
| No domains or cases listed | the bucket is not `<domain>/<case>/<file>.pdf`: check with `gcloud storage ls gs://<bucket>/*/*/`, then adapt `_tree()` (2.4) |
| Icons show as `?` or boxes | the terminal font has no emoji; the text after the icon is still right |
