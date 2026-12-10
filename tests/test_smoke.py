"""Smoke tests for the scaffolding: the package imports and the CLIs parse."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

SCRIPTS = [
    "tools/extract_lexers.py",
    "tools/make_fixtures.py",
    "tools/fuzz.py",
    "harness/diff_tokens.py",
    "harness/bench.py",
]


def test_package_imports() -> None:
    import ferrolex

    assert ferrolex.__version__ == "0.0.0"
    assert callable(ferrolex.highlight)
    assert callable(ferrolex.get_lexer_by_name)


def test_nothing_is_native_yet() -> None:
    import ferrolex

    assert ferrolex.native_lexers() == []
    assert not ferrolex.is_native("python")


def test_highlight_falls_back_to_pygments() -> None:
    pygments = pytest.importorskip("pygments")
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import PythonLexer

    import ferrolex

    code = "def f(x):\n    return x + 1\n"
    expected = pygments.highlight(code, PythonLexer(), HtmlFormatter())
    actual = ferrolex.highlight(code, ferrolex.get_lexer_by_name("python"), HtmlFormatter())
    assert actual == expected


@pytest.mark.parametrize("script", SCRIPTS)
def test_cli_help(script: str) -> None:
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / script), "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout


def test_example_ir_is_valid_json() -> None:
    data = json.loads((REPO_ROOT / "ir" / "example.json").read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert "root" in data["states"]
