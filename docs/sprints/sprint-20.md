# Sprint 20: Sphinx and Markdown integration; offline wheel; final check

**Phase:** Integration and release · **Estimated time:** 6–8 hours (never less than 3) · **Before starting:** Sprint 19 accepted (`scripts/accept.sh 19` passes).

## Goal

Real documentation tools produce byte-identical sites with ferrolex, a wheel built offline works in a brand-new environment, and every success criterion is answered honestly. Nothing is published.

## Why it matters

This proves ferrolex works where people would actually use it, and closes the project with an honest scorecard.

## What it looks like when done

```text
examples/sphinx/            small Sphinx project with code blocks in all 20 languages
examples/markdown/          .md files + build.py (Python-Markdown with codehilite)
README.md                   short guide: enabling ferrolex in Sphinx and in Markdown
docs/success-criteria.md    "## Results" section: each criterion MET or NOT MET with evidence
```

## Requirements (Claude Code implements all of these)

1. **R20.1** The Sphinx and Markdown examples follow [interfaces.md §10](../interfaces.md) and contain code blocks in all 20 languages.
2. **R20.2** `maturin build --release` works offline (use `--compatibility linux` if the manylinux check objects, and record it).
3. **R20.3** `docs/success-criteria.md` gets a `## Results` section marking each of the 5 criteria `MET` or `NOT MET` with a link to the evidence; the targets above it are unchanged.
4. **R20.4** Nothing is uploaded anywhere.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 20`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Sphinx | site built with and without ferrolex | identical files; all 20 languages highlighted natively | S20.1 |
| 2 | Markdown | site built with and without ferrolex | identical files; all 20 languages highlighted natively | S20.2 |
| 3 | Wheel | offline build, fresh venv, no package index, import + comparison | works; native; identical output | S20.3 |
| 4 | Scorecard | Results section of success-criteria.md | 5 criteria marked | S20.4 |
| 5 | Your review | built site in Chrome; README status | looks right; claims match evidence | M20.1, M20.2 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–19 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 20
   ```

   The last line must be `SPRINT 20: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 20 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- Enabling ferrolex needs more steps than the README describes.
- The build needed the network.

## Not part of this sprint

- Publishing to PyPI or crates.io (not part of this project).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 20 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-20.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 20` regularly. The sprint is done only when it ends with
"SPRINT 20: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
