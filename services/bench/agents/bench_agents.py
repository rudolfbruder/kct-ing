from __future__ import annotations

from services.bench.agents.answers import BenchFindings, BenchVerdict
from services.config import settings
from services.control_testing.agents.prompt_file_agent import PromptFileAgent


class BenchFindingsAgent(PromptFileAgent):
    """Bench, per evidence part: what this evidence shows for every test step, with exact quotes.

    Instructions: prompts/bench_findings.md
    Output: BenchFindings (services/bench/agents/answers.py)
    """

    name = "bench_findings"
    output_schema = BenchFindings

    @property
    def max_tokens(self) -> int:
        return settings().assessment_max_tokens


class BenchVerdictAgent(PromptFileAgent):
    """Bench, once per run: the findings of all parts into a result per step and a verdict.

    Instructions: prompts/bench_verdict.md
    Output: BenchVerdict (services/bench/agents/answers.py)
    """

    name = "bench_verdict"
    output_schema = BenchVerdict

    @property
    def max_tokens(self) -> int:
        return settings().verdict_max_tokens
