#!/usr/bin/env python3
"""Timing harness: Pygments vs ferrolex tokenization (and HTML formatting).

Measures wall-clock time for ``list(lexer.get_tokens(text))`` on corpus files,
single-threaded, with warm-up runs and repeated measurements (reporting
median and spread). Before timing, it checks the two outputs are identical;
a speedup on wrong output is not reported.

The headline target (docs/success-criteria.md) is >=10x faster tokenization
than Pygments on files >=1 MB, single core. That number is unvalidated until
this harness produces it.

Baseline (Pygments-only) timings are recorded in session 1; comparisons in
sessions 8 and 9. Currently a stub: ``--help`` works, running raises
NotImplementedError.
"""

from __future__ import annotations

import argparse
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bench.py",
        description="Time Pygments vs ferrolex tokenization on corpus files.",
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        default=REPO_ROOT / "corpus",
        help="corpus root directory (default: corpus/)",
    )
    parser.add_argument("--lexer", action="append", metavar="ALIAS", help="only benchmark this lexer (repeatable)")
    parser.add_argument(
        "--engine",
        choices=["pygments", "ferrolex", "both"],
        default="both",
        help="which engine(s) to time (default: both)",
    )
    parser.add_argument("--min-size", type=int, default=0, help="skip files smaller than this many bytes")
    parser.add_argument("--repeat", type=int, default=5, help="measured runs per file (default: 5)")
    parser.add_argument("--warmup", type=int, default=1, help="warm-up runs per file (default: 1)")
    parser.add_argument("--html", action="store_true", help="also time HtmlFormatter output")
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "harness" / "results",
        help="where to write results (default: harness/results/, git-ignored)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    raise NotImplementedError("bench.py is implemented in sessions 1, 8 and 9")


if __name__ == "__main__":
    raise SystemExit(main())
