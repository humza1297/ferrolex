#!/usr/bin/env bash
# Compare the tokens for one file between Pygments and ferrolex (sprint 9 onwards).
#
#   scripts/try_lex.sh ALIAS FILE      e.g. scripts/try_lex.sh python ~/some_script.py
#
# Prints SAME, or DIFFERENT with the first differing token side by side.

set -u
cd "$(dirname "$0")/.." || exit 2
VENV="${VENV:-.venv}"
if [ -x "$VENV/bin/python" ]; then PY="$VENV/bin/python"
elif [ -x "$VENV/Scripts/python.exe" ]; then PY="$VENV/Scripts/python.exe"
else PY="${PYTHON:-python3}"; fi
export CARGO_NET_OFFLINE=true
[ $# -eq 2 ] || { sed -n "2,6p" "$0"; exit 2; }
exec "$PY" acceptance/accept.py try-lex "$@"
