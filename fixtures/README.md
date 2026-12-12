# fixtures/: recorded Pygments output

Fixtures are **generated**, never edited by hand, and are git-ignored (everything here except this README).

```sh
python tools/make_fixtures.py            # all corpus files, all applicable lexers
python tools/make_fixtures.py --lexer python --html
```

`tools/make_fixtures.py` runs real Pygments over `corpus/` and stores one JSON file per corpus file in `fixtures/tokens/<source>/<alias>/<file>.json`, in the exact format of [docs/interfaces.md §3](../docs/interfaces.md). Each records:

- Pygments and Python versions (fixtures are only valid against exactly these versions; `harness/diff_tokens.py` refuses to compare against fixtures from a different version);
- lexer class and options;
- a hash of the input, to detect stale fixtures;
- the token stream from `list(lexer.get_tokens(text))`, as `[token_type, value]` pairs where `token_type` is `str(ttype)`;
- optionally the `HtmlFormatter` output.

Fixtures are the definition of correct. If ferrolex disagrees with a fixture, ferrolex is wrong (or the lexer must be fallback), never the fixture.

Regenerate them whenever the pinned Pygments or Python version changes.
