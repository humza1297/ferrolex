#!/usr/bin/env python3
"""Compare ferrolex token streams against Pygments fixtures.

For each fixture, this will run the same input through ferrolex's native
lexer and compare the result token by token (type and text). On the first
divergence it reports:

- fixture and lexer;
- token index and character offset;
- expected vs actual ``(token_type, value)``;
- a few tokens of context on each side;
- the lexer state stack at that point, when available.

Exit status: 0 if every compared stream is identical, 1 if any differ, 2 on
usage or environment errors (e.g. fixture recorded with a different Pygments
version). Any divergence means the lexer must be fallback.

Implemented in sprint 1 (``--engine pygments``); ``--engine ferrolex`` is
added in sprint 9. Currently a stub: ``--help`` works, running raises
NotImplementedError.
"""

from __future__ import annotations

import argparse
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="diff_tokens.py",
        description="Compare ferrolex output against Pygments fixtures; report the first divergence.",
    )
    parser.add_argument(
        "--engine",
        choices=["pygments", "ferrolex"],
        default="ferrolex",
        help="what to compare against the fixtures: live Pygments (sprint 1) or ferrolex (sprint 9)",
    )
    parser.add_argument(
        "--fixtures",
        type=Path,
        default=REPO_ROOT / "fixtures",
        help="fixtures root; token fixtures are read from DIR/tokens/ (default: fixtures/)",
    )
    parser.add_argument("--lexer", action="append", metavar="ALIAS", help="only check this lexer (repeatable)")
    parser.add_argument("--context", type=int, default=3, help="tokens of context to show (default: 3)")
    parser.add_argument(
        "--keep-going",
        action="store_true",
        help="report the first divergence of every fixture instead of stopping at the first failing one",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    raise NotImplementedError("diff_tokens.py is implemented in sprint 1")


if __name__ == "__main__":
    raise SystemExit(main())
