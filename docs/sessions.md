# Session plan

Work is split into nine sessions. Each one ends with green CI and honest docs about what is and is not done. `#[ignore]`d tests name the session that implements them.

| # | Session | Main outputs |
|---|---|---|
| 1 | **Reference harness**: fixtures, diff tool, fuzzer, baseline timings | `tools/make_fixtures.py`, `harness/diff_tokens.py`, basic `tools/fuzz.py`, Pygments-only baselines from `harness/bench.py`, initial corpus |
| 2 | **Lexer extraction to JSON IR**; classify native vs fallback with reasons | `tools/extract_lexers.py`, `ir/lexers/*.json`, classification report, `LexerIr::validate` |
| 3 | **Regex engine I**: syntax parser, groups, quantifiers, anchors, flags | `ferrolex-regex` `syntax`, `compile`, `vm`, `flags`; regex differential test harness |
| 4 | **Regex engine II**: lookaround, backreferences, Python Unicode classes, case folding | `unicode` and `casefold` tables generated from the reference CPython; lookbehind, conditionals, atomic groups |
| 5 | **Lexer runtime**: state stack, include/inherit, bygroups, using(), error recovery | `ferrolex-core` `state`, `actions`, `runtime`, `error_recovery`; first lexers passing fixtures |
| 6 | **Fuzz campaign**; harden the fallback detector | full `tools/fuzz.py`, ≥100k inputs per native lexer, every mismatch triaged and either fixed or demoted |
| 7 | **HTML formatter and Python bindings** (drop-in for `pygments.highlight`) | `ferrolex-html`, `ferrolex-py`, native path in `python/ferrolex` |
| 8 | **Performance**: keyword tries, first-char prefiltering, re-verify equivalence | optimisations behind the same tests; full equivalence re-run after every change |
| 9 | **Sphinx/Markdown integration**, full benchmark, local wheel build (no publishing) | integration examples, benchmark report, `maturin build` wheel built locally |

## Rules for every session

- Correctness first: no optimisation or feature lands if it changes any token on any fixture.
- When in doubt, mark fallback and record why.
- Keep the README status section accurate.
