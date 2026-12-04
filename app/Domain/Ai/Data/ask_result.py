from __future__ import annotations

from pydantic import BaseModel


class AskResult(BaseModel):
    question: str
    answer: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    duration_ms: int
