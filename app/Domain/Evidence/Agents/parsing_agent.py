"""The parsing agent: a chat in the console (adk run) or the browser (adk web) that lists the
domains and cases of the bucket, says which evidence files are parsed, parses a case after the user
agrees, and gives a summary with icons and links.

    from app.Domain.Evidence.Agents.parsing_agent import parsing_agent
    root_agent = parsing_agent(kct.evidence, settings())

Started by agents/kct_parsing/agent.py (./kct.sh agent). The model only picks the tools and
words the answers; parsing itself uses no AI. Needs google-adk.
"""
from __future__ import annotations

from pathlib import Path

from app.Domain.Evidence.Agents.parsing_agent_tools import ParsingAgentTools
from app.Providers.evidence_service_provider import EvidenceDomain
from app.Support.config import Settings

PROMPT = Path(__file__).resolve().parents[4] / "prompts" / "kct_parsing_agent.md"


def parsing_agent(evidence: EvidenceDomain, config: Settings):
    from google.adk.agents import Agent

    tools = ParsingAgentTools(evidence)
    return Agent(
        name="kct_parsing",
        model=config.agent_model,
        description="Lists domains and cases, says which evidence files are parsed, parses a case, shows what is inside and gives links.",
        instruction=PROMPT.read_text(encoding="utf-8"),
        tools=[tools.list_domains, tools.list_cases, tools.case_status, tools.case_map, tools.parse_case,
               tools.download],
    )
