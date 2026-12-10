#!/usr/bin/env python3
"""Record Pygments' token streams for the corpus as reference fixtures.

For every corpus file and every lexer that applies to it, this will run
``list(lexer.get_tokens(text))`` under real Pygments and store the result as a
fixture in ``fixtures/`` (git-ignored). Each fixture records:

- the Pygments and Python versions used (fixtures are only valid against the
  exact versions recorded; the diff tool refuses mismatches);
- the lexer class and options;
- a hash of the input, so stale fixtures are detected;
- the token stream as a list of ``[token_type, value]`` pairs, where
  ``token_type`` is ``str(ttype)``, e.g. ``"Token.Name.Builtin"``;
- optionally the ``HtmlFormatter`` output, for byte-identical HTML checks.

Fixtures are the definition of correct. Implemented in session 1. Currently a
stub: ``--help`` works, running raises NotImplementedError.
"""

from __future__ import annotations

import argparse
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="make_fixtures.py",
        description="Record Pygments token streams for the corpus as reference fixtures.",
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        default=REPO_ROOT / "corpus",
        help="corpus root directory (default: corpus/)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "fixtures",
        help="fixture output directory (default: fixtures/, git-ignored)",
    )
    parser.add_argument(
        "--lexer",
        action="append",
        metavar="ALIAS",
        help="only record fixtures for this lexer alias (repeatable; default: all applicable)",
    )
    parser.add_argument(
        "--html",
        action="store_true",
        help="also record HtmlFormatter output for each fixture",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite existing fixtures even if their input hash is unchanged",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    raise NotImplementedError("make_fixtures.py is implemented in session 1")


if __name__ == "__main__":
    raise SystemExit(main())
