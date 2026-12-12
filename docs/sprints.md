# Sprint plan

The project is planned as **20 sprints**. A sprint is one working block of **at least 3 hours** with Claude Code, and it delivers **exactly one milestone**.

Each sprint below lists:

- **Goal**: the milestone in one sentence.
- **You will have**: the files or features that should exist at the end.
- **Success check**: things *you* run or look at. Every box must be ticked. If any box cannot be ticked, the sprint is not finished, whatever the model says.
- **Not done if**: common ways a sprint looks finished when it is not.

`#[ignore]`d Rust tests are labelled with the sprint that must make them pass (for example `#[ignore = "sprint 6: ..."]`).

## Every sprint, before calling it done

These apply to all 20 sprints in addition to the sprint's own checks. The first five are automated: run `scripts/check.sh N` (with `N` = the sprint number) and every line must say `PASS` (or `SKIP` if rustfmt/clippy are not installed on the machine).

- [ ] `cargo fmt --all --check` passes.
- [ ] `cargo clippy --workspace --all-targets --all-features -- -D warnings` passes.
- [ ] `cargo test --workspace` shows `0 failed` for every crate.
- [ ] `pytest` shows all tests passed.
- [ ] No test is still `#[ignore]`d for this sprint ("no tests still ignored for sprint N").
- [ ] The README "Status" section says what works now and nothing more.
- [ ] The work is committed in git on the machine. The next time the repository is moved to a connected machine and pushed, the GitHub Actions run must be green; a red run reopens the sprint.

## Overview

| Sprint | Phase | Milestone |
|---|---|---|
| 1 | Reference harness | Pygments fixtures recorded, and the diff tool catches a planted error |
| 2 | Reference harness | Corpus complete, fuzzer reproducible, 50,000 regex cases recorded from Python, baseline timings |
| 3 | Lexer extraction | Every Pygments lexer exported to JSON IR that Rust loads and validates |
| 4 | Lexer extraction | Native-candidate / fallback report with a reason for every lexer |
| 5 | Regex engine I | Parser agrees with Python on which patterns are valid |
| 6 | Regex engine I | Basic matching agrees with Python on 20,000 cases |
| 7 | Regex engine II | Lookaround, backreferences, conditionals, atomic groups; runaway patterns stop safely |
| 8 | Regex engine II | Python Unicode classes and case folding; 50,000 cases agree with Python |
| 9 | Lexer runtime | First real lexer (INI) matches Pygments on every corpus file |
| 10 | Lexer runtime | 12 plain-regex languages match Pygments on every corpus file |
| 11 | Lexer runtime | C, C++, C# and PHP match Pygments |
| 12 | Lexer runtime | JSON, YAML, Ruby and Markdown match Pygments: all 20 languages done on the corpus |
| 13 | Fuzz campaign | 100,000 fuzzed inputs run per language, every mismatch logged |
| 14 | Fuzz campaign | Zero mismatches on a fresh 100,000-input run; coverage report |
| 15 | HTML formatter | HTML byte-identical to Pygments with default options |
| 16 | Python bindings | `ferrolex.highlight` works as a drop-in, HTML options included |
| 17 | Performance | Measured speedup, with equivalence re-verified |
| 18 | Performance | ≥10× faster on files of 1 MB or more (or an honest measured number) |
| 19 | Integration | Sphinx and Markdown sites build identically with ferrolex |
| 20 | Release build | Offline wheel builds, installs and passes all tests on a clean environment |

---

## Phase 1: Reference harness (sprints 1–2)

### Sprint 1: Fixtures and diff tool

**Goal:** Pygments' own output is recorded as fixtures, and a tool can detect any difference from it.

**You will have:**
- The project building and testing on the offline machine ([offline.md](offline.md)).
- `tools/make_fixtures.py` implemented.
- `harness/diff_tokens.py` implemented. Until ferrolex can lex, it compares *live Pygments* against the fixtures (`--engine pygments`).
- A starter corpus: at least 3 files for each of the 20 languages.

