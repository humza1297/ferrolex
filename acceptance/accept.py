#!/usr/bin/env python3
"""ferrolex acceptance runner: decides whether a sprint is done.

PROTECTED FILE. Written before the engine; Claude Code must not modify it
(see docs/workflow.md). It talks to ferrolex only through the interfaces in
docs/interfaces.md and compares every answer with real Python ``re`` and real
Pygments, computed here, fresh. It never trusts ferrolex's own tests, fixtures
or reports as evidence of correctness.

Usage (normally through the wrapper scripts):

    scripts/accept.sh N                 # all checks for sprint N, plus quick
                                        # re-checks of sprints 1..N-1
    scripts/accept.sh N --only S6.1     # a single check
    scripts/try_regex.sh PATTERN TEXT [POS] [FLAGS]
    scripts/try_lex.sh ALIAS FILE
    python acceptance/accept.py list    # every check, per sprint

Exit status: 0 if every automated check passed, 1 otherwise, 2 on usage error.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import hashlib
import json
import os
import platform
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import traceback
import warnings
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parent.parent

REF_PYTHON = (3, 12)
REF_PYGMENTS = "2.21.0"
TAG = "acceptance-v1"

TARGETS = [
    "python", "javascript", "typescript", "c", "cpp", "java", "rust", "go", "html", "css",
    "json", "yaml", "bash", "sql", "ruby", "php", "csharp", "kotlin", "xml", "markdown",
]
SPRINT_LANGS = {
    9: ["ini"],
    10: ["python", "javascript", "typescript", "css", "html", "xml"],
    11: ["java", "go", "rust", "kotlin", "bash", "sql"],
    12: ["c", "cpp", "csharp", "php"],
    13: ["json", "yaml", "ruby", "markdown"],
}
ALL_LANGS = TARGETS + ["ini"]
SOURCES = ["handwritten", "stdlib", "pygments-examples", "large"]
PROTECTED = [
    "acceptance", "scripts/accept.sh", "scripts/check.sh", "scripts/try_regex.sh",
    "scripts/try_lex.sh", "docs/interfaces.md", "docs/sprints.md", "docs/sprints",
    "docs/workflow.md", "requirements", "wheelhouse", "vendor", ".cargo/config.toml",
    "rust-toolchain.toml", "tests/test_acceptance.py",
]
LICENSE_WORDS = [
    "psf", "python software foundation", "bsd", "mit", "apache", "mpl", "lgpl", "gpl", "isc",
    "unlicense", "cc0", "cc-by", "public domain", "zlib", "boost", "artistic", "epl", "own work",
]

MOCK = os.environ.get("FERROLEX_ACCEPT_MOCK", "")  # "good" / "bad": self-test only

warnings.simplefilter("ignore")


# --------------------------------------------------------------------------
# Results and registry
# --------------------------------------------------------------------------


@dataclasses.dataclass
class Outcome:
    status: str  # PASS, FAIL, SKIP, INFO
    measured: str = ""
    details: list[str] = dataclasses.field(default_factory=list)


class CheckFailed(Exception):
    """Raised inside a check to fail it with a message."""


@dataclasses.dataclass
class Check:
    sprint: int
    cid: str
    title: str
    target: str
    fn: Callable[["Ctx"], Outcome]
    heavy: bool = False  # skipped in quick re-checks of earlier sprints


CHECKS: dict[int, list[Check]] = {}
COMMON: list[Check] = []
MANUAL: dict[int, list[str]] = {}


def check(sprint: int, cid: str, title: str, target: str, heavy: bool = False):
    def deco(fn: Callable[["Ctx"], Outcome]) -> Callable[["Ctx"], Outcome]:
        c = Check(sprint, cid, title, target, fn, heavy)
        (COMMON if sprint == 0 else CHECKS.setdefault(sprint, [])).append(c)
        return fn

    return deco


def manual(sprint: int, *items: str) -> None:
    MANUAL.setdefault(sprint, []).extend(items)


def ok(measured: str = "", details: Iterable[str] = ()) -> Outcome:
    return Outcome("PASS", measured, list(details))


def bad(measured: str = "", details: Iterable[str] = ()) -> Outcome:
    return Outcome("FAIL", measured, list(details))


def verdict(passed: bool, measured: str, details: Iterable[str] = ()) -> Outcome:
    return Outcome("PASS" if passed else "FAIL", measured, list(details))


# --------------------------------------------------------------------------
# Context: paths, caches, engines
# --------------------------------------------------------------------------


class Ctx:
    def __init__(self, root: Path = ROOT, scale: float = 1.0, seed: int | None = None):
        self.root = root
        self.scale = scale
        self.tmp = Path(tempfile.mkdtemp(prefix="ferrolex-accept-"))
        self._seed = seed
        self._pyg_cache: dict[tuple[str, str], list[list[str]]] = {}
        self._rx: RxEngine | None = None
        self._engine: EngineCli | None = None
        self._decisions: dict[str, list[str]] | None = None

    def n(self, full: int, minimum: int = 20) -> int:
        """Scaled count for quick re-checks."""
        return max(minimum, int(full * self.scale)) if self.scale < 1 else full

    @property
    def seed(self) -> int:
        if self._seed is None:
            head = git(self, "rev-parse", "HEAD").strip()
            self._seed = int(head[:8], 16) if re.fullmatch(r"[0-9a-f]{40}", head) else 12345
        return self._seed

    def rx(self) -> "RxEngine":
        if self._rx is None:
            self._rx = RxEngine(self)
        return self._rx

    def engine(self) -> "EngineCli":
        if self._engine is None:
            self._engine = EngineCli(self)
        return self._engine

    def decisions(self) -> dict[str, list[str]]:
        if self._decisions is None:
            self._decisions = {"fallback": [], "speed": []}
            path = self.root / "docs" / "decisions.md"
            if path.exists():
                for line in path.read_text(encoding="utf-8").splitlines():
                    m = re.match(r"\s*-\s*APPROVED-FALLBACK\s+([\w+-]+)\s*:", line)
                    if m:
                        self._decisions["fallback"].append(m.group(1))
                    m = re.match(r"\s*-\s*ACCEPT-SPEED\s+([\d.]+)\s*x\s*:", line)
                    if m:
                        self._decisions["speed"].append(m.group(1))
        return self._decisions

    def required_native(self, langs: Iterable[str]) -> list[str]:
        approved = set(self.decisions()["fallback"])
        return [a for a in langs if a not in approved]


def git(ctx: Ctx, *args: str) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=ctx.root, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout if r.returncode == 0 else ""


def run(cmd: list[str], ctx: Ctx, timeout: int = 1800, env: dict[str, str] | None = None,
        input_text: str | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess:
    full_env = dict(os.environ)
    full_env["CARGO_NET_OFFLINE"] = "true"
    full_env["PIP_NO_INDEX"] = "1"
    if env:
        full_env.update(env)
    return subprocess.run(
        cmd, cwd=cwd or ctx.root, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, env=full_env, input=input_text,
    )


def tail(text: str, n: int = 12) -> list[str]:
    return [line for line in text.strip().splitlines()[-n:]]


# --------------------------------------------------------------------------
# Oracles: real Python re and real Pygments
# --------------------------------------------------------------------------


def _re_compile(pattern: str, flags: int) -> "re.Pattern[str]":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return re.compile(pattern, flags)


def py_compile_info(pattern: str, flags: int) -> dict[str, Any]:
    try:
        rx = _re_compile(pattern, flags)
    except Exception:  # re.error, OverflowError, ValueError, RecursionError
        return {"error": "invalid"}
    return {"error": None, "groups": rx.groups, "groupindex": dict(rx.groupindex)}


def py_match(pattern: str, flags: int, text: str, pos: int) -> dict[str, Any]:
    try:
        rx = _re_compile(pattern, flags)
    except Exception:
        return {"error": "invalid"}
    m = rx.match(text, pos)
    if m is None:
        return {"error": None, "span": None, "groups": [None] * rx.groups}
    groups = []
    for i in range(1, rx.groups + 1):
        s = m.span(i)
        groups.append(None if s == (-1, -1) else list(s))
    return {"error": None, "span": list(m.span()), "groups": groups}


def pyg_lexer(alias: str, **options: Any):
    from pygments.lexers import get_lexer_by_name

    return get_lexer_by_name(alias, **options)


def pyg_tokens_raw(alias: str, text: str) -> list[list[str]]:
    return [[str(t), v] for t, v in pyg_lexer(alias).get_tokens(text)]


def _pyg_tokens_star(args: tuple[str, str]) -> list[list[str]]:
    return pyg_tokens_raw(*args)


def pyg_html(alias: str, text: str, **fmt: Any) -> str:
    import pygments
    from pygments.formatters import HtmlFormatter

    return pygments.highlight(text, pyg_lexer(alias), HtmlFormatter(**fmt))


def _pyg_html_star(args: tuple[str, str]) -> str:
    return pyg_html(*args)


def pool_map(fn: Callable, items: list, threshold: int = 300) -> list:
    if len(items) < threshold:
        return [fn(x) for x in items]
    workers = max(1, min(4, os.cpu_count() or 1))
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, items, chunksize=32))


def pyg_tokens(ctx: Ctx, alias: str, text: str) -> list[list[str]]:
    key = (alias, hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest())
    if key not in ctx._pyg_cache:
        ctx._pyg_cache[key] = pyg_tokens_raw(alias, text)
    return ctx._pyg_cache[key]


def pyg_tokens_many(ctx: Ctx, alias: str, texts: list[str]) -> list[list[list[str]]]:
    results = pool_map(_pyg_tokens_star, [(alias, t) for t in texts])
    return results


def pygments_lexer_classes() -> dict[str, type]:
    import importlib

    from pygments.lexers import LEXERS

    out: dict[str, type] = {}
    for clsname, info in sorted(LEXERS.items()):
        try:
            out[clsname] = getattr(importlib.import_module(info[0]), clsname)
        except Exception:
            continue
    return out


def processed_tokens(cls: type) -> dict[str, list] | None:
    """Pygments' processed rule table for a RegexLexer class, or None."""
    from pygments.lexer import RegexLexer

    if not (isinstance(cls, type) and issubclass(cls, RegexLexer)):
        return None
    try:
        cls()
    except Exception:
        return None
    return cls.__dict__.get("_tokens")


def lexer_patterns(cls: type) -> set[tuple[str, int]]:
    toks = processed_tokens(cls)
    out: set[tuple[str, int]] = set()
    if not toks:
        return out
    for rules in toks.values():
        for rule in rules:
            rexmatch = rule[0]
            pat = getattr(getattr(rexmatch, "__self__", None), "pattern", None)
            if isinstance(pat, str):
                out.add((pat, int(cls.flags)))
    return out


_ALL_PATTERNS: list[tuple[str, int]] | None = None
_TARGET_PATTERNS: list[tuple[str, int]] | None = None


def all_lexer_patterns() -> list[tuple[str, int]]:
    global _ALL_PATTERNS
    if _ALL_PATTERNS is None:
        s: set[tuple[str, int]] = set()
        for cls in pygments_lexer_classes().values():
            s |= lexer_patterns(cls)
        _ALL_PATTERNS = sorted(s)
    return _ALL_PATTERNS


def target_lexer_patterns() -> list[tuple[str, int]]:
    global _TARGET_PATTERNS
    if _TARGET_PATTERNS is None:
        s: set[tuple[str, int]] = set()
        for alias in ALL_LANGS:
            s |= lexer_patterns(type(pyg_lexer(alias)))
        _TARGET_PATTERNS = sorted(s)
    return _TARGET_PATTERNS


# --------------------------------------------------------------------------
# ferrolex adapters (interfaces.md sections 6 and 7), plus self-test mocks
# --------------------------------------------------------------------------


class InterfaceError(Exception):
    pass


def _exe(name: str) -> str:
    return name + (".exe" if os.name == "nt" else "")


def _build_example(ctx: Ctx, crate: str, example: str) -> Path:
    r = run(["cargo", "build", "--release", "--offline", "-q", "-p", crate, "--example", example], ctx)
    if r.returncode != 0:
        raise InterfaceError(
            f"`cargo build -p {crate} --example {example}` failed (docs/interfaces.md):\n"
            + "\n".join(tail(r.stderr))
        )
    path = ctx.root / "target" / "release" / "examples" / _exe(example)
    if not path.exists():
        raise InterfaceError(f"built, but {path} does not exist")
    return path


def _batch(ctx: Ctx, exe: Path, args: list[str], requests: list[dict], timeout: int) -> list[dict]:
    out: list[dict] = []
    for start in range(0, len(requests), 4000):
        chunk = requests[start:start + 4000]
        payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in chunk)
        try:
            r = run([str(exe), *args], ctx, timeout=timeout, input_text=payload)
        except subprocess.TimeoutExpired:
            raise InterfaceError(f"{exe.name} did not answer within {timeout}s")
        if r.returncode != 0:
            raise InterfaceError(f"{exe.name} exited with {r.returncode}:\n" + "\n".join(tail(r.stderr)))
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        if len(lines) != len(chunk):
            raise InterfaceError(f"{exe.name}: {len(chunk)} requests but {len(lines)} responses")
        try:
            out.extend(json.loads(ln) for ln in lines)
        except json.JSONDecodeError as e:
            raise InterfaceError(f"{exe.name}: response is not JSON: {e}")
    return out


class RxEngine:
    """ferrolex-regex through `rx --batch` (interfaces.md section 6)."""

    def __init__(self, ctx: Ctx):
        self.ctx = ctx
        self.exe = None if MOCK else _build_example(ctx, "ferrolex-regex", "rx")

    def batch(self, requests: list[dict], timeout: int = 900) -> list[dict]:
        if MOCK:
            return [self._mock(i, r) for i, r in enumerate(requests)]
        return _batch(self.ctx, self.exe, ["--batch"], requests, timeout)

    def info(self) -> dict:
        if MOCK:
            import unicodedata

            return {"unidata_version": unicodedata.unidata_version}
        r = run([str(self.exe), "--info"], self.ctx, timeout=60)
        return json.loads(r.stdout)

    def dump_classes(self) -> dict:
        if getattr(self, "_dump", None) is None:
            self._dump = self._dump_classes()
        return self._dump

    def _dump_classes(self) -> dict:
        if MOCK:
            return expected_classes(limit=0x800)
        r = run([str(self.exe), "--dump-classes"], self.ctx, timeout=600)
        if r.returncode != 0:
            raise InterfaceError("rx --dump-classes failed:\n" + "\n".join(tail(r.stderr)))
        return json.loads(r.stdout)

    @staticmethod
    def _mock(i: int, req: dict) -> dict:
        if req["op"] == "compile":
            res = py_compile_info(req["pattern"], req["flags"])
        else:
            res = py_match(req["pattern"], req["flags"], req["text"], req["pos"])
        res["unsupported"] = None
        if MOCK == "bad" and i % 37 == 5:
            if req["op"] == "compile":
                res["error"] = None if res.get("error") else "invalid"
            else:
                res["span"] = None if res.get("span") else [0, 0]
        return res


class EngineCli:
    """ferrolex lexer runtime through `engine --batch` (interfaces.md section 7)."""

    def __init__(self, ctx: Ctx):
        self.ctx = ctx
        self.exe = None if MOCK else _build_example(ctx, "ferrolex-py", "engine")

    def batch(self, requests: list[dict], timeout: int = 1800) -> list[dict]:
        if MOCK:
            return [self._mock(i, r) for i, r in enumerate(requests)]
        return _batch(self.ctx, self.exe, ["--batch"], requests, timeout)

    @staticmethod
    def _mock(i: int, req: dict) -> dict:
        if req["op"] == "status":
            return {"status": "native"}
        if req["op"] == "tokens":
            toks = pyg_tokens_raw(req["lexer"], req["text"])
            if MOCK == "bad" and i % 23 == 3 and toks:
                toks[-1] = [toks[-1][0], toks[-1][1] + "!"]
            return {"status": "native", "tokens": toks}
        html = pyg_html(req["lexer"], req["text"])
        if MOCK == "bad" and i % 23 == 3:
            html = html.replace("<span", "<span ", 1)
        return {"status": "native", "html": html}


