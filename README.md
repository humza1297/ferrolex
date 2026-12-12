# ferrolex

A Rust engine that runs Pygments' existing lexer definitions and produces token streams identical to Pygments, usable as a drop-in replacement from Python.

> **Status: early scaffolding. Nothing is implemented yet.**
>
> This repository contains the project layout, documentation, build configuration and stubs. The regex engine, lexer runtime, HTML formatter and Python bindings are signatures with `todo!()` bodies. Today, `import ferrolex` works only because every call is handed straight to Pygments. There are no speedups and no native lexers yet. See [docs/sprints.md](docs/sprints.md) for the plan: 20 sprints, each with a checkable milestone.

## Why

Pygments is the standard syntax highlighter for Python tooling (Sphinx, MkDocs, Jupyter, ...). Its lexers are hundreds of carefully written regex state machines, and that work should not be redone. ferrolex aims to *execute those same definitions* faster, without changing a single token of output.

## Principles

1. **Token-for-token equivalence with Pygments is the only definition of correct.** Same token types, same text, same order. No "close enough".
2. **Refuse when unsure.** Any lexer that cannot be proven equivalent is marked *fallback* and handed back to real Pygments. Output is never wrong, only sometimes slower.
3. **The core is built from scratch:** a regex engine that reproduces Python `re` semantics (no third-party regex crates such as `regex`, `fancy-regex`, `onig` or `pcre2`), the lexer compiler and state-machine runtime, and the HTML formatter.
4. **Development works fully offline** once dependencies are vendored. See [docs/offline.md](docs/offline.md).

## How it will work

```
Pygments lexer classes
  └─ tools/extract_lexers.py ──> JSON IR (ir/)          one file per lexer, native or fallback + reasons
       └─ ferrolex-core: compile IR ──> state machine   regexes compiled by ferrolex-regex
            └─ runtime ──> tokens                        identical to lexer.get_tokens(text)
                 └─ ferrolex-html ──> HTML               byte-identical to HtmlFormatter
```

Correctness is established by differential testing against Pygments itself: recorded fixtures over a corpus, plus large fuzz campaigns. A single mismatch demotes a lexer to fallback. Details: [docs/design.md](docs/design.md). Targets: [docs/success-criteria.md](docs/success-criteria.md).

## Intended usage (API shape, not yet functional natively)

```python
import ferrolex
from pygments.formatters import HtmlFormatter

lexer = ferrolex.get_lexer_by_name("python")   # native if proven, else Pygments' own lexer
html = ferrolex.highlight(code, lexer, HtmlFormatter())
```

Currently `ferrolex.native_lexers()` returns `[]` and both calls go to Pygments.

## Layout

| Path | Purpose |
|---|---|
| `crates/ferrolex-regex` | Python-`re`-compatible regex engine: parser, compiler, backtracking VM, Python's `\w`/`\d`/`\s`, case folding |
| `crates/ferrolex-core` | Lexer IR types, state stack, actions (`bygroups`, `using`, `default`), runtime, error recovery, tokens |
| `crates/ferrolex-html` | HTML formatter matching `pygments.formatters.HtmlFormatter` |
| `crates/ferrolex-py` | PyO3 bindings (the only crate that depends on `pyo3`) |
| `python/ferrolex` | Public Python API and fallback to Pygments |
| `tools/` | Lexer extraction, fixture recording, fuzzing |
| `harness/` | Token diffing and benchmarking |
| `corpus/`, `fixtures/`, `ir/` | Test inputs, recorded reference outputs, extracted lexer IR |
| `docs/` | Design, success criteria, sprint plan, offline builds |
| `vendor/`, `wheelhouse/`, `third_party/` | Packed dependencies and reference sources, so everything works with no internet |
| `scripts/` | `setup_offline.sh` (one-time machine setup) and `check.sh` (per-sprint checklist) |

## Development

Development works **fully offline**: Rust crates are vendored in `vendor/`, Python wheels are in `wheelhouse/`, and the reference Pygments and CPython sources are in `third_party/`. See [docs/offline.md](docs/offline.md).

Requirements: Linux, Rust 1.78 or newer, Python 3.12 (the reference interpreter; 3.11+ works).

```sh
scripts/setup_offline.sh        # creates .venv, installs from wheelhouse/, builds and tests; prints PASS/WARN/FAIL
source .venv/bin/activate

scripts/check.sh                # fmt, clippy, cargo test, pytest in one go
cargo test --workspace          # placeholder tests pass; real tests are #[ignore]d until their sprint
pytest                          # smoke tests for the Python layer
maturin develop                 # build the (stub) extension into the venv
```

The PyO3 layer is behind the `python` cargo feature (maturin turns it on), so `cargo test` never needs libpython.

Reference versions: **Pygments 2.21.0** and **Python 3.12**. All fixtures and equivalence claims are tied to them.

See [CONTRIBUTING.md](CONTRIBUTING.md) for rules on dependencies and correctness claims, and [CLAUDE.md](CLAUDE.md) for the rules given to Claude Code.

## How the work is planned and checked

The engine is built in 20 sprints by Claude Code. Each sprint has a spec in [docs/sprints/](docs/sprints/) with requirements and a table of measurable targets, and is accepted only when the protected acceptance runner (`scripts/accept.sh N`) confirms every target against real Pygments and Python. Start with [docs/sprints.md](docs/sprints.md) and [docs/workflow.md](docs/workflow.md).

## License

MIT. See [LICENSE](LICENSE). ferrolex is not affiliated with the Pygments project.

Pygments is BSD-2-Clause. Lexer definitions are read from an installed Pygments at extraction time; generated IR (`ir/lexers/`) is derived from Pygments and is git-ignored. Any future build that embeds generated IR must ship Pygments' license notice alongside it.
