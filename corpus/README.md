# corpus/: test inputs

Every input here is fed to both Pygments and ferrolex. Pygments' output on it (recorded by `tools/make_fixtures.py`) is the definition of correct.

## Layout

Files live at `corpus/<source>/<alias>/<file>`, where `<alias>` is the Pygments lexer alias used to lex the file (for example `python`, `cpp`, `ini`), whatever its extension. See [docs/interfaces.md §2](../docs/interfaces.md).

| `<source>` | Contents | Tracked in git |
|---|---|---|
| `handwritten/` | Tricky inputs written by hand for this project | yes |
| `stdlib/` | Files copied from the Python standard library | yes, once added |
| `pygments-examples/` | Pygments' example files (`tests/examplefiles/` in the Pygments source tree) | yes, once added |
| `large/` | One file of 1 MB or more per language, for performance (may concatenate other corpus files) | yes, once added |
| `fuzz/` | Failing inputs saved by `tools/fuzz.py` | no (git-ignored); promote interesting ones to `handwritten/` |

## Allowed sources

Only these, so the corpus is legally clean and builds stay offline:

1. **Our own files**, written for this project (MIT, like the rest of the repository).
2. **The Python standard library** of the reference interpreter (on the development machine: the installed Python 3.12, e.g. `python3.12 -c "import sysconfig; print(sysconfig.get_paths()['stdlib'])"`). Licensed under the PSF License Agreement, which permits copying and redistribution provided the PSF copyright notice is retained. Keep each file's header intact and record the exact Python version it came from.
3. **Pygments' example files**, from `tests/examplefiles/` in `third_party/pygments-2.21.0.tar.gz` (the reference Pygments, packed for offline use; see [third_party/README.md](../third_party/README.md)). Pygments is BSD-2-Clause, but some example files are third-party code with their own licenses. Check each file before adding it and skip anything whose license is unclear or incompatible.

Not allowed: files scraped from the web, other projects' repositories, or anything of unknown provenance.

## Provenance

When adding files from sources 2 or 3, record for each one, on **one line** of `corpus/<source>/SOURCES.md`: its path relative to that directory (e.g. `python/textwrap.py`), original path, upstream version or tag, and license name. Keep files byte-for-byte identical to upstream: no reformatting and no line-ending conversion (`.gitattributes` marks `corpus/` as binary-safe for this reason).