**Success check:**
- [ ] `scripts/setup_offline.sh` ends with `0 failed`, and every WARN it prints is one of the known ones listed in [offline.md](offline.md).
- [ ] `python tools/make_fixtures.py` creates fixture files in `fixtures/`, at least one per corpus file per language.
- [ ] Open any fixture. It names the Pygments version, the Python version and the lexer, and it lists tokens as `["Token.Keyword", "def"]` pairs you can read.
- [ ] `python harness/diff_tokens.py --engine pygments` prints a summary with 0 differences and exits with code 0.
- [ ] **Planted-error test:** change one token's text in one fixture by hand, then run the diff again. It must exit with code 1 and print the fixture name, the token position, and the expected vs actual token. Restore the fixture afterwards.
- [ ] Changing the installed Pygments version makes the diff tool refuse to run against the old fixtures, with a clear message.

**Not done if:** the diff tool only says "different" without showing where, or fixtures are missing for any of the 20 languages.

### Sprint 2: Corpus, fuzzer, regex cases, baseline timings

**Goal:** all the reference material the later sprints test against exists.

**You will have:**
- A full corpus with provenance recorded in `SOURCES.md` files ([corpus/README.md](../corpus/README.md)). On the offline machine the sources are: Pygments' example files from `third_party/pygments-2.21.0.tar.gz`, the installed Python 3.12 standard library, and hand-written files.
- `tools/fuzz.py` generating inputs reproducibly.
- A new `tools/regex_cases.py` that records Python `re` results for regex test cases into `fixtures/regex/`.
- Pygments-only baseline timings from `harness/bench.py`.

**Success check:**
- [ ] The corpus has at least 10 files per language for each of the 20 languages, plus at least 20 hand-written tricky files in `corpus/handwritten/`.
- [ ] At least one file of 1 MB or more exists for each of the 20 languages. A file may be built by concatenating corpus files, as long as `SOURCES.md` says so.
- [ ] Every copied file has a line in a `SOURCES.md` with its origin, version and license.
- [ ] Running `python tools/fuzz.py --lexer python --count 100 --seed 1` twice produces exactly the same inputs both times (compare the output folders or their hashes).
- [ ] `python tools/regex_cases.py` reports at least 50,000 recorded cases. Each case stores the pattern, flags, text, start position, and Python's result (match span and every group span, or "no match", or the error).
- [ ] `python harness/bench.py --engine pygments` prints a timing table per language, and the table is saved under `harness/results/`.

**Not done if:** the fuzzer gives different output for the same seed, or the regex cases come only from hand-picked patterns (they must also include every pattern from the extracted lexers once sprint 3 lands; re-run then).

---

## Phase 2: Lexer extraction (sprints 3–4)

### Sprint 3: Every lexer exported to JSON IR

**Goal:** every lexer Pygments ships is exported to the JSON format, and Rust can load all of it.

**You will have:**
- `tools/extract_lexers.py` implemented.
- `LexerIr::validate` implemented in Rust.
- A Rust test that loads and validates every file in `ir/lexers/`.

**Success check:**
- [ ] `python tools/extract_lexers.py --all` writes one JSON file per lexer into `ir/lexers/`.
- [ ] The number of files equals the number Pygments reports. Compare with: `python -c "from pygments.lexers import get_all_lexers; print(len(list(get_all_lexers())))"`.
- [ ] `cargo test -p ferrolex-core` loads and validates every one of those files with no failures.
- [ ] **Spot check:** open `ir/lexers/IniLexer.json` next to the `IniLexer` source in Pygments. The first three rules of `root` match: same patterns, same token types, same state changes.

**Not done if:** any lexer is silently skipped. A lexer that cannot be represented must still get a file, marked `fallback`.

### Sprint 4: Native-candidate / fallback report

**Goal:** you know exactly which lexers can be run natively and why the others cannot.

**You will have:**
- `docs/coverage.md`, generated by `extract_lexers.py --report`, listing every lexer as native-candidate or fallback with its reason.
- A section in it for the 20 target languages, saying for each one what blocks it (if anything) and which sprint handles that.

**Success check:**
- [ ] Every fallback lexer in `docs/coverage.md` has a non-empty, specific reason (for example "overrides get_tokens_unprocessed", not "unsupported").
- [ ] **Spot check:** pick 3 fallback lexers at random, open their Pygments source, and confirm each reason is true.
- [ ] The 20-language section exists and each language is assigned to sprint 10, 11 or 12.
- [ ] The report shows the total number of lexers and the percentage that are native candidates.

