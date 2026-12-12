# ferrolex: notes for Claude Code

ferrolex is a Rust engine that runs Pygments' lexer definitions and must produce token streams **identical** to Pygments. Read `README.md`, `docs/design.md` and `docs/sprints.md` before changing anything.

## How work is organised

- Work happens in **sprints** (`docs/sprints.md`): at least 3 hours each (lengths vary; each sprint lists an estimate), one milestone, with success checks the human runs and verifies. Ask which sprint we are in if it is not clear.
- A sprint is done only when every box in its "Success check" list and the "Every sprint" list is true. Do not report a sprint as done otherwise; say which boxes are still open.
- `#[ignore = "sprint N: ..."]` marks tests sprint N must make pass. Remove the `#[ignore]` when implementing them; never delete or weaken those tests.
- `scripts/check.sh N` runs the automated part of the checklist for sprint N. Run it before saying a sprint is finished, and show its output.

## Hard rules

1. **Pygments' output is the only definition of correct.** Same token types, same text, same order. Never "close enough".
2. **Refuse when unsure.** If equivalence cannot be shown, mark the lexer, regex feature or formatter option as fallback, with a specific reason. Never hide a mismatch by excluding cases, loosening a comparison or regenerating fixtures from ferrolex's own output.
3. **Fixtures come only from real Pygments** (`tools/make_fixtures.py`). Never edit them by hand, except the deliberate planted-error test in sprint 1, which must be reverted.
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
scripts/check.sh <sprint>         # before declaring a sprint done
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
