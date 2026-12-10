"""Delegation to real Pygments.

Every lexer that ferrolex cannot prove token-for-token equivalent is handled
here, by Pygments itself. This is what makes the project's guarantee possible:
output is never wrong, only sometimes slower.

Pygments is imported lazily so that ``import ferrolex`` stays cheap.
"""

from __future__ import annotations

from typing import Any


def get_lexer_by_name(name: str, **options: Any) -> Any:
    """Return Pygments' own lexer for ``name`` (``pygments.lexers.get_lexer_by_name``)."""
    from pygments.lexers import get_lexer_by_name as _pygments_get_lexer_by_name

    return _pygments_get_lexer_by_name(name, **options)


def highlight(code: str, lexer: Any, formatter: Any, outfile: Any = None) -> Any:
    """Run ``pygments.highlight`` unchanged."""
    from pygments import highlight as _pygments_highlight

    return _pygments_highlight(code, lexer, formatter, outfile)
