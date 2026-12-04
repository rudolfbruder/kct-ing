"""AiController: the "What is 5+2?" smoke test over HTTP (kct.ai.ask)."""
from __future__ import annotations

from pydantic import BaseModel

from app.Domain.Ai.Data.ask_result import AskResult
from bootstrap.app import boot


class AskRequest(BaseModel):
    question: str = "What is 5+2?"


class AiController:
    def ask(self, request: AskRequest) -> AskResult:
        return boot().ai.ask.execute(request.question)
