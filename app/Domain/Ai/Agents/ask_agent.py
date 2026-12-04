from __future__ import annotations

from app.Domain.Ai.Agents.agent import Agent


class AskAgent(Agent):
    """Answers one question in one sentence; used to check that the AI provider works."""
    name = "ask"
    max_tokens = 1024

    def instructions(self) -> str:
        return "Answer the question in one short sentence."
