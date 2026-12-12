#!/usr/bin/env python3
"""Dump Pygments lexers' processed rule tables to ferrolex JSON IR.

For each selected lexer class this will:

1. let Pygments process the class's ``tokens`` table (``get_tokendefs`` /
   ``_process_state``), which expands ``words()``, ``include()``, ``inherit``,
   ``combined()`` and ``default()``;
2. write one ``<ir-dir>/<ClassName>.json`` file in the schema described in
   ``ir/README.md`` (mirrored by ``crates/ferrolex-core/src/ir.rs``);
3. classify the lexer as ``native`` candidate or ``fallback``, recording a
   human-readable reason for every fallback (not a ``RegexLexer``, overrides
   ``get_tokens_unprocessed``, uses callbacks, uses ``ExtendedRegexLexer``
   context, has filters, uses an unsupported regex feature, ...).

Being a ``native`` *candidate* is not enough to run natively: a lexer only
becomes native after it passes the fixture and fuzz checks (sprints 9-14).

Implemented in sprints 3-4. Currently a stub: ``--help`` works, running raises
NotImplementedError.
"""

from __future__ import annotations

import argparse
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="extract_lexers.py",
        description="Dump Pygments lexers' processed rule tables to ferrolex JSON IR.",
    )
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument(
        "--lexer",
        action="append",
        metavar="ALIAS",
        help="lexer alias to extract (repeatable)",
    )
    selection.add_argument("--all", action="store_true", help="extract every lexer Pygments ships")
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "ir" / "lexers",
        help="output directory (default: ir/lexers/, git-ignored)",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="also write a native/fallback classification report (JSON) to this path",
    )
    parser.add_argument("--pretty", action="store_true", help="indent JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    raise NotImplementedError("extract_lexers.py is implemented in sprints 3-4")


if __name__ == "__main__":
    raise SystemExit(main())
