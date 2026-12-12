"""Self-tests for the acceptance runner (protected).

They prove the checks in acceptance/accept.py PASS a correct engine and FAIL a
wrong one, using stand-in engines built on Python re and Pygments ("mock good")
and the same with deliberate errors ("mock bad"). They never touch the real
engine, so they pass before any of it exists.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import platform
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("pygments")

REPO_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("ferrolex_accept", REPO_ROOT / "acceptance" / "accept.py")
accept = importlib.util.module_from_spec(_spec)
sys.modules["ferrolex_accept"] = accept
_spec.loader.exec_module(accept)


@pytest.fixture
def mock(monkeypatch):
    def set_mode(mode: str) -> None:
        monkeypatch.setattr(accept, "MOCK", mode)

    set_mode("good")
    return set_mode


def ctx(root: Path = REPO_ROOT, scale: float = 0.01) -> "accept.Ctx":
    return accept.Ctx(root=root, scale=scale, seed=4242)


def write_corpus(root: Path) -> None:
    files = {
        "handwritten/ini/basic.ini": "[section]\nkey = value\n; comment\n",
        "handwritten/ini/broken.ini": "[unclosed\n=x\r\nk=${v}\n",
        "handwritten/python/f.py": "def f(x):\n    return f'{x!r}'  # c\n",
    }
    for rel, text in files.items():
        p = root / "corpus" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))


def write_fixtures(c: "accept.Ctx") -> None:
    import pygments

    for f in accept.corpus(c):
        raw = f.path.read_bytes()
        fx = {
            "format": 1, "pygments_version": pygments.__version__, "python_version": platform.python_version(),
            "lexer": f.alias, "source": f.path.relative_to(c.root).as_posix(),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "tokens": accept.pyg_tokens_raw(f.alias, raw.decode("utf-8")),
        }
        p = accept.fixture_path(c, f)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(fx), encoding="utf-8")


def test_every_sprint_has_checks_with_unique_ids() -> None:
    ids = [c.cid for c in accept.COMMON]
    for n in range(1, 21):
        assert accept.CHECKS.get(n), f"sprint {n} has no automated checks"
        ids += [c.cid for c in accept.CHECKS[n]]
    assert len(ids) == len(set(ids))


def test_every_sprint_spec_exists_and_lists_its_checks() -> None:
    for n in range(1, 21):
        spec = (REPO_ROOT / "docs" / "sprints" / f"sprint-{n:02d}.md").read_text(encoding="utf-8")
        for c in accept.CHECKS[n]:
            assert c.cid in spec, f"{c.cid} not described in sprint-{n:02d}.md"


@pytest.mark.parametrize("level", ["basic", "advanced", "full"])
def test_regex_differential_passes_correct_and_fails_wrong(mock, level: str) -> None:
    cases = accept.regex_cases(1, level, 400)
    assert len({c["pattern"] for c in cases}) > 200
    assert accept.regex_diff(ctx(), cases).status == "PASS"
    mock("bad")
    assert accept.regex_diff(ctx(), cases).status == "FAIL"


def test_regex_generator_is_deterministic() -> None:
    assert accept.regex_cases(7, "full", 50) == accept.regex_cases(7, "full", 50)
    assert accept.regex_cases(7, "full", 50) != accept.regex_cases(8, "full", 50)


def test_tricky_regex_cases(mock) -> None:
    assert accept.s6_tricky(ctx()).status == "PASS"
    assert accept.s7_tricky(ctx()).status == "PASS"
    mock("bad")
    assert accept.s7_tricky(ctx()).status == "FAIL"


def test_invalid_pattern_check(mock) -> None:
    assert accept.s5_invalid(ctx(scale=0.05)).status == "PASS"
    mock("bad")
    assert accept.s5_invalid(ctx(scale=0.05)).status == "FAIL"


def test_unicode_tables_reference() -> None:
    exp = accept.expected_classes(limit=0x2200)
    assert exp["ignorecase"][str(ord("k"))] == [ord("K"), ord("k"), 0x212A]
    assert [0x30, 0x39] in exp["d"]


def test_unicode_checks_with_mock(mock) -> None:
    assert accept.s8_version(ctx()).status == "PASS"
    assert accept.s8_classes(ctx()).status == "PASS"
    assert accept.s8_ignorecase(ctx()).status == "PASS"


def test_lexer_checks_pass_correct_and_fail_wrong(mock, tmp_path: Path) -> None:
    write_corpus(tmp_path)
    assert accept.s9_edges(ctx(tmp_path)).status == "PASS"
    assert accept.lang_corpus_check(ctx(tmp_path, scale=1), ["ini", "python"]).status == "PASS"
    assert accept.lang_fuzz_check(ctx(tmp_path), ["ini"], 2000).status == "PASS"
    mock("bad")
    assert accept.s9_edges(ctx(tmp_path)).status == "FAIL"
    assert accept.lang_fuzz_check(ctx(tmp_path), ["ini"], 2000).status == "FAIL"


def test_lexer_fuzz_inputs_are_deterministic_and_varied() -> None:
    base = ["[s]\nk=v\n" * 20, "x = 1\n" * 50]
    a = accept.lex_inputs(3, "ini", base, 200)
    assert a == accept.lex_inputs(3, "ini", base, 200)
    assert len(set(a)) > 150


def test_html_check_with_mock(mock, tmp_path: Path, monkeypatch) -> None:
    write_corpus(tmp_path)
    monkeypatch.setattr(accept, "ALL_LANGS", ["ini"])
    assert accept.s16_corpus(ctx(tmp_path, scale=1)).status == "PASS"
    mock("bad")
    assert accept.s16_fuzz(ctx(tmp_path)).status == "FAIL"


def test_fixture_checks_detect_tampering(tmp_path: Path) -> None:
    write_corpus(tmp_path)
    c = ctx(tmp_path, scale=1)
    write_fixtures(c)
    assert accept.s1_fixtures_complete(c).status == "PASS"
    assert accept.s1_fixtures_genuine(c).status == "PASS"
    victim = next((tmp_path / "fixtures" / "tokens").rglob("basic.ini.json"))
    fx = json.loads(victim.read_text(encoding="utf-8"))
    fx["tokens"][1][1] += "X"
    victim.write_text(json.dumps(fx), encoding="utf-8")
    assert accept.s1_fixtures_genuine(ctx(tmp_path, scale=1)).status == "FAIL"
    (tmp_path / "corpus" / "handwritten" / "python" / "f.py").unlink()
    assert accept.s1_fixtures_complete(ctx(tmp_path, scale=1)).status == "FAIL"


def _export_ir(cls: type) -> dict:
    """Minimal faithful export of a Pygments class, to exercise the IR comparator."""
    from pygments.token import _TokenType

    states = {}
    for state, rules in accept.processed_tokens(cls).items():
        out = []
        for rexmatch, action, new in rules:
            pat = rexmatch.__self__.pattern
            rule: dict = {"kind": "match", "pattern": pat}
            if type(action) is _TokenType:
                rule["action"] = {"kind": "token", "token": str(action)}
            elif action is None:
                rule["action"] = None
            else:
                rule["action"] = {"kind": "unsupported", "repr": repr(action)}
            if new is None:
                rule["transition"] = None
            elif isinstance(new, int):
                rule["transition"] = {"kind": "pop", "depth": -new}
            else:
                rule["transition"] = {"kind": "push", "states": [new] if isinstance(new, str) else list(new)}
            out.append(rule)
        states[state] = out
    import pygments

    return {"schema_version": 1, "source": {"pygments_version": pygments.__version__}, "flags": int(cls.flags),
            "status": "native", "fallback_reasons": [], "states": states}


def test_ir_fidelity_and_reason_checks(tmp_path: Path) -> None:
    from pygments.lexers import IniLexer, PythonConsoleLexer

    d = tmp_path / "ir" / "lexers"
    d.mkdir(parents=True)
    ir = _export_ir(IniLexer)
    (d / "IniLexer.json").write_text(json.dumps(ir), encoding="utf-8")
    fb = {"schema_version": 1, "status": "fallback", "states": {}, "fallback_reasons": ["not-regex-lexer: delegates to a console lexer"]}
    (d / "PythonConsoleLexer.json").write_text(json.dumps(fb), encoding="utf-8")
    assert PythonConsoleLexer is not None
    assert accept.s3_fidelity(ctx(tmp_path, scale=1)).status == "PASS"
    assert accept.s4_truth(ctx(tmp_path, scale=1)).status == "PASS"

    ir["states"]["root"][0]["pattern"] += "x"
    (d / "IniLexer.json").write_text(json.dumps(ir), encoding="utf-8")
    assert accept.s3_fidelity(ctx(tmp_path, scale=1)).status == "FAIL"

    lie = dict(fb, fallback_reasons=["not-regex-lexer: claimed falsely"], status="fallback")
    (d / "IniLexer.json").write_text(json.dumps(lie), encoding="utf-8")
    assert accept.s4_truth(ctx(tmp_path, scale=1)).status == "FAIL"


def test_try_regex_command(mock, capsys) -> None:
    assert accept.main(["try-regex", r"(\w)\1", "aab"]) == 0
    assert capsys.readouterr().out.strip().endswith("SAME")


def test_decisions_are_parsed(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "decisions.md").write_text(
        "- APPROVED-FALLBACK yaml: needs Python callbacks\n- ACCEPT-SPEED 7.5x: good enough\n", encoding="utf-8")
    c = ctx(tmp_path)
    assert c.decisions() == {"fallback": ["yaml"], "speed": ["7.5"]}
    assert c.required_native(["yaml", "json"]) == ["json"]


def test_required_tests_file_matches_ignore_labels() -> None:
    listed = [ln.split("\t") for ln in (REPO_ROOT / "acceptance" / "required_tests.txt").read_text(encoding="utf-8").splitlines()
              if ln and not ln.startswith("#")]
    assert len(listed) >= 21
    for sprint, path, name in listed:
        assert re.search(rf"fn {name}\(", (REPO_ROOT / path).read_text(encoding="utf-8")), (path, name)
