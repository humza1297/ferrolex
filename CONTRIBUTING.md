# Contributing

ferrolex is in early scaffolding. Read [docs/design.md](docs/design.md) and [docs/sprints.md](docs/sprints.md) first.

## Ground rules

1. **Pygments' output is the definition of correct.** A change that alters any token (type or text) on any fixture, for any lexer marked native, is a bug, whatever the reason.
2. **When unsure, fall back.** If you cannot show a lexer, regex feature or formatter option behaves identically, make it fallback and record why. Never ship "close enough".
3. **No unbacked claims.** "Native", "identical" and "N× faster" are only written down (README, docs, release notes) when a harness run supports them. Record the Pygments and Python versions with the result.
4. **Keep the README status honest.**

## Dependencies

Rust (enforced in review):

- `serde` and `serde_json`: IR only.
- `pyo3`: **only** in `crates/ferrolex-py`.
- **No third-party regex engines**: no `regex`, `regex-automata`, `fancy-regex`, `onig`, `pcre2` or similar, in any crate, including dev-dependencies. The regex engine is built from scratch to reproduce Python `re` exactly.
- Anything else needs a discussion first. Development is offline, so any change to dependencies has to be made on a connected machine, re-vendored and committed together with `Cargo.lock` ([docs/offline.md](docs/offline.md)).

Python: runtime `pygments`; development `pytest`, `pygments`, `maturin` (pinned in `requirements/dev.txt`, wheels in `wheelhouse/`); sprint 20 adds `sphinx` and `markdown` (`requirements/integration.txt`).

## Workflow

```sh
cargo fmt --all
cargo clippy --workspace --all-targets --all-features -- -D warnings
cargo test --workspace
pytest
scripts/check.sh <sprint>    # all of the above, plus the sprint's ignored-test check
```

All of these run in CI and must pass.

- Unit tests for unimplemented behaviour are written up front and marked `#[ignore = "sprint N: ..."]`. Remove the `#[ignore]` when you implement that behaviour.
- Crates use `#![forbid(unsafe_code)]` except `ferrolex-py` (PyO3 needs unsafe internally). Introducing `unsafe` elsewhere needs a design discussion and a benchmark that justifies it.
- The scaffolding `#![allow(unused_variables)]` (and `dead_code` in `ferrolex-core`) lines exist only because bodies are `todo!()`. Remove them as each crate is implemented.
- Bug reports that show a divergence from Pygments should include: Pygments version, Python version, lexer, a minimal input, and the first differing token (`harness/diff_tokens.py` prints this).

## Corpus

Only add inputs from the allowed sources in [corpus/README.md](corpus/README.md), with provenance recorded. Keep files byte-identical to their source.

## License

By contributing you agree that your contributions are licensed under the MIT License.
