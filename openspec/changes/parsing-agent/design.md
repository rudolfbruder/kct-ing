# Design

## Context

`ParseEvidence.execute(case_id, path)` parses one file, writes `<name>.structure/` next to it
and adds a row to `evidences`. `EvidenceQueries` lists files and reads results by case.
ADK (`google-adk`) is installed on the Workbench machine.

## Decisions

### 1. The tools are a plain class; the agent is a thin wrapper
`ParsingAgentTools(evidence)` has five methods returning dicts. ADK offers bound methods as
tools (name, arguments and docstring). The tests call the methods directly, without ADK or a
model. `parsing_agent()` only builds `Agent(model, instruction, tools)`;
`agents/kct_parsing/agent.py` is the folder ADK loads.

### 2. Confirmation is inside the tool
`parse_case(confirmed=False)` only returns the files it would parse. Even if the model skips
the question, nothing is parsed until a call with `confirmed=True`. Works the same in
`adk run` and `adk web`, whatever the ADK version.

### 3. Domains and cases are folders
Nothing fills the `cases` table yet, so they come from the bucket: `IAM/KC-0472/EV-07.pdf` is
case `KC-0472` of domain `IAM` (everything deeper under the case folder belongs to the case).
Files with fewer than two folders belong to no case. Results are recorded with the case folder
name as `case_id`, as for single files.

### 3b. Icons, counts and links are made in code
The tools return `summary` lines and an `icon` per file (✅ ❌ ⬜); the model only shows them,
so it cannot miscount.

### 4. Parsed or not comes from one cheap query
`parsed_files()` reads only `case_id, file, output_uri, parsed_at`, newest per file
(`QUALIFY ROW_NUMBER()`). BigQuery charges by columns read; the JSON column is never read.

### 5. Links need a login; downloads stay inside the bank
Browser links are `https://storage.cloud.google.com/<bucket>/<path>`: Google checks the login
and the bucket rights on every click. Where the browser is blocked, `download` copies the files
to `storage/downloads/` with the machine's login; JupyterLab shows them. No signed URLs: anyone
holding one could download C3 evidence.

### 6. Nothing of the chat is stored
`./kct.sh agent` and `agent-web` pass `memory://` for sessions, artifacts and memory, so ADK
neither writes `.adk/` files nor connects to Vertex AI sessions. `adk web` has no login, so it
listens on 127.0.0.1 only.

## Risks / Trade-offs

- [The model can word things wrong] → it only relays tool output; links and counts come from code.
- [A failed file is not recorded] → shown in the chat and the log; storing it needs a migration.
- [`google-adk` pulls many packages] → only the agent imports it; tests skip the agent test without it.
