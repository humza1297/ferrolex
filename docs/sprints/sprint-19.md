# Sprint 19: The 10× target

**Phase:** Performance · **Estimated time:** 5–10 hours (never less than 3) · **Before starting:** Sprint 18 accepted (`scripts/accept.sh 18` passes).

## Goal

Measure whether ferrolex tokenizes at least 10× faster than Pygments on files of 1 MB or more (single core), and either reach it or record the honest number.

## Why it matters

10× is the stated target, but it was a guess made before any code existed. This sprint either proves it or tells you the true number so you can decide.

## What it looks like when done

```text
$ scripts/accept.sh 19
[PASS] S19.1 The 10x target
       measured: median 11.3x - target MET          (or: NOT met, with your decision)
```

## Requirements (Claude Code implements all of these)

1. **R19.1** Further optimisation toward 10×, single-threaded, with the full equivalence checks after each change.
2. **R19.2** `docs/benchmarks.md` states the measured median honestly.
3. **R19.3** If the target is not reached by the end of the time, the sprint ends with the real number and the main bottlenecks listed; you then decide between one more performance sprint and accepting the number (`- ACCEPT-SPEED <x>x: <reason>` in `docs/decisions.md`).

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 19`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Speed target | median speedup on 1 MB+ files, measured by the runner | ≥ 10× (or your written ACCEPT-SPEED decision) | S19.1 |
| 2 | Honest reporting | median in docs/benchmarks.md vs. the runner's measurement | within 25% | S19.2 |
| 3 | Equivalence | corpus tokens + HTML + 10,000 fuzzed inputs per language (new seed) | 0 mismatches | S19.3 |
| 4 | Your review | docs/benchmarks.md | readable, matches the runner | M19.1 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–18 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 19
   ```

   The last line must be `SPRINT 19: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 19 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- The README claims a speedup that docs/benchmarks.md does not show.

## Not part of this sprint

- Integration and release (sprint 20).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 19 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-19.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 19` regularly. The sprint is done only when it ends with
"SPRINT 19: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