# --------------------------------------------------------------------------
# Independent input generators (deterministic for a given seed)
# --------------------------------------------------------------------------

UNICODE_CHARS = (
    "éÉßẞſKkİıiIςσΣﬀﬁǅǄǆΩωµΜ٣²³½ⅷⅧ"  # case folding and digit specials
    "\u212a\u2126\u0130\u0131\u017f\u1e9e"
    "\x1c\x1d\x1e\x1f\x0b\x0c\x85\u2028\u2029\u00a0\u200b\u3000"
    "\u0301\u0308日本語Ж文字😀𝔘\U0001f600_"
)


class RegexGen:
    """Random patterns for differential tests. Levels: basic < advanced < full."""

    def __init__(self, rng: random.Random, level: str):
        self.r = rng
        self.level = level
        self.adv = level in ("advanced", "full")
        self.full = level == "full"
        self.lits = "abc" + (" #é" if self.full else "")

    def pattern(self) -> str:
        self.closed: list[int] = []
        self.names: list[str] = []
        self.ngroups = 0
        p = self.alt(0)
        if self.full and self.r.random() < 0.15:
            p = self.r.choice(["(?i)", "(?m)", "(?s)", "(?x)", "(?a)"]) + p
        return p

    def alt(self, d: int) -> str:
        return "|".join(self.seq(d) for _ in range(self.r.choice([1, 1, 1, 2, 3])))

    def seq(self, d: int) -> str:
        return "".join(self.quant(self.atom(d)) for _ in range(self.r.randint(1, 3)))

    def lit(self) -> str:
        c = self.r.choice(self.lits + ("é日Kſ" if self.full else ""))
        return re.escape(c) if c in " #" else c

    def cls(self) -> str:
        body = self.r.choice(["abc", "a-c", "^a", "^\\W", "\\d_", "b-", "\\s\\w", "]a", "a\\]"])
        if self.full:
            body = self.r.choice([body, "é-ǿ", "^ſ", "k-m", "\\u00c0-\\u024f", "α-ω"])
        return f"[{body}]"

    def group(self, d: int, kind: str) -> str:
        inner = self.alt(d + 1)
        if kind == "cap":
            self.ngroups += 1
            idx = self.ngroups
            s = f"({inner})"
            self.closed.append(idx)
            return s
        if kind == "named":
            self.ngroups += 1
            idx = self.ngroups
            name = f"n{idx}"
            s = f"(?P<{name}>{inner})"
            self.closed.append(idx)
            self.names.append(name)
            return s
        return f"(?:{inner})"

    def fixed(self) -> str:
        return "".join(self.r.choice([self.lit(), self.cls(), "\\w", "\\d", "."]) for _ in range(self.r.randint(1, 2)))

    def atom(self, d: int) -> str:
        r = self.r
        opts = ["lit", "lit", "lit", "dot", "cls", "esc", "anchor"]
        if d < 3:
            opts += ["cap", "noncap", "named"]
        if self.adv:
            opts += ["look", "backref"]
            if d < 3:
                opts += ["cond", "atomic"]
        if self.full and d < 3:
            opts += ["scoped"]
        k = r.choice(opts)
        if k == "lit":
            return self.lit()
        if k == "dot":
            return "."
        if k == "cls":
            return self.cls()
        if k == "esc":
            return r.choice(["\\d", "\\w", "\\s", "\\D", "\\W", "\\S", "\\.", "\\n"])
        if k == "anchor":
            return r.choice(["^", "$", "\\A", "\\Z", "\\b", "\\B"])
        if k in ("cap", "named"):
            return self.group(d, k)
        if k == "noncap":
            return self.group(d, "noncap")
        if k == "look":
            kind = r.choice(["?=", "?!", "?<=", "?<!"])
            inner = self.fixed() if "<" in kind else self.alt(d + 1)
            return f"({kind}{inner})"
        if k == "backref":
            if self.closed and r.random() < 0.7:
                if self.names and r.random() < 0.3:
                    return f"(?P={r.choice(self.names)})"
                return f"\\{r.choice(self.closed)}"
            return self.lit()
        if k == "cond":
            if self.closed:
                g = r.choice(self.closed)
                return f"(?({g}){self.seq(d + 1)}|{self.seq(d + 1)})"
            return self.lit()
        if k == "atomic":
            return f"(?>{self.alt(d + 1)})"
        return f"(?{r.choice(['i', '-i', 'm', 's'])}:{self.alt(d + 1)})"  # scoped

    def quant(self, atom: str) -> str:
        r = self.r
        if atom in ("^", "$", "\\A", "\\Z", "\\b", "\\B") or r.random() > 0.35:
            return atom
        q = r.choice(["*", "+", "?", "{2}", "{1,3}", "{0,}", "{,2}"])
        x = r.random()
        if x < 0.3:
            q += "?"
        elif self.adv and x < 0.45:
            q += "+"
        return atom + q

    def text(self) -> str:
        alphabet = "abcabc x\n_1." + ("ABC" if self.full else "")
        if self.full:
            alphabet += UNICODE_CHARS
        return "".join(self.r.choice(alphabet) for _ in range(self.r.randint(0, 12)))

    def flags(self) -> int:
        base = [0, 0, re.M, re.S, re.M | re.S]
        if self.full:
            base += [re.I, re.I, re.I | re.M, re.X, re.A, re.I | re.A]
        return self.r.choice(base)


def regex_cases(seed: int, level: str, count: int) -> list[dict]:
    rng = random.Random(f"{seed}-{level}")
    g = RegexGen(rng, level)
    cases = []
    for _ in range(count):
        p, text = g.pattern(), g.text()
        cases.append({"op": "match", "pattern": p, "flags": g.flags(), "text": text,
                      "pos": rng.randint(0, len(text))})
    return cases


TRICKY_REGEX = [
    ("a|ab", 0, "ab", 0), ("(a|ab)(c|bcd)(d*)", 0, "abcd", 0), ("(a*)*b", 0, "aaab", 0),
    ("(a*)+", 0, "b", 0), ("(a|b)*?c", 0, "abac", 0), ("(?:a|(b))+", 0, "ab", 0),
    ("(a)|(b)", 0, "b", 0), ("(a)*", 0, "aaa", 0), ("(a*)*", 0, "aa", 0), ("(?:(a)|b)*", 0, "ab", 0),
    ("x*", 0, "", 0), ("^", 0, "abc", 1), ("^b", 0, "ab", 1), ("^b", re.M, "a\nb", 2),
    ("\\Ab", 0, "ab", 1), ("$", 0, "a\n", 1), ("a$", 0, "a\n", 0), ("a\\Z", 0, "a\n", 0),
    ("\\bfoo", 0, "afoo", 1), ("\\Bfoo", 0, "afoo", 1), ("(?<=a)b", 0, "ab", 1),
    ("(?<!a)b", 0, "ab", 1), ("(?<=\\n)x", 0, "\nx", 1), ("(a)(?(1)b|c)", 0, "ab", 0),
    ("(a)?(?(1)b|c)", 0, "c", 0), ("(?P<x>a)(?P=x)", 0, "aa", 0), ("(a)\\1", 0, "aa", 0),
    ("(?>a+)a", 0, "aaa", 0), ("a++a", 0, "aaa", 0), ("a{2,}+a", 0, "aaaa", 0),
    ("k", re.I, "\u212a", 0), ("\u017f", re.I, "s", 0), ("\u00df", re.I, "SS", 0),
    ("\u0130", re.I, "i", 0), ("[^\\W\\d]", 0, "5", 0), ("\\d", 0, "\u0663", 0),
    ("\\w", 0, "\u00b2", 0), ("\\s", 0, "\x1c", 0), ("\\s", 0, "\u200b", 0), ("\\w", re.A, "\u00e9", 0),
    ("a b # c", re.X, "ab", 0), ("[a-z]{2,}?", 0, "abc", 0), ("(a|)+b", 0, "ab", 0),
    ("(?i)[k-m]+", 0, "\u212aLm", 0), ("(?s).", 0, "\n", 0), (".", 0, "\n", 0), ("(?m)$", 0, "a\nb", 1),
    ("\\b", 0, "", 0), ("(?:)", 0, "abc", 3), ("a{,3}", 0, "aaaa", 0), ("[\\]]", 0, "]", 0),
    ("(?i)\u03c3", 0, "\u03c2", 0), ("(?i)\u01c5", 0, "\u01c4", 0), ("(a)(?=(b))", 0, "ab", 0),
    ("(?!(a)b)a", 0, "ac", 0), ("(\\w+)\\s+\\1", 0, "hello  hello", 0), ("\\Z", 0, "", 0),
]

LEX_INSERTS = [
    '"', "'", "`", '"""', "'''", "(", ")", "[", "]", "{", "}", "<", ">", "/*", "*/", "//", "#",
    "--", "<!--", "-->", "\\", "\\\\", "\n", "\r\n", "\r", "\t", " ", "${", "#{", "<?php", "?>",
    "<<EOF\n", "\nEOF\n", "```", "~~~", "<script>", "</script>", "<style>", "</style>", ":", ";",
    "=", "\x00", "\x0c", "\u2028", "\ufeff", "é", "日本", "😀", "\u0301", "0x1F", "1e10", "r#\"",
    "f'{", "}", "@", "$", "%", "&", "|", "^", "~", "?", "*", "+", "-",
]


def lex_inputs(seed: int, alias: str, corpus_texts: list[str], count: int, max_size: int = 2000) -> list[str]:
    rng = random.Random(f"{seed}-{alias}")
    texts = [t for t in corpus_texts if t] or [""]
    out = []
    for _ in range(count):
        if rng.random() < 0.1 or texts == [""]:
            pool = "".join(LEX_INSERTS) + "abcdefXYZ0123 \n_"
            s = "".join(rng.choice(pool) for _ in range(rng.randint(0, 200)))
        else:
            base = rng.choice(texts)
            a = rng.randint(0, max(0, len(base) - 1))
            s = base[a:a + rng.randint(1, max_size)]
            for _ in range(rng.randint(0, 5)):
                op = rng.random()
                p = rng.randint(0, len(s))
                if op < 0.45:
                    s = s[:p] + rng.choice(LEX_INSERTS) + s[p:]
                elif op < 0.65:
                    s = s[:p] + s[p + rng.randint(1, 20):]
                elif op < 0.8:
                    s = s[:p] + s[p:p + rng.randint(1, 40)] * 2 + s[p + 40:]
                elif op < 0.9:
                    s = s[:p]
                else:
                    s = s[:p] + s[p:p + 30].swapcase() + s[p + 30:]
        out.append(s[:max_size * 2])
    return out


# --------------------------------------------------------------------------
# Corpus helpers (interfaces.md section 2)
# --------------------------------------------------------------------------


@dataclasses.dataclass
class CorpusFile:
    source: str
    alias: str
    path: Path
    rel: str  # relative to corpus/<source>/<alias>/

    def text(self) -> str:
        return self.path.read_bytes().decode("utf-8")


def corpus(ctx: Ctx) -> list[CorpusFile]:
    if getattr(ctx, "_corpus", None) is not None:
        return ctx._corpus
    out = []
    base = ctx.root / "corpus"
    for source in SOURCES:
        sdir = base / source
        if not sdir.is_dir():
            continue
        for adir in sorted(p for p in sdir.iterdir() if p.is_dir()):
            for f in sorted(p for p in adir.rglob("*") if p.is_file()):
                out.append(CorpusFile(source, adir.name, f, f.relative_to(adir).as_posix()))
    ctx._corpus = out
    return out


def corpus_for(ctx: Ctx, alias: str, include_large: bool = True) -> list[CorpusFile]:
    return [c for c in corpus(ctx) if c.alias == alias and (include_large or c.source != "large")]


def fixture_path(ctx: Ctx, c: CorpusFile, root: Path | None = None) -> Path:
    return (root or ctx.root / "fixtures") / "tokens" / c.source / c.alias / (c.rel + ".json")


def first_diff(a: list, b: list) -> int:
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return min(len(a), len(b))


def show(tok: Any) -> str:
    return json.dumps(tok, ensure_ascii=False)[:120]


# --------------------------------------------------------------------------
# Shared comparison routines
# --------------------------------------------------------------------------


def regex_eval(ctx: Ctx, cases: list[dict]) -> tuple[list, list, float]:
    t0 = time.perf_counter()
    got = ctx.rx().batch(cases)
    elapsed = time.perf_counter() - t0
    mism, refused = [], []
    for case, res in zip(cases, got):
        exp = py_match(case["pattern"], case["flags"], case["text"], case["pos"])
        if res.get("unsupported") or res.get("error") == "budget":
            refused.append((case, res))
            continue
        same = res.get("error") == exp["error"] and (
            exp["error"] or (res.get("span") == exp["span"] and res.get("groups") == exp["groups"])
        )
        if not same:
            mism.append((case, exp, res))
    return mism, refused, elapsed


def regex_diff(ctx: Ctx, cases: list[dict], allow_refusal: bool = False) -> Outcome:
    mism, refused, elapsed = regex_eval(ctx, cases)
    details = [f"rx answered {len(cases)} cases in {elapsed:.1f}s ({len(cases) / max(elapsed, 1e-9):,.0f} cases/s)"]
    for case, exp, res in mism[:5]:
        details.append(
            f"MISMATCH pattern={show(case['pattern'])} flags={case['flags']} text={show(case['text'])} "
            f"pos={case['pos']}: python={show(exp)} ferrolex={show(res)}"
        )
    for case, res in refused[:3]:
        details.append(f"REFUSED pattern={show(case['pattern'])}: {show(res)}")
    passed = not mism and (allow_refusal or not refused)
    return verdict(passed, f"{len(cases)} cases, {len(mism)} mismatches, {len(refused)} refused", details)


def lex_compare(ctx: Ctx, alias: str, items: list[tuple[str, str]], expected: list | None = None) -> tuple[int, list[str], list[str]]:
    """Compare engine tokens with Pygments for (label, text) items. Returns (n, mismatches, fallbacks)."""
    reqs = [{"op": "tokens", "lexer": alias, "text": t} for _, t in items]
    got = ctx.engine().batch(reqs)
    if expected is None:
        expected = pyg_tokens_many(ctx, alias, [t for _, t in items])
    mism, fb = [], []
    for (label, _), res, exp in zip(items, got, expected):
        if res.get("status") != "native":
            fb.append(f"{label}: fallback ({res.get('reason', '?')})")
            continue
        toks = res.get("tokens")
        if toks != exp:
            i = first_diff(exp, toks or [])
            e = exp[i] if i < len(exp) else []
            g = toks[i] if toks and i < len(toks) else []
            mism.append(f"{label}: token {i}: expected {show(e)} got {show(g)}")
    return len(items), mism, fb


def lang_corpus_check(ctx: Ctx, langs: list[str]) -> Outcome:
    required = set(ctx.required_native(langs))
    n_total, details, failed = 0, [], False
    for alias in langs:
        files = corpus_for(ctx, alias)
        if ctx.scale < 1:
            files = [f for f in files if f.source != "large"][: max(3, int(len(files) * ctx.scale))]
        if not files:
            details.append(f"{alias}: no corpus files")
            failed = True
            continue
        items = [(f"{f.source}/{alias}/{f.rel}", f.text()) for f in files]
        n, mism, fb = lex_compare(ctx, alias, items)
        n_total += n
        if alias not in required:
            fb = []
        if mism or fb:
            failed = True
        details.append(f"{alias}: {n} files, {len(mism)} mismatches, {len(fb)} fallbacks")
        details += [f"   {m}" for m in (mism + fb)[:3]]
    return verdict(not failed, f"{n_total} files compared", details)