**Not done if:** the 20-language section disagrees with what sprints 10–12 plan to do and nobody updated this document.

---

## Phase 3: Regex engine I (sprints 5–6)

### Sprint 5: Parser agrees with Python

**Goal:** ferrolex's regex parser accepts and rejects exactly the patterns Python does.

**You will have:**
- `ferrolex-regex` `syntax` module and flag validation implemented.
- A check that runs the parser over every pattern from `ir/lexers/` and over a list of at least 1,000 invalid patterns.

**Success check:**
- [ ] Every pattern in every extracted lexer either parses or is reported as `Unsupported` with a reason. The check prints counts like `N parsed, M unsupported, 0 disagreements`.
- [ ] On the invalid-pattern list, ferrolex rejects a pattern exactly when Python's `re.compile` raises. The output says `0 disagreements`.
- [ ] Group counts and group names match Python (`pattern.groups`, `pattern.groupindex`) for every lexer pattern.

**Not done if:** "unsupported" is used as a shortcut for features Python supports and the plan needs (lookaround, backreferences, etc. may be unsupported only until sprint 7).

### Sprint 6: Basic matching agrees with Python

**Goal:** literals, classes, groups, quantifiers, alternation and anchors match exactly like Python.

**You will have:**
- `compile` and `vm` implemented for those features.
- A differential Rust test that runs the recorded cases from `fixtures/regex/`.
- A small tool to try a pattern by hand: `cargo run -p ferrolex-regex --example rx -- PATTERN TEXT [POS]`.

**Success check:**
- [ ] The differential test reports at least 20,000 cases using these features, with 0 mismatches.
- [ ] **Try it yourself:** run 5 patterns of your own choice through `rx` and through Python's `re.compile(PATTERN).match(TEXT, POS)`. The match spans and every group span are the same.
- [ ] `a|ab` on `ab` matches `a` (first alternative wins, as in Python).

**Not done if:** cases with mismatches were removed or excluded to make the number zero.

---

## Phase 4: Regex engine II (sprints 7–8)

### Sprint 7: Lookaround, backreferences, conditionals, atomic groups

**Goal:** the advanced features match Python, and runaway patterns stop safely.

**You will have:**
- Lookahead, lookbehind, backreferences, `(?(1)yes|no)`, atomic groups and possessive quantifiers.
- The step budget enforced in the VM.

**Success check:**
- [ ] The differential test passes with 0 mismatches on all cases that use these features.
- [ ] Lookbehind can see text before the start position: `(?<=a)b` matches `"ab"` at position 1, as in Python.
- [ ] **Runaway test:** the pattern `(a+)+$` on 30 `a`s followed by `b` returns "budget exceeded" in under 1 second instead of hanging.

**Not done if:** the runaway pattern hangs or crashes.

### Sprint 8: Python Unicode classes and case folding; 50,000 cases

**Goal:** `\w`, `\d`, `\s` and case-insensitive matching behave exactly like Python for every character.

**You will have:**
- A generator script that builds the Unicode and case-folding tables from the installed CPython.
- `unicode` and `casefold` modules using those tables.

**Success check:**
- [ ] `ferrolex_regex::unicode::UNIDATA_VERSION` equals Python's `unicodedata.unidata_version`.
- [ ] An **exhaustive** test checks all 1,114,112 code points for `\w`, `\d`, `\s` and case-insensitive equality against Python, with 0 differences.
- [ ] The full differential test runs at least 50,000 cases with 0 mismatches. **This is the regex success criterion in [success-criteria.md](success-criteria.md).**
- [ ] `#![allow(unused_variables)]` is removed from `ferrolex-regex`.

**Not done if:** the tables were built from Rust's Unicode data instead of Python's.

---

## Phase 5: Lexer runtime (sprints 9–12)

### Sprint 9: First real lexer matches Pygments

**Goal:** a real Pygments lexer runs in Rust and matches Pygments token for token.

**You will have:**
- The runtime: state stack, actions (`token`, `bygroups`, `default`), input preprocessing, error recovery.
- A tool to lex a file by hand: `cargo run -p ferrolex-core --example lex -- ir/lexers/IniLexer.json FILE`, printing tokens in the fixture format.
- `harness/diff_tokens.py --engine ferrolex` calling that tool.

