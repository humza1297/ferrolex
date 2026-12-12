# acceptance/: the sprint acceptance runner

**Protected directory.** Claude Code must not modify anything here (check C2 fails if it does). See [docs/workflow.md](../docs/workflow.md) for how changes are approved.

| File | Purpose |
|---|---|
| `accept.py` | The runner. `scripts/accept.sh N` checks sprint N; `scripts/try_regex.sh` and `scripts/try_lex.sh` compare single inputs. |
| `allowed_crates.txt` | Every Rust package allowed in `Cargo.lock` (check C3). |
| `required_tests.txt` | The tests written with the scaffold, by sprint (check C9). |

## Why it can be trusted

- It was written **before** the engine, so it was not shaped around the engine's behaviour.
- It talks to ferrolex only through the command-line and Python interfaces in [docs/interfaces.md](../docs/interfaces.md).
- Every expected answer is computed **fresh** from real Python `re` and real Pygments 2.21.0. It never uses ferrolex's tests, fixtures, logs or reports as evidence.
- It generates its **own** random test inputs (regex patterns, mangled source files), seeded from the current commit for the zero-mismatch checks, so they cannot be tuned in advance.
- A crash, a missing interface or a wrong answer is always a `FAIL`, never a pass.
- `tests/test_acceptance.py` proves each kind of check passes a correct stand-in engine and fails a deliberately broken one.

## Output

Each check prints `[PASS]`, `[FAIL]`, `[SKIP]` (tool not installed, CI covers it) or `[INFO]` (measured but no threshold), with its **target** and the **measured** value. The last line is `SPRINT N: AUTOMATED CHECKS ACCEPTED` or `SPRINT N: NOT ACCEPTED`. A copy is saved to `harness/results/accept/`.

`python acceptance/accept.py list` prints every check of every sprint.
