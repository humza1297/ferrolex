# ir/: lexer intermediate representation

The IR is a JSON description of one Pygments lexer's **processed** rule table: what `RegexLexer` actually executes after Pygments has expanded `words()`, `include()`, `inherit`, `combined()` and `default()`.

- Produced by `tools/extract_lexers.py` into `ir/lexers/<ClassName>.json` (git-ignored: it is generated, and derived from BSD-2-Clause Pygments code).
- Consumed by `ferrolex-core` (`crates/ferrolex-core/src/ir.rs` is the authoritative definition; this page mirrors it).
- [`example.json`](example.json) is a small hand-written example used by the Rust and Python tests. It is illustrative and is not a real Pygments lexer.

## Schema (version 1)

```text
LexerIr {
  schema_version:   1
  source: {
    pygments_version: string      # pygments.__version__ at extraction
    python_version:   string      # platform.python_version() at extraction
    class_path:       string      # e.g. "pygments.lexers.python.PythonLexer"
  }
  name:             string        # lexer.name
  aliases:          [string]
  filenames:        [string]
  mimetypes:        [string]
  flags:            int           # Python re flag bits (re.MULTILINE == 8)
  status:           "native" | "fallback"
  fallback_reasons: [string]      # empty for native
  states:           { state_name: [Rule] }   # must contain "root"
}

Rule (tagged by "kind"):
  { kind: "match",   pattern: string, action?: Action | null, transition?: Transition | null }
  { kind: "default", transition: Transition }
  { kind: "include", state: string }    # normally already expanded by Pygments
  { kind: "inherit" }                   # normally already expanded by Pygments

Action (tagged by "kind"):
  { kind: "token",       token: "Token.Name.Builtin" }       # str(ttype)
  { kind: "bygroups",    groups: [Action | null] }           # group 1 first; null = skip
  { kind: "using",       target: "this" | { "class": string },
                         state?: [string], options?: { ... } }
  { kind: "unsupported", repr: string }                      # forces status "fallback"

Transition (tagged by "kind"):
  { kind: "push", states: [string] }   # applied in order; "#pop" and "#push" are special
  { kind: "pop",  depth: int }         # "#pop:n"; never removes the bottom state
```

## Mapping from Pygments

| Pygments (processed) | IR |
|---|---|
| `(rex.match, Token.X, None)` | `{"kind":"match","pattern":...,"action":{"kind":"token","token":"Token.X"}}` |
| `bygroups(A, None, B)` | `{"kind":"bygroups","groups":[A, null, B]}` |
| `using(this)` / `using(CssLexer)` | `{"kind":"using","target":"this"}` / `{"kind":"using","target":{"class":"pygments.lexers.css.CssLexer"}}` |
| new state `'#pop'` | `{"kind":"pop","depth":1}` |
| new state `-2` (`'#pop:2'`) | `{"kind":"pop","depth":2}` |
| new state `'#push'` | `{"kind":"push","states":["#push"]}` |
| new state `('a', 'b')` | `{"kind":"push","states":["a","b"]}` |
| `default('#pop')` | `{"kind":"default","transition":{"kind":"pop","depth":1}}` |
| any other callable | `{"kind":"unsupported","repr":"<function ...>"}` |

Pygments represents a `combined('a', 'b')` state as a generated state; the extractor emits it as an ordinary named state.

## Rules

- Rules are tried in order; the first match wins.
- Patterns are matched with Python `pattern.match(text, pos)` semantics using the lexer's `flags`.
- Unknown fields are rejected (`deny_unknown_fields`), so schema drift is caught early.
- Bump `schema_version` (and `SCHEMA_VERSION` in `ir.rs`) on any incompatible change.
