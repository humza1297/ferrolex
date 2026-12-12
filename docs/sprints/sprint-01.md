# Sprint 1: Fixtures and diff tool

**Phase:** Reference harness · **Estimated time:** 4–5 hours (never less than 3) · **Before starting:** `scripts/setup_offline.sh` has been run on the machine.

## Goal

Real Pygments output for a starter set of files is recorded, and a diff tool reliably finds any difference from it.

## Why it matters

Every later sprint is judged against these recordings. If the recordings or the diff tool were wrong, every later "identical" result would mean nothing, so this sprint proves both are trustworthy.

## What it looks like when done

```text
corpus/
  handwritten/<alias>/...        at least 3 files for each of the 20 languages
  (optionally stdlib/ and pygments-examples/ too, see corpus/README.md)
fixtures/tokens/<source>/<alias>/<file>.json   one per corpus file (generated, not committed)
tools/make_fixtures.py           implemented
harness/diff_tokens.py           implemented for --engine pygments
tests/test_make_fixtures.py, tests/test_diff_tokens.py
```

Running the diff tool on untouched fixtures prints a summary and exits 0. On a changed fixture it prints a line such as:

```text
DIFF handwritten/python/f.py.json token 12: expected ["Token.Name", "x"] got ["Token.Name", "y"]
```

## Requirements (Claude Code implements all of these)

1. **R1.1** Corpus files follow the layout in [interfaces.md §2](../interfaces.md): `corpus/<source>/<alias>/<file>`, valid UTF-8, at least 3 per target language. Files may be hand-written, copied from Pygments' example files in `third_party/pygments-2.21.0.tar.gz`, or copied from the installed Python 3.12 standard library.
2. **R1.2** `python tools/make_fixtures.py` with no arguments records one fixture per corpus file in the exact format of [interfaces.md §3](../interfaces.md), by running real Pygments. It also deletes fixtures whose corpus file no longer exists.
3. **R1.3** `harness/diff_tokens.py --engine pygments` follows [interfaces.md §4](../interfaces.md): `--fixtures DIR`, `--lexer`, exit codes 0 / 1 / 2, the exact `DIFF` line format, and refusal (exit 2, message containing "version") when a fixture was recorded with a different Pygments or Python version.
4. **R1.4** pytest tests cover both tools, including a planted difference and a version mismatch.
5. **R1.5** The offline setup works on the development machine (`scripts/setup_offline.sh`).

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 1`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Corpus size | files per language under `corpus/` | ≥ 3 for each of the 20 languages; all valid UTF-8 | S1.1 |
| 2 | Fixture completeness | fixtures compared with corpus files | 100% present, 0 stale | S1.2 |
| 3 | Fixture accuracy | every fixture re-checked against live Pygments by the acceptance runner | 100% identical; versions and file hashes correct | S1.3 |
| 4 | False alarms | diff tool on untouched fixtures | 0 differences, exit code 0 | S1.4 |
| 5 | Detection rate | 3 errors planted by the runner (changed text, changed type, missing token) | 3 / 3 caught, with the exact file and token index | S1.5 |
| 6 | Version safety | a fixture marked with another Pygments version | refused, exit code 2 | S1.6 |
| 7 | Machine setup | `scripts/setup_offline.sh` | summary says 0 failed | M1.1 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 1
   ```

   The last line must be `SPRINT 1: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 1 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- The diff tool only says "different" without saying where.
- Any fixture was produced by anything other than running Pygments.
- A language has fewer than 3 corpus files.

## Not part of this sprint

- The full corpus, fuzzer and regex cases (sprint 2).
- Comparing ferrolex itself (sprint 9).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 1 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-01.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 1` regularly. The sprint is done only when it ends with
"SPRINT 1: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
