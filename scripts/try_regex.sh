#!/usr/bin/env bash
# Compare one regex match between Python re and ferrolex (sprint 6 onwards).
#
#   scripts/try_regex.sh 'PATTERN' 'TEXT' [POS] [FLAGS]
#   scripts/try_regex.sh '(\w)\1' 'aab'
#   scripts/try_regex.sh 'straße' 'STRASSE' 0 I
#
# Prints both answers, then SAME or DIFFERENT.

set -u
cd "$(dirname "$0")/.." || exit 2
VENV="${VENV:-.venv}"
if [ -x "$VENV/bin/python" ]; then PY="$VENV/bin/python"
elif [ -x "$VENV/Scripts/python.exe" ]; then PY="$VENV/Scripts/python.exe"
else PY="${PYTHON:-python3}"; fi
export CARGO_NET_OFFLINE=true
[ $# -ge 2 ] || { sed -n "2,8p" "$0"; exit 2; }
exec "$PY" acceptance/accept.py try-regex "$@"
