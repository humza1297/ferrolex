#!/usr/bin/env bash
# One-time setup on the offline development machine. Safe to re-run.
#
#   scripts/setup_offline.sh                 # dev tools only
#   scripts/setup_offline.sh --integration   # also Sphinx + Markdown (sprint 20)
#
# Every step prints PASS, WARN or FAIL. The script exits non-zero if anything
# FAILs. Nothing here uses the network: Rust crates come from vendor/, Python
# packages from wheelhouse/ (falling back to the machine's pip mirror only if
# a wheel does not fit the machine).
#
# Environment overrides: PYTHON (interpreter to build the venv with), VENV
# (venv directory, default .venv).

set -u
cd "$(dirname "$0")/.." || exit 2

INTEGRATION=0
for arg in "$@"; do
    case "$arg" in
        --integration) INTEGRATION=1 ;;
        -h|--help) sed -n '2,15p' "$0"; exit 0 ;;
        *) echo "unknown argument: $arg" >&2; exit 2 ;;
    esac
done

PASSES=0; WARNS=0; FAILS=0
pass() { echo "[PASS] $*"; PASSES=$((PASSES + 1)); }
warn() { echo "[WARN] $*"; WARNS=$((WARNS + 1)); }
fail() { echo "[FAIL] $*"; FAILS=$((FAILS + 1)); }
info() { echo "       $*"; }

REQUIRED_PYGMENTS="2.21.0"
MIN_RUST="1.78"
VENV="${VENV:-.venv}"
export CARGO_NET_OFFLINE=true

version_ge() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1)" = "$2" ]; }

echo "== Machine =="
if [ "$(uname -s)" = "Linux" ]; then pass "Linux"; else warn "not Linux ($(uname -s)); scripts target the Linux dev machine"; fi
if [ "$(uname -m)" = "x86_64" ]; then
    pass "x86_64 (matches wheelhouse/)"
else
    warn "architecture is $(uname -m); wheelhouse/ is x86_64, so binary wheels (maturin, markupsafe, charset-normalizer) will come from the pip mirror"
fi
info "CPU cores: $(nproc 2>/dev/null || echo '?')"

echo "== Python =="
if [ -z "${PYTHON:-}" ]; then
    if command -v python3.12 >/dev/null 2>&1; then PYTHON=python3.12; else PYTHON=python3; fi
fi
if ! command -v "$PYTHON" >/dev/null 2>&1; then
    fail "no Python interpreter found (tried $PYTHON)"
else
    PYVER="$("$PYTHON" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')"
    case "$PYVER" in
        3.12.*) pass "Python $PYVER ($PYTHON) is the reference interpreter" ;;
        3.1[1-9].*) warn "Python $PYVER: works, but the reference interpreter is 3.12 (fixtures and Unicode tables depend on it)" ;;
        *) fail "Python $PYVER is too old (need 3.11+, reference is 3.12)" ;;
    esac
fi

echo "== Rust =="
if ! command -v cargo >/dev/null 2>&1; then
    fail "cargo not found on PATH"
elif ! cargo --version >/dev/null 2>&1; then
    fail "cargo fails inside the repo; probably rust-toolchain.toml asks for 'stable' and rustup cannot download it"
    info "fix: rustup toolchain list; then export RUSTUP_TOOLCHAIN=<installed toolchain name>"
else
    RUSTV="$(rustc --version | awk '{print $2}')"
    if version_ge "$RUSTV" "$MIN_RUST"; then pass "rustc $RUSTV (need >= $MIN_RUST)"; else fail "rustc $RUSTV is older than $MIN_RUST"; fi
    if cargo fmt --version >/dev/null 2>&1; then pass "rustfmt available"; else warn "rustfmt missing: 'cargo fmt --check' cannot run here (CI still checks it)"; fi
    if cargo clippy --version >/dev/null 2>&1; then pass "clippy available"; else warn "clippy missing: lint check cannot run here (CI still checks it)"; fi
