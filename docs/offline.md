# Offline development

After a one-time online step, everything (build, test, lint, wheel) must work with no network access. This is a project requirement, not a convenience.

## One-time setup (online)

### Rust crates

From the repository root:

```sh
cargo vendor vendor/ > vendor-config.toml
```

`cargo vendor` copies every dependency (including transitive ones) into `vendor/` and prints the source-replacement config. Put that config in `.cargo/config.toml`:

```toml
# .cargo/config.toml
[source.crates-io]
replace-with = "vendored-sources"

[source.vendored-sources]
directory = "vendor"

[net]
offline = true
```

`vendor/` and `.cargo/config.toml` are git-ignored on purpose: they are a local build choice, and committing the config without the directory would break everyone else's build. Keep `Cargo.lock` committed so the vendored set is reproducible.

The Rust toolchain itself (pinned to stable by `rust-toolchain.toml`) must also be installed while online, with the `rustfmt` and `clippy` components.

### Python packages

```sh
pip download -d wheelhouse/ pytest pygments "maturin>=1.5,<2"
```

`wheelhouse/` is git-ignored.

## Offline

```sh
# Rust
cargo build --workspace --offline
cargo test --workspace --offline
cargo clippy --workspace --all-targets --offline -- -D warnings

# Python environment
python -m venv .venv
# activate it, then:
pip install --no-index --find-links wheelhouse/ pytest pygments maturin
pytest

# Extension / wheel (no build isolation, so pip does not try to fetch maturin)
CARGO_NET_OFFLINE=true maturin develop
CARGO_NET_OFFLINE=true maturin build --release
```

`CARGO_NET_OFFLINE=true` makes every cargo invocation, including the ones maturin runs, fail rather than touch the network. If you install the package with pip instead of maturin, pass `--no-build-isolation --no-index --find-links wheelhouse/`.

## Checking that it really is offline

Disconnect (or run inside a container with networking disabled) and run the full offline sequence above from a clean `target/`. Any step that needs the network is a bug.

## Corpus and fixtures

Corpus inputs come only from files in this repository, the Python standard library, and Pygments' example files (see [corpus/README.md](../corpus/README.md)). Fixtures are generated locally from the installed Pygments, so no step of the test loop downloads anything.
