# Design

> Status: this describes the intended architecture. None of it is implemented yet.

## Principles

1. **Token-for-token equivalence with Pygments is the only definition of correct.** For a given Pygments version, Python version, lexer, options and input, ferrolex must produce exactly the token stream of `list(lexer.get_tokens(text))`: same token types, same text, same order. No "close enough", no "visually identical".
2. **Refuse when unsure.** Any lexer that cannot be proven equivalent is marked *fallback* and handed back to real Pygments. Output is never wrong, only sometimes slower.
3. **The core is built from scratch.** The regex engine reproduces Python `re` semantics and uses no third-party regex crates (`regex`, `fancy-regex`, `onig`, `pcre2`, ...). The lexer compiler, state-machine runtime and HTML formatter are also our own. Rust dependencies are limited to `serde`/`serde_json` (IR) and `pyo3` (bindings only).
4. **Development works fully offline** once dependencies are vendored ([offline.md](offline.md)).

## Pipeline

```
           Python (reference)                         Rust (ferrolex)
┌──────────────────────────────────┐
│ Pygments lexer classes           │
│   tokens = { 'root': [...] }     │
└───────────────┬──────────────────┘
                │ 1. extraction (tools/extract_lexers.py)
                ▼
┌──────────────────────────────────┐
│ JSON IR, one file per lexer      │  ir/README.md, ferrolex-core::ir
│ status: native | fallback        │
└───────────────┬──────────────────┘
                │ 2. compile (ferrolex-core::runtime::CompiledLexer::from_ir)
                ▼
        ┌───────────────────────────────────────────────┐
        │ compiled states → rules → ferrolex-regex       │
        └───────────────┬───────────────────────────────┘
                        │ 3. runtime (state stack, actions, error recovery)
                        ▼
        ┌───────────────────────────────────────────────┐
        │ tokens == list(lexer.get_tokens(text))         │
        └───────────────┬───────────────────────────────┘
                        │ 4. formatter (ferrolex-html)
                        ▼
        ┌───────────────────────────────────────────────┐
        │ HTML == highlight(text, lexer, HtmlFormatter())│
        └───────────────────────────────────────────────┘
```

### 1. Extraction → IR

We do not parse Pygments' source. We import Pygments and let it process each lexer class the way it does at runtime (`RegexLexerMeta.get_tokendefs` / `_process_state`). That expands `words()`, `include()`, `inherit`, `combined()` and `default()`, so the extracted tables are exactly what Pygments executes. Each lexer becomes one JSON file (schema: [ir/README.md](../ir/README.md)), recording the Pygments and Python versions it came from.

Extraction also classifies each lexer. Anything not representable is recorded with a reason and the lexer is `fallback`, for example:

- not a `RegexLexer` (hand-written `get_tokens_unprocessed`, `DelegatingLexer`, ...);
- `ExtendedRegexLexer` callbacks that use the lexer context;
- callback actions other than `bygroups`, `using` and token types;
- `using()` targets that are themselves fallback;
- lexer-specific preprocessing, `analyse_text`-dependent behaviour, or filters;
- regex features `ferrolex-regex` reports as `Unsupported`.

Being *representable* only makes a lexer a native **candidate**.

### 2. Compile

`CompiledLexer::from_ir` compiles every pattern with `ferrolex-regex` using the lexer's flags (Pygments' default is `re.MULTILINE`), resolves state names to ids, and compiles actions. Any error refuses the whole lexer.

### 3. Runtime

The runtime mirrors `RegexLexer.get_tokens_unprocessed` line by line:

- At `pos`, try the current state's rules in order with `pattern.match(text, pos)`. The first match wins (not the longest).
- Run the action: a token type yields `(pos, ttype, m.group())` (even if empty); `bygroups` yields non-empty groups and calls callables for participating groups; `using(...)` runs another lexer's `get_tokens_unprocessed` on the matched text, offset by the match start.
- Apply the transition: tuples are applied left to right (`#pop` only if depth > 1, `#push` duplicates the top); `#pop:n` removes `n` states but never the bottom one.
- Advance to `m.end()`.
- If nothing matches: on `\n`, reset the stack to `['root']` and yield `(Whitespace, '\n')`; otherwise yield `(Error, char)` for one code point; at end of text, stop.

`get_tokens` adds the preprocessing of `Lexer.get_tokens`: `\r\n` and `\r` become `\n`, `stripall` / `stripnl`, `tabsize`, and `ensurenl` appends a final `\n`.

Positions inside Rust are UTF-8 byte offsets on `char` boundaries; Python's are code-point indices. Only token types and text are compared, so this does not affect equivalence, but anything that exposes offsets must convert. Python `str` can contain lone surrogates and Rust `str` cannot; such inputs always fall back.

### 4. Regex engine (`ferrolex-regex`)

A backtracking engine that reproduces CPython's `_sre`:

- Python's parser behaviour, including quirks (literal `{` when not a valid repeat, inline flags, verbose mode, possessive quantifiers and atomic groups from 3.11);
- leftmost, first-alternative-wins matching, lazy / greedy / possessive repeats, Python's capture semantics in repeats;
- `pattern.match(text, pos)` semantics: `^`/`\A` refer to the real start of the string and lookbehind can see text before `pos`;
- Python's `\w`, `\d`, `\s` (`str.isalnum`, `str.isdecimal`, `Py_UNICODE_ISSPACE`) from the reference CPython's Unicode database, not Rust's;
- `IGNORECASE` as `_sre` does it: simple lowercase mapping plus the `_casefix` equivalences, no multi-character folding.

Python has no step limit. ferrolex has one; when it is exceeded the input is handed to Pygments.

### 5. HTML formatter (`ferrolex-html`)

Byte-identical to `HtmlFormatter` for a supported subset of options: escaping, CSS class names (`STANDARD_TYPES` plus `-Suffix` for subtypes), merging adjacent same-class tokens, line handling for `linenos`/`hl_lines`/anchors, and the wrapper markup. Unsupported options go to Pygments' formatter.

### 6. Python layer

`ferrolex.get_lexer_by_name` and `ferrolex.highlight` are drop-ins for their Pygments counterparts. The native path is used only for lexers in `native_lexers()` with a supported formatter configuration; everything else calls Pygments unchanged.

## The fallback rule

A lexer is **native** only if all of the following hold for the pinned Pygments and Python versions:

1. extraction represented it completely (no `Unsupported` actions or regex features);
2. its token stream is identical to Pygments on **100%** of corpus files that apply to it;
3. its token stream is identical on **at least 100,000** fuzzed inputs;
4. every lexer it reaches through `using()` is itself native.

One mismatch, anywhere, makes it **fallback**, with the reason recorded. Fallback is not a failure mode; it is how the project guarantees correct output. At runtime, a native lexer that hits something it cannot reproduce (step budget exceeded, lone surrogates, unsupported option) also falls back for that call.

Equivalence is tied to versions: fixtures and native status are recorded against an exact Pygments and Python version, and are re-verified when either changes.

## Testing strategy

- **Fixtures** (`tools/make_fixtures.py`): Pygments' own output on the corpus is the ground truth.
- **Differential diffing** (`harness/diff_tokens.py`): first divergence, with context and state stack.
- **Fuzzing** (`tools/fuzz.py`): random, mutated and Unicode-heavy inputs, compared live against Pygments.
- **Regex differential tests**: `ferrolex-regex` vs Python `re` on match position and all group spans.
- **Benchmarks** (`harness/bench.py`): only on inputs where outputs were verified identical.
