# Tasks

## 1. Reads and actions

- [x] 1.1 `ParsedFileData`, `FileStatusData`, `CaseStatusData`, `FileParseOutcomeData` in `Data/evidence_status.py`
- [x] 1.2 `ParseResultRepository.parsed_files()` for BigQuery (small columns only) and memory; unit test with a mocked client
- [x] 1.3 `EvidenceQueries.domains()`, `cases(domain)`, `case(domain, case_id)` (`<domain>/<case>/<files>`); feature tests
- [x] 1.4 `ParseCase` (only new or all, one failure does not stop the rest) and `DownloadEvidence`; registered in the provider; feature tests

## 2. Agent

- [x] 2.1 `app/Support/links.py` (login links, nothing for a local folder); unit test
- [x] 2.2 `ParsingAgentTools` with confirmation in `parse_case` and errors as `{"error": ...}`; feature tests
- [x] 2.3 `parsing_agent()`, `prompts/kct_parsing_agent.md`, `agents/kct_parsing/`; test that ADK sees the five tools (skipped without google-adk); icons and summaries made in code
- [x] 2.4 `./kct.sh agent` and `agent-web` (memory only, 127.0.0.1); `google-adk` pinned; settings in `.env.example`

## 3. Docs and checks

- [x] 3.1 README, AGENTS.md, architecture guideline
- [x] 3.2 `python -m unittest discover tests` and `python scripts/run_notebooks.py` pass
- [ ] 3.3 Try it on the Workbench with the real bucket, BigQuery and Vertex AI
