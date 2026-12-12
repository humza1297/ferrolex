# Sprint 18: First speedups, equivalence re-verified

**Phase:** Performance · **Estimated time:** 5–7 hours (never less than 3) · **Before starting:** Sprint 17 accepted (`scripts/accept.sh 17` passes).

## Goal

ferrolex is measurably faster than Pygments on every language, on one core, with nothing broken.

## Why it matters

Speed is the reason to use ferrolex, but never at the cost of correctness, so every optimisation is followed by the full equivalence checks.

## What it looks like when done

```text
docs/benchmarks.md   machine, Python and Pygments versions; one row per language;
                     "Median speedup (files of 1 MB or more): 4.2x"   (example)
```

## Requirements (Claude Code implements all of these)

1. **R18.1** Profile first, then optimise (for example keyword tries, first-character prefilters, fewer allocations, cheaper conversion of tokens to Python objects). Single-threaded only.
2. **R18.2** `docs/benchmarks.md` follows [interfaces.md §8b](../interfaces.md).
3. **R18.3** All equivalence checks still pass after the optimisations.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 18`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Speed | Pygments vs. ferrolex `get_tokens()` on each 1 MB+ file, median of 3, measured by the runner | median ≥ 2×; no language slower than Pygments | S18.1 |
| 2 | Single core | CPU time vs. wall time during the benchmark | ≤ 1.2× (no hidden threads) | S18.1 |
| 3 | Equivalence | whole corpus + 2,000 fuzzed inputs per language | 0 mismatches | S18.2 |
| 4 | Report | docs/benchmarks.md | versions and all 20 languages present | S18.3 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–17 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 18
   ```

   The last line must be `SPRINT 18: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 18 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- Speed numbers are reported without the equivalence re-check.

## Not part of this sprint

- The 10× target (sprint 19).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 18 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-18.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 18` regularly. The sprint is done only when it ends with
"SPRINT 18: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
