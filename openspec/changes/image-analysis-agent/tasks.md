# Tasks

## 1. Packages and settings

- [ ] 1.1 Pin `google-adk` and `google-genai` in `requirements.txt` with a comment on licence and why; verify `uv pip install -r requirements.txt` succeeds in `.venv` and `python -c "import google.adk, google.genai"` works
- [ ] 1.2 Add `image_model`, `agent_model`, `vertex_location` to `Settings` in `app/Support/config.py` from `KCT_IMAGE_MODEL`, `KCT_AGENT_MODEL`, `KCT_VERTEX_LOCATION` (defaults `gemini-2.5-flash`, `gemini-2.5-flash`, `europe-west4`); document them in `.env.example`; verify with a unit test of the defaults

## 2. Contract and data

- [ ] 2.1 Add `PictureFindingsData` (model answer: kind, description, is_noise, noise_reason, text, values), `PictureAnalysisData` and `ImageAnalysisData` (`kct.image-analysis/1`) in `app/Domain/Evidence/Data/image_analysis.py`; verify a unit test builds and dumps one analysis
- [ ] 2.2 Write `docs/contracts/image_analysis.v1.md` and generate `image_analysis.v1.json`; add a contract test like `test_evidence_structure_contract.py`; verify it passes
- [ ] 2.3 Add contract `ImageAnalyser` in `app/Domain/Evidence/Contracts/image_analyser.py` and `FakeImageAnalyser` (answers from a dict by picture SHA-256, can raise for one picture) in `tests/support.py`; verify it is used by the tests in group 3

## 3. Analysis action

- [ ] 3.1 Add `AnalyseEvidenceImages.execute(case_id, path)`: read `structure.json` (clear error when missing), collect image blocks of the document and its embedded documents with their files; verify a feature test with `tests/sample_pdf.py` lists every picture block with its block id
- [ ] 3.2 Skip noise before the model: bytes repeated on several pages, box smaller than 57 points on both sides, no saved file, format other than PNG/JPEG/WEBP, each with its reason; verify unit tests per reason and that the fake analyser is not called for them
- [ ] 3.3 Call the analyser once per distinct picture SHA-256, copy the finding to every block, mark model noise as skipped, record a model error per picture and continue; verify tests for the repeated screenshot, model noise and one failing picture
- [ ] 3.4 Write `image_analysis.json` into the output folder, replacing an earlier one; verify a test that analyses twice and a test that re-parsing removes the file
- [ ] 3.5 Add `.ai/guidelines/image-analysis.md` (what is sent to the model, noise rules, how to change the prompt) and link it from AGENTS.md; verify the links resolve

## 4. Gemini analyser

- [ ] 4.1 Write `prompts/image_analysis.md`: plain-English instruction for kind, description, exact text, key values, noise; verify it states that text must be copied as written and values not guessed
- [ ] 4.2 Add `GeminiImageAnalyser` in `app/Domain/Evidence/Services/gemini_image_analyser.py` (google-genai, `vertexai=True`, project and location from settings, temperature 0, response schema `PictureFindingsData`, no picture content in logs); verify a unit test with a mocked client checks the request (model, location, schema, image part) and the parsed answer

## 5. Records in BigQuery

- [ ] 5.1 Add `database/migrations/008_create_image_analyses_table.sql`; verify the migrator test of real migrations still passes and `./kct.sh migrate --pretend` shows only 008 on a migrated dataset
- [ ] 5.2 Add contract `ImageAnalysisRepository` with `BigQueryImageAnalysisRepository` (one row per picture, streaming insert, parameterised `for_case`) and `MemoryImageAnalysisRepository`; verify unit tests with a mocked BigQuery client like `test_storage_drivers.py`
- [ ] 5.3 Wire analyser, repository, action and query in `app/Providers/evidence_service_provider.py` (analyser built lazily, results driver reused); verify `boot()` still works without google-genai imported and the feature test runs through `kct.evidence.analyse_images`
- [ ] 5.4 Update README (BigQuery tables, setup) and `openspec` docs that list tables; verify `openspec validate --all --strict` passes

## 6. Console agent

- [ ] 6.1 Add `agents/kct_images/__init__.py` and `agent.py` with `root_agent` (model from `KCT_AGENT_MODEL`, Vertex settings from `.env`, instruction `prompts/kct_images_agent.md`) and tools `list_parsed_files`, `analyse_pictures`, `read_picture_analysis` that only call actions and queries; verify a unit test (skipped without `google.adk`) that the agent loads with three tools
- [ ] 6.2 Write `prompts/kct_images_agent.md`: answer only from tool results, always name block ids, say when no picture holds the answer; verify the agent test checks the instruction is loaded
- [ ] 6.3 Add `./kct.sh agent` (runs `adk run agents/kct_images`) and a README section "Picture analysis in the console" with an example session; verify `./kct.sh help` lists it

## 7. Integration checks

- [ ] 7.1 Run `python -m unittest discover tests`, `python scripts/run_notebooks.py` and `openspec validate --all --strict`; all pass
- [ ] 7.2 On the Workbench machine: migrate, parse a fake sample PDF in the bucket, `./kct.sh agent`, ask "analyse the pictures of <case>/<file>"; verify `image_analysis.json` is next to `structure.json` and rows are in `image_analyses`

## Workflow follow-up

- Confirm with the bank that pictures of real evidence may be sent to Gemini on Vertex AI (EU) before using it on real cases.
- Archive the change after review (`/opsx:archive image-analysis-agent`).