fi

echo "== Packed files =="
if (cd wheelhouse && sha256sum --quiet -c SHA256SUMS) >/dev/null 2>&1; then
    pass "wheelhouse/ checksums"
else
    fail "wheelhouse/ checksums do not match SHA256SUMS (corrupted copy or line-ending conversion)"
fi
if echo "610ca751c9bc2492b38eb9a38a7fbc93edbbb2d7182edaf34e66ae493dee5c8c  third_party/pygments-2.21.0.tar.gz" | sha256sum --quiet -c - >/dev/null 2>&1; then
    pass "third_party/pygments-2.21.0.tar.gz checksum"
else
    fail "third_party/pygments-2.21.0.tar.gz checksum mismatch"
fi
if [ -f .cargo/config.toml ] && [ -d vendor ]; then pass "vendored crates and .cargo/config.toml present"; else fail "vendor/ or .cargo/config.toml missing"; fi

echo "== Python environment ($VENV) =="
if [ ! -x "$VENV/bin/python" ] && [ ! -x "$VENV/Scripts/python.exe" ]; then
    "$PYTHON" -m venv "$VENV" && pass "created $VENV" || fail "could not create $VENV"
else
    pass "$VENV exists"
fi
if [ -x "$VENV/bin/python" ]; then VPY="$VENV/bin/python"; else VPY="$VENV/Scripts/python.exe"; fi

REQS="requirements/dev.txt"
[ "$INTEGRATION" = 1 ] && REQS="requirements/integration.txt"
if [ -x "$VPY" ]; then
    if "$VPY" -m pip install -q --no-index --find-links wheelhouse -r "$REQS" >/tmp/ferrolex-pip.log 2>&1; then
        pass "installed $REQS from wheelhouse/ (no network)"
    elif "$VPY" -m pip install -q -r "$REQS" >>/tmp/ferrolex-pip.log 2>&1; then
        warn "installed $REQS from the pip mirror (wheelhouse/ did not fit this machine)"
    else
        fail "could not install $REQS (log: /tmp/ferrolex-pip.log)"
    fi
    GOT="$("$VPY" -c 'import pygments; print(pygments.__version__)' 2>/dev/null)"
    if [ "$GOT" = "$REQUIRED_PYGMENTS" ]; then pass "Pygments $GOT (reference version)"; else fail "Pygments is '$GOT', expected $REQUIRED_PYGMENTS"; fi
fi

echo "== Build and test =="
if cargo build --workspace --offline -q 2>/tmp/ferrolex-build.log; then pass "cargo build (offline, vendored crates)"; else fail "cargo build (log: /tmp/ferrolex-build.log)"; fi
if cargo test --workspace --offline -q >/tmp/ferrolex-test.log 2>&1; then pass "cargo test"; else fail "cargo test (log: /tmp/ferrolex-test.log)"; fi
if [ -x "$VPY" ] && "$VPY" -m pytest -q -p no:cacheprovider >/tmp/ferrolex-pytest.log 2>&1; then pass "pytest"; else fail "pytest (log: /tmp/ferrolex-pytest.log)"; fi
if cargo test -p ferrolex-py --features python --offline --no-run -q >/tmp/ferrolex-pylink.log 2>&1; then
    pass "PyO3 layer links against libpython (optional)"
else
    warn "PyO3 tests cannot link against libpython here (log: /tmp/ferrolex-pylink.log)"
    info "Only affects 'cargo test --features python'. maturin builds (sprint 17) do not need libpython."
fi

echo
echo "Summary: $PASSES passed, $WARNS warnings, $FAILS failed."
if [ "$FAILS" -gt 0 ]; then
    echo "Fix the FAIL items before starting a sprint. See docs/offline.md."
    exit 1
fi
echo "Ready. Activate the environment with:  source $VENV/bin/activate"
echo "Run the per-sprint checklist with:      scripts/check.sh <sprint-number>"