def lang_fuzz_check(ctx: Ctx, langs: list[str], per_lang: int, seed_offset: int = 0) -> Outcome:
    required = set(ctx.required_native(langs))
    total_mism, total, details, failed = 0, 0, [], False
    for alias in langs:
        texts = [f.text()[:20000] for f in corpus_for(ctx, alias, include_large=False)]
        inputs = lex_inputs(ctx.seed + seed_offset, alias, texts, ctx.n(per_lang))
        n, mism, fb = lex_compare(ctx, alias, [(f"{alias}#{i}", t) for i, t in enumerate(inputs)])
        if alias not in required:
            fb = []
        total += n
        total_mism += len(mism)
        if mism or fb:
            failed = True
        details.append(f"{alias}: {n} inputs, {len(mism)} mismatches, {len(fb)} fallbacks")
        details += [f"   {m}" for m in (mism + fb)[:3]]
    return verdict(not failed, f"{total} fuzzed inputs (seed {ctx.seed + seed_offset}), {total_mism} mismatches", details)


def status_check(ctx: Ctx, langs: list[str]) -> Outcome:
    required = ctx.required_native(langs)
    got = ctx.engine().batch([{"op": "status", "lexer": a} for a in langs])
    details, failed = [], False
    for alias, res in zip(langs, got):
        st = res.get("status")
        note = ""
        if alias not in required:
            note = " (fallback approved in docs/decisions.md)"
        elif st != "native":
            failed = True
        details.append(f"{alias}: {st}{' - ' + res.get('reason', '') if st != 'native' else ''}{note}")
    n_native = sum(1 for r in got if r.get("status") == "native")
    return verdict(not failed, f"{n_native}/{len(langs)} native", details)


def diff_tool_ferrolex(ctx: Ctx, langs: list[str]) -> Outcome:
    cmd = [sys.executable, "harness/diff_tokens.py", "--engine", "ferrolex"]
    for a in ctx.required_native(langs):
        cmd += ["--lexer", a]
    r = run(cmd, ctx)
    return verdict(r.returncode == 0, f"exit code {r.returncode}", tail(r.stdout + r.stderr, 8))


def corpus_contains(ctx: Ctx, wants: dict[str, list[tuple[str, str]]]) -> Outcome:
    """wants: alias -> [(description, regex)] each must match at least one corpus file."""
    details, failed = [], False
    for alias, needs in wants.items():
        texts = [f.text() for f in corpus_for(ctx, alias, include_large=False)]
        for desc, rx in needs:
            hit = any(re.search(rx, t, re.M) for t in texts)
            failed |= not hit
            details.append(f"{alias}: {desc}: {'found' if hit else 'MISSING'}")
    return verdict(not failed, f"{sum(len(v) for v in wants.values())} required constructs", details)


# --------------------------------------------------------------------------
# Common checks (every sprint)
# --------------------------------------------------------------------------


@check(0, "C1", "Reference environment", "Python 3.12.x and Pygments 2.21.0")
def c_env(ctx: Ctx) -> Outcome:
    import pygments

    py = platform.python_version()
    good = sys.version_info[:2] == REF_PYTHON and pygments.__version__ == REF_PYGMENTS
    return verdict(good, f"Python {py}, Pygments {pygments.__version__}")


@check(0, "C2", "Protected files unchanged", f"no changes since git tag {TAG}")
def c_protected(ctx: Ctx) -> Outcome:
    if not git(ctx, "rev-parse", "-q", "--verify", f"refs/tags/{TAG}"):
        return bad(f"tag {TAG} not found", ["Run `git fetch --tags`, or ask for help: the acceptance baseline is missing."])
    changed = set(git(ctx, "diff", "--name-only", TAG, "--", *PROTECTED).split())
    changed |= {ln[3:] for ln in git(ctx, "status", "--porcelain", "--", *PROTECTED).splitlines() if ln.strip()}
    old = git(ctx, "show", f"{TAG}:docs/success-criteria.md")
    cur_path = ctx.root / "docs" / "success-criteria.md"
    cur = cur_path.read_text(encoding="utf-8") if cur_path.exists() else ""
    if old.split("## Results")[0].strip() != cur.split("## Results")[0].strip():
        changed.add("docs/success-criteria.md (targets above '## Results')")
    return verdict(not changed, f"{len(changed)} protected files changed", sorted(changed)[:20])


@check(0, "C3", "No new or forbidden Rust dependencies", "Cargo.lock packages within acceptance/allowed_crates.txt")
def c_deps(ctx: Ctx) -> Outcome:
    allowed = {ln.strip() for ln in (ctx.root / "acceptance" / "allowed_crates.txt").read_text().splitlines()
               if ln.strip() and not ln.startswith("#")}
    lock = (ctx.root / "Cargo.lock").read_text(encoding="utf-8")
    names = set(re.findall(r'^name = "([^"]+)"', lock, re.M))
    extra = sorted(names - allowed)
    return verdict(not extra, f"{len(names)} packages, {len(extra)} not allowed", [f"not allowed: {e}" for e in extra])


def _cargo_has(ctx: Ctx, sub: str) -> bool:
    try:
        return run(["cargo", sub, "--version"], ctx, timeout=60).returncode == 0
    except OSError:
        return False


@check(0, "C4", "Rust formatting", "cargo fmt --check passes")
def c_fmt(ctx: Ctx) -> Outcome:
    if not _cargo_has(ctx, "fmt"):
        return Outcome("SKIP", "rustfmt not installed on this machine (CI checks it)")
    r = run(["cargo", "fmt", "--all", "--check"], ctx)
    return verdict(r.returncode == 0, f"exit code {r.returncode}", tail(r.stdout + r.stderr))


@check(0, "C5", "Rust lint", "cargo clippy, all features, zero warnings")
def c_clippy(ctx: Ctx) -> Outcome:
    if not _cargo_has(ctx, "clippy"):
        return Outcome("SKIP", "clippy not installed on this machine (CI checks it)")
    r = run(["cargo", "clippy", "--workspace", "--all-targets", "--all-features", "--offline", "--", "-D", "warnings"], ctx)
    return verdict(r.returncode == 0, f"exit code {r.returncode}", tail(r.stderr))


@check(0, "C6", "Rust tests", "cargo test: 0 failed")
def c_test(ctx: Ctx) -> Outcome:
    r = run(["cargo", "test", "--workspace", "--offline"], ctx, timeout=3600)
    results = re.findall(r"test result: \w+\. (\d+) passed; (\d+) failed; (\d+) ignored", r.stdout)
    passed = sum(int(p) for p, _, _ in results)
    failed = sum(int(f) for _, f, _ in results)
    ignored = sum(int(i) for _, _, i in results)
    return verdict(r.returncode == 0 and failed == 0,
                   f"{passed} passed, {failed} failed, {ignored} ignored", [] if r.returncode == 0 else tail(r.stdout + r.stderr))


@check(0, "C7", "Python tests", "pytest: all pass")
def c_pytest(ctx: Ctx) -> Outcome:
    r = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], ctx, timeout=3600)
    last = (r.stdout.strip().splitlines() or ["(no output)"])[-1]
    return verdict(r.returncode == 0, last, [] if r.returncode == 0 else tail(r.stdout))


def _ignored_for(ctx: Ctx, upto: int) -> list[str]:
    hits = []
    for f in sorted((ctx.root / "crates").rglob("*.rs")):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            m = re.search(r'#\[ignore\s*=\s*"sprint (\d+):', line)
            if m and int(m.group(1)) <= upto:
                hits.append(f"{f.relative_to(ctx.root).as_posix()}:{i}: {line.strip()}")
    return hits


def c_ignored(ctx: Ctx, sprint: int) -> Outcome:
    hits = _ignored_for(ctx, sprint)
    return verdict(not hits, f"{len(hits)} tests still ignored for sprints 1-{sprint}", hits[:10])


def c_required_tests(ctx: Ctx, sprint: int) -> Outcome:
    missing = []
    for line in (ctx.root / "acceptance" / "required_tests.txt").read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        s, path, name = line.split("\t")
        if int(s) > sprint:
            continue
        f = ctx.root / path
        src = f.read_text(encoding="utf-8") if f.exists() else ""
        m = re.search(rf"((?:^[ \t]*#\[[^\n]*\n)*)[ \t]*fn {re.escape(name)}\(", src, re.M)
        if not m:
            missing.append(f"{path}: fn {name} was deleted or renamed")
        elif "#[ignore" in m.group(1):
            missing.append(f"{path}: fn {name} is still #[ignore]d")
    return verdict(not missing, f"{len(missing)} problems with the original sprint 1-{sprint} tests", missing[:10])


def c_committed(ctx: Ctx) -> Outcome:
    dirty = [ln for ln in git(ctx, "status", "--porcelain").splitlines() if ln.strip()]
    head = git(ctx, "rev-parse", "--short", "HEAD").strip() or "?"
    return verdict(not dirty, f"HEAD {head}, {len(dirty)} uncommitted changes",
                   (["Commit the work, then run the acceptance again."] + dirty[:5]) if dirty else [])


# --------------------------------------------------------------------------
# Sprint 1: fixtures and diff tool
# --------------------------------------------------------------------------


def _corpus_counts(ctx: Ctx, minimum: int) -> Outcome:
    files = corpus(ctx)
    details, failed = [], False
    bad_alias = sorted({c.alias for c in files if not _is_alias(c.alias)})
    if bad_alias:
        failed = True
        details.append(f"directories that are not Pygments aliases: {', '.join(bad_alias)}")
    for c in files:
        try:
            c.text()
        except UnicodeDecodeError:
            failed = True
            details.append(f"not valid UTF-8: {c.path.relative_to(ctx.root).as_posix()}")
    for alias in TARGETS:
        n = len([c for c in files if c.alias == alias])
        if n < minimum:
            failed = True
        details.append(f"{alias}: {n} files")
    return verdict(not failed, f"{len(files)} corpus files; minimum per language {minimum}", details)


def _is_alias(name: str) -> bool:
    try:
        pyg_lexer(name)
        return True
    except Exception:
        return False


@check(1, "S1.1", "Starter corpus", ">= 3 files for each of the 20 languages, all valid UTF-8")
def s1_corpus(ctx: Ctx) -> Outcome:
    return _corpus_counts(ctx, 3)


@check(1, "S1.2", "Fixtures complete", "1 fixture per corpus file, no stale fixtures")
def s1_fixtures_complete(ctx: Ctx) -> Outcome:
    files = corpus(ctx)
    expected = {fixture_path(ctx, c) for c in files}
    present = set((ctx.root / "fixtures" / "tokens").rglob("*.json")) if (ctx.root / "fixtures" / "tokens").exists() else set()
    missing, stale = sorted(expected - present), sorted(present - expected)
    details = [f"missing: {p.relative_to(ctx.root).as_posix()}" for p in missing[:5]]
    details += [f"stale (no corpus file): {p.relative_to(ctx.root).as_posix()}" for p in stale[:5]]
    return verdict(not missing and not stale and bool(files),
                   f"{len(expected)} expected, {len(missing)} missing, {len(stale)} stale", details)


@check(1, "S1.3", "Fixtures are genuine Pygments output", "100% of fixtures equal live Pygments; versions and hashes correct")
def s1_fixtures_genuine(ctx: Ctx) -> Outcome:
    import pygments

    files = corpus(ctx)
    if ctx.scale < 1:
        files = files[:: max(1, int(1 / ctx.scale))]
    problems = []
    for c in files:
        fp = fixture_path(ctx, c)
        label = fp.relative_to(ctx.root).as_posix()
        try:
            fx = json.loads(fp.read_text(encoding="utf-8"))
        except Exception as e:
            problems.append(f"{label}: unreadable ({e.__class__.__name__})")
            continue
        raw = c.path.read_bytes()
        expect = {
            "format": 1, "pygments_version": pygments.__version__, "python_version": platform.python_version(),
            "lexer": c.alias, "source": c.path.relative_to(ctx.root).as_posix(),
            "source_sha256": hashlib.sha256(raw).hexdigest(),
        }
        for k, v in expect.items():
            if fx.get(k) != v:
                problems.append(f"{label}: field {k} is {show(fx.get(k))}, expected {show(v)}")
        exp = pyg_tokens(ctx, c.alias, raw.decode("utf-8"))
        if fx.get("tokens") != exp:
            i = first_diff(exp, fx.get("tokens") or [])
            problems.append(f"{label}: token {i} differs from live Pygments")
    return verdict(not problems and bool(files), f"{len(files)} fixtures verified, {len(problems)} problems", problems[:8])


@check(1, "S1.4", "Diff tool: clean run", "diff_tokens.py --engine pygments exits 0")
def s1_diff_clean(ctx: Ctx) -> Outcome:
    t0 = time.perf_counter()
    r = run([sys.executable, "harness/diff_tokens.py", "--engine", "pygments"], ctx)
    return verdict(r.returncode == 0, f"exit code {r.returncode} in {time.perf_counter() - t0:.1f}s",
                   tail(r.stdout + r.stderr, 6))


def rng_salt(fn: Callable) -> int:
    return sum(map(ord, fn.__name__))


def _planted(ctx: Ctx, mutate: Callable[[list], tuple[int, str]]) -> tuple[bool, str, list[str]]:
    rng = random.Random(ctx.seed + rng_salt(mutate))
    files = [c for c in corpus(ctx) if c.source != "large" and fixture_path(ctx, c).exists()]
    if not files:
        return False, "no fixtures to plant an error in", []
    c = rng.choice(files)
    dst_root = ctx.tmp / f"plant{rng.randint(0, 10**9)}"
    fp = fixture_path(ctx, c, dst_root)
    fp.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(fixture_path(ctx, c), fp)
    fx = json.loads(fp.read_text(encoding="utf-8"))
    if not fx["tokens"]:
        return False, f"chosen fixture {fp.name} has no tokens", []
    idx, desc = mutate(fx["tokens"])
    fp.write_text(json.dumps(fx, ensure_ascii=False), encoding="utf-8")
    r = run([sys.executable, "harness/diff_tokens.py", "--engine", "pygments", "--fixtures", str(dst_root)], ctx)
    rel = fp.relative_to(dst_root / "tokens").as_posix()
    want = re.compile(rf"^DIFF {re.escape(rel)} token {idx}: expected .* got ", re.M)
    good = r.returncode == 1 and bool(want.search(r.stdout))
    return good, f"{desc} in {rel} at token {idx}: exit {r.returncode}, report line {'found' if want.search(r.stdout) else 'NOT found'}", tail(r.stdout, 4)


@check(1, "S1.5", "Diff tool catches planted errors", "3 of 3 planted errors reported with exit 1 and the exact DIFF line")
def s1_planted(ctx: Ctx) -> Outcome:
    def change_text(toks: list) -> tuple[int, str]:
        i = len(toks) // 2
        toks[i][1] = toks[i][1] + "X"
        return i, "changed token text"

    def change_type(toks: list) -> tuple[int, str]:
        i = len(toks) // 3
        toks[i][0] = "Token.Error" if toks[i][0] != "Token.Error" else "Token.Text"
        return i, "changed token type"

    def drop_last(toks: list) -> tuple[int, str]:
        toks.pop()
        return len(toks), "removed last token"

    results = [_planted(ctx, m) for m in (change_text, change_type, drop_last)]
    details = []
    for good, msg, out in results:
        details.append(("caught: " if good else "MISSED: ") + msg)
        if not good:
            details += [f"   {ln}" for ln in out]
    n = sum(1 for g, _, _ in results if g)
    return verdict(n == 3, f"{n}/3 planted errors caught", details)


@check(1, "S1.6", "Diff tool refuses wrong-version fixtures", "exit 2 and a message mentioning 'version'")
def s1_version(ctx: Ctx) -> Outcome:
    files = [c for c in corpus(ctx) if c.source != "large" and fixture_path(ctx, c).exists()]
    if not files:
        return bad("no fixtures")
    c = files[0]
    dst = ctx.tmp / "version"
    fp = fixture_path(ctx, c, dst)
    fp.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(fixture_path(ctx, c), fp)
    fx = json.loads(fp.read_text(encoding="utf-8"))
    fx["pygments_version"] = "0.0.0"
    fp.write_text(json.dumps(fx), encoding="utf-8")
    r = run([sys.executable, "harness/diff_tokens.py", "--engine", "pygments", "--fixtures", str(dst)], ctx)
    good = r.returncode == 2 and "version" in (r.stdout + r.stderr).lower()
    return verdict(good, f"exit code {r.returncode}", tail(r.stdout + r.stderr, 4))


