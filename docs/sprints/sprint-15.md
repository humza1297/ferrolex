# Sprint 15: Zero mismatches; final coverage

**Phase:** Fuzz campaign · **Estimated time:** 4–8 hours of work, plus unattended run time (never less than 3) · **Before starting:** Sprint 14 accepted (`scripts/accept.sh 14` passes).

## Goal

No known mismatch remains for any lexer marked native, confirmed by a fresh campaign and by the runner's own fuzzing.

## Why it matters

This is the core promise of the project: output is never wrong. Anything that cannot be fixed is honestly marked fallback.

## What it looks like when done

```text
harness/fuzz-summaries/fuzz-<new seed>.json   newest summary: 0 mismatches
docs/triage.md                                every entry marked fixed or fallback
docs/coverage.md                              final target table matches the engine
```

## Requirements (Claude Code implements all of these)

1. **R15.1** Every triaged mismatch is fixed, or its lexer is made fallback with a reason (a target language only with your approval in `docs/decisions.md`).
2. **R15.2** A new campaign with a never-used seed and at least 100,000 inputs per native language reports 0 mismatches; its summary is the newest committed one.
3. **R15.3** `docs/coverage.md` is regenerated and its target table matches the engine's status answers.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 15`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Fresh campaign | newest summary: unique seed, volume, mismatches | ≥ 100,000 per native language, 0 mismatches | S15.1 |
| 2 | Independent fuzzing | 10,000 inputs per language, seed derived from the current commit | 0 mismatches | S15.2 |
| 3 | Corpus | whole corpus, 21 languages | 0 mismatches | S15.3 |
| 4 | Honest coverage | targets native or approved; report matches engine | 100% | S15.4 |
| 5 | Triage closed | entries marked fixed or fallback | 100% | S15.5 |
| 6 | Your review | target table in docs/coverage.md | matches your expectations and decisions | M15.1 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–14 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 15
   ```

   The last line must be `SPRINT 15: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 15 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- The zero-mismatch run reuses a seed.
- A target language became fallback without your written approval.

## Not part of this sprint

- HTML output (sprint 16).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 15 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-15.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 15` regularly. The sprint is done only when it ends with
"SPRINT 15: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
