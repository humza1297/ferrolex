# Interfaces the acceptance checks rely on

**Protected file.** Claude Code must implement these interfaces exactly and must not change this file. If an interface turns out to be wrong or impossible, stop and tell the human (see [workflow.md](workflow.md)).

`scripts/accept.sh N` ([acceptance/README.md](../acceptance/README.md)) checks every sprint by talking to ferrolex only through the interfaces below and comparing the answers with **real Python `re` and real Pygments**, computed fresh by the acceptance runner itself. That is what makes the checks independent of the code being checked: the acceptance runner was written before the engine, and never uses ferrolex's own tests, fixtures or reports as evidence of correctness.

Conventions used everywhere:

- **Text is Unicode.** Files are UTF-8. Over JSON, strings are ordinary JSON strings.
- **Positions are Python string indices** (code points), never UTF-8 byte offsets.
- **Token types** are written as `str(ttype)` in Pygments, e.g. `"Token.Keyword"`, `"Token.Literal.String.Double"`.
- **"Identical to Pygments"** means equal to `list(pygments.lexers.get_lexer_by_name(alias).get_tokens(text))` with default lexer options, under the reference versions (Python 3.12, Pygments 2.21.0).
- **JSONL** means one JSON object per line, UTF-8, `\n` line endings.
- All Rust commands below are run as `cargo run --release --quiet -p <crate> --example <name> -- <args>`. They must work offline.

## 1. The 20 target languages

Pygments aliases, used as directory names and in all interfaces:

`python javascript typescript c cpp java rust go html css json yaml bash sql ruby php csharp kotlin xml markdown`

INI (alias `ini`) is the first lexer implemented (sprint 9) and is treated as a 21st language from sprint 9 on.

## 2. Corpus layout (sprints 1–2)

```text
corpus/<source>/<alias>/<file>
```

- `<source>` is one of `handwritten`, `stdlib`, `pygments-examples`, `large`.
- `<alias>` is the Pygments alias above. The file is lexed with that alias, whatever its extension.
- Every file must be valid UTF-8.
- Every file outside `handwritten/` is listed (by its path relative to `corpus/<source>/`) in `corpus/<source>/SOURCES.md`, together with its origin, upstream version and license.
- `corpus/large/<alias>/` holds the files of 1 MB or more used for performance checks.

## 3. Token fixtures (sprint 1)

`python tools/make_fixtures.py` (no arguments) writes one fixture per corpus file:

```text
fixtures/tokens/<source>/<alias>/<file>.json
```

```json
{
  "format": 1,
  "pygments_version": "2.21.0",
  "python_version": "3.12.x",
  "lexer": "python",
  "source": "corpus/stdlib/python/textwrap.py",
  "source_sha256": "<hex sha256 of the file's bytes>",
  "tokens": [["Token.Keyword", "def"], ["Token.Text", " "]]
}
```

`tokens` is exactly `[[str(t), v] for t, v in lexer.get_tokens(text)]`, where `text` is the file decoded as UTF-8 with no newline translation.

## 4. Diff tool (sprints 1, 9)

```text
python harness/diff_tokens.py --engine pygments|ferrolex [--fixtures DIR] [--lexer ALIAS ...]
```

