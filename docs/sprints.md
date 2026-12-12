# Sprint plan

**Protected file.** The project is built in **20 sprints**. Each sprint is one working block of **at least 3 hours** (lengths vary; each lists an estimate) and delivers **exactly one milestone** that you can verify without reading or writing code. Estimates include reviewing the model's work and the back-and-forth.

## Who does what

- **Claude Code writes all the code**, tests and scripts, whichever model it runs on.
- **You decide whether a sprint is done**, using two things only:
  1. `scripts/accept.sh N`, the **acceptance runner**. It was written before the engine and is protected from changes. It measures every metric of the sprint by comparing ferrolex's answers with **real Pygments and real Python, computed fresh**, and prints `PASS` or `FAIL` with the measured number and the target. It ends with `SPRINT N: AUTOMATED CHECKS ACCEPTED` or `NOT ACCEPTED`.
  2. A few **manual checks** (marked `M`), such as trying your own file or looking at a page in Chrome. None of them needs code.
- If the runner says `FAIL`, the sprint is not done, whatever the model says.

How to run a sprint day to day is in [workflow.md](workflow.md). The exact interfaces the runner relies on are in [interfaces.md](interfaces.md).

## What every sprint spec contains

Each sprint has its own page in [`sprints/`](sprints/):

- **Goal**: the milestone in one sentence.
- **Why it matters**, in plain words.
- **What it looks like when done**: files, commands and example output.
- **Requirements** `R<sprint>.<n>`: what Claude Code must build.
- **Metrics and targets**: every measurable item, how it is measured, the target, and the check id (`S…` automated, `M…` manual).
- **How you verify it**, **Not done if**, **Not part of this sprint**.
- **A prompt to paste** into Claude Code to start the sprint.

## Checks in every sprint

The runner always runs these first, then the sprint's own checks, then a quick re-run of all earlier sprints' checks (so nothing that worked can silently break).

| Check | What it measures | Target |
|---|---|---|
| C1 | Python and Pygments versions | Python 3.12.x, Pygments 2.21.0 |
| C2 | Protected files (runner, specs, interfaces, packed dependencies, targets in success-criteria.md) | unchanged since tag `acceptance-v1` |
| C3 | Rust dependencies | nothing outside `acceptance/allowed_crates.txt` (so no third-party regex engine) |
| C4 | Rust formatting | `cargo fmt --check` passes (skipped if rustfmt is missing) |
| C5 | Rust lint | `cargo clippy` with zero warnings (skipped if clippy is missing) |
| C6 | Rust tests | 0 failed |
| C7 | Python tests | all pass |
| C8 | Tests postponed to this or an earlier sprint | none still ignored |
| C9 | The tests written with the scaffold | none deleted, renamed or ignored once their sprint is reached |
| C10 | Work committed | no uncommitted changes, so the result is tied to a commit |

## The 20 sprints

| Sprint | Phase | Milestone | Est. hours | Spec |
|---|---|---|---|---|
| 1 | Reference harness | Pygments fixtures recorded; the diff tool catches 3 of 3 planted errors | 4–5 | [sprint-01](sprints/sprint-01.md) |
| 2 | Reference harness | Full corpus with provenance; reproducible fuzzer; 50,000 Python regex results; baseline timings | 4–6 | [sprint-02](sprints/sprint-02.md) |
| 3 | Lexer extraction | Every Pygments lexer exported to JSON IR, rule-for-rule faithful; Rust loads all of it | 5–7 | [sprint-03](sprints/sprint-03.md) |
| 4 | Lexer extraction | Coverage report with a verified reason for every non-native lexer | 3–4 | [sprint-04](sprints/sprint-04.md) |
| 5 | Regex engine I | Parser accepts and rejects exactly what Python does | 5–7 | [sprint-05](sprints/sprint-05.md) |
| 6 | Regex engine I | Basic matching: 20,000 cases identical to Python | 6–8 | [sprint-06](sprints/sprint-06.md) |
| 7 | Regex engine II | Lookaround, backreferences, conditionals, atomic groups; runaway patterns stop in under 2 s | 5–7 | [sprint-07](sprints/sprint-07.md) |
| 8 | Regex engine II | Unicode classes and case folding identical for all 1.1M code points; 50,000 cases identical | 4–6 | [sprint-08](sprints/sprint-08.md) |
| 9 | Lexer runtime | First lexer (INI) identical to Pygments, including broken input | 6–8 | [sprint-09](sprints/sprint-09.md) |
| 10 | Lexer runtime | Python, JavaScript, TypeScript, CSS, HTML, XML identical | 6–8 | [sprint-10](sprints/sprint-10.md) |
| 11 | Lexer runtime | Java, Go, Rust, Kotlin, Bash, SQL identical | 4–6 | [sprint-11](sprints/sprint-11.md) |
| 12 | Lexer runtime | C, C++, C#, PHP identical (hand-ported Pygments code) | 6–8 | [sprint-12](sprints/sprint-12.md) |
| 13 | Lexer runtime | JSON, YAML, Ruby, Markdown identical; all 20 languages pass the corpus | 8–12 | [sprint-13](sprints/sprint-13.md) |
| 14 | Fuzz campaign | 100,000 fuzzed inputs per language; every mismatch logged with a reproducer | 5–8 + unattended | [sprint-14](sprints/sprint-14.md) |
| 15 | Fuzz campaign | Zero mismatches on a fresh campaign and on the runner's own fuzzing | 4–8 + unattended | [sprint-15](sprints/sprint-15.md) |
| 16 | HTML formatter | HTML byte-identical to Pygments | 5–7 | [sprint-16](sprints/sprint-16.md) |
| 17 | Python bindings | Drop-in `ferrolex.highlight`, all formatter options, really native | 6–8 | [sprint-17](sprints/sprint-17.md) |
| 18 | Performance | ≥ 2× faster on every language, single core, still identical | 5–7 | [sprint-18](sprints/sprint-18.md) |
| 19 | Performance | ≥ 10× faster on 1 MB+ files, or the honest number and your decision | 5–10 | [sprint-19](sprints/sprint-19.md) |
| 20 | Integration and release | Sphinx and Markdown sites identical; offline wheel works; scorecard filled in | 6–8 | [sprint-20](sprints/sprint-20.md) |
| | | **Total** | **~100–150** | |

No sprint is planned below 3 hours. If a sprint's checks all pass early, spend the remaining time widening that sprint's coverage (more corpus files, more edge cases) rather than starting the next milestone.

The widest ranges are sprint 13 (YAML, Ruby and Markdown are driven by Python callbacks that must be hand-ported) and sprint 19 (the speed target may need more than one attempt).

## Your decisions

Two things are yours alone to decide, and you record them in [decisions.md](decisions.md):

- letting a target language stay **fallback** (`- APPROVED-FALLBACK <alias>: <reason>`);
- accepting a speed **below 10×** (`- ACCEPT-SPEED <x>x: <reason>`).

The runner prints every decision it used at the top of its report.
