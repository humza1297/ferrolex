# Success criteria

> None of these are met yet. This file defines what "done" means; it is not a status report.

All criteria are measured against one pinned Pygments version and one pinned Python version, recorded alongside the results. The reference versions are **Pygments 2.21.0** and **Python 3.12** (the development machine's interpreter).

## Equivalence

- **Every lexer marked native**: token stream (type and text) identical to Pygments on **100%** of corpus files and on **≥100,000** fuzzed inputs. **One mismatch → fallback.**
- **Regex engine**: agrees with Python `re` on match position and **all groups** across **≥50,000** differential cases.
- **HTML output**: byte-identical to Pygments `HtmlFormatter` for native lexers.

## Coverage

- **Native coverage** on a fixed list of 20 common languages:
  Python, JavaScript, TypeScript, C, C++, Java, Rust, Go, HTML, CSS,
  JSON, YAML, Bash, SQL, Ruby, PHP, C#, Kotlin, XML, Markdown.

- Report the **overall percentage of Pygments lexers** that are native, with the fallback reason for each of the rest.

## Performance

- Target **≥10× faster tokenization** than Pygments on files **≥1 MB** (single core). **To be validated**; this is a target, not a claim, until `harness/bench.py` measures it on verified-identical output.