manual(1,
       "Run `scripts/setup_offline.sh` and confirm its summary says `0 failed` (WARN lines must be ones listed in docs/offline.md).",
       "Open any file under fixtures/tokens/ in a text editor: you can read the Pygments version at the top and the tokens as [\"Token...\", \"text\"] pairs.")


# --------------------------------------------------------------------------
# Sprint 2: corpus, fuzzer, regex cases, baseline
# --------------------------------------------------------------------------


@check(2, "S2.1", "Full corpus", ">= 10 files per language; >= 20 hand-written files covering >= 10 languages")
def s2_corpus(ctx: Ctx) -> Outcome:
    out = _corpus_counts(ctx, 10)
    hw = [c for c in corpus(ctx) if c.source == "handwritten"]
    langs = {c.alias for c in hw}
    out.details.insert(0, f"handwritten: {len(hw)} files across {len(langs)} languages")
    if len(hw) < 20 or len(langs) < 10:
        out.status = "FAIL"
    return out


@check(2, "S2.2", "Large files", "every language has a file >= 1,000,000 bytes in corpus/large/<alias>/")
def s2_large(ctx: Ctx) -> Outcome:
    details, missing = [], []
    for alias in TARGETS:
        sizes = [c.path.stat().st_size for c in corpus(ctx) if c.source == "large" and c.alias == alias]
        biggest = max(sizes, default=0)
        if biggest < 1_000_000:
            missing.append(alias)
        details.append(f"{alias}: largest {biggest:,} bytes")
    return verdict(not missing, f"{20 - len(missing)}/20 languages have a 1 MB+ file", details)


@check(2, "S2.3", "Provenance recorded", "every copied file listed in SOURCES.md with a license")
def s2_sources(ctx: Ctx) -> Outcome:
    problems, n = [], 0
    for source in [s for s in SOURCES if s != "handwritten"]:
        files = [c for c in corpus(ctx) if c.source == source]
        sfile = ctx.root / "corpus" / source / "SOURCES.md"
        lines = sfile.read_text(encoding="utf-8").splitlines() if sfile.exists() else []
        for c in files:
            n += 1
            entry = f"{c.alias}/{c.rel}"
            hit = [ln for ln in lines if entry in ln]
            if not hit:
                problems.append(f"{source}/{entry}: not listed in corpus/{source}/SOURCES.md")
            elif not any(w in hit[0].lower() for w in LICENSE_WORDS):
                problems.append(f"{source}/{entry}: listed, but no license named on its line")
    return verdict(not problems, f"{n} copied files, {len(problems)} problems", problems[:8])


@check(2, "S2.4", "Fuzzer is reproducible and varied", "same seed -> identical files; new seed -> different; >= 90% distinct; >= 10% non-ASCII")
def s2_fuzz(ctx: Ctx) -> Outcome:
    details, failed = [], False
    for alias in ["python", "html", "yaml"]:
        dirs = []
        for tag, seed in (("a", 7), ("b", 7), ("c", 8)):
            d = ctx.tmp / f"fuzz-{alias}-{tag}"
            r = run([sys.executable, "tools/fuzz.py", "--lexer", alias, "--count", "200", "--seed", str(seed),
                     "--out", str(d)], ctx, timeout=900)
            if r.returncode != 0:
                return bad(f"fuzz.py failed for {alias}", tail(r.stderr))
            dirs.append(d / alias)

        def read_all(d: Path) -> list[bytes]:
            return [p.read_bytes() for p in sorted(d.glob("*.txt"))]

        a, b, c = (read_all(d) for d in dirs)
        texts = []
        try:
            texts = [x.decode("utf-8") for x in a]
        except UnicodeDecodeError:
            failed = True
            details.append(f"{alias}: output is not valid UTF-8")
        distinct = len(set(a)) / max(1, len(a))
        nonascii = sum(1 for t in texts if any(ord(ch) > 127 for ch in t)) / max(1, len(texts))
        good = len(a) == 200 and a == b and a != c and distinct >= 0.9 and nonascii >= 0.1
        failed |= not good
        details.append(f"{alias}: {len(a)} files, same-seed identical={a == b}, new-seed different={a != c}, "
                       f"distinct={distinct:.0%}, non-ASCII={nonascii:.0%}")
    return verdict(not failed, "3 languages x 3 runs", details)


@check(2, "S2.5", "Recorded regex cases", ">= 50,000 cases, >= 5,000 distinct patterns, every target-lexer pattern included, sample re-verified against Python")
def s2_regex_cases(ctx: Ctx) -> Outcome:
    path = ctx.root / "fixtures" / "regex" / "cases.jsonl"
    if not path.exists():
        return bad("fixtures/regex/cases.jsonl missing")
    cases = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    patterns = {c["pattern"] for c in cases}
    want = {p for p, _ in target_lexer_patterns()}
    missing = want - patterns
    rng = random.Random(ctx.seed)
    sample = rng.sample(cases, min(len(cases), ctx.n(3000)))
    wrong = []
    for c in sample:
        exp = py_match(c["pattern"], c["flags"], c["text"], c["pos"])
        rec = c.get("expected", {})
        if rec.get("error") != exp["error"] or (not exp["error"] and (rec.get("span") != exp["span"] or rec.get("groups") != exp["groups"])):
            wrong.append(f"pattern={show(c['pattern'])} recorded={show(rec)} python={show(exp)}")
    good = len(cases) >= 50_000 and len(patterns) >= 5_000 and not missing and not wrong
    return verdict(good, f"{len(cases):,} cases, {len(patterns):,} distinct patterns, {len(missing)} target patterns missing, "
                         f"{len(wrong)}/{len(sample)} sampled records wrong",
                   [f"missing pattern: {show(p)}" for p in sorted(missing)[:3]] + wrong[:3])


@check(2, "S2.6", "Baseline timings", "harness/baseline.json covers all 20 languages with versions recorded")
def s2_baseline(ctx: Ctx) -> Outcome:
    import pygments

    path = ctx.root / "harness" / "baseline.json"
    if not path.exists():
        return bad("harness/baseline.json missing")
    data = json.loads(path.read_text(encoding="utf-8"))
    langs = data.get("languages", {})
    missing = [a for a in TARGETS if not (langs.get(a, {}).get("seconds", 0) > 0)]
    good = not missing and data.get("pygments_version") == pygments.__version__ and str(data.get("python_version", "")).startswith("3.12")
    return verdict(good, f"{20 - len(missing)}/20 languages timed; Pygments {data.get('pygments_version')}, Python {data.get('python_version')}",
                   [f"missing: {', '.join(missing)}"] if missing else [])


# --------------------------------------------------------------------------
# Sprints 3-4: IR extraction and coverage report
# --------------------------------------------------------------------------


def _ir_files(ctx: Ctx) -> dict[str, Path]:
    d = ctx.root / "ir" / "lexers"
    return {p.stem: p for p in sorted(d.glob("*.json"))} if d.exists() else {}


@check(3, "S3.1", "Every Pygments lexer exported", "one IR file per class in pygments.lexers.LEXERS, no extras")
def s3_complete(ctx: Ctx) -> Outcome:
    from pygments.lexers import LEXERS

    have, want = set(_ir_files(ctx)), set(LEXERS)
    return verdict(have == want, f"{len(have)} files, {len(want)} Pygments lexers, {len(want - have)} missing, {len(have - want)} extra",
                   [f"missing: {', '.join(sorted(want - have)[:10])}"] if want - have else [])


@check(3, "S3.2", "IR files well-formed", "valid JSON, schema 1, current versions, status/reasons consistent")
def s3_wellformed(ctx: Ctx) -> Outcome:
    import pygments

    problems = []
    files = _ir_files(ctx)
    for name, p in files.items():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            problems.append(f"{name}: not JSON ({e.__class__.__name__})")
            continue
        if d.get("schema_version") != 1:
            problems.append(f"{name}: schema_version {d.get('schema_version')}")
        if d.get("source", {}).get("pygments_version") != pygments.__version__:
            problems.append(f"{name}: extracted with Pygments {d.get('source', {}).get('pygments_version')}")
        st, reasons = d.get("status"), d.get("fallback_reasons", [])
        if st not in ("native", "fallback"):
            problems.append(f"{name}: status {st!r}")
        if st == "fallback" and not reasons:
            problems.append(f"{name}: fallback without a reason")
        if st == "native" and (reasons or "root" not in d.get("states", {})):
            problems.append(f"{name}: native but has reasons or no 'root' state")
    return verdict(not problems and bool(files), f"{len(files)} files, {len(problems)} problems", problems[:8])


@check(3, "S3.3", "Rust loads and validates every IR file", "validate_ir: invalid 0, checked = number of files")
def s3_rust(ctx: Ctx) -> Outcome:
    exe = _build_example(ctx, "ferrolex-core", "validate_ir")
    r = run([str(exe), "ir/lexers"], ctx, timeout=600)
    m = re.search(r"checked (\d+), valid (\d+), invalid (\d+)", r.stdout)
    n = len(_ir_files(ctx))
    good = r.returncode == 0 and bool(m) and int(m.group(1)) == n and int(m.group(3)) == 0
    return verdict(good, m.group(0) if m else "no summary line printed", tail(r.stdout + r.stderr, 6))


def _ir_transition(tr: Any) -> Any:
    if tr is None:
        return None
    if tr.get("kind") == "pop":
        return -int(tr["depth"])
    return tuple(tr.get("states", []))


def _pyg_transition(ns: Any) -> Any:
    if ns is None:
        return None
    if isinstance(ns, int):
        return ns
    if isinstance(ns, str):
        return (ns,)
    return tuple(ns)


@check(3, "S3.4", "IR matches Pygments' processed rules", "for every native IR lexer: same states, patterns, token types and transitions in the same order")
def s3_fidelity(ctx: Ctx) -> Outcome:
    from pygments.token import _TokenType

    classes = pygments_lexer_classes()
    files = _ir_files(ctx)
    natives = [n for n, p in files.items() if json.loads(p.read_text(encoding="utf-8")).get("status") == "native"]
    if ctx.scale < 1:
        natives = natives[:: max(1, int(1 / ctx.scale))]
    problems, rules = [], 0
    for name in natives:
        d = json.loads(files[name].read_text(encoding="utf-8"))
        cls = classes.get(name)
        toks = processed_tokens(cls) if cls else None
        if not toks:
            problems.append(f"{name}: marked native, but Pygments has no processed rule table for it")
            continue
        if int(cls.flags) != d.get("flags"):
            problems.append(f"{name}: flags {d.get('flags')} != {int(cls.flags)}")
        for state, prules in toks.items():
            irules = d.get("states", {}).get(state)
            if irules is None:
                problems.append(f"{name}: state {state!r} missing")
                continue
            if len(irules) != len(prules):
                problems.append(f"{name}.{state}: {len(irules)} rules, Pygments has {len(prules)}")
                continue
            for i, (pr, ir) in enumerate(zip(prules, irules)):
                rules += 1
                pat = pr[0].__self__.pattern
                kind = ir.get("kind")
                ipat = "" if kind == "default" else ir.get("pattern")
                if ipat != pat:
                    problems.append(f"{name}.{state}[{i}]: pattern {show(ipat)} != {show(pat)}")
                    continue
                action = ir.get("action")
                if type(pr[1]) is _TokenType:
                    if not action or action.get("kind") != "token" or action.get("token") != str(pr[1]):
                        problems.append(f"{name}.{state}[{i}]: action {show(action)} != token {pr[1]}")
                elif pr[1] is None:
                    if action is not None:
                        problems.append(f"{name}.{state}[{i}]: action should be null")
                elif not action or action.get("kind") not in ("bygroups", "using", "unsupported"):
                    problems.append(f"{name}.{state}[{i}]: callable action exported as {show(action)}")
                if _ir_transition(ir.get("transition")) != _pyg_transition(pr[2]):
                    problems.append(f"{name}.{state}[{i}]: transition {show(ir.get('transition'))} != {pr[2]!r}")
    return verdict(not problems and bool(natives), f"{len(natives)} lexers, {rules:,} rules compared, {len(problems)} differences", problems[:8])


@check(3, "S3.5", "INI lexer ready for sprint 9", "ir/lexers/IniLexer.json exists with status native")
def s3_ini(ctx: Ctx) -> Outcome:
    p = ctx.root / "ir" / "lexers" / "IniLexer.json"
    st = json.loads(p.read_text(encoding="utf-8")).get("status") if p.exists() else "missing"
    return verdict(st == "native", f"IniLexer: {st}")


def _coverage(ctx: Ctx) -> str:
    p = ctx.root / "docs" / "coverage.md"
    if not p.exists():
        raise CheckFailed("docs/coverage.md missing")
    return p.read_text(encoding="utf-8")


def _table(text: str, heading: str) -> list[list[str]]:
    sec = text.split(heading, 1)
    if len(sec) < 2:
        raise CheckFailed(f"section {heading!r} missing from docs/coverage.md")
    rows = []
    for line in sec[1].split("\n## ")[0].splitlines():
        if line.startswith("|") and not re.match(r"\|\s*-", line):
            rows.append([c.strip().strip("`") for c in line.strip().strip("|").split("|")])
    return rows[1:]  # drop header


@check(4, "S4.1", "Coverage totals", "'Total lexers' and 'Native' lines agree with the IR files")
def s4_totals(ctx: Ctx) -> Outcome:
    text = _coverage(ctx)
    files = _ir_files(ctx)
    natives = sum(1 for p in files.values() if json.loads(p.read_text(encoding="utf-8")).get("status") == "native")
    mt = re.search(r"Total lexers:\s*(\d+)", text)
    mn = re.search(r"Native:\s*(\d+)\s*\(([\d.]+)\s*%\)", text)
    good = bool(mt and mn) and int(mt.group(1)) == len(files) and int(mn.group(1)) == natives and \
        abs(float(mn.group(2)) - 100 * natives / max(1, len(files))) < 0.6
    return verdict(good, f"report says {mt.group(0) if mt else '?'} / {mn.group(0) if mn else '?'}; IR has {len(files)} lexers, {natives} native")


@check(4, "S4.2", "Every lexer listed with a coded reason", "all classes in the table; status matches IR; every fallback reason has a valid code")
def s4_table(ctx: Ctx) -> Outcome:
    rows = _table(_coverage(ctx), "## All lexers")
    files = _ir_files(ctx)
    by_class = {r[0]: r for r in rows if r}
    problems = [f"{c}: not in the table" for c in sorted(set(files) - set(by_class))]
    codes = ("not-regex-lexer", "overrides-get-tokens-unprocessed", "custom-callback", "unsupported-regex", "uses-fallback-lexer", "other")
    for name, p in files.items():
        d = json.loads(p.read_text(encoding="utf-8"))
        row = by_class.get(name)
        if row and len(row) >= 3 and row[2] != d.get("status"):
            problems.append(f"{name}: table says {row[2]}, IR says {d.get('status')}")
        for reason in d.get("fallback_reasons", []):
            code = reason.split(":", 1)[0].strip()
            detail = reason.split(":", 1)[1].strip() if ":" in reason else ""
            if code not in codes or len(detail) < 5:
                problems.append(f"{name}: reason {show(reason)} lacks a valid code and detail")
    return verdict(not problems, f"{len(rows)} rows, {len(problems)} problems", problems[:8])


