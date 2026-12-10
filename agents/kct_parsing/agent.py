"""The parsing agent for ADK: `./kct.sh agent` (console) or `./kct.sh agent-web` (browser).

ADK loads this file and uses `root_agent`. The agent itself is built in
app/Domain/Evidence/Agents/parsing_agent.py, on the same evidence domain as the API and the
notebooks, with the same settings (.env).

The model runs on Vertex AI (project KCT_PROJECT_ID or the project of the Google login, region
KCT_VERTEX_LOCATION). To use a Gemini API key instead, set GOOGLE_API_KEY and
GOOGLE_GENAI_USE_VERTEXAI=FALSE in .env.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))          # adk loads this folder on its own: make app/ importable

from app.Domain.Evidence.Agents.parsing_agent import parsing_agent  # noqa: E402
from app.Support.config import settings  # noqa: E402
from bootstrap.app import boot  # noqa: E402

config = settings()                        # also loads .env into the environment
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", config.vertex_location)
if config.gcp_project:
    os.environ.setdefault("GOOGLE_CLOUD_PROJECT", config.gcp_project)

root_agent = parsing_agent(boot().evidence, config)
