# third_party/: reference sources, packed for offline work

Nothing here is compiled into ferrolex. These are the upstream sources that define "correct", shipped so they can be read and used on a machine with no internet.

| Path | What | Version | License | Used for |
|---|---|---|---|---|
| `pygments-2.21.0.tar.gz` | Pygments source distribution from PyPI (sha256 `610ca751c9bc2492b38eb9a38a7fbc93edbbb2d7182edaf34e66ae493dee5c8c`) | 2.21.0, the reference version pinned in `requirements/dev.txt` | BSD-2-Clause (some example files carry their own licenses) | Reading lexer source and callbacks (sprints 3–4, 12–13); `tests/examplefiles/` feeds `corpus/pygments-examples/` (sprint 2) |
| `cpython-3.12.16/` | CPython's regex engine (`Modules/_sre/`), its Python front end (`Lib/re/`) and `LICENSE` | v3.12.16 | PSF License Agreement (see `cpython-3.12.16/LICENSE`) | The definition of `re` semantics for the regex engine (sprints 5–8) |

## Notes

- The installed Python 3.12 on the development machine is the reference interpreter. Its patch version may differ from 3.12.16; the regex engine is not expected to differ between 3.12 patch releases, but the differential tests against the *installed* Python are what count.
- Extract the Pygments tarball outside the repository or into a git-ignored location, for example:
  `tar -xzf third_party/pygments-2.21.0.tar.gz -C /tmp`
- Copy example files into `corpus/pygments-examples/` only after checking each file's license, and record them in `corpus/pygments-examples/SOURCES.md` ([corpus/README.md](../corpus/README.md)).
- Files are kept byte-for-byte as downloaded (`.gitattributes` disables line-ending conversion here).
