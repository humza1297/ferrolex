# Sprint 17: Drop-in Python API

**Phase:** Python bindings · **Estimated time:** 6–8 hours (never less than 3) · **Before starting:** Sprint 16 accepted (`scripts/accept.sh 16` passes).

## Goal

From Python, ferrolex is a drop-in replacement for `pygments.highlight` and `get_lexer_by_name`, with any options, and it really uses the native engine.

## Why it matters

This is how people will use ferrolex. Any option combination must give Pygments' exact output, natively where proven, by falling back otherwise.

## What it looks like when done

```python
>>> import ferrolex
>>> from pygments.formatters import HtmlFormatter
>>> lexer = ferrolex.get_lexer_by_name("python")
>>> ferrolex.explain(lexer, HtmlFormatter())
'native'
>>> ferrolex.highlight(code, lexer, HtmlFormatter(linenos="table")) == pygments.highlight(code, PythonLexer(), HtmlFormatter(linenos="table"))
True
```

## Requirements (Claude Code implements all of these)

1. **R17.1** The Python API follows [interfaces.md §9](../interfaces.md), built with `maturin develop --release`.
2. **R17.2** Formatter options the native formatter supports run natively; all others fall back silently. Lexer options are honoured (natively or by fallback).
3. **R17.3** `FERROLEX_OFF` and `FERROLEX_STATS` work.
4. **R17.4** CI builds the extension and runs the Python tests against it.
5. **R17.5** The test labelled `sprint 17` is no longer ignored and passes.

## Metrics and targets

Every metric is measured by the acceptance runner (`scripts/accept.sh 17`) unless its check id starts with `M` (you check it yourself). The runner compares against real Pygments and Python, not against ferrolex's own tests.

| # | Metric | How it is measured | Target | Check |
|---|---|---|---|---|
| 1 | Installed and native | import location, `NATIVE_AVAILABLE`, `native_lexers()` | compiled extension; all target languages listed | S17.1 |
| 2 | Really native | `explain()` for every target language | 'native' | S17.2 |
| 3 | Drop-in accuracy | every corpus file × 11 formatter option sets | 0 differences | S17.3 |
| 4 | Token accuracy | 500 fuzzed inputs per language through `get_tokens()` | 0 differences | S17.4 |
| 5 | Fallback correctness | non-native lexers and non-default lexer options | 0 differences | S17.5 |
| 6 | Switches | `FERROLEX_OFF`, `FERROLEX_STATS` | work as specified | S17.6 |
| 7 | Your check | `ferrolex.native_lexers()` in a Python prompt | lists the expected languages | M17.1 |
| | Every-sprint checks | environment, protected files, dependencies, formatting, lint, tests, no ignored or deleted tests, work committed | all pass | C1–C10 |
| | No regressions | quick re-run of the automated checks of sprints 1–16 | all pass | (automatic) |

## How you verify it

1. In your own terminal (not the model's), run:

   ```sh
   scripts/accept.sh 17
   ```

   The last line must be `SPRINT 17: AUTOMATED CHECKS ACCEPTED.` Any `[FAIL]` line names the metric that is not met and shows the measured value.
2. Do the `[MANUAL]` checks it lists at the end.
3. Commit: `git add -A && git commit -m "Sprint 17 accepted"` and run step 1 once more (check C10 needs a clean commit).

## Not done if

- Any option gives different output instead of falling back.
- Everything silently falls back (explain() catches this).

## Not part of this sprint

- Speed (sprints 18–19).

## Prompt to start the sprint

Paste this into Claude Code:

```text
We are starting sprint 17 of ferrolex. Read CLAUDE.md, docs/workflow.md, docs/interfaces.md and docs/sprints/sprint-17.md.
First give me a short plan in plain language (no code) and tell me which requirements are hardest.
Then implement it step by step, explaining each step in plain language as you go.
Do not modify protected files. Run `scripts/accept.sh 17` regularly. The sprint is done only when it ends with
"SPRINT 17: AUTOMATED CHECKS ACCEPTED". Then list the manual checks I need to do.
```
