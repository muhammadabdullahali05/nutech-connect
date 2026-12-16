#!/usr/bin/env bash
# One-shot setup + launch.   ./run.sh          -> train if needed, then serve
#                            ./run.sh train    -> force retrain
#                            ./run.sh test     -> run the test suite
#                            ./run.sh scan URL -> scan from the terminal
set -euo pipefail
cd "$(dirname "$0")"

PY=python3
VENV=.venv
[ -d "$VENV" ] || { echo "creating virtualenv…"; $PY -m venv "$VENV"; }
# shellcheck disable=SC1091
source "$VENV/bin/activate"
pip install -q --upgrade pip
pip install -q -r requirements.txt

case "${1:-serve}" in
  train) python -m phishguard.train "${@:2}" ;;
  test)  python -m pytest -q ;;
  scan)  python -m phishguard.cli "${@:2}" ;;
  serve)
    [ -f models/phishguard.joblib ] || { echo "no model yet - training first…"; python -m phishguard.train; }
    echo
    echo "PhishGuard is live:  http://localhost:8000     (API docs: /docs)"
    python -m uvicorn phishguard.api:app --host 0.0.0.0 --port 8000
    ;;
  *) echo "usage: ./run.sh [serve|train|test|scan URL]"; exit 1 ;;
esac
