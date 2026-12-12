# corpus/handwritten/

Tricky inputs written by hand for this project. Each one targets a specific way an engine could diverge from Pygments. Put each file in the directory of the lexer alias it is for (`corpus/handwritten/<alias>/<topic>.<ext>`), and where the language allows comments, start it with a short comment saying what it tests.

Ideas for what belongs here:

- **Line endings**: `\r\n`, lone `\r`, no final newline, only newlines, empty file.
- **Unicode**: non-ASCII identifiers and digits (`٣`, `²`), `\x1c`-`\x1f`, `\v`, U+0085, U+2028/U+2029, combining marks, astral-plane characters, case-folding specials (`ſ`, `K` KELVIN SIGN, `İ`, `ς`).
- **Error recovery**: characters no rule matches, unmatched `\n` inside nested states, deep state stacks that `#pop` past the bottom.
- **State machine edges**: unterminated strings and comments at end of file, deeply nested interpolation, heredocs, embedded languages via `using()`.
- **Regex edges**: empty matches, alternation order (`a|ab`), lazy vs greedy, backreferences, lookbehind at the start of a `using()` sub-lexer.
- **Pathological sizes**: very long lines, very long tokens, many tiny tokens.

Inputs from `corpus/fuzz/` that exposed a real divergence should be minimised and promoted here, so the regression is permanent.
