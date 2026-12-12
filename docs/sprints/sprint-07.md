# Sprint 7: Lookaround, backreferences, conditionals, atomic groups

**Phase:** Regex engine II · **Estimated time:** 5–7 hours (never less than 3) · **Before starting:** Sprint 6 accepted (`scripts/accept.sh 6` passes).

## Goal

The advanced regex features match Python exactly, and patterns that would run forever stop safely.

## Why it matters

Many Pygments lexers use lookahead, lookbehind and backreferences. Some regexes can take exponential time; ferrolex must then refuse (fall back) instead of hanging.

## What it looks like when done

```text
$ scripts/try_regex.sh '(?<=a)b' 'ab' 1
  Python re : match 'b' at 1-2
  ferrolex  : match 'b' at 1-2
SAME
```

## Requirements (Claude Code implements all of these)

1. **R7.1** Lookahead, negative lookahead, lookbehind and negative lookbehind (fixed width, as Python requires), numeric and named backreferences, `(?(1)yes|no)`, atomic groups `(?>...)`, possessive quantifiers `*+ ++ ?+ {m,n}+`.
2. **R7.2** Lookbehind can see text before `pos`.
3. **R7.3** A step budget stops runaway matching and answers `"error": "budget"`. The budget must be large enough that no corpus file ever hits it.
4. **R7.4** The tests labelled `sprint 7` are no longer ignored and pass.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 7`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Accuracy | 20,000 generated cases using the advanced features | 0 mismatches, 0 refused | S7.1 |
| 2 | Classic traps | all ASCII tricky cases, incl. lookbehind before `pos` | 0 mismatches | S7.2 |
| 3 | Safety (latency) | 4 known catastrophic patterns | each answered within 2 seconds | S7.3 |
| 4 | Your own patterns | `scripts/try_regex.sh` with 3 advanced patterns | 3 × SAME | M7.1 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–6 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 7
   ```

   The last line must be `SPRINT 7: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 7 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- A runaway pattern hangs or crashes the engine.

## Not part of this sprint

- Unicode and case-insensitive matching (sprint 8).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 7 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-07.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 7` regularly. The sprint is done only when it ends with
"SPRINT 7: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
