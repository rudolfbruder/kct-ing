#!/usr/bin/env bash
# Set up and run KCT without Docker (for example on Vertex AI Workbench).
#
#   ./kct.sh install       install requirements.txt (KCT_PIP_INDEX=<mirror-url> for an internal mirror)
#   ./kct.sh migrate       create or change the BigQuery tables (--status, --pretend)
#   ./kct.sh api [port]    start the API (default port 8000), docs on /docs
#   ./kct.sh test          run the tests and the notebooks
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
  test)
    "$PYTHON" -m unittest discover tests
    "$PYTHON" scripts/run_notebooks.py ;;
  *)
    sed -n '2,9p' "$0"; exit 1 ;;
esac