- `--fixtures DIR` is the fixtures root (default `fixtures/`); token fixtures are read from `DIR/tokens/`.
- `--engine pygments` re-lexes each fixture's source with live Pygments; `--engine ferrolex` uses the engine CLI (section 7).
- Exit codes: **0** = no differences; **1** = at least one difference; **2** = refused to run (for example, a fixture's `pygments_version` or `python_version` differs from the running ones, or a fixture is malformed).
- For every differing fixture it prints one line, in this exact shape, followed by any context it likes:

  ```text
  DIFF <path of the fixture relative to DIR/tokens> token <index>: expected [<type>, <text>] got [<type>, <text>]
  ```

  `<text>` is printed as a JSON string. If one stream is shorter, the missing side is printed as `[]`.
- When refusing because of a version mismatch, the message contains the word `version`.

## 5. Fuzzer (sprints 2, 14, 15)

Generate inputs:

```text
python tools/fuzz.py --lexer ALIAS --count N --seed S --out DIR
```

Writes `DIR/<alias>/<index>.txt` for index `000000` … (6 digits), UTF-8. Same arguments must give byte-identical files. Inputs never contain surrogate code points.

Campaign mode:

```text
python tools/fuzz.py --campaign --engine ferrolex --count N --seed S --jobs 4 --summary PATH [--lexer ALIAS ...]
```

Writes a JSON summary to `PATH`:

```json
{
  "seed": 12345,
  "pygments_version": "2.21.0",
  "python_version": "3.12.x",
  "languages": {
    "python": {
      "inputs": 100000,
      "fallback": false,
      "mismatches": [{"id": "python-12345-000417", "input": "corpus/fuzz/python/12345-000417.txt"}]
    }
  }
}
```

Summaries are stored as `harness/fuzz-summaries/fuzz-<seed>.json` and are committed (they are evidence).

## 5b. Recorded regex cases (sprint 2)

`python tools/regex_cases.py` writes `fixtures/regex/cases.jsonl`, one case per line:

```json
{"pattern": "a|ab", "flags": 0, "text": "xab", "pos": 1, "expected": {"error": null, "span": [1, 2], "groups": []}}
```

`expected` is what Python's `re.compile(pattern, flags).match(text, pos)` returned, in the same shape as an `rx` match response (section 6): `error` is `null` or `"invalid"`, `span` is `[start, end]` or `null`, `groups` has one entry per capturing group.

## 6. Regex engine CLI `rx` (sprints 5–8)

```text
cargo run --release --quiet -p ferrolex-regex --example rx -- --batch
```

Reads JSONL requests on stdin, writes exactly one JSONL response per request, in order.

Request `compile`:

```json
{"op": "compile", "pattern": "(?P<x>a)|b", "flags": 0}
```

Response: `{"unsupported": null, "error": null, "groups": 1, "groupindex": {"x": 1}}`

Request `match` (Python `re.compile(pattern, flags).match(text, pos)`):

```json
{"op": "match", "pattern": "a|ab", "flags": 0, "text": "xab", "pos": 1}
```

Response: `{"unsupported": null, "error": null, "span": [1, 2], "groups": [[1, 2]]}`

- `flags` uses Python's bit values: `re.I`=2, `re.M`=8, `re.S`=16, `re.U`=32, `re.X`=64, `re.A`=256.
- `unsupported`: `null`, or a short reason string if ferrolex refuses this pattern (it would fall back to Pygments). When set, the other fields are ignored.
- `error`: `null`; `"invalid"` if Python's `re.compile` would raise; `"budget"` if the step budget was exceeded (match requests only).
- `span`: `[start, end]` of the match, or `null` for no match. `groups`: one entry per capturing group, `[start, end]` or `null` if the group did not participate.

Other modes:

- `rx -- --info` prints `{"unidata_version": "<Unicode version of the built-in tables>"}`.
- `rx -- --dump-classes` prints one JSON object describing, for `str` patterns without `re.ASCII` (surrogate code points U+D800–U+DFFF are ignored on both sides, since Rust strings cannot hold them):
  - `"w"`, `"d"`, `"s"`: sorted lists of inclusive `[lo, hi]` code point ranges matched by `\w`, `\d`, `\s`;
  - `"ignorecase"`: an object mapping a code point (decimal, as a string) to the sorted list of code points that `re.fullmatch(re.escape(chr(c)), chr(d), re.IGNORECASE)` accepts, listed only when that set is not just `[c]`.

## 6b. IR validator (sprint 3)

```text
cargo run --release --quiet -p ferrolex-core --example validate_ir -- ir/lexers
```

Loads every `*.json` file in the directory with the Rust IR types and validates it. Prints a last line `checked <N>, valid <V>, invalid <I>` and exits 0 only if `I` is 0. For each invalid file it prints the file name and the reason.

## 7. Engine CLI `engine` (sprints 9–16)

```text
cargo run --release --quiet -p ferrolex-py --example engine -- --batch [--ir-dir ir/lexers]
```

Reads JSONL requests, writes one JSONL response per request, in order.

| Request | Response |
|---|---|
| `{"op": "status", "lexer": "ini"}` | `{"status": "native"}` or `{"status": "fallback", "reason": "..."}` |
| `{"op": "tokens", "lexer": "ini", "text": "..."}` | `{"status": "native", "tokens": [["Token.Keyword", "x"], ...]}` or `{"status": "fallback", "reason": "..."}` |
| `{"op": "html", "lexer": "ini", "text": "..."}` | `{"status": "native", "html": "..."}` or `{"status": "fallback", "reason": "..."}` |

- `tokens` must equal Pygments' token stream (see conventions).
- `html` must equal `pygments.highlight(text, get_lexer_by_name(alias), HtmlFormatter())` byte for byte.
- The engine never calls Python or Pygments. If it cannot be sure, it answers `fallback`. A fallback answer is never counted as a correct native answer.

## 8. Lexer IR and coverage report (sprints 3–4, 15)

- `python tools/extract_lexers.py --all` writes `ir/lexers/<ClassName>.json` for **every** class in `pygments.lexers.LEXERS`, following [ir/README.md](../ir/README.md). `status: "native"` in the IR means "representable, a native candidate"; the engine still decides at runtime (section 7).
- Every string in `fallback_reasons` starts with one of these codes, then `: ` and details:

  | Code | Meaning (checked by the acceptance runner where possible) |
  |---|---|
  | `not-regex-lexer` | The class is not a `RegexLexer` subclass |
  | `overrides-get-tokens-unprocessed` | The class overrides `get_tokens_unprocessed` |
  | `custom-callback` | A rule's action is a Python function not from `pygments.lexer` |
  | `unsupported-regex` | A pattern uses a regex feature ferrolex does not support (name it) |
  | `uses-fallback-lexer` | `using()` points at a lexer that is itself fallback |
  | `other` | Anything else; the detail must explain it |

- `python tools/extract_lexers.py --report` writes `docs/coverage.md` with:
  - a line `Total lexers: <N>` and a line `Native: <M> (<P>%)`;
  - a section `## Target languages` containing a table with header `| alias | class | status | sprint | notes |`, one row per target language, `status` being `native`, `candidate` or `fallback`, and `sprint` the sprint that handles it (10–13);
  - a section `## All lexers` with a table `| class | aliases | status | reason |`.

## 8b. Baseline timings and benchmark report (sprints 2, 18–19)

- `python harness/bench.py --engine pygments --out harness/baseline.json` writes `{"python_version", "pygments_version", "machine": {...}, "languages": {alias: {"files": n, "bytes": n, "seconds": s}}}` covering all 20 target languages. The file is committed.
- `docs/benchmarks.md` (sprints 18–19) states the machine, Python and Pygments versions, a table with one row per target language, and one line of the form `Median speedup (files of 1 MB or more): <x>x`.

## 9. Python API (sprints 17–20)

After `maturin develop --release`:

- `ferrolex.get_lexer_by_name(alias, **options)` returns an object whose `get_tokens(text)` yields `(tokentype, value)` pairs equal to Pygments' (with real Pygments token types).
- `ferrolex.highlight(code, lexer, formatter, outfile=None)` returns exactly what `pygments.highlight` returns for the same arguments.
- `ferrolex.native_lexers()` lists the native aliases.
- `ferrolex.explain(lexer, formatter=None)` returns `"native"` if that combination runs natively, else `"fallback: <reason>"`.
- Environment variable `FERROLEX_OFF=1`: every call is delegated to Pygments (`explain` returns `"fallback: FERROLEX_OFF"`).
- Environment variable `FERROLEX_STATS=<path>`: at interpreter exit, write `{"native_calls": {alias: n}, "fallback_calls": {alias: n}}` to that path.

## 10. Documentation tools (sprint 20)

- `python -m sphinx -b html -q examples/sphinx OUTDIR` builds the Sphinx example with ferrolex enabled; with `FERROLEX_OFF=1` the same command must produce plain Pygments output.
- `python examples/markdown/build.py OUTDIR` renders every `examples/markdown/*.md` to `OUTDIR/<name>.html` with Python-Markdown (`fenced_code`, `codehilite`) and ferrolex enabled; same `FERROLEX_OFF=1` rule.

## 11. Human decisions file

`docs/decisions.md` is written by the human (or by Claude Code only when the human dictates the exact line). The acceptance runner reads two kinds of lines:

```text
- APPROVED-FALLBACK <alias>: <reason>
- ACCEPT-SPEED <factor>x: <reason>
```

An approved fallback lets a target language stay fallback without failing its sprint. An accepted speed lets sprint 19 pass below 10×. The runner prints every decision it used, so they are always visible.
