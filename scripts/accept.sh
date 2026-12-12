#!/usr/bin/env bash
# Decide whether sprint N is done (protected; see docs/workflow.md).
#
#   scripts/accept.sh 6                # every check for sprint 6, plus quick re-checks of sprints 1-5
#   scripts/accept.sh 6 --only S6.1    # one check
#   scripts/accept.sh list             # every check for every sprint

set -u
cd "$(dirname "$0")/.." || exit 2
VENV="${VENV:-.venv}"
if [ -x "$VENV/bin/python" ]; then PY="$VENV/bin/python"
elif [ -x "$VENV/Scripts/python.exe" ]; then PY="$VENV/Scripts/python.exe"
else PY="${PYTHON:-python3}"; fi
export CARGO_NET_OFFLINE=true
if [ "${1:-}" = "list" ]; then exec "$PY" acceptance/accept.py list; fi
[ $# -ge 1 ] || { sed -n "2,6p" "$0"; exit 2; }
exec "$PY" acceptance/accept.py sprint "$@"
