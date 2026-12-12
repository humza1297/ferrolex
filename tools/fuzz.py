#!/usr/bin/env python3
"""Generate random, mutated and Unicode-heavy inputs for differential testing.

Strategies:

- ``random``: random byte/char soup, biased towards each lexer's punctuation
  and keywords;
- ``mutate``: splice, duplicate, truncate and bit-flip corpus files (keeps
  inputs close to real code, which reaches deep lexer states);
- ``unicode``: inject characters where Python and naive engines disagree:
  non-ASCII digits and letters, ``\\x1c``-``\\x1f``, ``\\v``, U+0085, U+2028,
  combining marks, case-folding specials (U+017F, U+212A, U+0130, U+03C2),
  astral-plane characters, ``\\r`` / ``\\r\\n`` line endings.

Every generated input is fed to both Pygments and ferrolex by the diff harness.
A single mismatch demotes the lexer to fallback. Runs are reproducible from
``--seed``.

Implemented in sprint 2 (basic) and sprints 14-15 (full campaign). Currently a
stub: ``--help`` works, running raises NotImplementedError.
"""

from __future__ import annotations

import argparse
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fuzz.py",
        description="Generate random/mutated/Unicode-heavy inputs for differential testing.",
    )
    parser.add_argument("--lexer", action="append", metavar="ALIAS", help="target lexer alias (repeatable)")
    parser.add_argument(
        "--strategy",
        choices=["random", "mutate", "unicode", "all"],
        default="all",
        help="input generation strategy (default: all)",
    )
    parser.add_argument("--count", type=int, default=1000, help="inputs per lexer (default: 1000)")
    parser.add_argument("--seed", type=int, default=0, help="random seed (default: 0)")
    parser.add_argument("--max-size", type=int, default=4096, help="max input size in characters")
    parser.add_argument(
        "--corpus",
        type=Path,
        default=REPO_ROOT / "corpus",
        help="seed corpus for the mutate strategy (default: corpus/)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "corpus" / "fuzz",
        help="generation mode: write inputs to DIR/<alias>/<index>.txt; campaign mode: failing inputs (default: corpus/fuzz/)",
    )
    parser.add_argument("--campaign", action="store_true", help="compare engine output with Pygments on every input (sprints 14-15)")
    parser.add_argument("--engine", choices=["ferrolex"], default="ferrolex", help="engine to test in campaign mode")
    parser.add_argument("--jobs", type=int, default=4, help="parallel worker processes in campaign mode (default: 4)")
    parser.add_argument("--summary", type=Path, help="campaign summary JSON (harness/fuzz-summaries/fuzz-<seed>.json)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    raise NotImplementedError("fuzz.py is implemented in sprints 2 and 14-15")


if __name__ == "__main__":
    raise SystemExit(main())
