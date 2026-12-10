# Proposal

## Why

Parsing a case today means opening the notebook, listing a folder and clicking through files,
or calling the API one file at a time. Nothing shows which cases have evidence that is not
parsed yet. Testers want one place that lists the cases, says what is parsed, parses the rest
after they agree, and gives them the results and links. It is also the first ADK agent in KCT,
on a job with no AI risk: the parser stays AI-free and the model only picks the tools.

## What Changes

- New reads: the bucket as domains, cases and files (`<domain>/<case>/<file>.pdf`), each PDF
  parsed or not, and the newest parse of every file without its JSON (a cheap BigQuery query).
- New actions: parse every PDF of a case (only the new ones, or all again), one file failing
  does not stop the others; copy a PDF and its parse output to the machine (`storage/downloads`).
- A console agent (`./kct.sh agent`, ADK `adk run`) and the same agent in the browser on the
  machine only (`./kct.sh agent-web`, `adk web` on 127.0.0.1) with five tools: list domains,
  list cases, case status, parse case (asks first), download. Summaries and icons
  (✅ parsed, ❌ failed, ⬜ not parsed) are made in code.
- Links: `gs://` paths, and browser links that need a Google login with read access to the
  bucket (`storage.cloud.google.com`, Cloud Console folder). No signed or public links.
- Chats are not stored: sessions, artifacts and memory stay in the process (`memory://`).
- New package: `google-adk` (Apache-2.0, brings `google-genai` and many Google Cloud libraries).
- New settings: `KCT_AGENT_MODEL` (default `gemini-2.5-flash`), `KCT_VERTEX_LOCATION`
  (default `europe-west4`).
- The JSON contract and the BigQuery tables do not change.
- Out of scope: failed parses in BigQuery, picture analysis (change `image-analysis-agent`),
  the effectiveness check.

## Capabilities

### New Capabilities
- `evidence-parsing-agent`: case status, parsing a whole case, downloads, links, and the agent.

### Modified Capabilities
- none

## Impact

- Code: `app/Domain/Evidence/` (Data `evidence_status.py`, Actions `parse_case.py`,
  `download_evidence.py`, Agents `parsing_agent.py`, `parsing_agent_tools.py`, new query
  methods, `parsed_files()` on the results repository), `app/Support/links.py`,
  `agents/kct_parsing/`, `prompts/kct_parsing_agent.md`, `kct.sh`.
- The model gets case ids, file names, dates and links, never the evidence content.
