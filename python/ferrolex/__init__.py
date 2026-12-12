"""ferrolex: Pygments' lexers, run by a Rust engine, with identical output.

Status: early scaffolding. No lexer runs natively yet, so every call below is
delegated to real Pygments via :mod:`ferrolex._fallback`. The API shape is the
intended one: a drop-in for ``pygments.highlight`` and
``pygments.lexers.get_lexer_by_name``.

Rule: a lexer is used natively only if it is listed by :func:`native_lexers`,
which only contains lexers proven token-for-token equivalent to Pygments.
Everything else goes to Pygments. Output is never wrong, only sometimes slower.
"""

from __future__ import annotations

from typing import Any

from . import _fallback

__all__ = [
    "NATIVE_AVAILABLE",
    "__version__",
    "get_lexer_by_name",
    "highlight",
    "is_native",
    "native_lexers",
]

# Keep in sync with Cargo.toml ([workspace.package] version) and pyproject.toml.
__version__ = "0.0.0"

try:
    from . import _native  # type: ignore[attr-defined]
except ImportError:  # extension not built (e.g. running from a source checkout)
    _native = None

#: True if the compiled extension ``ferrolex._native`` is importable.
NATIVE_AVAILABLE: bool = _native is not None


def native_lexers() -> list[str]:
    """Aliases of lexers that ferrolex runs natively. Currently always empty."""
    if _native is None:
        return []
    return list(_native.native_lexers())


def is_native(name: str) -> bool:
    """True if the lexer alias ``name`` runs natively."""
    return name.lower() in native_lexers()


def get_lexer_by_name(name: str, **options: Any) -> Any:
    """Drop-in for ``pygments.lexers.get_lexer_by_name``.

    Returns a native ferrolex lexer when ``name`` is proven equivalent, and
    Pygments' own lexer otherwise.
    """
    if is_native(name):
        raise NotImplementedError("native lexer objects arrive in sprint 17")
    return _fallback.get_lexer_by_name(name, **options)


def highlight(code: str, lexer: Any, formatter: Any, outfile: Any = None) -> Any:
    """Drop-in for ``pygments.highlight``.

    Takes the native path only for native lexers with a supported formatter
    configuration; otherwise defers to Pygments.
    """
    return _fallback.highlight(code, lexer, formatter, outfile)
