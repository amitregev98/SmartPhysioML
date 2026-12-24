"""Policy test: type-checker suppressions must be narrow, tagged and justified (QA-002, D-062).

The rules, checked on COMMENT tokens only (so string literals and docstrings are never matched):

1. No blanket ``type: ignore`` comment of any form anywhere in the checked trees.
2. No Pyright ignore comment in production trees (``backend``, ``experiments``, ``scripts``, ``.claude``).
3. In tests, every Pyright ignore comment lists at least one rule in brackets.
4. Every such comment is followed by ``# <tag>: <non-empty reason>`` with a tag from ``ALLOWED_TAGS``.
5. A Pyright ignore comment sits on a code line, and no file-level ``pyright:`` directive other
   than an ignore comment is used (for example a mode switch).

Remaining suppressions are inventoried in ``docs/QA_002_SUPPRESSION_INVENTORY.md``.
"""

from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHECKED_TREES = ("backend", "experiments", "scripts", "tests", ".claude/hooks")
PRODUCTION_TREES = ("backend", "experiments", "scripts", ".claude")
ALLOWED_TAGS = ("invalid-input", "test-double", "numpy-stub", "analyzer-limit")

_TYPE_IGNORE = re.compile(r"type\s*:\s*ignore")
_PYRIGHT_IGNORE = re.compile(r"pyright\s*:\s*ignore")
_PYRIGHT_DIRECTIVE = re.compile(r"^#\s*pyright\s*:")
_WELL_FORMED = re.compile(
    r"^#\s*pyright:\s*ignore\[\s*[A-Za-z]\w*(?:\s*,\s*[A-Za-z]\w*)*\s*\]"
    r"\s*#\s*(?P<tag>[a-z-]+):\s*(?P<reason>\S.*)$"
)


def check_source(source: str, *, production: bool) -> list[str]:
    """Return the policy violations found in the comments of one source text.

    Args:
        source: Python source code.
        production: True for files under a production tree, where no Pyright ignore is allowed.

    Returns:
        One human readable message per violation, prefixed with the line number.
    """
    problems: list[str] = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.COMMENT:
            continue
        text = token.string
        line_no = token.start[0]
        if _TYPE_IGNORE.search(text):
            problems.append(f"line {line_no}: blanket type-ignore comment")
            continue
        is_ignore = bool(_PYRIGHT_IGNORE.search(text))
        if not is_ignore:
            if _PYRIGHT_DIRECTIVE.match(text):
                problems.append(f"line {line_no}: file-level pyright directive")
            continue
        if production:
            problems.append(f"line {line_no}: pyright ignore in a production file")
            continue
        if token.line.strip().startswith("#"):
            problems.append(f"line {line_no}: pyright ignore must be on a code line")
            continue
        match = _WELL_FORMED.match(text)
        if match is None:
            problems.append(
                f"line {line_no}: pyright ignore needs a rule list and a '# <tag>: <reason>' suffix"
            )
        elif match.group("tag") not in ALLOWED_TAGS:
            problems.append(f"line {line_no}: unknown tag {match.group('tag')!r}")
    return problems


def _python_files() -> list[Path]:
    files: list[Path] = []
    for tree in CHECKED_TREES:
        base = ROOT / tree
        if base.is_dir():
            files.extend(p for p in base.rglob("*.py") if "__pycache__" not in p.parts)
    return sorted(files)


def _is_production(path: Path) -> bool:
    relative = path.relative_to(ROOT).as_posix()
    return any(relative == tree or relative.startswith(tree + "/") for tree in PRODUCTION_TREES)


def test_whole_tree_follows_suppression_policy() -> None:
    files = _python_files()
    assert len(files) > 50
    violations: list[str] = []
    for path in files:
        source = path.read_text(encoding="utf-8-sig")
        for problem in check_source(source, production=_is_production(path)):
            violations.append(f"{path.relative_to(ROOT).as_posix()}: {problem}")
    assert violations == []


def test_checker_accepts_compliant_sources() -> None:
    tagged = (
        "def f(x):\n"
        "    g(x)  # pyright: ignore[reportArgumentType]  # invalid-input: a str is not an int\n"
        "    h(x)  # pyright: ignore[reportArgumentType, reportCallIssue]  # test-double: fake\n"
    )
    assert check_source(tagged, production=False) == []
    in_strings = 's = "# type: ignore"\nt = """# pyright: ignore"""\n# ordinary comment\n'
    assert check_source(in_strings, production=True) == []


@pytest.mark.parametrize(
    ("source", "production", "fragment"),
    [
        ("x = 1  # type: ignore\n", False, "blanket"),
        ("x = 1  # type: ignore[arg-type]\n", False, "blanket"),
        ("x = 1  #type:ignore\n", True, "blanket"),
        ("x = f()  # pyright: ignore[reportArgumentType]  # invalid-input: why\n", True, "production"),
        ("x = f()  # pyright: ignore\n", False, "rule list"),
        ("x = f()  # pyright: ignore[]  # invalid-input: why\n", False, "rule list"),
        ("x = f()  # pyright: ignore[reportArgumentType]\n", False, "rule list"),
        ("x = f()  # pyright: ignore[reportArgumentType]  # invalid-input:\n", False, "rule list"),
        ("x = f()  # pyright: ignore[reportArgumentType]  # because: why\n", False, "unknown tag"),
        ("# pyright: ignore[reportArgumentType]  # invalid-input: why\nx = 1\n", False, "code line"),
        ("# pyright: basic\nx = 1\n", False, "file-level"),
        ("# pyright: strict\nx = 1\n", True, "file-level"),
    ],
)
def test_checker_rejects_violations(source: str, production: bool, fragment: str) -> None:
    problems = check_source(source, production=production)
    assert len(problems) == 1
    assert fragment in problems[0]