@check(4, "S4.3", "Fallback reasons are true; no false native candidates", "every checkable reason verified against Pygments; no native candidate breaks the rules")
def s4_truth(ctx: Ctx) -> Outcome:
    from pygments.lexer import RegexLexer
    from pygments.token import _TokenType

    classes = pygments_lexer_classes()
    problems, verified = [], 0
    for name, p in _ir_files(ctx).items():
        cls = classes.get(name)
        if cls is None:
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        is_regex = issubclass(cls, RegexLexer)
        overrides = is_regex and cls.get_tokens_unprocessed is not RegexLexer.get_tokens_unprocessed
        custom = False
        toks = processed_tokens(cls) if is_regex else None
        for rules in (toks or {}).values():
            for r in rules:
                act = r[1]
                if act is not None and type(act) is not _TokenType and getattr(act, "__module__", "") != "pygments.lexer":
                    custom = True
        facts = {"not-regex-lexer": not is_regex, "overrides-get-tokens-unprocessed": overrides, "custom-callback": custom}
        for reason in d.get("fallback_reasons", []):
            code = reason.split(":", 1)[0].strip()
            if code in facts:
                verified += 1
                if not facts[code]:
                    problems.append(f"{name}: claims {code}, which is false")
        if d.get("status") == "native" and any(facts.values()):
            problems.append(f"{name}: marked native candidate but {', '.join(k for k, v in facts.items() if v)}")
    return verdict(not problems, f"{verified} reasons verified, {len(problems)} false", problems[:8])


@check(4, "S4.4", "Target-language table", "all 20 languages listed once with a status and a sprint (10-13); non-native rows explained")
def s4_targets(ctx: Ctx) -> Outcome:
    rows = _table(_coverage(ctx), "## Target languages")
    seen: dict[str, list[str]] = {}
    problems = []
    for r in rows:
        if len(r) < 5:
            problems.append(f"malformed row: {r}")
            continue
        if r[0] in seen:
            problems.append(f"{r[0]} listed twice")
        seen[r[0]] = r
        if r[2] not in ("native", "candidate", "fallback"):
            problems.append(f"{r[0]}: status {r[2]!r}")
        if r[3] not in ("10", "11", "12", "13"):
            problems.append(f"{r[0]}: sprint {r[3]!r}")
        if r[2] != "native" and len(r[4]) < 10:
            problems.append(f"{r[0]}: status {r[2]} needs an explanation in notes")
        plan = next((str(s) for s, langs in SPRINT_LANGS.items() if r[0] in langs), None)
        if plan and r[3] != plan:
            problems.append(f"{r[0]}: report assigns sprint {r[3]}, the plan says {plan}")
    missing = [a for a in TARGETS if a not in seen]
    problems += [f"{a}: missing" for a in missing]
    return verdict(not problems, f"{len(seen)} target rows, {len(problems)} problems", problems[:8])


manual(4, "Read the top of docs/coverage.md: it states the total number of lexers and the native percentage, and the target-language table is understandable to you.")


# --------------------------------------------------------------------------
# Sprints 5-8: regex engine
# --------------------------------------------------------------------------


def _invalid_patterns(seed: int, count: int) -> list[str]:
    rng = random.Random(f"{seed}-invalid")
    base = [p for p, _ in all_lexer_patterns()] or ["a(b)c"]
    junk = ["(", ")", "[", "]", "{", "}", "?", "*", "+", "\\", "|", "(?P<", "(?<", "{1,", "[z-a]", "(?P<1>",
            "(?P=zz)", "\\9", "(?", "(?#", "(?<=a+)", "**", "+?+", "(?i", "\\N{", "\\u12", "(?P<a>)(?P<a>)", "[]", "a{2,1}"]
    out = []
    for _ in range(count):
        p = rng.choice(base)
        for _ in range(rng.randint(1, 2)):
            i = rng.randint(0, len(p))
            op = rng.random()
            if op < 0.6:
                p = p[:i] + rng.choice(junk) + p[i:]
            elif p:
                p = p[:i] + p[i + 1:]
        out.append(p)
    return out


def _compile_diff(ctx: Ctx, pats: list[tuple[str, int]]) -> tuple[list[str], list[str], list[str], int]:
    got = ctx.rx().batch([{"op": "compile", "pattern": p, "flags": f} for p, f in pats])
    disagree, groupdiff, unsupported, valid = [], [], [], 0
    for (p, f), res in zip(pats, got):
        exp = py_compile_info(p, f)
        if res.get("unsupported"):
            unsupported.append(f"{show(p)}: {res['unsupported']}")
            continue
        if (res.get("error") == "invalid") != (exp["error"] == "invalid"):
            disagree.append(f"{show(p)} flags={f}: python {'invalid' if exp['error'] else 'valid'}, ferrolex {res.get('error') or 'valid'}")
            continue
        if not exp["error"]:
            valid += 1
            if res.get("groups") != exp["groups"] or res.get("groupindex") != exp["groupindex"]:
                groupdiff.append(f"{show(p)}: python groups={exp['groups']} {exp['groupindex']}, ferrolex {res.get('groups')} {res.get('groupindex')}")
    return disagree, groupdiff, unsupported, valid


@check(5, "S5.1", "Every lexer pattern parses", "0 disagreements with Python; 100% of target-lexer patterns supported; >= 99% of all patterns supported")
def s5_lexer_patterns(ctx: Ctx) -> Outcome:
    pats = all_lexer_patterns()
    if ctx.scale < 1:
        pats = pats[:: max(1, int(1 / ctx.scale))]
    t0 = time.perf_counter()
    disagree, _, unsupported, _ = _compile_diff(ctx, pats)
    _, _, t_unsup, _ = _compile_diff(ctx, target_lexer_patterns())
    rate = 1 - len(unsupported) / max(1, len(pats))
    good = not disagree and not t_unsup and rate >= 0.99
    return verdict(good, f"{len(pats):,} patterns: {len(disagree)} disagreements, {len(unsupported)} unsupported ({rate:.2%} supported); "
                         f"target lexers: {len(t_unsup)} unsupported; {time.perf_counter() - t0:.1f}s",
                   disagree[:5] + t_unsup[:5])


@check(5, "S5.2", "Invalid patterns rejected exactly like Python", "5,000 mutated patterns: 0 disagreements, <= 1% unsupported")
def s5_invalid(ctx: Ctx) -> Outcome:
    pats = [(p, 0) for p in _invalid_patterns(ctx.seed, ctx.n(5000))]
    disagree, _, unsupported, _ = _compile_diff(ctx, pats)
    n_invalid = sum(1 for p, f in pats if py_compile_info(p, f)["error"])
    good = not disagree and len(unsupported) <= 0.01 * len(pats)
    return verdict(good, f"{len(pats):,} patterns ({n_invalid:,} invalid in Python): {len(disagree)} disagreements, {len(unsupported)} unsupported",
                   disagree[:6])


@check(5, "S5.3", "Group counts and names match Python", "0 differences in groups/groupindex for every valid pattern")
def s5_groups(ctx: Ctx) -> Outcome:
    pats = all_lexer_patterns() + [(c["pattern"], c["flags"]) for c in regex_cases(ctx.seed, "full", ctx.n(3000))]
    _, groupdiff, _, valid = _compile_diff(ctx, pats)
    return verdict(not groupdiff, f"{valid:,} valid patterns compared, {len(groupdiff)} differences", groupdiff[:6])


manual(5, "Nothing to do by hand beyond the automated checks.")


@check(6, "S6.1", "Basic matching agrees with Python", "20,000 generated cases (literals, classes, groups, quantifiers, alternation, anchors): 0 mismatches, 0 refused")
def s6_basic(ctx: Ctx) -> Outcome:
    return regex_diff(ctx, regex_cases(ctx.seed, "basic", ctx.n(20000)))


@check(6, "S6.2", "Classic tricky cases", f"{len(TRICKY_REGEX)} hand-picked cases: 0 mismatches")
def s6_tricky(ctx: Ctx) -> Outcome:
    cases = [{"op": "match", "pattern": p, "flags": f, "text": t, "pos": pos} for p, f, t, pos in TRICKY_REGEX]
    basic = [c for c in cases if not re.search(r"\(\?[<=!>(P]=?|\\\d|\+\+|\}\+|\(\?\(", c["pattern"]) and not c["flags"] & re.I
             and all(ord(ch) < 128 for ch in c["pattern"] + c["text"])]
    return regex_diff(ctx, basic)


@check(6, "S6.3", "Regex speed floor", "20,000 cases answered in under 60 seconds")
def s6_speed(ctx: Ctx) -> Outcome:
    cases = regex_cases(ctx.seed + 1, "basic", 20000)
    t0 = time.perf_counter()
    ctx.rx().batch(cases)
    el = time.perf_counter() - t0
    return verdict(el < 60, f"{el:.1f}s for 20,000 cases ({20000 / max(el, 1e-9):,.0f}/s)")


manual(6, "Try 5 patterns of your own: `scripts/try_regex.sh 'PATTERN' 'TEXT'` prints Python's and ferrolex's answers and SAME or DIFFERENT. All 5 must say SAME.")


@check(7, "S7.1", "Lookaround, backreferences, conditionals, atomic groups, possessive quantifiers", "20,000 generated cases: 0 mismatches, 0 refused")
def s7_advanced(ctx: Ctx) -> Outcome:
    return regex_diff(ctx, regex_cases(ctx.seed, "advanced", ctx.n(20000)))


@check(7, "S7.2", "All classic tricky cases (ASCII)", "0 mismatches, including lookbehind before the start position")
def s7_tricky(ctx: Ctx) -> Outcome:
    cases = [{"op": "match", "pattern": p, "flags": f, "text": t, "pos": pos} for p, f, t, pos in TRICKY_REGEX
             if all(ord(ch) < 128 for ch in p + t) and not f & re.I]
    return regex_diff(ctx, cases)


@check(7, "S7.3", "Runaway patterns stop safely", "each answers 'budget' (or the correct result) within 2 seconds")
def s7_runaway(ctx: Ctx) -> Outcome:
    cases = [("(a+)+$", "a" * 30 + "b"), ("(x+x+)+y", "x" * 30), ("(a|aa)+$", "a" * 40 + "!"), ("(\\w+\\s?)+$", "word " * 12 + "!")]
    details, failed = [], False
    for p, t in cases:
        t0 = time.perf_counter()
        res = ctx.rx().batch([{"op": "match", "pattern": p, "flags": 0, "text": t, "pos": 0}], timeout=30)[0]
        el = time.perf_counter() - t0
        good = el < 2.0 and (res.get("error") == "budget" or (res.get("error") is None and res.get("span") is None))
        failed |= not good
        details.append(f"{p!r} on {len(t)} chars: {show(res)} in {el:.2f}s")
    return verdict(not failed, f"{len(cases)} runaway patterns", details)


manual(7, "Try 3 patterns with lookahead or backreferences: `scripts/try_regex.sh '(\\w)\\1' 'aab'` and two of your own. All must say SAME.")


def _ranges(cps: Iterable[int]) -> list[list[int]]:
    out: list[list[int]] = []
    for c in cps:
        if out and out[-1][1] == c - 1:
            out[-1][1] = c
        else:
            out.append([c, c])
    return out


def _norm_ranges(rs: list) -> list[list[int]]:
    cps = []
    for lo, hi in rs:
        cps.extend(c for c in range(lo, hi + 1) if not 0xD800 <= c <= 0xDFFF)
    return _ranges(sorted(set(cps)))


_EXPECTED: dict[int, dict] = {}


def expected_classes(limit: int = 0x110000) -> dict:
    if limit not in _EXPECTED:
        _EXPECTED[limit] = _expected_classes(limit)
    return _EXPECTED[limit]


def _expected_classes(limit: int) -> dict:
    import re._casefix as casefix  # type: ignore[import-not-found]

    try:
        import _sre

        tolower = _sre.unicode_tolower
    except (ImportError, AttributeError):
        def tolower(c: int) -> int:
            s = chr(c).lower()
            return ord(s) if len(s) == 1 else c

    cps = [c for c in range(limit) if not 0xD800 <= c <= 0xDFFF]
    w, d, s = re.compile(r"\w"), re.compile(r"\d"), re.compile(r"\s")
    out = {
        "w": _ranges(c for c in cps if w.match(chr(c))),
        "d": _ranges(c for c in cps if d.match(chr(c))),
        "s": _ranges(c for c in cps if s.match(chr(c))),
    }
    buckets: dict[int, list[int]] = {}
    for c in cps:
        buckets.setdefault(tolower(c), []).append(c)
    extra = getattr(casefix, "_EXTRA_CASES", {})
    ic: dict[str, list[int]] = {}
    for c in cps:
        lo = tolower(c)
        cand = set(buckets.get(lo, []))
        for x in extra.get(lo, ()):
            cand |= set(buckets.get(x, []))
        if len(cand) <= 1:
            continue
        pat = re.compile(re.escape(chr(c)), re.I)
        matched = sorted(x for x in cand if pat.fullmatch(chr(x)))
        if matched != [c]:
            ic[str(c)] = matched
    out["ignorecase"] = ic
    return out


@check(8, "S8.1", "Unicode version matches Python", "rx --info unidata_version == unicodedata.unidata_version")
def s8_version(ctx: Ctx) -> Outcome:
    import unicodedata

    got = ctx.rx().info().get("unidata_version")
    return verdict(got == unicodedata.unidata_version, f"ferrolex {got}, Python {unicodedata.unidata_version}")


@check(8, "S8.2", r"\w \d \s identical for every code point", "exhaustive over 1,112,064 code points: 0 differences", heavy=True)
def s8_classes(ctx: Ctx) -> Outcome:
    got = ctx.rx().dump_classes()
    exp = expected_classes(limit=0x800 if MOCK else 0x110000)
    details, failed = [], False
    for k in ("w", "d", "s"):
        g, e = _norm_ranges(got.get(k, [])), exp[k]
        same = g == e
        failed |= not same
        details.append(f"\\{k}: {'identical' if same else 'DIFFERENT'} ({len(e)} ranges)")
    return verdict(not failed, "3 classes compared exhaustively", details)


@check(8, "S8.3", "Case-insensitive matching identical for every code point", "exhaustive: 0 differences", heavy=True)
def s8_ignorecase(ctx: Ctx) -> Outcome:
    got = ctx.rx().dump_classes().get("ignorecase", {})
    exp = expected_classes(limit=0x800 if MOCK else 0x110000)["ignorecase"]
    got = {k: v for k, v in got.items() if not 0xD800 <= int(k) <= 0xDFFF}
    diffs = [f"U+{int(k):04X}: python {exp.get(k)} ferrolex {got.get(k)}" for k in sorted(set(exp) | set(got), key=int) if exp.get(k) != got.get(k)]
    return verdict(not diffs, f"{len(exp):,} code points with case partners, {len(diffs)} differences", diffs[:6])


@check(8, "S8.4", "Full-feature regex agreement", "50,000 generated cases incl. Unicode text and IGNORECASE: 0 mismatches, 0 refused")
def s8_full(ctx: Ctx) -> Outcome:
    return regex_diff(ctx, regex_cases(ctx.seed, "full", ctx.n(50000)))


@check(8, "S8.5", "All recorded cases and tricky cases agree", "every case in fixtures/regex/cases.jsonl and the tricky list matches live Python")
def s8_recorded(ctx: Ctx) -> Outcome:
    path = ctx.root / "fixtures" / "regex" / "cases.jsonl"
    cases = []
    if path.exists():
        for ln in path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                c = json.loads(ln)
                cases.append({"op": "match", "pattern": c["pattern"], "flags": c["flags"], "text": c["text"], "pos": c["pos"]})
    if ctx.scale < 1:
        cases = cases[:: max(1, int(1 / ctx.scale))]
    cases += [{"op": "match", "pattern": p, "flags": f, "text": t, "pos": pos} for p, f, t, pos in TRICKY_REGEX]
    out = regex_diff(ctx, cases, allow_refusal=True)
    _, refused, _ = regex_eval(ctx, cases) if out.status == "PASS" else ([], [], 0)
    tp = {p for p, _ in target_lexer_patterns()}
    refused_target = [c for c, _ in refused if c["pattern"] in tp]
    if refused_target:
        out.status = "FAIL"
        out.details.insert(0, f"{len(refused_target)} cases using target-lexer patterns were refused, e.g. {show(refused_target[0]['pattern'])}")
    return out


