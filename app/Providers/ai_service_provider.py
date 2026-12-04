"""AiServiceProvider: builds the AI domain's actions (Laravel: a service provider's register())."""
from __future__ import annotations

from dataclasses import dataclass

from app.Domain.Ai.Actions.ask_ai import AskAi


@dataclass(frozen=True)
class AiDomain:
    ask: AskAi                       # kct.ai.ask.execute("What is 5+2?")


def register() -> AiDomain:
    return AiDomain(ask=AskAi())
