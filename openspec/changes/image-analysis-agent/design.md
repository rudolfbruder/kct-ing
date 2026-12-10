# Design

## Context

- Parsing is `ParseEvidence.execute(case_id, path)` (`app/Domain/Evidence/Actions/parse_evidence.py`).
  It writes `KC-0472/EV-07.structure/structure.json` plus `images/p<page>_<n>.<ext>` and, for
  embedded PDFs, `attachments/<n>_<stem>/images/...`. It empties that folder first.
- Image blocks are `ImageBlockData(id, file, bbox)`; `file` is relative to `structure.json`
  and `None` when pypdf could not decode the picture
  (`app/Domain/Evidence/Data/structured_document.py`). Pages have `width`/`height` in points.
- Storage and results sit behind `EvidenceStorage` and `ParseResultRepository`, picked in
  `app/Providers/evidence_service_provider.py` from `KCT_EVIDENCE_DRIVER` and
  `KCT_RESULTS_DRIVER`. Settings are `app/Support/config.py`.
- There is no AI code on this branch; `prompts/` does not exist yet. ADK is installed on the
  bank's Workbench machine, not yet in `requirements.txt`.

## Goals / Non-Goals

**Goals:**
- One analysis per picture, with a fixed JSON shape, testable without the cloud.
- The console agent is a thin front: the same action can later get a batch command or an
  app button without touching the analysis.

**Non-Goals:**
- Letting the model decide which pictures to look at, or chain its own steps.
- Exact repeatability: model answers can vary between runs (see Risks).

## Decisions

### 1. The analysis is an action; the ADK agent only calls it
`AnalyseEvidenceImages.execute(case_id, path)` in `app/Domain/Evidence/Actions/` does the
work: read `structure.json`, pick pictures, call the analyser per distinct picture, write
`image_analysis.json`, save the records. The ADK agent (`agents/kct_images/agent.py`,
`root_agent`) has three tools that call actions and queries only:
`list_parsed_files(case_id)`, `analyse_pictures(case_id, path)`,
`read_picture_analysis(case_id, path)`.

Rejected: letting the ADK chat agent look at the pictures itself. The output would be free
text, not a fixed shape; it could not be tested with a fake; and batch use later would need
a chat.

### 2. One model call per picture, with a response schema
A new contract `ImageAnalyser.analyse(image_bytes, mime_type) -> PictureFindingsData` with
`GeminiImageAnalyser` (google-genai client, `vertexai=True`, temperature 0, response schema =
the pydantic DTO) and `FakeImageAnalyser` for tests. The instruction is
`prompts/image_analysis.md`, read at start. The model returns kind, description,
`is_noise` with reason, text and key values in one answer; for noise, text and values are
dropped.

Rejected: an ADK `LlmAgent` with `output_schema` per picture. It adds a runner and session
per picture for no gain; google-genai is already a dependency of google-adk.
Rejected: two calls (classify, then extract). Doubles cost for real pictures; one call with
`is_noise` is enough.

### 3. Noise is filtered before the model where it is certain
Without a model call: same picture bytes (SHA-256) on more than one page of the file
(logos, letterheads), and pictures smaller than 57 points (2 cm) on both sides of the
image block's box. Everything else goes to the model, which can still mark noise.
Same bytes are analysed once and the finding is copied to every block (spec: "Same
picture is analysed once").

### 4. Output and records
- `image_analysis.json`: `ImageAnalysisData` (`schema: kct.image-analysis/1`, file, sha256 of
  the PDF, model, analysed_at, `pictures: [PictureAnalysisData]` with block_id, file,
  sha256, kind, description, skipped, skip_reason, error, text, values `[{name, value}]`).
  Described in `docs/contracts/image_analysis.v1.md`, JSON Schema next to it with a test
  that keeps them equal (like the evidence contract).
- Records: contract `ImageAnalysisRepository.save(case_id, analysis)` /
  `for_case(case_id)`, with `BigQueryImageAnalysisRepository` (table `image_analyses`,
  streaming insert, parameterised query) and `MemoryImageAnalysisRepository`, picked by the
  same `KCT_RESULTS_DRIVER`.
- Migration `database/migrations/008_create_image_analyses_table.sql`: case_id, file,
  block_id, picture_file, picture_sha256, kind, description, skipped BOOL, skip_reason,
  error, text, key_values JSON, model, analysed_at TIMESTAMP; partitioned by
  `DATE(analysed_at)`, clustered by `case_id`.
- Re-parsing already empties the `.structure/` folder, so the old `image_analysis.json`
  goes with it; no change to `ParseEvidence` is needed.

### 5. Where it lives and how it is wired
Same `Evidence` domain (it reads evidence output). The provider builds
`analyse_images` and its query and adds them to `EvidenceDomain`; the analyser is built
lazily so `boot()` works without google-genai installed. The ADK folder imports
`bootstrap.app.boot()` so the agent uses the same settings and storage.

Settings (`.env`): `KCT_IMAGE_MODEL` (default `gemini-2.5-flash`), `KCT_AGENT_MODEL` (default
`gemini-2.5-flash`), `KCT_VERTEX_LOCATION` (default `europe-west4`), project from
`KCT_PROJECT_ID`. The agent sets `GOOGLE_GENAI_USE_VERTEXAI=TRUE` and the project and
location for ADK from these.

Accepted picture types: PNG, JPEG, WEBP. Others (JPEG 2000, TIFF, JBIG2) are skipped with
reason `format not supported`.

### 6. Packages
`google-adk` and `google-genai` pinned in `requirements.txt` (Apache-2.0, pure Python).
`google-adk` pulls in many packages (Google Cloud libraries, OpenTelemetry, SQLAlchemy,
FastAPI); already approved and installed on the Workbench machine. Tests do not need them:
the fake analyser is used, and the agent test is skipped when `google.adk` is missing.

## Risks / Trade-offs

- [Pictures of C3 evidence go to Gemini] → Vertex AI in the bank's project, EU region only,
  no picture content in logs; confirm with the bank before use on real evidence.
- [Model answers vary and can be wrong, OCR can misread] → temperature 0, fixed schema,
  block id and picture file in every entry so a tester can check the picture; the parser
  output stays the source of truth.
- [Cost on files with many pictures] → noise filter before the model, one call per distinct
  picture; model name in `.env` to pick a cheaper or better one.
- [Large scans can be slow] → pictures are analysed one after another; the agent says how
  many are done. A batch command can add parallel calls later.
- [`google-adk` has many dependencies] → only the agent folder imports it; the rest of KCT
  runs without it.

## Migration Plan

1. Merge; install `requirements.txt` on the Workbench machine.
2. `./kct.sh migrate` creates `image_analyses` (008 only).
3. Set `KCT_IMAGE_MODEL` / `KCT_VERTEX_LOCATION` if the defaults do not suit.
4. `adk run agents/kct_images`.

Rollback: stop using the agent; the table and the JSON files can stay, nothing else reads them.

## Open Questions

- Which EU region the bank prefers for Vertex AI (default `europe-west4`); a setting, so it
  does not change the design.