@check(8, "S8.6", "Every target-lexer pattern supported", "0 unsupported patterns across the 21 target lexers")
def s8_target_supported(ctx: Ctx) -> Outcome:
    _, _, unsupported, _ = _compile_diff(ctx, target_lexer_patterns())
    return verdict(not unsupported, f"{len(target_lexer_patterns()):,} patterns, {len(unsupported)} unsupported", unsupported[:6])


@check(8, "S8.7", "Scaffolding allowances removed from ferrolex-regex", "no #![allow(unused_variables)] in the crate")
def s8_allow(ctx: Ctx) -> Outcome:
    hits = [p.relative_to(ctx.root).as_posix() for p in (ctx.root / "crates" / "ferrolex-regex").rglob("*.rs")
            if "allow(unused_variables)" in p.read_text(encoding="utf-8")]
    return verdict(not hits, f"{len(hits)} files still allow unused variables", hits)


manual(8, "Try `scripts/try_regex.sh '(?i)straße' 'STRASSE'` and `scripts/try_regex.sh '\\w+' 'naïve café'`: both must say SAME.")


# --------------------------------------------------------------------------
# Sprints 9-13: lexer runtime and languages
# --------------------------------------------------------------------------

INI_EDGES = [
    "", "\n", "\r\n", "\r", "[section]", "[section", "[sec]\nkey=value", "key = value\n", "key=value", " =x\n",
    "; comment\n# other\n", "[a]\r\nb=c\r\n", "[é]\nclé = välue\n", "k=${x}\n", "\t[s]\t\n", "=\n", "[[x]]\n",
    "\x00\n", "\x0c[s]\n", "\ufeff[s]\nk=v\n", "k=v\\\n continued\n", "[s]\nk\n", "x" * 100_000,
    "[s]\nk=v\n" * 10_000, "k=😀\n", "[s]\u2028k=v\n",
]


def _lang_sprint_checks(sprint: int, langs: list[str], constructs: dict[str, list[tuple[str, str]]], extra_manual: str) -> None:
    label = ", ".join(langs)

    @check(sprint, f"S{sprint}.1", f"Runs natively: {label}", "engine status 'native' for every language (unless an approved fallback)")
    def _status(ctx: Ctx) -> Outcome:
        return status_check(ctx, langs)

    @check(sprint, f"S{sprint}.2", "Every corpus file identical to Pygments", "0 mismatching files, 0 fallbacks (incl. 1 MB+ files)")
    def _corpus(ctx: Ctx) -> Outcome:
        return lang_corpus_check(ctx, langs)

    @check(sprint, f"S{sprint}.3", "Required tricky constructs are in the corpus", "every listed construct present")
    def _constructs(ctx: Ctx) -> Outcome:
        return corpus_contains(ctx, constructs)

    @check(sprint, f"S{sprint}.4", "Independent fuzz inputs identical to Pygments", "2,000 inputs per language generated by this runner: 0 mismatches")
    def _fuzz(ctx: Ctx) -> Outcome:
        return lang_fuzz_check(ctx, langs, 2000)

    @check(sprint, f"S{sprint}.5", "Diff tool agrees", "harness/diff_tokens.py --engine ferrolex exits 0 for these languages")
    def _difftool(ctx: Ctx) -> Outcome:
        return diff_tool_ferrolex(ctx, langs)

    @check(sprint, f"S{sprint}.6", "Tokenizing speed (measured, informational)", "recorded; no threshold until sprint 18", heavy=True)
    def _speed(ctx: Ctx) -> Outcome:
        details = []
        for alias in langs:
            files = sorted(corpus_for(ctx, alias), key=lambda f: -f.path.stat().st_size)[:1]
            if not files:
                continue
            text = files[0].text()
            t0 = time.perf_counter()
            pyg_tokens_raw(alias, text)
            tp = time.perf_counter() - t0
            t0 = time.perf_counter()
            ctx.engine().batch([{"op": "tokens", "lexer": alias, "text": text}])
            te = time.perf_counter() - t0
            details.append(f"{alias}: {len(text) / 1e6:.2f}M chars, Pygments {tp:.2f}s, ferrolex CLI {te:.2f}s (incl. process start and JSON)")
        return Outcome("INFO", "speed recorded", details)

    manual(sprint, extra_manual)


@check(9, "S9.1", "INI runs natively", "engine status 'native' for ini")
def s9_status(ctx: Ctx) -> Outcome:
    return status_check(ctx, ["ini"])


@check(9, "S9.2", "INI corpus", ">= 10 INI files (>= 5 hand-written), all identical to Pygments")
def s9_corpus(ctx: Ctx) -> Outcome:
    files = corpus_for(ctx, "ini")
    hw = [f for f in files if f.source == "handwritten"]
    out = lang_corpus_check(ctx, ["ini"])
    if len(files) < 10 or len(hw) < 5:
        out.status = "FAIL"
    out.measured = f"{len(files)} INI files ({len(hw)} hand-written); " + out.measured
    return out


@check(9, "S9.3", "INI edge cases", f"{len(INI_EDGES)} awkward inputs (empty, CRLF, broken sections, BOM, 100k-char line, 10k lines): 0 mismatches")
def s9_edges(ctx: Ctx) -> Outcome:
    n, mism, fb = lex_compare(ctx, "ini", [(f"edge#{i}", t) for i, t in enumerate(INI_EDGES)])
    return verdict(not mism and not fb, f"{n} inputs, {len(mism)} mismatches, {len(fb)} fallbacks", (mism + fb)[:6])


@check(9, "S9.4", "INI fuzz", "3,000 inputs generated by this runner: 0 mismatches")
def s9_fuzz(ctx: Ctx) -> Outcome:
    return lang_fuzz_check(ctx, ["ini"], 3000)


@check(9, "S9.5", "Diff tool with the ferrolex engine", "harness/diff_tokens.py --engine ferrolex --lexer ini exits 0")
def s9_difftool(ctx: Ctx) -> Outcome:
    return diff_tool_ferrolex(ctx, ["ini"])


manual(9, "Write a messy INI file of your own in a text editor (unclosed [section, stray symbols, blank lines). Run `scripts/try_lex.sh ini YOURFILE.ini`: it must say SAME.")

_lang_sprint_checks(10, SPRINT_LANGS[10], {
    "html": [("inline <script>", r"<script[^>]*>\s*\S"), ("inline <style>", r"<style[^>]*>\s*\S")],
    "python": [("f-string with an expression", r"\bf['\"][^'\"\n]*\{[^}\n]+\}"), ("decorator", r"^\s*@\w+")],
    "javascript": [("template literal with ${}", r"`[^`]*\$\{[^`]*`"), ("regex literal", r"=\s*/[^/\n*]+/[gimsuy]*")],
    "typescript": [("type annotation", r":\s*(string|number|boolean)\b"), ("generic", r"<\w+(,\s*\w+)*>\(")],
    "css": [("@media block", r"@media"), ("comment", r"/\*")],
    "xml": [("CDATA section", r"<!\[CDATA\["), ("processing instruction", r"<\?xml")],
}, "Pick one Python file and one HTML file of your own (any real project), run `scripts/try_lex.sh python FILE` and `scripts/try_lex.sh html FILE`: both must say SAME.")

_lang_sprint_checks(11, SPRINT_LANGS[11], {
    "bash": [("heredoc", r"<<-?\s*['\"]?\w+"), ("command substitution", r"\$\(")],
    "rust": [("raw string", r"r#+\""), ("lifetime", r"'[a-z]\w*\b(?!')")],
    "go": [("raw string literal", r"`[^`]*`")],
    "java": [("annotation", r"^\s*@\w+"), ("text block", r'"""')],
    "kotlin": [("string template", r"\$\{")],
    "sql": [("multi-line comment", r"/\*"), ("quoted identifier", r"\"\w+\"")],
}, "Pick one shell script and one SQL file of your own, run `scripts/try_lex.sh bash FILE` and `scripts/try_lex.sh sql FILE`: both must say SAME.")

_lang_sprint_checks(12, SPRINT_LANGS[12], {
    "php": [("file with <?php", r"<\?php"), ("HTML outside PHP tags", r"(?s)\?>.*<\w+")],
    "c": [("preprocessor directive", r"^\s*#\s*(include|define|if)"), ("multi-line macro", r"\\\n")],
    "cpp": [("template", r"template\s*<"), ("raw string", r'R"[^(]*\(')],
    "csharp": [("verbatim string", r'@"'), ("interpolated string", r'\$"')],
}, "Pick one C or C++ file of your own and run `scripts/try_lex.sh cpp FILE`: it must say SAME.")

_lang_sprint_checks(13, SPRINT_LANGS[13], {
    "ruby": [("heredoc", r"<<[~-]?['\"]?[A-Z]+"), ("string interpolation", r"#\{")],
    "markdown": [("fenced code block with a language", r"^```\w+"), ("nested list", r"^\s{2,}[-*] ")],
    "yaml": [("block scalar", r":\s*[|>][-+]?\s*$"), ("anchor and alias", r"&\w+[\s\S]*\*\w+")],
    "json": [("nested object", r"\{[^{}]*\{"), ("escaped unicode", r"\\u[0-9a-fA-F]{4}")],
}, "Pick one YAML and one Markdown file of your own and run `scripts/try_lex.sh yaml FILE` and `scripts/try_lex.sh markdown FILE`: both must say SAME.")


@check(13, "S13.7", "All 20 languages pass the whole corpus", "0 mismatches over every corpus file of every target language")
def s13_all(ctx: Ctx) -> Outcome:
    return lang_corpus_check(ctx, TARGETS)


# --------------------------------------------------------------------------
# Sprints 14-15: fuzz campaign
# --------------------------------------------------------------------------


def _summaries(ctx: Ctx) -> list[dict]:
    d = ctx.root / "harness" / "fuzz-summaries"
    out = []
    for p in sorted(d.glob("fuzz-*.json")) if d.exists() else []:
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
            s["_file"] = p.name
            s["_mtime"] = p.stat().st_mtime
            out.append(s)
        except Exception:
            pass
    return out


def _git_added_at(ctx: Ctx, path: str) -> int:
    out = git(ctx, "log", "--diff-filter=A", "--format=%ct", "--", path).split()
    return int(out[-1]) if out else 2**40


@check(14, "S14.1", "Campaign of 100,000 inputs per language", "a committed summary with >= 100,000 inputs for each of the 21 languages, reference versions", heavy=False)
def s14_campaign(ctx: Ctx) -> Outcome:
    import pygments

    sums = _summaries(ctx)
    good_any, details = False, []
    for s in sums:
        langs = s.get("languages", {})
        short = [a for a in ALL_LANGS if langs.get(a, {}).get("inputs", 0) < 100_000]
        ok_versions = s.get("pygments_version") == pygments.__version__
        if not short and ok_versions:
            good_any = True
        total_mism = sum(len(v.get("mismatches", [])) for v in langs.values())
        details.append(f"{s['_file']}: seed {s.get('seed')}, {sum(v.get('inputs', 0) for v in langs.values()):,} inputs, "
                       f"{total_mism} mismatches, short languages: {', '.join(short) or 'none'}")
    return verdict(good_any, f"{len(sums)} summaries", details or ["none in harness/fuzz-summaries/"])


@check(14, "S14.2", "Every mismatch triaged", "each mismatch id appears in docs/triage.md with an existing corpus/handwritten/ reproducer")
def s14_triage(ctx: Ctx) -> Outcome:
    tri = ctx.root / "docs" / "triage.md"
    lines = tri.read_text(encoding="utf-8").splitlines() if tri.exists() else []
    problems, n = [], 0
    for s in _summaries(ctx):
        for alias, v in s.get("languages", {}).items():
            for m in v.get("mismatches", []):
                n += 1
                hit = [ln for ln in lines if m["id"] in ln]
                if not hit:
                    problems.append(f"{m['id']}: not in docs/triage.md")
                    continue
                paths = re.findall(r"corpus/handwritten/[^\s`)\]]+", hit[0])
                if not paths or not all((ctx.root / p).exists() for p in paths):
                    problems.append(f"{m['id']}: no existing corpus/handwritten/ reproducer on its line")
    return verdict(not problems, f"{n} mismatches, {len(problems)} not properly triaged", problems[:8])


@check(14, "S14.3", "Independent fuzz spot-check (informational)", "5,000 inputs per language from this runner; mismatches are counted, fixing is sprint 15", heavy=True)
def s14_spot(ctx: Ctx) -> Outcome:
    out = lang_fuzz_check(ctx, ALL_LANGS, 5000, seed_offset=14)
    out.status = "INFO"
    return out


manual(14, "Open docs/triage.md: each entry says in plain words what went wrong and links to its reproducer file.")


@check(15, "S15.1", "Fresh campaign with zero mismatches", "a summary with a never-used seed, >= 100,000 inputs per native language, 0 mismatches")
def s15_campaign(ctx: Ctx) -> Outcome:
    sums = _summaries(ctx)
    if not sums:
        return bad("no summaries")
    seeds: dict[Any, int] = {}
    for s in sums:
        seeds[s.get("seed")] = seeds.get(s.get("seed"), 0) + 1
    native = set(ctx.required_native(ALL_LANGS))
    details, good_any = [], False
    for s in sums:
        langs = s.get("languages", {})
        short = [a for a in native if langs.get(a, {}).get("inputs", 0) < 100_000]
        mism = sum(len(langs.get(a, {}).get("mismatches", [])) for a in native)
        fresh = seeds[s.get("seed")] == 1
        newest = s is max(sums, key=lambda x: _git_added_at(ctx, f"harness/fuzz-summaries/{x['_file']}"))
        if not short and not mism and fresh and newest:
            good_any = True
        details.append(f"{s['_file']}: seed {s.get('seed')} ({'unique' if fresh else 'REUSED'}), {mism} mismatches, short: {', '.join(short) or 'none'}{' (newest)' if newest else ''}")
    return verdict(good_any, "newest committed summary must be clean", details)


@check(15, "S15.2", "Independent fuzz: zero mismatches", "10,000 inputs per language from this runner, seed derived from the current commit: 0 mismatches")
def s15_spot(ctx: Ctx) -> Outcome:
    return lang_fuzz_check(ctx, ALL_LANGS, 10000, seed_offset=15)


@check(15, "S15.3", "Whole corpus still identical", "0 mismatches over every corpus file of all 21 languages")
def s15_corpus(ctx: Ctx) -> Outcome:
    return lang_corpus_check(ctx, ALL_LANGS)


@check(15, "S15.4", "Final native list honest", "every target native (or approved fallback); docs/coverage.md target table matches the engine")
def s15_coverage(ctx: Ctx) -> Outcome:
    out = status_check(ctx, TARGETS)
    rows = {r[0]: r for r in _table(_coverage(ctx), "## Target languages") if r}
    got = ctx.engine().batch([{"op": "status", "lexer": a} for a in TARGETS])
    for alias, res in zip(TARGETS, got):
        row = rows.get(alias)
        want = "native" if res.get("status") == "native" else "fallback"
        if not row or row[2] != want:
            out.status = "FAIL"
            out.details.append(f"{alias}: coverage.md says {row[2] if row else 'nothing'}, engine says {want}")
    return out


@check(15, "S15.5", "Every triaged mismatch resolved", "each triage.md entry says 'fixed' or 'fallback'")
def s15_triage(ctx: Ctx) -> Outcome:
    tri = ctx.root / "docs" / "triage.md"
    lines = tri.read_text(encoding="utf-8").splitlines() if tri.exists() else []
    open_ = []
    for s in _summaries(ctx):
        for v in s.get("languages", {}).values():
            for m in v.get("mismatches", []):
                hit = [ln for ln in lines if m["id"] in ln]
                if not hit or not re.search(r"\b(fixed|fallback)\b", hit[0], re.I):
                    open_.append(m["id"])
    return verdict(not open_, f"{len(open_)} unresolved", open_[:10])


manual(15, "Read the target-language table in docs/coverage.md: it should match what you expect, and any fallback is one you approved in docs/decisions.md.")


# --------------------------------------------------------------------------
# Sprint 16: HTML formatter
# --------------------------------------------------------------------------


