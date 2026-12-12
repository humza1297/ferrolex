# Sprint 3: Every lexer exported to JSON IR

**Phase:** Lexer extraction · **Estimated time:** 5–7 hours (never less than 3) · **Before starting:** Sprint 2 accepted (`scripts/accept.sh 2` passes).

## Goal

Every lexer Pygments ships is exported to the JSON intermediate form, faithfully, and the Rust code loads and validates all of it.

## Why it matters

The Rust engine never runs Python. It only sees these JSON files, so they must describe Pygments' rules exactly: same patterns, same order, same token types, same state changes.

## What it looks like when done

```text
ir/lexers/<ClassName>.json      one per Pygments lexer class (generated, not committed)
tools/extract_lexers.py         --all implemented
crates/ferrolex-core/examples/validate_ir.rs
```

```text
$ cargo run --release -q -p ferrolex-core --example validate_ir -- ir/lexers
checked 600, valid 600, invalid 0        (numbers illustrative)
```

## Requirements (Claude Code implements all of these)

1. **R3.1** `python tools/extract_lexers.py --all` writes one file per class in `pygments.lexers.LEXERS`, following [ir/README.md](../../ir/README.md).
2. **R3.2** For lexers marked `native`, the states, rule order, patterns (verbatim), token types and transitions equal Pygments' processed rule table (`cls._tokens`).
3. **R3.3** Anything that cannot be represented makes the lexer `fallback` with coded reasons ([interfaces.md §8](../interfaces.md)). No lexer is skipped.
4. **R3.4** `LexerIr::validate` is implemented and the `validate_ir` example follows [interfaces.md §6b](../interfaces.md).
5. **R3.5** `IniLexer` is exported as `native` (sprint 9 runs it).
6. **R3.6** The test labelled `sprint 3` is no longer ignored and passes.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 3`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Completeness | IR files vs. Pygments lexer classes | 100%, no extras | S3.1 |
| 2 | Well-formedness | schema, versions, status/reason consistency | 0 problems | S3.2 |
| 3 | Rust compatibility | `validate_ir` over all files | invalid 0 | S3.3 |
| 4 | Fidelity | every rule of every native lexer compared with Pygments by the runner | 0 differences | S3.4 |
| 5 | INI readiness | `IniLexer.json` status | native | S3.5 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–2 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 3
   ```

   The last line must be `SPRINT 3: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 3 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- Any lexer is silently skipped.
- A pattern was rewritten, normalised or reordered.

## Not part of this sprint

- The coverage report (sprint 4).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 3 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-03.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 3` regularly. The sprint is done only when it ends with
"SPRINT 3: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
