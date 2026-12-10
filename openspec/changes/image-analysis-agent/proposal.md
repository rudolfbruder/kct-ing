# Proposal

## Why

The PDF parser saves every picture of an evidence file but cannot read it: scanned pages,
screenshots of systems and stamped approvals come out as image blocks without text. Much of
the evidence that matters for a control test (who approved, when, which setting) is only in
those pictures, so testers still have to open them one by one.

## What Changes

- A new step after parsing reads the pictures of one parsed evidence file and, for each
  picture, records what it shows (kind and a short description), all text in it, and the key
  values it holds (dates, user names, approvals, ticket ids, settings).
- Logos and decorations are recognised and skipped without a full analysis, to save cost.
- The result is written as `image_analysis.json` next to `structure.json`, and one row per
  picture goes to a new BigQuery table `image_analyses` (new migration).
- An ADK agent lets a tester run this from the console with `adk run` and ask about the
  results in plain language ("analyse the pictures of KC-0472/EV-07.pdf").
- The parser stays AI-free; parsing is unchanged. Re-parsing a file removes its old
  analysis, because the pictures may have changed.
- New packages: `google-adk` (Apache-2.0, pure Python, many Google Cloud dependencies) and
  `google-genai` (Apache-2.0, pure Python; already a dependency of `google-adk`).
- The JSON contract of parsed evidence does not change. A new contract
  `kct.image-analysis/1` describes `image_analysis.json`.
- Out of scope: a batch command, a button in the Jupyter app, analysing pictures inside
  Word or Excel files, and using the analysis in the effectiveness check.

## Capabilities

### New Capabilities
- `evidence-image-analysis`: reading the pictures of a parsed evidence file with an AI
  model, the image analysis JSON, its BigQuery record, and the console agent that runs it.

### Modified Capabilities
- `bigquery-migrations`: the list of KCT tables gains `image_analyses`.

## Impact

- Code: a new action, a new contract with a Gemini implementation and a fake for tests, a
  results repository (BigQuery and memory), the ADK agent folder, a prompt file in
  `prompts/`, settings for the model and Vertex AI region.
- Data: pictures of C3 evidence are sent to Gemini on Vertex AI in an EU region, inside the
  bank's Google Cloud project. This needs the bank's confirmation before use on real
  evidence.
- BigQuery: migration `008_create_image_analyses_table.sql`; run `./kct.sh migrate`.
- Cost: one model call per distinct picture that is not skipped.
- Docs: README, AGENTS.md, `.env.example`, `docs/contracts/image_analysis.v1.md`, and a
  guideline for agents.
