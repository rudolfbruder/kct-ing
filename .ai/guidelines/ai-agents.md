# AI agents and providers

## An agent is one job for a model

`app/Domain/Ai/Agents/agent.py` (`Agent`), most agents extend `PromptFileAgent`
(`services/control_testing/agents/prompt_file_agent.py`):

```python
class BenchVerdictAgent(PromptFileAgent):
    name = "bench_verdict"              # instructions: prompts/bench_verdict.md
    output_schema = BenchVerdict        # pydantic model; the answer is validated against it

    @property
    def max_tokens(self) -> int:        # a property when it comes from settings
        return settings().verdict_max_tokens
```

`response = Agent().prompt(text, attachments=[Document, ...])`; `response.structured` is the
validated model, `response.usage` the tokens.

A new agent needs, in one commit:

1. the class in `services/<domain>/agents/`;
2. its instructions in `prompts/<name>.md` (plain English, numbered rules, the output fields
   explained);
3. a fake answer in `tests/fixtures/fake_ai/<name>.json` that validates against the schema;
4. tests with the fake AI.

## Rules for prompts and answers

- Instructions live in `prompts/`, never in Python strings. The request text (built in the
  service) carries the case data: titles of the documents sent, the steps as JSON.
- Answers are structured (`output_schema`). Ask for exact quotes and references, never for
  free text the code has to parse.
- The model's output is checked, not trusted: references (`services/assessment/references.py`),
  quotes (`app/Domain/Bench/Services/quote_checker.py`), unknown step references dropped and logged.
- An answer cut at `max_tokens` raises `AiOutputTruncatedError`; an answer that does not
  match the schema raises `AiInvalidOutputError`. Raise the agent's limit, do not hide the error.
- `temperature` defaults to `KCT_TEMPERATURE` (0).

## Providers (`KCT_AI_PROVIDER`)

| Name | What | File |
|---|---|---|
| `fake` | Answers from `tests/fixtures/fake_ai/` (default in tests) | `providers/fake.py` |
| `gemini` | Gemini on Vertex AI (`google-genai`, `KCT_PROJECT_ID`, `KCT_LOCATION`) | `providers/gemini.py` |
| `anthropic` | Claude on Vertex AI or the Anthropic API (`KCT_ANTHROPIC_PLATFORM`) | `providers/anthropic.py` |
| `replay` | Recorded real answers (`KCT_AI_REPLAY`, `demo/recordings/`) | `providers/replay.py` |

- `KCT_AI_RECORD=<name>` with a real provider also saves every answer, for replay in demos.
  Recordings hold the model's text only, never the documents.
- `app/Domain/Ai/Services/provider_manager.py` builds providers lazily, so a missing SDK only fails when used.
- `KCT_FAKE_DELAY="1-3"` makes the fake wait like a real model (for the apps' loaders).

## Attachments

`Document(data, title, mime_type)` (`app/Domain/Ai/Data/attachments.py`). Models read PDF, text
(`.md`, `.txt`, `.csv`) and images. Everything else is converted first (see `evidence.md`).
The title is what the model cites, so keep titles unique and meaningful.

## Cost

Each run stores tokens; `KCT_PRICE_INPUT_PER_MTOK` / `KCT_PRICE_OUTPUT_PER_MTOK` give a cost.
Never call a real model from tests or notebooks run by `scripts/run_notebooks.py`.
