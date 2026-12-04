"""AskAi: the smallest round trip through the AI layer, to check that the provider works.

    kct.ai.ask.execute("What is 5+2?").answer          notebook, the bench app's "Test connection"
    POST /api/v1/ask {"question": "What is 5+2?"}      API

In fake mode the answer comes from tests/fixtures/fake_ai/ask.*, whatever the question.
"""
from __future__ import annotations

from app.Domain.Ai.Agents.ask_agent import AskAgent
from app.Domain.Ai.Data.ask_result import AskResult


class AskAi:
    def execute(self, question: str) -> AskResult:
        response = AskAgent().prompt(question)
        return AskResult(
            question=question,
            answer=response.text,
            provider=response.provider,
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            duration_ms=response.duration_ms,
        )