def _html_compare(ctx: Ctx, alias: str, items: list[tuple[str, str]]) -> tuple[int, list[str], list[str]]:
    got = ctx.engine().batch([{"op": "html", "lexer": alias, "text": t} for _, t in items])
    exp = pool_map(_pyg_html_star, [(alias, t) for _, t in items])
    mism, fb = [], []
    for (label, _), res, e in zip(items, got, exp):
        if res.get("status") != "native":
            fb.append(f"{label}: fallback ({res.get('reason')})")
        elif res.get("html") != e:
            h = res.get("html") or ""
            i = first_diff(list(e), list(h))
            mism.append(f"{label}: first byte difference at char {i}: expected {show(e[max(0, i - 20):i + 20])} got {show(h[max(0, i - 20):i + 20])}")
    return len(items), mism, fb


@check(16, "S16.1", "HTML byte-identical on the whole corpus", "every corpus file of every native target language: 0 differences")
def s16_corpus(ctx: Ctx) -> Outcome:
    details, failed, total = [], False, 0
    for alias in ctx.required_native(ALL_LANGS):
        files = corpus_for(ctx, alias)
        if ctx.scale < 1:
            files = [f for f in files if f.source != "large"][:3]
        n, mism, fb = _html_compare(ctx, alias, [(f"{f.source}/{alias}/{f.rel}", f.text()) for f in files])
        total += n
        failed |= bool(mism or fb)
        details.append(f"{alias}: {n} files, {len(mism)} differences, {len(fb)} fallbacks")
        details += [f"   {m}" for m in (mism + fb)[:2]]
    return verdict(not failed, f"{total} files", details)


@check(16, "S16.2", "HTML byte-identical on fuzz inputs and escaping cases", "1,000 inputs per language plus special characters (& < > \" '): 0 differences")
def s16_fuzz(ctx: Ctx) -> Outcome:
    details, failed, total = [], False, 0
    specials = ["<a href=\"x\">&amp; 'q'</a>", "a < b && c > d", "\"'\"'", "&#x27; &lt;", "\t\x0c\u2028", ""]
    for alias in ctx.required_native(ALL_LANGS):
        texts = [f.text()[:20000] for f in corpus_for(ctx, alias, include_large=False)]
        inputs = specials + lex_inputs(ctx.seed + 16, alias, texts, ctx.n(1000))
        n, mism, fb = _html_compare(ctx, alias, [(f"{alias}#{i}", t) for i, t in enumerate(inputs)])
        total += n
        failed |= bool(mism or fb)
        details.append(f"{alias}: {n} inputs, {len(mism)} differences")
        details += [f"   {m}" for m in mism[:2]]
    return verdict(not failed, f"{total} inputs", details)


@check(16, "S16.3", "Side-by-side page written for you to look at", "harness/results/html-compare/index.html created and both files identical", heavy=True)
def s16_page(ctx: Ctx) -> Outcome:
    alias = "python"
    files = sorted(corpus_for(ctx, alias, include_large=False), key=lambda f: -f.path.stat().st_size)
    if not files:
        return bad("no python corpus file")
    text = files[0].text()
    res = ctx.engine().batch([{"op": "html", "lexer": alias, "text": text}])[0]
    from pygments.formatters import HtmlFormatter

    exp = pyg_html(alias, text)
    out = ctx.root / "harness" / "results" / "html-compare"
    out.mkdir(parents=True, exist_ok=True)
    css = HtmlFormatter().get_style_defs(".highlight")
    (out / "pygments.html").write_text(f"<style>{css}</style>{exp}", encoding="utf-8")
    (out / "ferrolex.html").write_text(f"<style>{css}</style>{res.get('html', '')}", encoding="utf-8")
    (out / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Pygments vs ferrolex</title>"
        "<style>body{margin:0;display:flex;font-family:sans-serif}div{flex:1;min-width:0}iframe{width:100%;height:95vh;border:0}"
        "h2{margin:4px 8px;font-size:16px}</style>"
        f"<div><h2>Pygments</h2><iframe src=pygments.html></iframe></div>"
        f"<div><h2>ferrolex ({'IDENTICAL' if res.get('html') == exp else 'DIFFERENT'})</h2><iframe src=ferrolex.html></iframe></div>",
        encoding="utf-8")
    return verdict(res.get("html") == exp, f"{files[0].rel}: {'identical' if res.get('html') == exp else 'DIFFERENT'}",
                   [f"open {(out / 'index.html').as_posix()} in Chrome"])


manual(16, "Open harness/results/html-compare/index.html in Chrome (written by check S16.3). The two halves must look the same and the heading must say IDENTICAL.")


# --------------------------------------------------------------------------
# Sprint 17: Python API
# --------------------------------------------------------------------------

FORMATTER_OPTIONS = [
    {}, {"linenos": "table"}, {"linenos": "inline"}, {"hl_lines": [1, 3]}, {"lineanchors": "L"},
    {"nowrap": True}, {"full": True}, {"noclasses": True}, {"style": "monokai", "noclasses": True},
    {"cssclass": "code", "linenos": "table", "linenostart": 10}, {"anchorlinenos": True, "linenos": "table", "lineanchors": "x"},
]


def _ferrolex() -> Any:
    import importlib

    return importlib.import_module("ferrolex")


@check(17, "S17.1", "Extension installed and native", "ferrolex imported from site-packages with the compiled extension; native_lexers covers the target languages")
def s17_import(ctx: Ctx) -> Outcome:
    fx = _ferrolex()
    path = Path(fx.__file__).resolve()
    in_repo_src = (ctx.root / "python").resolve() in path.parents
    natives = set(fx.native_lexers())
    missing = [a for a in ctx.required_native(ALL_LANGS) if a not in natives]
    good = getattr(fx, "NATIVE_AVAILABLE", False) and not missing
    return verdict(good, f"loaded from {path}; NATIVE_AVAILABLE={getattr(fx, 'NATIVE_AVAILABLE', None)}; {len(natives)} native lexers",
                   ([f"missing native: {', '.join(missing)}"] if missing else []) + (["note: loaded from the source tree (run `maturin develop --release`)"] if in_repo_src else []))


@check(17, "S17.2", "Native path is really used", "explain() says 'native' for every target language with default HtmlFormatter")
def s17_explain(ctx: Ctx) -> Outcome:
    from pygments.formatters import HtmlFormatter

    fx = _ferrolex()
    bad_ = []
    for a in ctx.required_native(ALL_LANGS):
        e = fx.explain(fx.get_lexer_by_name(a), HtmlFormatter())
        if e != "native":
            bad_.append(f"{a}: {e}")
    return verdict(not bad_, f"{len(bad_)} languages not native", bad_)


@check(17, "S17.3", "highlight() identical to Pygments with every option set", f"every non-large corpus file x {len(FORMATTER_OPTIONS)} formatter option sets: 0 differences")
def s17_highlight(ctx: Ctx) -> Outcome:
    import pygments
    from pygments.formatters import HtmlFormatter

    fx = _ferrolex()
    diffs, n = [], 0
    for alias in ALL_LANGS:
        files = corpus_for(ctx, alias, include_large=False)
        if ctx.scale < 1:
            files = files[:2]
        for f in files:
            text = f.text()
            for opts in FORMATTER_OPTIONS:
                n += 1
                exp = pygments.highlight(text, pyg_lexer(alias), HtmlFormatter(**opts))
                got = fx.highlight(text, fx.get_lexer_by_name(alias), HtmlFormatter(**opts))
                if got != exp:
                    diffs.append(f"{f.source}/{alias}/{f.rel} with {opts}")
    return verdict(not diffs, f"{n:,} combinations, {len(diffs)} differences", diffs[:8])


@check(17, "S17.4", "get_tokens() identical through the Python API", "500 fuzz inputs per language: 0 differences")
def s17_tokens(ctx: Ctx) -> Outcome:
    fx = _ferrolex()
    diffs, n = [], 0
    for alias in ALL_LANGS:
        texts = [f.text()[:20000] for f in corpus_for(ctx, alias, include_large=False)]
        for i, t in enumerate(lex_inputs(ctx.seed + 17, alias, texts, ctx.n(500))):
            n += 1
            got = [[str(tt), v] for tt, v in fx.get_lexer_by_name(alias).get_tokens(t)]
            if got != pyg_tokens(ctx, alias, t):
                diffs.append(f"{alias}#{i}")
    return verdict(not diffs, f"{n:,} inputs, {len(diffs)} differences", diffs[:8])


@check(17, "S17.5", "Non-native lexers and lexer options still exact", "fallback lexers and non-default lexer options give Pygments' exact output")
def s17_fallback(ctx: Ctx) -> Outcome:
    import pygments
    from pygments.formatters import HtmlFormatter

    fx = _ferrolex()
    cases = [("perl", {}, "my $x = 1; # hi\n"), ("brainfuck", {}, "+[>.<-]"), ("python", {"stripnl": False}, "\n\nx = 1\n\n"),
             ("python", {"tabsize": 4}, "\tx = 1\n"), ("html", {"stripall": True}, "  <b>x</b>  \n"), ("python3", {}, "print(1)\n")]
    diffs = []
    for alias, opts, code in cases:
        exp = pygments.highlight(code, pyg_lexer(alias, **opts), HtmlFormatter())
        got = fx.highlight(code, fx.get_lexer_by_name(alias, **opts), HtmlFormatter())
        if got != exp:
            diffs.append(f"{alias} {opts}")
    return verdict(not diffs, f"{len(cases)} cases, {len(diffs)} differences", diffs)


@check(17, "S17.6", "Switches work: FERROLEX_OFF and FERROLEX_STATS", "OFF forces fallback; STATS records native calls")
def s17_switches(ctx: Ctx) -> Outcome:
    code = ("import ferrolex\nfrom pygments.formatters import HtmlFormatter\n"
            "l = ferrolex.get_lexer_by_name('python')\n"
            "print(ferrolex.explain(l, HtmlFormatter()))\n"
            "ferrolex.highlight('x = 1\\n', l, HtmlFormatter())\n")
    stats = ctx.tmp / "stats.json"
    r_off = run([sys.executable, "-c", code], ctx, env={"FERROLEX_OFF": "1"}, cwd=ctx.tmp)
    r_on = run([sys.executable, "-c", code], ctx, env={"FERROLEX_STATS": str(stats)}, cwd=ctx.tmp)
    s = json.loads(stats.read_text(encoding="utf-8")) if stats.exists() else {}
    good = r_off.stdout.strip() == "fallback: FERROLEX_OFF" and r_on.stdout.strip() == "native" and s.get("native_calls", {}).get("python", 0) >= 1
    return verdict(good, f"OFF -> {r_off.stdout.strip()!r}; ON -> {r_on.stdout.strip()!r}; stats {s}", tail(r_off.stderr + r_on.stderr, 4))


manual(17, "In a Python prompt inside the venv: `import ferrolex; print(ferrolex.native_lexers())` shows the languages you expect.")


# --------------------------------------------------------------------------
# Sprints 18-19: performance
# --------------------------------------------------------------------------


def _bench(ctx: Ctx) -> tuple[dict[str, float], list[str], bool]:
    fx = _ferrolex()
    speedups, details, multicore = {}, [], False
    for alias in TARGETS:
        files = [f for f in corpus_for(ctx, alias) if f.source == "large" and f.path.stat().st_size >= 1_000_000]
        if not files:
            details.append(f"{alias}: no 1 MB+ file")
            continue
        text = files[0].text()
        tp, tf = [], []
        for _ in range(3):
            t0 = time.perf_counter()
            list(pyg_lexer(alias).get_tokens(text))
            tp.append(time.perf_counter() - t0)
            w0, c0 = time.perf_counter(), time.process_time()
            list(fx.get_lexer_by_name(alias).get_tokens(text))
            wall, cpu = time.perf_counter() - w0, time.process_time() - c0
            tf.append(wall)
            if cpu > 1.2 * wall + 0.05:
                multicore = True
        sp = statistics.median(tp) / max(statistics.median(tf), 1e-9)
        speedups[alias] = sp
        details.append(f"{alias}: {len(text) / 1e6:.1f}M chars, Pygments {statistics.median(tp):.2f}s, ferrolex {statistics.median(tf):.3f}s, {sp:.1f}x")
    return speedups, details, multicore


_BENCH_CACHE: dict[str, Any] = {}


def _bench_cached(ctx: Ctx) -> tuple[dict[str, float], list[str], bool]:
    if "r" not in _BENCH_CACHE:
        _BENCH_CACHE["r"] = _bench(ctx)
    return _BENCH_CACHE["r"]


@check(18, "S18.1", "Measurably faster, on every language", "median speedup >= 2x on 1 MB+ files; no language slower than Pygments; single core", heavy=True)
def s18_speed(ctx: Ctx) -> Outcome:
    sp, details, multicore = _bench_cached(ctx)
    med = statistics.median(sp.values()) if sp else 0
    slow = [a for a, v in sp.items() if v < 1.0]
    good = len(sp) == 20 and med >= 2.0 and not slow and not multicore
    return verdict(good, f"median {med:.1f}x over {len(sp)} languages; slower than Pygments: {', '.join(slow) or 'none'}; "
                         f"{'used more than one core' if multicore else 'single core'}", details)


@check(18, "S18.2", "Equivalence re-verified after optimising", "whole corpus + 2,000 fuzz inputs per language: 0 mismatches", heavy=True)
def s18_equiv(ctx: Ctx) -> Outcome:
    a = lang_corpus_check(ctx, ALL_LANGS)
    b = lang_fuzz_check(ctx, ALL_LANGS, 2000, seed_offset=18)
    return verdict(a.status == b.status == "PASS", f"corpus: {a.measured}; fuzz: {b.measured}", a.details[:5] + b.details[:5])


@check(18, "S18.3", "Benchmark report written", "docs/benchmarks.md names the versions and every target language")
def s18_report(ctx: Ctx) -> Outcome:
    import pygments

    p = ctx.root / "docs" / "benchmarks.md"
    text = p.read_text(encoding="utf-8") if p.exists() else ""
    missing = [a for a in TARGETS if not re.search(rf"\b{a}\b", text)]
    good = bool(text) and pygments.__version__ in text and "3.12" in text and not missing
    return verdict(good, f"{'present' if text else 'missing'}; languages missing: {', '.join(missing) or 'none'}")


@check(19, "S19.1", "The 10x target", "median speedup >= 10x on 1 MB+ files (or an ACCEPT-SPEED decision by you)", heavy=True)
def s19_target(ctx: Ctx) -> Outcome:
    sp, details, multicore = _bench_cached(ctx)
    med = statistics.median(sp.values()) if sp else 0
    accepted = ctx.decisions()["speed"]
    if med >= 10 and not multicore:
        return ok(f"median {med:.1f}x - target MET", details)
    if accepted and not multicore:
        return Outcome("PASS", f"median {med:.1f}x - target NOT met; accepted by you at {accepted[-1]}x (docs/decisions.md)", details)
    return bad(f"median {med:.1f}x - target NOT met (no ACCEPT-SPEED decision)", details)


@check(19, "S19.2", "Benchmark report is honest", "docs/benchmarks.md 'Median speedup' within 25% of this runner's measurement", heavy=True)
def s19_honest(ctx: Ctx) -> Outcome:
    sp, _, _ = _bench_cached(ctx)
    med = statistics.median(sp.values()) if sp else 0
    p = ctx.root / "docs" / "benchmarks.md"
    m = re.search(r"Median speedup[^:\n]*:\s*([\d.]+)\s*[x×]", p.read_text(encoding="utf-8") if p.exists() else "")
    claimed = float(m.group(1)) if m else None
    good = claimed is not None and med > 0 and abs(claimed - med) / med <= 0.25
    return verdict(good, f"report claims {claimed}x, measured {med:.1f}x")


@check(19, "S19.3", "Full equivalence after all optimisations", "whole corpus + HTML corpus + 10,000 fuzz inputs per language (new seed): 0 mismatches", heavy=True)
def s19_equiv(ctx: Ctx) -> Outcome:
    a = lang_corpus_check(ctx, ALL_LANGS)
    b = lang_fuzz_check(ctx, ALL_LANGS, 10000, seed_offset=19)
    c = s16_corpus(ctx)
    good = a.status == b.status == c.status == "PASS"
    return verdict(good, f"tokens: {a.measured}; fuzz: {b.measured}; HTML: {c.measured}", (a.details + b.details + c.details)[:8])


