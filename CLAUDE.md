# ferrolex: notes for Claude Code

ferrolex is a Rust engine that runs Pygments' lexer definitions and must produce token streams **identical** to Pygments. Read `README.md`, `docs/design.md`, `docs/sprints.md`, `docs/interfaces.md` and the current sprint's page in `docs/sprints/` before changing anything.

## Who you are working with

- **You write all the code.** The human does not write or read code. They verify each sprint with the acceptance runner and a few manual checks, and they make the decisions.
- Explain plans, progress and problems in **plain language**: what you did, why, and which metric in the sprint spec it moves. Do not ask the human to edit code, write a test or debug; if you need a decision, offer clear options and a recommendation.
- Ask which sprint is current if it is not clear. Work only on that sprint's requirements; do not start the next sprint.

## How a sprint is judged

- Each sprint page (`docs/sprints/sprint-NN.md`) lists requirements `R<n>.<k>` and a metrics table. Every metric has a check id: `S…` checks are measured by `scripts/accept.sh N`; `M…` checks are done by the human.
- **A sprint is done only when `scripts/accept.sh N` ends with `SPRINT N: AUTOMATED CHECKS ACCEPTED`.** Run it regularly. When you report, paste its summary and the `[FAIL]` lines; never claim success without that output. Then list the `[MANUAL]` checks for the human.
- The runner compares ferrolex with real Pygments and Python through the interfaces in `docs/interfaces.md`. Implement those interfaces **exactly**.
- `#[ignore = "sprint N: ..."]` marks tests sprint N must make pass. Remove the `#[ignore]` when implementing them; never delete, rename or weaken those tests (`acceptance/required_tests.txt` lists them).
- `scripts/check.sh` is a quicker subset (format, lint, tests); the runner is the authority.

## Protected files: never modify

`acceptance/`, `docs/interfaces.md`, `docs/sprints.md`, `docs/sprints/`, `docs/workflow.md`, `scripts/accept.sh`, `scripts/check.sh`, `scripts/try_regex.sh`, `scripts/try_lex.sh`, `tests/test_acceptance.py`, `requirements/`, `vendor/`, `wheelhouse/`, `.cargo/config.toml`, `rust-toolchain.toml`, and the targets in `docs/success-criteria.md` (only its `## Results` section may be filled in, in sprint 20). Never move or delete git tags. Never edit `docs/decisions.md` unless the human dictates the exact line.

If a protected file or a check looks wrong, stop and explain it to the human in plain words, with a small example where Python or Pygments disagrees with the check. Do not work around it.

## Hard rules

1. **Pygments' output is the only definition of correct.** Same token types, same text, same order. Never "close enough".
2. **Refuse when unsure.** If equivalence cannot be shown, mark the lexer, regex feature or formatter option as fallback, with a specific reason. A **target** language may only become fallback after the human adds an `APPROVED-FALLBACK` line to `docs/decisions.md`. Never hide a mismatch by excluding cases, loosening a comparison or regenerating fixtures from ferrolex's own output.
3. **Fixtures come only from real Pygments** (`tools/make_fixtures.py`). Never edit them by hand.
4. **No third-party regex engines** (`regex`, `regex-automata`, `fancy-regex`, `onig`, `pcre2`, ...). The regex engine is ours.
5. **No new dependencies.** Rust: only `serde`, `serde_json`, and `pyo3` (only in `crates/ferrolex-py`). Python: what is in `requirements/`. The machine is offline, so new packages cannot be fetched anyway; if one seems necessary, stop and ask.
6. **No unbacked claims.** "Native", "identical" and "N× faster" are written down only with harness output that supports them, recorded with the Pygments and Python versions.

## The development machine

- Linux, 4 cores, 16 GB RAM, **no internet**, no Docker, no apt-get, no GPU.
- Rust and cargo are installed; rustfmt/clippy may not be (`scripts/setup_offline.sh` reports this).
- Python 3.12 is the **reference interpreter**. Pygments **2.21.0** is the **reference Pygments** (`requirements/dev.txt`).
- Everything is packed in the repo:
  - `vendor/`: all Rust crates. `.cargo/config.toml` forces offline builds from it. Never run `cargo update` or add crates.
  - `wheelhouse/`: Python wheels. Install with `pip install --no-index --find-links wheelhouse -r requirements/dev.txt`.
  - `third_party/pygments-2.21.0.tar.gz`: Pygments source, including `tests/examplefiles/` for the corpus.
  - `third_party/cpython-3.12.16/`: CPython's `_sre` C sources and `Lib/re/`, the reference for regex semantics. The installed Python's own `re` is the oracle for differential tests.
- Long jobs (fuzz campaigns, benchmarks) should use all 4 cores and run under `tmux` so they survive a closed terminal.
- Any user interface (for example, a report viewer) must be a local web page opened in the machine's Chrome.

## Commands

```sh
scripts/setup_offline.sh          # once per machine; prints PASS/WARN/FAIL
source .venv/bin/activate
scripts/accept.sh <sprint>        # the acceptance runner: decides whether the sprint is done
scripts/check.sh                  # quick subset: fmt, clippy, cargo test, pytest
scripts/try_regex.sh 'PAT' 'TEXT' # one regex: Python vs ferrolex
scripts/try_lex.sh ALIAS FILE     # one file: Pygments vs ferrolex
cargo test --workspace            # PyO3 layer excluded (feature "python" is off by default)
cargo clippy --workspace --all-targets --all-features -- -D warnings
pytest
maturin develop                   # sprint 17 onwards; builds with features python + pyo3/extension-module
```

## Code layout

- `crates/ferrolex-regex`: Python-`re`-compatible regex engine (no dependencies).
- `crates/ferrolex-core`: IR, state stack, actions, runtime, error recovery, tokens.
- `crates/ferrolex-html`: HtmlFormatter clone.
- `crates/ferrolex-py`: plain Rust API in `lib.rs`; PyO3 wrapper in `python.rs`, behind the `python` feature.
- `python/ferrolex`: public Python API; `_fallback.py` delegates to Pygments.
- `tools/`, `harness/`: extraction, fixtures, fuzzing, diffing, benchmarking (Python CLIs).
- `acceptance/`: the protected acceptance runner. Read it to understand what is measured; never change it.