**Success check:**
- [ ] `python harness/diff_tokens.py --engine ferrolex --lexer ini` reports 0 differences over every INI file in the corpus.
- [ ] **Try it yourself:** write a small broken INI file (an unclosed `[section`, a stray character). The tokens from `lex` match `list(IniLexer().get_tokens(text))` in Python, including the `Error` tokens.
- [ ] A file with Windows line endings (`\r\n`) and one with no final newline both match.

**Not done if:** the runtime only works on well-formed input.

### Sprint 10: 12 plain-regex languages

**Goal:** the languages whose Pygments lexers are plain regex tables all match Pygments.

Languages (confirm against `docs/coverage.md` from sprint 4): Python, JavaScript, TypeScript, Java, Go, Rust, Kotlin, CSS, HTML, XML, Bash, SQL.

**You will have:**
- `using()` (including lexing embedded languages, such as CSS and JavaScript inside HTML), nested `bygroups`, and combined states.

**Success check:**
- [ ] `python harness/diff_tokens.py --engine ferrolex` reports 0 differences for every corpus file of all 12 languages.
- [ ] The HTML corpus includes at least one file with an inline `<script>` and one with an inline `<style>`, and both match.

**Not done if:** a language was quietly moved to fallback to reach 0. Moving a language is allowed only if `docs/coverage.md` explains why and you agree.

### Sprint 11: C, C++, C# and PHP

**Goal:** lexers that adjust tokens in custom Python code match Pygments.

These lexers override `get_tokens_unprocessed` or build their tables at runtime, so they need small hand-written Rust equivalents of that Python code.

**Success check:**
- [ ] 0 differences on every corpus file for C, C++, C# and PHP.
- [ ] Each hand-written Rust equivalent names, in a comment, the exact Pygments function and version it reproduces.
- [ ] PHP files with and without the opening `<?php` tag both match.

**Not done if:** the Rust code reproduces the output on the corpus but does not follow the Pygments logic, so it would break on other inputs. Sprint 13's fuzzing will expose that.

### Sprint 12: JSON, YAML, Ruby and Markdown

**Goal:** the hardest four (custom lexer or callback-driven) match Pygments, so all 20 languages pass the corpus.

**Success check:**
- [ ] 0 differences on every corpus file for JSON, YAML, Ruby and Markdown.
- [ ] Ruby heredocs and Markdown fenced code blocks in other languages are covered by corpus files, and they match.
- [ ] `python harness/diff_tokens.py --engine ferrolex` over the **whole corpus for all 20 languages** reports 0 differences.

**Not done if:** any of the 20 is not covered by the final whole-corpus run.

---

## Phase 6: Fuzz campaign (sprints 13–14)

### Sprint 13: 100,000 fuzzed inputs per language

**Goal:** every one of the 20 lexers has been run against 100,000 fuzzed inputs and compared with Pygments.

This is 2 million comparisons. Run it under `tmux` using all 4 cores, and expect it to take hours; start it early in the sprint and triage while it runs.

**Success check:**
- [ ] `tools/fuzz.py` prints a table: language, inputs run, mismatches. Every one of the 20 languages shows at least 100,000 inputs run.
- [ ] Every mismatch has an entry in `docs/triage.md` with a minimal input that reproduces it, saved under `corpus/handwritten/`.

**Not done if:** the campaign was stopped early for any language.

### Sprint 14: Zero mismatches; coverage report

**Goal:** no known mismatches remain for any lexer marked native.

**Success check:**
- [ ] A **new** fuzz run with a seed never used before, at least 100,000 inputs per native lexer, reports 0 mismatches.
- [ ] Every lexer that could not be fixed is marked fallback, with the reason in `docs/coverage.md`.
- [ ] `docs/coverage.md` shows how many of the 20 languages are native and the percentage of all Pygments lexers that are native.
- [ ] The whole-corpus diff still reports 0 differences.

**Not done if:** the zero-mismatch run reuses a seed from sprint 13.

---

## Phase 7: HTML formatter and Python bindings (sprints 15–16)

### Sprint 15: HTML byte-identical with default options

**Goal:** ferrolex's HTML output is identical, byte for byte, to Pygments' `HtmlFormatter()`.

