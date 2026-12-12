# Running a sprint (guide for the human)

**Protected file.** This is for you, the person running the project. You do not write code: Claude Code writes all of it. Your job is to start each sprint, keep it on track, and decide whether it is done using the acceptance runner and a few manual checks.

## Once, on the development machine

```sh
git clone <repository> ferrolex     # or unpack the downloaded zip
cd ferrolex
git fetch --tags                    # only if cloned: the runner needs the tag acceptance-v1
scripts/setup_offline.sh            # prints PASS / WARN / FAIL for each step; must end with 0 failed
source .venv/bin/activate           # do this in every new terminal
```

If you downloaded a zip instead of cloning, the git history and the `acceptance-v1` tag are missing and check C2 cannot run. Clone the repository on a connected machine and copy the whole folder (including the hidden `.git` folder) instead.

## Starting a sprint

1. Open the sprint's page in `docs/sprints/` (for example `docs/sprints/sprint-06.md`) and read **Goal**, **What it looks like when done** and **Metrics and targets**. Ten minutes is enough.
2. Start Claude Code in the `ferrolex` folder and paste the prompt at the bottom of that page.
3. Ask it to explain its plan in plain language before it starts. If you do not understand the plan, ask again until you do.

## During the sprint

- Let it work in steps. After each step, ask: "What did you just do, in plain words, and which metric does it move?"
- Ask it to run `scripts/accept.sh N` now and then and tell you which checks pass. Failing checks early in a sprint are normal.
- Long jobs (fuzz campaigns, benchmarks) should run in `tmux` so they keep going if a window closes: `tmux new -s fuzz`, run the command, detach with `Ctrl-b` then `d`, come back with `tmux attach -t fuzz`.
- You can try things yourself at any time:
  - `scripts/try_regex.sh 'PATTERN' 'TEXT'` (sprint 6 onwards): Python's answer and ferrolex's, then SAME or DIFFERENT.
  - `scripts/try_lex.sh ALIAS FILE` (sprint 9 onwards): SAME, or the first differing token side by side.

### Red flags: stop the model and ask why

- It edits anything under `acceptance/`, `docs/sprints/`, `docs/interfaces.md`, `docs/workflow.md`, `requirements/`, `vendor/`, `wheelhouse/`, or `tests/test_acceptance.py`. (Check C2 will fail anyway.)
- It deletes, renames or `#[ignore]`s a test. (Checks C8 and C9 will fail anyway.)
- It wants to add a dependency or download something. The machine is offline; the answer is no.
- It marks a target language "fallback" to make checks pass. Only you can approve that, in `docs/decisions.md`.
- It says "done" or "all tests pass" without showing the runner's final line.
- It suggests changing a target or threshold. Targets only change if you decide so (see below).

## Ending a sprint

1. In **your own terminal**, not inside the model's session, run:

   ```sh
   scripts/accept.sh N
   ```

   It can take from a few minutes (early sprints) to an hour or more (sprints 14, 15, 19). The report is also saved under `harness/results/accept/`.
2. If the last line is `SPRINT N: NOT ACCEPTED`, the sprint is not done. Read the `[FAIL]` lines: each shows the target and the measured value. Give them to Claude Code and continue, in this session or the next one.
3. If it says `SPRINT N: AUTOMATED CHECKS ACCEPTED`, do the `[MANUAL]` checks it lists.
4. Commit and confirm:

   ```sh
   git add -A
   git commit -m "Sprint N accepted"
   scripts/accept.sh N        # once more: check C10 needs everything committed
   git tag sprint-N
   ```

A sprint that runs out of time simply continues next time. Never start sprint N+1 before sprint N is accepted.

## When the model says a check is wrong

It may be right: the runner was written before the engine existed. But protected files only change with your approval:

1. Ask it to explain, in plain words, why the check is wrong and what it wants to change, and to show a small example where Python or Pygments itself disagrees with the check.
2. If you are convinced, let it make the change in a separate commit that touches only protected files, then re-baseline the tag yourself:

   ```sh
   git tag -f acceptance-v1
   ```

3. Note the change and the reason in `docs/decisions.md`.

If you are not sure, keep the check as it is. A strict check can cost time; a loose check can let wrong output through.

## Your two kinds of decisions

Written in `docs/decisions.md`, one line each, with a date:

- `- APPROVED-FALLBACK yaml: needs a full YAML parser, not worth it (2027-02-01)`: lets a target language stay fallback.
- `- ACCEPT-SPEED 7.5x: good enough for our use (2027-03-10)`: lets sprint 19 pass below 10×.

## Getting work off the machine

The machine has no internet. Commit as you go. When you move the folder to a connected machine, `git push --tags` sends everything to GitHub, where CI runs again.

## When the machine is the problem

If something cannot work because of a tooling limit (for example, a missing system library or a tool that is not installed), write down exactly what failed and tell your project contact. `scripts/setup_offline.sh` output is the most useful thing to send.

## Words you will see

| Word | Meaning |
|---|---|
| Lexer | The part that splits source code into pieces (tokens), each labelled with a type like keyword or string. |
| Token | One labelled piece, for example `["Token.Keyword", "def"]`. |
| Pygments | The existing Python highlighter ferrolex must copy exactly. |
| Fixture | A recording of Pygments' tokens for one corpus file. |
| Corpus | The collection of test input files in `corpus/`. |
| Fuzzing | Testing with large numbers of random, mangled inputs. |
| Regex | A text-matching pattern; every Pygments rule is one. |
| Native | ferrolex handles it itself, proven identical to Pygments. |
| Fallback | ferrolex hands the work back to real Pygments: slower, never wrong. |
| Mismatch | Any difference from Pygments. The target is always zero. |
