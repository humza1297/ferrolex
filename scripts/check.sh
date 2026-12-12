#!/usr/bin/env bash
# The "Every sprint, before calling it done" checklist from docs/sprints.md,
# in one command.
#
#   scripts/check.sh        # automated checks only
#   scripts/check.sh 6      # also: no test may still be ignored for sprint 6
#
# Prints PASS / SKIP / FAIL per check and exits non-zero on any FAIL.
# The sprint's own success checks in docs/sprints.md are still yours to do.

set -u
cd "$(dirname "$0")/.." || exit 2

SPRINT="${1:-}"
case "$SPRINT" in
    ''|[0-9]|[0-9][0-9]) ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "usage: scripts/check.sh [SPRINT_NUMBER]" >&2; exit 2 ;;
esac

VENV="${VENV:-.venv}"
if [ -x "$VENV/bin/python" ]; then PY="$VENV/bin/python"
elif [ -x "$VENV/Scripts/python.exe" ]; then PY="$VENV/Scripts/python.exe"
else PY="${PYTHON:-python3}"; fi
export CARGO_NET_OFFLINE=true

PASSES=0; SKIPS=0; FAILS=0
LOG="$(mktemp -d 2>/dev/null || echo /tmp)/ferrolex-check"
mkdir -p "$LOG"

run() {
    local name="$1"; shift
    local log="$LOG/$(echo "$name" | tr -c 'a-zA-Z0-9' '_').log"
    if "$@" >"$log" 2>&1; then
        echo "[PASS] $name"; PASSES=$((PASSES + 1))
    else
        echo "[FAIL] $name"; FAILS=$((FAILS + 1))
        tail -n 15 "$log" | sed 's/^/         /'
        echo "         (full log: $log)"
    fi
}
skip() { echo "[SKIP] $*"; SKIPS=$((SKIPS + 1)); }

if cargo fmt --version >/dev/null 2>&1; then
    run "cargo fmt --check" cargo fmt --all --check
else
    skip "cargo fmt --check (rustfmt not installed here; CI checks it)"
fi
if cargo clippy --version >/dev/null 2>&1; then
    run "cargo clippy (all features, warnings are errors)" \
        cargo clippy --workspace --all-targets --all-features --offline -- -D warnings
else
    skip "cargo clippy (clippy not installed here; CI checks it)"
fi
run "cargo test --workspace" cargo test --workspace --offline
run "pytest" "$PY" -m pytest -q -p no:cacheprovider

if [ -n "$SPRINT" ]; then
    LEFT="$(grep -rn "\"sprint $SPRINT:" crates || true)"
    if [ -z "$LEFT" ]; then
        echo "[PASS] no tests still ignored for sprint $SPRINT"; PASSES=$((PASSES + 1))
    else
        echo "[FAIL] tests still ignored for sprint $SPRINT:"; FAILS=$((FAILS + 1))
        echo "$LEFT" | sed 's/^/         /'
    fi
fi

if [ -n "$(git status --porcelain 2>/dev/null)" ]; then
    echo "[NOTE] uncommitted changes: commit before closing the sprint"
fi

echo
echo "Summary: $PASSES passed, $SKIPS skipped, $FAILS failed."
echo "Still yours to check by hand: the sprint's own boxes in docs/sprints.md,"
echo "and that the README status section is accurate."
[ "$FAILS" -eq 0 ]