**Success check:**
- [ ] Fixtures re-recorded with `make_fixtures.py --html`.
- [ ] `python harness/diff_tokens.py --engine ferrolex --html` reports 0 differences for every corpus file of every native lexer.
- [ ] **See it yourself:** save the HTML from ferrolex and from Pygments for one large file and compare them with a file-compare tool (`cmp`, `fc /b`, or VS Code's compare). They are identical.

**Not done if:** the output only looks the same in a browser but differs in bytes (spacing, entity escaping, class names).

### Sprint 16: Drop-in Python API

**Goal:** from Python, ferrolex is a drop-in replacement for `pygments.highlight`.

**Success check:**
- [ ] `maturin develop` builds the extension without errors.
- [ ] `python -c "import ferrolex; print(ferrolex.native_lexers())"` lists the native lexers.
- [ ] A pytest test confirms `ferrolex.highlight(code, ferrolex.get_lexer_by_name(name), HtmlFormatter(**opts))` equals `pygments.highlight(...)` for every corpus file of every native lexer, with these options: default, `linenos="table"`, `linenos="inline"`, `hl_lines=[1, 3]`, `lineanchors="L"`.
- [ ] An unsupported option still produces Pygments' exact output (it silently falls back), and a test proves it.
- [ ] CI builds the extension and runs these tests.

**Not done if:** any option combination gives different output instead of falling back.

---

## Phase 8: Performance (sprints 17–18)

### Sprint 17: First speedups, equivalence re-verified

**Goal:** ferrolex is measurably faster, with nothing broken.

**Success check:**
- [ ] `python harness/bench.py --engine both` prints a table per language: Pygments time, ferrolex time, speedup.
- [ ] The results are saved in `docs/benchmarks.md` with the machine, Python version and Pygments version stated.
- [ ] After the optimisations: whole-corpus diff, HTML diff, and a 10,000-input fuzz run per native lexer all report 0 differences.

**Not done if:** speed numbers are reported without the equivalence re-check above.

### Sprint 18: The 10× target

**Goal:** measure whether ferrolex is at least 10× faster than Pygments on files of 1 MB or more, single core.

**Success check:**
- [ ] `python harness/bench.py --engine both --min-size 1000000` reports the median speedup for each of the 20 languages.
- [ ] **Pass:** the median speedup is 10× or more. **If not:** the sprint ends with the real number in `docs/benchmarks.md`, the main bottlenecks listed, and you decide between one more performance sprint and accepting the measured number. Do not mark the target as met.
- [ ] Full equivalence re-check (corpus, HTML, and a fresh 100,000-input fuzz run per native lexer) reports 0 differences.

**Not done if:** the README claims a speedup that `docs/benchmarks.md` does not show.

---

## Phase 9: Integration and release build (sprints 19–20)

### Sprint 19: Sphinx and Markdown integration

**Goal:** real documentation tools produce identical output with ferrolex.

**You will have:**
- `examples/sphinx/`: a small Sphinx project with code blocks in all 20 languages.
- `examples/markdown/`: the same for Python-Markdown with `codehilite`.
- A short guide in the README for enabling ferrolex in each.
- Sphinx and Markdown installed offline with `scripts/setup_offline.sh --integration` (wheels are in `wheelhouse/`).

**Success check:**
- [ ] Build each example twice, once with plain Pygments and once with ferrolex enabled. Comparing the two output folders (`diff -r`, or a folder-compare tool) shows no differences.
- [ ] Build times for both are added to `docs/benchmarks.md`.

**Not done if:** enabling ferrolex needs more steps than the README guide describes.

### Sprint 20: Offline wheel and final check

**Goal:** a wheel is built offline and works on a clean environment. Nothing is published.

**Success check:**
- [ ] On the offline machine, `maturin build --release` produces a wheel in `target/wheels/`. (If maturin's manylinux check objects to the machine's system libraries, `--compatibility linux` is acceptable for a local wheel; record which was used.)
- [ ] In a brand-new virtual environment (also offline), installing that wheel and running `pytest` passes.
- [ ] Every box in [success-criteria.md](success-criteria.md) is either ticked with a link to the evidence, or marked "not met" with the measured value.
- [ ] The README status section matches `docs/coverage.md` and `docs/benchmarks.md`.
- [ ] Nothing was uploaded to PyPI or crates.io.

**Not done if:** the build needed the network at any point.
