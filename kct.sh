#!/usr/bin/env bash
# Set up and run KCT without Docker (for example on Vertex AI Workbench).
#
#   ./kct.sh install       install requirements.txt (KCT_PIP_INDEX=<mirror-url> for an internal mirror)
#   ./kct.sh migrate       create or change the BigQuery tables (--status, --pretend)
#   ./kct.sh api [port]    start the API (default port 8000), docs on /docs
#   ./kct.sh test          run the tests and the notebooks
#   ./kct.sh agent         chat with the parsing agent in the console (adk run)
#   ./kct.sh agent-web [port]  the same agent in the browser, on this machine only (adk web, port 8001)
#
# Settings are read from .env (copy .env.example).
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"

case "${1:-}" in
  install)
    "$PYTHON" -m pip install ${KCT_PIP_INDEX:+--index-url "$KCT_PIP_INDEX"} -r requirements.txt ;;
  migrate)
    shift; "$PYTHON" scripts/migrate.py "$@" ;;
  api)
    "$PYTHON" -m uvicorn main:app --host 0.0.0.0 --port "${2:-8000}" ;;
  agent)
    # Sessions, artifacts and memory stay in this process: nothing of the chat is stored.
    adk run --session_service_uri memory:// --artifact_service_uri memory:// \
      --memory_service_uri memory:// agents/kct_parsing ;;
  agent-web)
    # adk web has no login: it listens on this machine only (127.0.0.1), never on the network.
    adk web --host 127.0.0.1 --port "${2:-8001}" --session_service_uri memory:// \
      --artifact_service_uri memory:// --memory_service_uri memory:// agents ;;
  test)
    "$PYTHON" -m unittest discover tests
    "$PYTHON" scripts/run_notebooks.py ;;
  *)
    sed -n '2,11p' "$0"; exit 1 ;;
esac
