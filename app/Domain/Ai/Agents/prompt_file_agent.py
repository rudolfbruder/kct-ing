from __future__ import annotations

from app.Domain.Ai.Agents.agent import Agent
from app.Support.config import settings


class PromptFileAgent(Agent):
    """An agent whose instructions are the file prompts/<name>.md."""

    def instructions(self) -> str:
        return (settings().prompts_root / f"{self.name}.md").read_text(encoding="utf-8")
