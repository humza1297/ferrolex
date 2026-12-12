# Offline development

ferrolex is developed on a machine with **no internet access**. Everything a sprint needs is committed to this repository, so a clone (or a downloaded zip of it) is enough.

## The development machine

| | |
|---|---|
| OS | Linux (x86_64 assumed for the packed wheels) |
| Hardware | 4 CPU cores, 16 GB RAM, 200+ GB disk, no GPU |
| Network | none |
| Not available | apt-get, Docker, Go modules, NuGet, Ruby gems, native desktop toolkits |
| Available | Rust + cargo, Python 3.12, gcc/clang, git, tmux, vim, gdb, Chrome |
| Package mirrors | pip and cargo can install from a mirror that may lack new or unusual packages |

Interfaces, if any are ever needed, are local web pages opened in Chrome.

## What is packed, and why

| Path | Contents | Size |
|---|---|---|
| `vendor/` | Every Rust crate in `Cargo.lock` (27 crates), from `cargo vendor --versioned-dirs` | ~23 MB |
| `.cargo/config.toml` | Points cargo at `vendor/` and sets `net.offline = true` | |
| `wheelhouse/` | Python wheels for Linux x86_64 / CPython 3.12: dev tools (`requirements/dev.txt`) and Sphinx + Markdown (`requirements/integration.txt`), with `SHA256SUMS` | ~29 MB |
| `third_party/pygments-2.21.0.tar.gz` | Reference Pygments source, including `tests/examplefiles/` for the corpus | ~5 MB |
| `third_party/cpython-3.12.16/` | CPython's `Modules/_sre/` and `Lib/re/`, the reference for regex semantics | ~0.3 MB |

The cargo mirror is not used at all: the vendored set is exactly what `Cargo.lock` names, so a mirror missing a recent version cannot break the build. The pip mirror is only a fallback if a packed wheel does not fit the machine (for example, a non-x86_64 CPU).

Reference versions, which all fixtures and equivalence claims depend on:

- **Pygments 2.21.0** (pinned in `requirements/dev.txt`, source in `third_party/`)
- **Python 3.12** (the machine's interpreter)

## First time on the machine

```sh
git clone <repo> ferrolex      # or unpack the zip
cd ferrolex
scripts/setup_offline.sh       # add --integration for Sphinx/Markdown (sprint 20)
source .venv/bin/activate
scripts/check.sh
```

`setup_offline.sh` checks the machine and prints PASS / WARN / FAIL for each step:

- **Machine:** Linux, CPU architecture, core count.
- **Python:** 3.12 is the reference interpreter.
- **Rust:** rustc 1.78 or newer; whether rustfmt and clippy are installed.
- **Packed files:** checksums of the wheels and the Pygments tarball.
- **Python environment:** creates `.venv`, installs from `wheelhouse/`, and confirms Pygments is the reference version.
- **Build and test:** `cargo build`, `cargo test` and `pytest`, all offline.
- **PyO3 link check:** whether the PyO3 layer can link against libpython. This is optional; see below.

### Known WARN results and what they mean

| WARN | Effect | What to do |
|---|---|---|
| rustfmt or clippy missing | `scripts/check.sh` skips those checks | Nothing locally; CI runs them when the code is pushed from a connected machine |
| PyO3 tests cannot link against libpython | Only `cargo test --features python` is affected | Nothing; `cargo test` excludes the PyO3 layer by default and `maturin develop` does not need libpython |
| Installed from the pip mirror | Wheel did not fit the machine | Check that the installed versions match `requirements/` |
| Python is not 3.12 | Fixtures and Unicode tables would not match the reference | Use the machine's Python 3.12 (`PYTHON=python3.12 scripts/setup_offline.sh`) |

### If cargo fails immediately inside the repo

`rust-toolchain.toml` asks rustup for the `stable` toolchain. If the machine's toolchain has a different name, rustup tries to download `stable` and fails. Fix it for the session:

```sh
rustup toolchain list
export RUSTUP_TOOLCHAIN=<name from the list>
```

## Day to day

```sh
cargo build --workspace         # offline automatically (.cargo/config.toml)
cargo test --workspace
pytest
scripts/accept.sh <sprint>      # acceptance runner: decides whether a sprint is done
scripts/check.sh                # quick subset: fmt, clippy, tests
maturin develop                 # sprint 17 onwards
```

Long jobs (fuzzing, benchmarks) should run under `tmux` and use all 4 cores.

## Getting work off the machine

The machine cannot push to GitHub. Commit locally as you go. When you move the repository to a connected machine, push it; GitHub Actions then runs the full CI, including rustfmt and clippy if they were missing locally.

## Changing packed dependencies (needs internet)

Do this on a connected machine only, and only when a change is really needed (see the dependency rules in [CONTRIBUTING.md](../CONTRIBUTING.md)).

Rust:

```sh
# edit Cargo.toml
cargo vendor --versioned-dirs vendor
git add Cargo.lock vendor
```

Python (Linux x86_64, CPython 3.12 wheels):

```sh
pip download -d wheelhouse --only-binary=:all: \
  --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 --platform manylinux_2_28_x86_64 \
  --platform manylinux2010_x86_64 --platform manylinux_2_12_x86_64 \
  --python-version 3.12 --implementation cp --abi cp312 --abi abi3 --abi none \
  -r requirements/integration.txt
(cd wheelhouse && sha256sum *.whl > SHA256SUMS)
```

Changing the reference Pygments version also means replacing `third_party/pygments-*.tar.gz` (and the checksum in `scripts/setup_offline.sh` and `third_party/README.md`), then regenerating every fixture and re-running the full equivalence checks.
