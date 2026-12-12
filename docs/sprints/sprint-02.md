# Sprint 2: Corpus, fuzzer, regex cases, baseline timings

**Phase:** Reference harness · **Estimated time:** 4–6 hours (never less than 3) · **Before starting:** Sprint 1 accepted (`scripts/accept.sh 1` passes).

## Goal

All the reference material later sprints are tested against exists: a full corpus with recorded provenance, a reproducible fuzzer, 50,000 recorded Python regex results, and baseline Pygments timings.

## Why it matters

Later sprints need lots of varied, legally clean input, and a speed baseline to compare against. Building it once, up front, keeps every later measurement comparable.

## What it looks like when done

```text
corpus/handwritten/<alias>/...      ≥ 20 tricky files across ≥ 10 languages
corpus/stdlib/<alias>/..., corpus/pygments-examples/<alias>/...
corpus/large/<alias>/...            one file of 1 MB or more per language
corpus/<source>/SOURCES.md          one line per copied file: path, origin, version, license
tools/fuzz.py                       generation mode implemented
tools/regex_cases.py                new; writes fixtures/regex/cases.jsonl
harness/bench.py                    --engine pygments implemented
harness/baseline.json               committed
```

## Requirements (Claude Code implements all of these)

1. **R2.1** At least 10 corpus files per target language from the allowed sources in [corpus/README.md](../../corpus/README.md); at least 20 hand-written files covering at least 10 languages, each targeting an edge case listed in `corpus/handwritten/README.md`.
2. **R2.2** For every target language, `corpus/large/<alias>/` holds a file of at least 1,000,000 bytes (concatenating corpus files is allowed and must be recorded in `SOURCES.md`).
3. **R2.3** Every file outside `handwritten/` has one line in `corpus/<source>/SOURCES.md` with its path relative to that directory (e.g. `python/textwrap.py`), origin, upstream version and license name.
4. **R2.4** `tools/fuzz.py` generation mode follows [interfaces.md §5](../interfaces.md): same seed gives byte-identical files; inputs are varied, include Unicode, and never contain surrogates.
5. **R2.5** `tools/regex_cases.py` writes `fixtures/regex/cases.jsonl` in the format of [interfaces.md §5b](../interfaces.md): at least 50,000 cases and 5,000 distinct patterns, including every pattern used by the 21 target lexers (20 languages plus INI), with texts chosen to exercise them.
6. **R2.6** `python harness/bench.py --engine pygments --out harness/baseline.json` writes the baseline described in [interfaces.md §8b](../interfaces.md).
7. **R2.7** Fixtures are regenerated for the whole corpus (the sprint 1 checks re-run on it).

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 2`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Corpus size | files per language; hand-written files | ≥ 10 per language; ≥ 20 hand-written across ≥ 10 languages | S2.1 |
| 2 | Large inputs | largest file per language in `corpus/large/` | ≥ 1,000,000 bytes for all 20 | S2.2 |
| 3 | Provenance | copied files listed in `SOURCES.md` with a license | 100% | S2.3 |
| 4 | Fuzzer reproducibility | 3 languages × 200 inputs, run twice with seed 7 and once with seed 8 | identical / different as expected | S2.4 |
| 5 | Fuzzer variety | distinct inputs; inputs with non-ASCII characters | ≥ 90% distinct; ≥ 10% non-ASCII | S2.4 |
| 6 | Regex case volume | cases; distinct patterns; target-lexer patterns included | ≥ 50,000; ≥ 5,000; 100% | S2.5 |
| 7 | Regex case accuracy | 3,000 random recorded cases re-run in Python by the acceptance runner | 100% match | S2.5 |
| 8 | Baseline | `harness/baseline.json` | all 20 languages timed, versions recorded | S2.6 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–1 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 2
   ```

   The last line must be `SPRINT 2: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 2 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- The fuzzer gives different files for the same seed.
- Any copied file lacks a license line.
- Regex cases only use hand-picked patterns and miss lexer patterns.

## Not part of this sprint

- Running the fuzzer against ferrolex (sprint 14).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 2 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-02.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 2` regularly. The sprint is done only when it ends with
"SPRINT 2: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