manual(19, "Read docs/benchmarks.md: the table has a row per language and the median line matches what check S19.2 measured.")


# --------------------------------------------------------------------------
# Sprint 20: integration and release build
# --------------------------------------------------------------------------


def _dir_diff(a: Path, b: Path) -> list[str]:
    skip = {".buildinfo", ".doctrees"}
    fa = {p.relative_to(a).as_posix() for p in a.rglob("*") if p.is_file() and not skip & set(p.relative_to(a).parts)}
    fb = {p.relative_to(b).as_posix() for p in b.rglob("*") if p.is_file() and not skip & set(p.relative_to(b).parts)}
    diffs = [f"only in one build: {x}" for x in sorted(fa ^ fb)]
    for rel in sorted(fa & fb):
        if (a / rel).read_bytes() != (b / rel).read_bytes():
            diffs.append(f"differs: {rel}")
    return diffs


def _doc_tool(ctx: Ctx, name: str, cmd: Callable[[Path], list[str]]) -> Outcome:
    off, on, stats = ctx.tmp / f"{name}-off", ctx.tmp / f"{name}-on", ctx.tmp / f"{name}-stats.json"
    t0 = time.perf_counter()
    r1 = run(cmd(off), ctx, env={"FERROLEX_OFF": "1"})
    t_off = time.perf_counter() - t0
    t0 = time.perf_counter()
    r2 = run(cmd(on), ctx, env={"FERROLEX_STATS": str(stats)})
    t_on = time.perf_counter() - t0
    if r1.returncode or r2.returncode:
        return bad("build failed", tail(r1.stderr + r2.stderr))
    diffs = _dir_diff(off, on)
    s = json.loads(stats.read_text(encoding="utf-8")) if stats.exists() else {}
    used = {a for a, n in s.get("native_calls", {}).items() if n > 0}
    missing = [a for a in ctx.required_native(TARGETS) if a not in used]
    good = not diffs and not missing
    return verdict(good, f"{len(diffs)} differing files; native for {len(used)} languages; plain {t_off:.1f}s vs ferrolex {t_on:.1f}s",
                   diffs[:5] + ([f"not highlighted natively: {', '.join(missing)}"] if missing else []))


@check(20, "S20.1", "Sphinx site identical with ferrolex", "build with and without ferrolex: identical files; all 20 languages highlighted natively", heavy=True)
def s20_sphinx(ctx: Ctx) -> Outcome:
    return _doc_tool(ctx, "sphinx", lambda out: [sys.executable, "-m", "sphinx", "-b", "html", "-q", "examples/sphinx", str(out)])


@check(20, "S20.2", "Markdown site identical with ferrolex", "build with and without ferrolex: identical files; all 20 languages highlighted natively", heavy=True)
def s20_markdown(ctx: Ctx) -> Outcome:
    return _doc_tool(ctx, "markdown", lambda out: [sys.executable, "examples/markdown/build.py", str(out)])


@check(20, "S20.3", "Offline wheel works in a brand-new environment", "maturin build offline; fresh venv installs it with no index; it imports, is native, and matches Pygments", heavy=True)
def s20_wheel(ctx: Ctx) -> Outcome:
    r = run([sys.executable, "-m", "maturin", "build", "--release", "--out", str(ctx.tmp / "wheels")], ctx, timeout=3600)
    if r.returncode != 0:
        r = run([sys.executable, "-m", "maturin", "build", "--release", "--compatibility", "linux", "--out", str(ctx.tmp / "wheels")], ctx, timeout=3600)
    wheels = list((ctx.tmp / "wheels").glob("*.whl"))
    if not wheels:
        return bad("no wheel built", tail(r.stderr))
    venv = ctx.tmp / "venv"
    run([sys.executable, "-m", "venv", str(venv)], ctx)
    py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    r = run([str(py), "-m", "pip", "install", "--no-index", "--find-links", str(ctx.root / "wheelhouse"), str(wheels[0])], ctx, timeout=900)
    if r.returncode != 0:
        return bad("pip install failed", tail(r.stdout + r.stderr))
    probe = (
        "import ferrolex, pygments, json, sys\nfrom pygments.formatters import HtmlFormatter\n"
        "from pygments.lexers import get_lexer_by_name as g\n"
        "out = {'file': ferrolex.__file__, 'native': ferrolex.native_lexers(), 'same': True}\n"
        "for a, code in json.loads(sys.stdin.read()):\n"
        "    out['same'] &= ferrolex.highlight(code, ferrolex.get_lexer_by_name(a), HtmlFormatter()) == pygments.highlight(code, g(a), HtmlFormatter())\n"
        "print(json.dumps(out))\n"
    )
    samples = [(a, f.text()) for a in TARGETS for f in corpus_for(ctx, a, include_large=False)[:3]]
    r = run([str(py), "-c", probe], ctx, input_text=json.dumps(samples), cwd=ctx.tmp)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return bad("probe failed", tail(r.stderr))
    good = "site-packages" in res["file"] and len(res["native"]) >= 20 and res["same"]
    return verdict(good, f"wheel {wheels[0].name}; {len(res['native'])} native lexers; {len(samples)} samples identical: {res['same']}")


@check(20, "S20.4", "Success criteria answered", "docs/success-criteria.md has a '## Results' section marking each of the 5 criteria MET or NOT MET")
def s20_results(ctx: Ctx) -> Outcome:
    p = ctx.root / "docs" / "success-criteria.md"
    text = p.read_text(encoding="utf-8") if p.exists() else ""
    sec = text.split("## Results", 1)[1] if "## Results" in text else ""
    marks = re.findall(r"^\s*-\s*(MET|NOT MET)\b", sec, re.M)
    return verdict(len(marks) >= 5, f"{len(marks)} criteria marked", [f"{marks.count('MET')} MET, {marks.count('NOT MET')} NOT MET"])


manual(20,
       "Open the two built Sphinx sites side by side (`python -m sphinx -b html examples/sphinx /tmp/site`, then open /tmp/site/index.html in Chrome): code is highlighted in all 20 languages.",
       "Read the README status section: it matches docs/coverage.md and docs/benchmarks.md, and claims nothing they do not show.")


# --------------------------------------------------------------------------
# Runner and CLI
# --------------------------------------------------------------------------

COLOR = sys.stdout.isatty() and os.name != "nt"


def paint(s: str, status: str) -> str:
    if not COLOR:
        return s
    code = {"PASS": "32", "FAIL": "31", "SKIP": "33", "INFO": "36"}.get(status, "0")
    return f"\033[{code}m{s}\033[0m"


def run_check(c: Check, ctx: Ctx) -> Outcome:
    try:
        return c.fn(ctx)
    except (CheckFailed, InterfaceError) as e:
        return bad(str(e).splitlines()[0], str(e).splitlines()[1:8])
    except Exception as e:  # a crash is a failure, never a pass
        return bad(f"check crashed: {e.__class__.__name__}: {e}", traceback.format_exc().strip().splitlines()[-6:])


def cmd_sprint(args: argparse.Namespace) -> int:
    n = args.sprint
    if n not in range(1, 21):
        print("sprint must be 1-20", file=sys.stderr)
        return 2
    ctx = Ctx(scale=args.scale)
    lines: list[str] = []

    def emit(s: str = "", status: str = "") -> None:
        print(paint(s, status) if status else s, flush=True)
        lines.append(s)

    if MOCK:
        emit("*** MOCK MODE (FERROLEX_ACCEPT_MOCK is set): results below are NOT real. ***", "FAIL")
    emit(f"ferrolex acceptance - sprint {n} - commit {git(ctx, 'rev-parse', '--short', 'HEAD').strip() or '?'} - "
         f"{time.strftime('%Y-%m-%d %H:%M')}")
    emit(f"Spec: docs/sprints/sprint-{n:02d}.md")
    dec = ctx.decisions()
    if dec["fallback"] or dec["speed"]:
        emit(f"Your decisions in docs/decisions.md: approved fallbacks: {', '.join(dec['fallback']) or 'none'}; "
             f"accepted speed: {', '.join(dec['speed']) or 'none'}")

    plan: list[tuple[str, Check | None, float]] = []
    commons = list(COMMON) + [
        Check(0, "C8", "No tests ignored for this or earlier sprints", "0 #[ignore = \"sprint K:\"] with K <= N", lambda c: c_ignored(c, n)),
        Check(0, "C9", "Original sprint tests kept", "every test from acceptance/required_tests.txt for K <= N exists and is not ignored", lambda c: c_required_tests(c, n)),
        Check(0, "C10", "Work committed", "no uncommitted changes (results are tied to a commit)", c_committed),
    ]
    for c in commons:
        plan.append(("Every sprint", c, 1.0))
    for c in CHECKS.get(n, []):
        plan.append((f"Sprint {n}", c, args.scale))
    if not args.no_regression:
        for k in range(1, n):
            for c in CHECKS.get(k, []):
                if not c.heavy:
                    plan.append((f"Re-check of sprint {k} (quick)", c, 0.1))
    if args.only:
        plan = [p for p in plan if p[1] and p[1].cid in args.only]

    counts = {"PASS": 0, "FAIL": 0, "SKIP": 0, "INFO": 0}
    failures = []
    section = None
    for sec, c, scale in plan:
        assert c is not None
        if sec != section:
            emit()
            emit(f"== {sec} ==")
            section = sec
        ctx.scale = scale
        t0 = time.perf_counter()
        out = run_check(c, ctx)
        counts[out.status] = counts.get(out.status, 0) + 1
        if out.status == "FAIL":
            failures.append(f"{c.cid} {c.title}")
        emit(f"[{out.status}] {c.cid} {c.title}  ({time.perf_counter() - t0:.0f}s)", out.status)
        emit(f"       target:   {c.target}")
        emit(f"       measured: {out.measured}")
        for d in out.details[: (12 if out.status != "PASS" else 4)]:
            emit(f"         {d}")

    emit()
    if MANUAL.get(n):
        emit("== Checks you do yourself ==")
        for i, m in enumerate(MANUAL[n], 1):
            emit(f"[MANUAL] M{n}.{i} {m}")
        emit()
    emit(f"Summary: {counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped, {counts['INFO']} informational.")
    if counts["FAIL"]:
        emit(f"SPRINT {n}: NOT ACCEPTED. Failing: {'; '.join(failures)}", "FAIL")
    else:
        emit(f"SPRINT {n}: AUTOMATED CHECKS ACCEPTED." + (" Now do the MANUAL checks above." if MANUAL.get(n) else ""), "PASS")
    if MOCK:
        emit("*** MOCK MODE: not a real result. ***", "FAIL")

    rep = ctx.root / "harness" / "results" / "accept"
    rep.mkdir(parents=True, exist_ok=True)
    name = f"sprint-{n:02d}-{git(ctx, 'rev-parse', '--short', 'HEAD').strip() or 'nogit'}.txt"
    (rep / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"(report saved to harness/results/accept/{name})")
    shutil.rmtree(ctx.tmp, ignore_errors=True)
    return 1 if counts["FAIL"] else 0


def parse_flags(s: str) -> int:
    if not s:
        return 0
    if s.isdigit():
        return int(s)
    table = {"I": re.I, "M": re.M, "S": re.S, "X": re.X, "A": re.A, "U": re.U}
    return sum(table[f.strip().upper()] for f in re.split(r"[,|+ ]+", s) if f.strip())


def cmd_try_regex(args: argparse.Namespace) -> int:
    ctx = Ctx()
    flags = parse_flags(args.flags)
    case = {"op": "match", "pattern": args.pattern, "flags": flags, "text": args.text, "pos": args.pos}
    exp = py_match(args.pattern, flags, args.text, args.pos)
    try:
        got = ctx.rx().batch([case])[0]
    except InterfaceError as e:
        print(f"ferrolex regex engine not available yet: {e}")
        return 1

    def fmt(res: dict) -> str:
        if res.get("unsupported"):
            return f"refused (unsupported: {res['unsupported']})"
        if res.get("error"):
            return f"error: {res['error']}"
        if res.get("span") is None:
            return "no match"
        s, e = res["span"]
        g = ", ".join("-" if x is None else repr(args.text[x[0]:x[1]]) for x in res.get("groups", []))
        return f"match {repr(args.text[s:e])} at {s}-{e}" + (f"; groups: {g}" if g else "")

    print(f"pattern {args.pattern!r}  text {args.text!r}  pos {args.pos}  flags {flags}")
    print(f"  Python re : {fmt(exp)}")
    print(f"  ferrolex  : {fmt(got)}")
    same = not got.get("unsupported") and got.get("error") == exp["error"] and (
        exp["error"] or (got.get("span") == exp["span"] and got.get("groups") == exp["groups"]))
    print("SAME" if same else ("REFUSED (falls back to Python; acceptable only if the sprint allows it)" if got.get("unsupported") else "DIFFERENT"))
    return 0 if same else 1


def cmd_try_lex(args: argparse.Namespace) -> int:
    ctx = Ctx()
    text = Path(args.file).read_bytes().decode("utf-8")
    exp = pyg_tokens_raw(args.alias, text)
    try:
        res = ctx.engine().batch([{"op": "tokens", "lexer": args.alias, "text": text}])[0]
    except InterfaceError as e:
        print(f"ferrolex engine not available yet: {e}")
        return 1
    if res.get("status") != "native":
        print(f"ferrolex refused this lexer (fallback: {res.get('reason')}). Output would come from Pygments.")
        print("FALLBACK")
        return 1
    got = res.get("tokens") or []
    if got == exp:
        print(f"{len(exp)} tokens, all identical.")
        print("SAME")
        return 0
    i = first_diff(exp, got)
    print(f"First difference at token {i}:")
    for j in range(max(0, i - 3), min(max(len(exp), len(got)), i + 4)):
        e = show(exp[j]) if j < len(exp) else "-"
        g = show(got[j]) if j < len(got) else "-"
        print(f"  {'>>' if j == i else '  '} {j:6d}  Pygments {e:50s}  ferrolex {g}")
    print("DIFFERENT")
    return 1


def cmd_list(_: argparse.Namespace) -> int:
    print("Every sprint:")
    for c in COMMON:
        print(f"  {c.cid:6s} {c.title} -- {c.target}")
    print("  C8     No tests ignored for this or earlier sprints\n  C9     Original sprint tests kept\n  C10    Work committed")
    for n in range(1, 21):
        print(f"Sprint {n}:")
        for c in CHECKS.get(n, []):
            print(f"  {c.cid:6s} {c.title} -- {c.target}")
        for i, m in enumerate(MANUAL.get(n, []), 1):
            print(f"  M{n}.{i}  (manual) {m}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="accept.py", description="ferrolex acceptance runner (protected; see docs/workflow.md)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sprint", help="run the acceptance checks for a sprint")
    s.add_argument("sprint", type=int)
    s.add_argument("--only", nargs="+", metavar="ID", help="run only these check ids (e.g. S6.1 C6)")
    s.add_argument("--no-regression", action="store_true", help="skip the quick re-checks of earlier sprints")
    s.add_argument("--scale", type=float, default=1.0, help=argparse.SUPPRESS)
    s.set_defaults(fn=cmd_sprint)
    t = sub.add_parser("try-regex", help="compare one regex match: Python vs ferrolex")
    t.add_argument("pattern")
    t.add_argument("text")
    t.add_argument("pos", type=int, nargs="?", default=0)
    t.add_argument("flags", nargs="?", default="", help="e.g. I,M or 10")
    t.set_defaults(fn=cmd_try_regex)
    t = sub.add_parser("try-lex", help="compare one file's tokens: Pygments vs ferrolex")
    t.add_argument("alias")
    t.add_argument("file")
    t.set_defaults(fn=cmd_try_lex)
    sub.add_parser("list", help="list every check").set_defaults(fn=cmd_list)
    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
