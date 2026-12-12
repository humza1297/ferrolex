# Sprint 16: HTML byte-identical to Pygments

**Phase:** HTML formatter · **Estimated time:** 5–7 hours (never less than 3) · **Before starting:** Sprint 15 accepted (`scripts/accept.sh 15` passes).

## Goal

ferrolex's HTML output is identical, byte for byte, to Pygments' `HtmlFormatter()` with default options.

## Why it matters

Most users never see tokens; they see HTML. "Looks the same in a browser" is not enough: identical bytes mean nothing downstream can break.

## What it looks like when done

```text
crates/ferrolex-html                    HtmlFormatter (default options) implemented
engine --batch                          answers "html" requests
harness/results/html-compare/index.html side-by-side page written by the runner
```

## Requirements (Claude Code implements all of these)

1. **R16.1** Default `HtmlFormatter()` output reproduced exactly: wrapping `div`/`pre`, CSS class names (including token types without a standard short name), escaping of `& < > " '`, line handling.
2. **R16.2** The `engine` example answers `html` requests per [interfaces.md §7](../interfaces.md).
3. **R16.3** The tests labelled `sprint 16` are no longer ignored and pass.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 16`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Corpus accuracy | HTML for every corpus file of every native language | 0 byte differences | S16.1 |
| 2 | Robustness | 1,000 fuzzed inputs per language plus escaping cases | 0 byte differences | S16.2 |
| 3 | Visual check | side-by-side page in Chrome | both halves identical; heading says IDENTICAL | S16.3 / M16.1 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–15 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 16
   ```

   The last line must be `SPRINT 16: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 16 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- Output only looks the same in a browser but differs in bytes.

## Not part of this sprint

- Formatter options such as line numbers (sprint 17).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 16 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-16.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 16` regularly. The sprint is done only when it ends with
"SPRINT 16: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
