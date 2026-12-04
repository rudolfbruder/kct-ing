"""Provider tests with the network call replaced, using each SDK's real types."""
from __future__ import annotations

import importlib.util
import os
import unittest
from unittest import mock

from app.Domain.Ai.Data.attachments import Document
from app.Domain.Ai.Contracts.provider import ProviderRequest
from typing import List

from pydantic import BaseModel



class StepList(BaseModel):
    """A small output schema, as an agent would give."""
    steps: List[str]


REQUEST = ProviderRequest(
    agent="test_steps",
    instructions="System prompt",
    prompt="Produce the test steps.",
    attachments=[Document(data=b"%PDF-1.4", title="Control details: cd.pdf")],
    model="some-model",
    max_tokens=1000,
    temperature=0,
    output_schema=StepList,
)
ANSWER = '{"steps": []}'

# Converted evidence: an Excel workbook as Markdown text, and a picture from it.
MIXED = ProviderRequest(
    agent="test_steps",
    instructions="System prompt",
    prompt="Judge the evidence.",
    attachments=[
        Document(data=b"%PDF-1.4", title="ev-01.pdf"),
        Document(data="| Row | A |\n| 1 | ok |".encode(), title="ev-03.xlsx.md", mime_type="text/plain"),
        Document(data=b"\x89PNG\r\n", title="ev-03.xlsx_images/sheet3_image1.png", mime_type="image/png"),
    ],
    model="some-model",
    max_tokens=1000,
    temperature=0,
    output_schema=None,
)


def installed(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except ModuleNotFoundError:
        return False


@unittest.skipUnless(installed("google.genai"), "google-genai is not installed")
class GeminiProviderTest(unittest.TestCase):
    def setUp(self) -> None:
        from google.genai import types

        from app.Domain.Ai.Providers.gemini import GeminiProvider

        self.types = types
        with mock.patch("google.genai.Client"):
            self.provider = GeminiProvider(project="p", location="europe-west4")

    def answer(self, finish_reason):
        types = self.types
        return types.GenerateContentResponse(
            candidates=[
                types.Candidate(
                    content=types.Content(role="model", parts=[types.Part(text=ANSWER)]),
                    finish_reason=finish_reason,
                )
            ],
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=10, candidates_token_count=5
            ),
            model_version="gemini-2.5-pro-001",
        )

    def test_sends_documents_schema_and_limits(self) -> None:
        generate = self.provider.client.models.generate_content
        generate.return_value = self.answer(self.types.FinishReason.STOP)

        response = self.provider.prompt(REQUEST)

        call = generate.call_args.kwargs
        self.assertEqual(call["model"], "some-model")
        parts = call["contents"][0].parts
        self.assertEqual(parts[0].text, "Document: Control details: cd.pdf")
        self.assertEqual(parts[1].inline_data.mime_type, "application/pdf")
        self.assertEqual(parts[-1].text, "Produce the test steps.")
        self.assertEqual(call["config"].max_output_tokens, 1000)
        self.assertEqual(call["config"].response_mime_type, "application/json")
        self.assertEqual(call["config"].system_instruction, "System prompt")

        self.assertEqual(response.text, ANSWER)
        self.assertEqual((response.usage.input_tokens, response.usage.output_tokens), (10, 5))
        self.assertFalse(response.truncated)

    def test_sends_text_and_image_attachments(self) -> None:
        generate = self.provider.client.models.generate_content
        generate.return_value = self.answer(self.types.FinishReason.STOP)
        self.provider.prompt(MIXED)
        parts = generate.call_args.kwargs["contents"][0].parts
        mime_types = [p.inline_data.mime_type for p in parts if p.inline_data]
        self.assertEqual(mime_types, ["application/pdf", "text/plain", "image/png"])
        self.assertIn("Document: ev-03.xlsx.md", [p.text for p in parts])

    def test_reports_truncation(self) -> None:
        self.provider.client.models.generate_content.return_value = self.answer(
            self.types.FinishReason.MAX_TOKENS
        )
        self.assertTrue(self.provider.prompt(REQUEST).truncated)


@unittest.skipUnless(installed("anthropic"), "anthropic is not installed (only needed for Claude)")
class AnthropicProviderTest(unittest.TestCase):
    def setUp(self) -> None:
        from app.Domain.Ai.Providers.anthropic import AnthropicProvider

        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test"}):
            self.provider = AnthropicProvider(platform="api", project="", region="")

    def answer(self, stop_reason: str):
        from anthropic.types import Message

        return Message.model_validate(
            {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-opus-5-5",
                "content": [{"type": "text", "text": ANSWER}],
                "stop_reason": stop_reason,
                "stop_sequence": None,
                "usage": {"input_tokens": 10, "output_tokens": 5},
            }
        )

    def stream_returning(self, message):
        stream = mock.MagicMock()
        stream.__enter__.return_value.get_final_message.return_value = message
        return mock.patch.object(self.provider.client.messages, "stream", return_value=stream)

    def test_sends_documents_schema_and_limits(self) -> None:
        with self.stream_returning(self.answer("end_turn")) as stream:
            response = self.provider.prompt(REQUEST)

        call = stream.call_args.kwargs
        self.assertEqual(call["model"], "some-model")
        self.assertEqual(call["max_tokens"], 1000)
        self.assertEqual(call["system"], "System prompt")
        content = call["messages"][0]["content"]
        self.assertEqual(content[0]["type"], "document")
        self.assertEqual(content[0]["title"], "Control details: cd.pdf")
        self.assertEqual(content[-1], {"type": "text", "text": "Produce the test steps."})
        self.assertEqual(call["output_config"]["format"]["type"], "json_schema")

        self.assertEqual(response.text, ANSWER)
        self.assertEqual((response.usage.input_tokens, response.usage.output_tokens), (10, 5))
        self.assertFalse(response.truncated)

    def test_sends_text_and_image_attachments(self) -> None:
        with self.stream_returning(self.answer("end_turn")) as stream:
            self.provider.prompt(MIXED)
        content = stream.call_args.kwargs["messages"][0]["content"]
        self.assertEqual(content[0]["source"]["type"], "base64")                     # PDF
        self.assertEqual(content[1]["source"], {"type": "text", "media_type": "text/plain",
                                                "data": "| Row | A |\n| 1 | ok |"})  # workbook text
        self.assertEqual(content[1]["title"], "ev-03.xlsx.md")
        self.assertEqual(content[2], {"type": "text", "text": "Image: ev-03.xlsx_images/sheet3_image1.png"})
        self.assertEqual(content[3]["type"], "image")
        self.assertEqual(content[3]["source"]["media_type"], "image/png")

    def test_reports_truncation(self) -> None:
        with self.stream_returning(self.answer("max_tokens")):
            self.assertTrue(self.provider.prompt(REQUEST).truncated)


if __name__ == "__main__":
    unittest.main()
