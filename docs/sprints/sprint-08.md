# Sprint 8: Python Unicode classes and case folding

**Phase:** Regex engine II · **Estimated time:** 4–6 hours (never less than 3) · **Before starting:** Sprint 7 accepted (`scripts/accept.sh 7` passes).

## Goal

`\w`, `\d`, `\s` and case-insensitive matching behave exactly like Python for every one of the 1.1 million code points, and 50,000 full-feature cases agree.

## Why it matters

Rust's idea of "letter" or "space" is not Python's. Source code contains non-English text, so tables must come from the reference Python itself.

## What it looks like when done

```text
tools/gen_unicode_tables.py                     new; builds Rust tables from the running Python
crates/ferrolex-regex/src/unicode_tables.rs     generated, committed, header names Python + Unicode versions
$ cargo run -q --release -p ferrolex-regex --example rx -- --info
{"unidata_version": "15.0.0"}                   (must equal Python's)
```

## Requirements (Claude Code implements all of these)

1. **R8.1** A generator script builds the `\w \d \s` tables and the case-insensitive equivalences from the running Python 3.12 (`unicodedata`, `str` methods, `_sre`, `re._casefix`), never from Rust's Unicode data.
2. **R8.2** `re.IGNORECASE` matches exactly like Python, including the special cases (`K` and KELVIN SIGN, `ſ`, `İ`, `ς`), and `re.ASCII` restricts classes like Python.
3. **R8.3** `rx --info` and `rx --dump-classes` follow [interfaces.md §6](../interfaces.md).
4. **R8.4** Every pattern used by the 21 target lexers is supported.
5. **R8.5** `#![allow(unused_variables)]` is removed from `ferrolex-regex`; the tests labelled `sprint 8` pass.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 8`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Unicode version | `rx --info` vs. `unicodedata.unidata_version` | equal | S8.1 |
| 2 | Character classes | `\w \d \s` over all 1,112,064 code points | 0 differences | S8.2 |
| 3 | Case folding | IGNORECASE partners of every code point | 0 differences | S8.3 |
| 4 | Accuracy | 50,000 generated cases incl. Unicode text and flags | 0 mismatches, 0 refused | S8.4 |
| 5 | Recorded cases | every case in `fixtures/regex/cases.jsonl` + tricky cases | 0 mismatches; target-lexer patterns never refused | S8.5 |
| 6 | Coverage | target-lexer patterns supported | 100% | S8.6 |
| 7 | Clean-up | scaffolding allowances in `ferrolex-regex` | removed | S8.7 |
| 8 | Your own check | `scripts/try_regex.sh '(?i)straße' 'STRASSE'` and one more | SAME | M8.1 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–7 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 8
   ```

   The last line must be `SPRINT 8: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 8 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- Tables were built from Rust's Unicode data instead of Python's.

## Not part of this sprint

- Lexers (sprint 9 onwards).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 8 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-08.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 8` regularly. The sprint is done only when it ends with
"SPRINT 8: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
