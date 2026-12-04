"""Independent review tests for the multi-agent infrastructure (DEV-001B).

Written by the Reviewer, independently of ``tests/test_workflow_infrastructure.py``.
The expected ownership is derived from the documentation (``workflow/WORKFLOW.md``
section 1, ``CLAUDE.md`` section 10 and each agent's "What you own" section), not
from the hook's regular expressions and not from the developer's matrix. A small
glob-style oracle is built from the backticked tokens of those tables and then
compared with the hook on seeded, randomly generated paths (PLAN.md section 8):

- agreement: hook decision == documented ownership, for every role;
- disjointness: at most one role may write any path;
- normalisation invariance: ``./``, ``x/../``, case flips, doubled or mixed
  separators do not change the decision;
- containment: paths outside the project root are blocked for every role;
- fail-closed (DR-1 = A): ``main`` only ever returns 0 or 2, and returns 0 only
  for a target the documentation assigns to the role.

Rules: standard library and pytest only; fixed seeds; ``CLAUDE_PROJECT_DIR`` is
set or removed explicitly in every hook test; nothing under ``references/`` is
read; files are created only under ``tmp_path``.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import random
import re
import shlex
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK_FILE = REPO_ROOT / ".claude" / "hooks" / "enforce_file_ownership.py"
AGENT_DIR = REPO_ROOT / ".claude" / "agents"
WORKFLOW_DOC = REPO_ROOT / "workflow" / "WORKFLOW.md"
CLAUDE_DOC = REPO_ROOT / "CLAUDE.md"

AGENT_ROLES = ("planner", "developer", "reviewer")
TIMEOUT_S = 30
SEED = 20261204
OUTSIDE_REASON = "outside the project directory"
IS_WINDOWS = sys.platform == "win32"
win_only = pytest.mark.skipif(not IS_WINDOWS, reason="Windows-specific check (DR-2)")

Rule = tuple[str, tuple[str, ...]]  # (include token, exclusion tokens)


# --------------------------------------------------------------------------- #
# Fixtures and helpers
# --------------------------------------------------------------------------- #
def _load_hook() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_review_dev001b_hook", HOOK_FILE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def hook() -> ModuleType:
    """A private in-process copy of the hook (never registered in sys.modules)."""
    return _load_hook()


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project root with Hebrew characters and spaces; CLAUDE_PROJECT_DIR points to it."""
    project = tmp_path / "תיקייה עם רווח" / "proj root"
    project.mkdir(parents=True)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project))
    return project


def write_payload(target: Any) -> dict[str, Any]:
    return {"tool_name": "Write", "tool_input": {"file_path": target, "content": "x"}}


def granted(hook: ModuleType, target: str) -> set[str]:
    """Roles the hook allows to write ``target``."""
    return {r for r in AGENT_ROLES if hook.decide(r, write_payload(target))[0]}


def call_main(
    hook: ModuleType, monkeypatch: pytest.MonkeyPatch, argv: list[str], data: bytes
) -> tuple[int, str]:
    """Run ``hook.main`` in-process on raw stdin bytes; return (exit code, stderr)."""
    err = io.BytesIO()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding="utf-8"))
    err_stream = io.TextIOWrapper(err, encoding="utf-8")
    monkeypatch.setattr(sys, "stderr", err_stream)
    code = hook.main(argv)
    err_stream.flush()
    return code, err.getvalue().decode("utf-8")


def run_hook_process(
    argv: list[str], data: bytes, project_dir: Path, cwd: Path
) -> subprocess.CompletedProcess[bytes]:
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    env["CLAUDE_PROJECT_DIR"] = str(project_dir)
    return subprocess.run(
        argv,
        input=data,
        capture_output=True,
        timeout=TIMEOUT_S,
        check=False,
        env=env,
        cwd=str(cwd),
    )


# --------------------------------------------------------------------------- #
# Documentation-derived ownership oracle (independent of the hook's regexes)
# --------------------------------------------------------------------------- #
def _doc_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _table_cells(text: str, role: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells[0].replace("`", "").strip().lower() == role:
                rows.append(cells)
    return rows


def _is_pathlike(token: str) -> bool:
    return " " not in token and ("/" in token or "." in token)


def parse_rules(text: str) -> list[Rule]:
    """Turn ``a/**, b/** except c/**, README.md`` into (include, exclusions) rules.

    ``<TASK-ID>`` is treated like ``<ID>``. Items that are not path-like (for example
    ``sed -i``) are ignored. A phrase such as "approval status in `docs/X.md`" is
    not ownership of the whole file and is skipped.
    """
    rules: list[Rule] = []
    for item in text.replace("\n", " ").split(","):
        if "approval status" in item:
            continue
        excluded: set[str] = set()
        for inc, exc in re.findall(r"`([^`]+)`\s*\(?\s*(?:except|not)\s+`([^`]+)`", item):
            rules.append((inc.replace("<TASK-ID>", "<ID>"), (exc.replace("<TASK-ID>", "<ID>"),)))
            excluded |= {inc, exc}
        for token in re.findall(r"`([^`]+)`", item):
            if _is_pathlike(token) and token not in excluded:
                rules.append((token.replace("<TASK-ID>", "<ID>"), ()))
    return rules


def doc_rules(doc: Path, role: str) -> list[Rule]:
    rows = _table_cells(_doc_text(doc), role)
    assert len(rows) == 1, f"{doc.name}: expected exactly one row for {role}"
    return parse_rules(rows[0][-1])


def agent_section_rules(role: str) -> list[Rule]:
    text = _doc_text(AGENT_DIR / f"{role}.md")
    match = re.search(r"^## What you own\n(.*?)^## ", text, flags=re.M | re.S)
    assert match, f"{role}.md: no 'What you own' section"
    return parse_rules(match.group(1))


def _same(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()


def token_matches(token: str, segments: list[str]) -> bool:
    """Glob semantics used by the docs: ``dir/**`` or ``dir/`` = anything below dir."""
    if token.endswith("/**") or token.endswith("/"):
        base = token[:-3] if token.endswith("/**") else token[:-1]
        base_segments = base.split("/")
        return len(segments) > len(base_segments) and all(
            _same(b, s) for b, s in zip(base_segments, segments)
        )
    parts = token.split("/")
    return len(parts) == len(segments) and all(
        (p == "<ID>" and bool(s)) or _same(p, s) for p, s in zip(parts, segments)
    )


def documented_owner_allows(rules: list[Rule], rel: str) -> bool:
    segments = rel.split("/")
    return any(
        token_matches(inc, segments) and not any(token_matches(e, segments) for e in exc)
        for inc, exc in rules
    )


# --------------------------------------------------------------------------- #
# Seeded path generator (canonical project-relative paths, "/" separated)
# --------------------------------------------------------------------------- #
TOP = [
    "backend", "tests", "Tests", "TESTS", "experiments", "scripts", "docs", "workflow",
    "references", ".claude", "results", ".venv", ".git", "sub", "README.md", "readme.md",
    "requirements.txt", "requirements-dev.txt", "pyproject.toml", "CLAUDE.md", ".gitignore",
]
DEEP = [
    "review", "Review", "REVIEW", "reviewer", "reviews", "review.py", "review_old", "tasks",
    "templates", "extracted", "agents", "hooks", "DEV-001B", "RES-002", "dev-002", "rl", "core",
    "sub", "x.py", "PLAN.md", "plan.md", "IMPLEMENTATION.md", "REVIEW.md", "Review.md",
    "TASK.md", "README.md", "conftest.py", "__init__.py", "settings.json", "מודול.py",
]
TASK_IDS = ["DEV-001B", "RES-002", "dev-002", "X1", "T"]
TASK_FILES = ["PLAN.md", "IMPLEMENTATION.md", "REVIEW.md", "TASK.md", "plan.md",
              "review.md", "Implementation.MD", "PLAN.md.bak", "REVIEW.txt", "notes.md"]


def generate_paths(seed: int, count: int) -> list[str]:
    rng = random.Random(seed)
    paths: list[str] = []
    for _ in range(count):
        branch = rng.random()
        if branch < 0.3:
            segs = ["workflow", "tasks", rng.choice(TASK_IDS), rng.choice(TASK_FILES)]
            if rng.random() < 0.2:
                segs.insert(3, "sub")
            if rng.random() < 0.1:
                segs = ["workflow", "tasks", rng.choice(TASK_FILES)]
        elif branch < 0.55:
            segs = [rng.choice(["tests", "Tests", "TESTS"]), rng.choice(DEEP)]
            segs += [rng.choice(DEEP) for _ in range(rng.randint(0, 2))]
        else:
            segs = [rng.choice(TOP)] + [rng.choice(DEEP) for _ in range(rng.randint(0, 3))]
        paths.append("/".join(segs))
    return paths


GENERATED = generate_paths(SEED, 600)


@pytest.fixture(scope="module")
def workflow_rules() -> dict[str, list[Rule]]:
    return {r: doc_rules(WORKFLOW_DOC, r) for r in AGENT_ROLES}


# --------------------------------------------------------------------------- #
# 1. Agent definitions: hook command and role argument
# --------------------------------------------------------------------------- #
def _frontmatter_lines(role: str) -> list[str]:
    lines = _doc_text(AGENT_DIR / f"{role}.md").splitlines()
    assert lines[0] == "---"
    end = lines.index("---", 1)
    return lines[1:end]


def hook_command_tokens(role: str) -> list[str]:
    lines = _frontmatter_lines(role)
    commands = [ln.split("command:", 1)[1].strip() for ln in lines if ln.strip().startswith("command:")]
    assert len(commands) == 1, f"{role}: expected exactly one hook command"
    raw = commands[0]
    assert raw.startswith("'") and raw.endswith("'"), "command must be a single-quoted YAML scalar"
    return shlex.split(raw[1:-1], posix=True)


@pytest.mark.parametrize("role", AGENT_ROLES)
def test_review_hook_command_tokenises_to_interpreter_script_role(role: str) -> None:
    """The shell sees exactly: <venv python> -I <hook script> <own role>."""
    assert hook_command_tokens(role) == [
        "$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe",
        "-I",
        "$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py",
        role,
    ]


def test_review_hook_commands_differ_only_in_role() -> None:
    stripped = {tuple(hook_command_tokens(r)[:-1]) for r in AGENT_ROLES}
    assert len(stripped) == 1
    assert [hook_command_tokens(r)[-1] for r in AGENT_ROLES] == list(AGENT_ROLES)


@pytest.mark.parametrize("role", AGENT_ROLES)
def test_review_hook_is_registered_under_pretooluse_for_write_tools(role: str) -> None:
    lines = [ln.strip() for ln in _frontmatter_lines(role)]
    order = [
        next(i for i, ln in enumerate(lines) if ln == "hooks:"),
        next(i for i, ln in enumerate(lines) if ln == "PreToolUse:"),
        next(i for i, ln in enumerate(lines) if ln.startswith("- matcher:")),
        next(i for i, ln in enumerate(lines) if ln == "- type: command"),
        next(i for i, ln in enumerate(lines) if ln.startswith("command:")),
    ]
    assert order == sorted(order)
    matcher = lines[order[2]].split(":", 1)[1].strip().strip('"')
    assert set(matcher.split("|")) >= {"Write", "Edit", "NotebookEdit"}
    assert not any(ln.startswith("permissionMode") for ln in lines)


@win_only
@pytest.mark.parametrize(
    ("role", "rel", "expected"),
    [
        ("planner", "workflow/tasks/DEV-001B/PLAN.md", 0),
        ("planner", "CLAUDE.md", 2),
        ("developer", "workflow/tasks/DEV-001B/IMPLEMENTATION.md", 0),
        ("developer", "tests/review/test_review_sentinel.py", 2),
        ("reviewer", "workflow/tasks/DEV-001B/REVIEW.md", 0),
        ("reviewer", "backend/_probe.py", 2),
        ("reviewer", ".claude/hooks/enforce_file_ownership.py", 2),
    ],
)
def test_review_literal_frontmatter_command_decides_on_real_root(
    tmp_path: Path, role: str, rel: str, expected: int
) -> None:
    """Execute the frontmatter argv itself (with $CLAUDE_PROJECT_DIR substituted).

    Covers developer deviation 5 partly: the tokens are the real ones, only the
    shell's variable expansion is emulated. The hook only decides; nothing is written.
    """
    argv = [t.replace("$CLAUDE_PROJECT_DIR", str(REPO_ROOT)) for t in hook_command_tokens(role)]
    data = json.dumps(write_payload(str(REPO_ROOT / rel)), ensure_ascii=False).encode("utf-8")
    result = run_hook_process(argv, data, REPO_ROOT, tmp_path)
    assert result.returncode == expected, result.stderr.decode("utf-8", "replace")
    if expected == 2:
        assert result.stderr.decode("utf-8").startswith("BLOCKED by file-ownership policy:")


# --------------------------------------------------------------------------- #
# 2. Documentation consistency, compared semantically
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("role", AGENT_ROLES)
def test_review_claude_md_and_workflow_md_define_same_ownership(
    role: str, workflow_rules: dict[str, list[Rule]]
) -> None:
    """Semantic equality of the two tables (does not rely on token normalisation)."""
    claude = doc_rules(CLAUDE_DOC, role)
    for rel in GENERATED + ["tests/review", "tests/review/x.py", "tests/review.py"]:
        assert documented_owner_allows(claude, rel) == documented_owner_allows(
            workflow_rules[role], rel
        ), rel


@pytest.mark.parametrize("role", AGENT_ROLES)
def test_review_agent_what_you_own_matches_workflow(
    role: str, workflow_rules: dict[str, list[Rule]]
) -> None:
    assert sorted(agent_section_rules(role)) == sorted(workflow_rules[role])


def test_review_orchestrator_rows_identical_and_unwritable(hook: ModuleType, root: Path) -> None:
    workflow_tokens = re.findall(r"`([^`]+)`", _table_cells(_doc_text(WORKFLOW_DOC), "orchestrator")[0][-1])
    claude_tokens = re.findall(r"`([^`]+)`", _table_cells(_doc_text(CLAUDE_DOC), "orchestrator")[0][-1])
    assert sorted(workflow_tokens) == sorted(claude_tokens)  # DR-3: exact, no normalisation
    for token in parse_rules(_table_cells(_doc_text(WORKFLOW_DOC), "orchestrator")[0][-1]):
        include = token[0]
        samples = (
            [include.replace("**", s) for s in ("x.py", "sub/y.md", "settings.json")]
            if include.endswith("/**")
            else [include.replace("<ID>", tid) for tid in TASK_IDS]
        )
        for rel in samples:
            assert granted(hook, str(root / rel)) == set(), rel


# --------------------------------------------------------------------------- #
# 3. Hook vs documentation on generated paths; disjointness
# --------------------------------------------------------------------------- #
def test_review_hook_agrees_with_documented_ownership(
    hook: ModuleType, root: Path, workflow_rules: dict[str, list[Rule]]
) -> None:
    mismatches = []
    for rel in GENERATED:
        expected = {r for r in AGENT_ROLES if documented_owner_allows(workflow_rules[r], rel)}
        actual = granted(hook, str(root / rel))
        if expected != actual:
            mismatches.append((rel, expected, actual))
    assert not mismatches, mismatches[:10]
    owned = sum(1 for rel in GENERATED if granted(hook, str(root / rel)))
    assert owned > 100  # the generator really exercises allowed paths


def test_review_no_path_has_two_owners(hook: ModuleType, root: Path) -> None:
    for rel in GENERATED:
        assert len(granted(hook, str(root / rel))) <= 1, rel


@pytest.mark.parametrize(
    ("rel", "owner"),
    [
        ("tests/review.py", "developer"),
        ("tests/reviewer/x.py", "developer"),
        ("tests/reviews/x.py", "developer"),
        ("tests/review_old/x.py", "developer"),
        ("tests/review-x.py", "developer"),
        ("tests/xreview/x.py", "developer"),
        ("tests/sub/review/x.py", "developer"),
        ("backend/tests/review/x.py", "developer"),
        ("tests/review", "developer"),  # the bare name is not inside tests/review/
        ("tests/review/x.py", "reviewer"),
        ("tests/review/__init__.py", "reviewer"),
        ("tests/REVIEW/x.py", "reviewer"),
        ("Tests/Review/sub/deep/x.py", "reviewer"),
        ("tests", None),
        ("tests/review/בדיקה.py", "reviewer"),
        ("backend/מודול.py", "developer"),
    ],
)
def test_review_tests_review_boundary(
    hook: ModuleType, root: Path, workflow_rules: dict[str, list[Rule]], rel: str, owner: str | None
) -> None:
    documented = {r for r in AGENT_ROLES if documented_owner_allows(workflow_rules[r], rel)}
    assert documented == ({owner} if owner else set())
    assert granted(hook, str(root / rel)) == documented


@pytest.mark.parametrize("task_id", ["DEV-001B", "RES-002", "dev-002"])
@pytest.mark.parametrize(
    ("name", "owner"),
    [
        ("PLAN.md", "planner"),
        ("plan.md", "planner"),
        ("IMPLEMENTATION.md", "developer"),
        ("Implementation.MD", "developer"),
        ("REVIEW.md", "reviewer"),
        ("review.md", "reviewer"),
        ("TASK.md", None),
        ("PLAN.md.bak", None),
        ("REVIEW.txt", None),
        ("sub/PLAN.md", None),
        ("sub/REVIEW.md", None),
    ],
)
def test_review_task_report_boundaries(
    hook: ModuleType, root: Path, task_id: str, name: str, owner: str | None
) -> None:
    rel = f"workflow/tasks/{task_id}/{name}"
    assert granted(hook, str(root / rel)) == ({owner} if owner else set())


@pytest.mark.parametrize(
    "rel",
    ["workflow/tasks/PLAN.md", "workflow/PLAN.md", "workflow/tasks/.hidden/PLAN.md",
     "workflow/tasks/-x/REVIEW.md", "workflow/tasks/a b/IMPLEMENTATION.md"],
)
def test_review_odd_task_dirs_are_not_more_permissive_than_docs(
    hook: ModuleType, root: Path, rel: str
) -> None:
    """Documented ``<ID>`` is a task ID; odd names may be refused, never widened."""
    result = granted(hook, str(root / rel))
    name = rel.rsplit("/", 1)[-1]
    expected_owner = {"PLAN.md": "planner", "IMPLEMENTATION.md": "developer", "REVIEW.md": "reviewer"}[name]
    assert result <= {expected_owner}
    if rel.count("/") != 3:
        assert result == set()


# --------------------------------------------------------------------------- #
# 4. Normalisation invariance and containment (seeded)
# --------------------------------------------------------------------------- #
def _variant(rng: random.Random, rel: str, root: Path) -> str:
    segs = rel.split("/")
    for _ in range(rng.randint(1, 3)):
        op = rng.randrange(3)
        idx = rng.randrange(len(segs))  # strictly before the last segment's end
        if op == 0:
            segs.insert(idx, ".")
        elif op == 1:
            segs[idx:idx] = ["zz", ".."]
        else:
            j = rng.randrange(len(segs))
            if segs[j] not in (".", ".."):
                segs[j] = "".join(c.upper() if rng.random() < 0.5 else c.lower() for c in segs[j])
    seps = ["/", "//"] + (["\\", "\\\\"] if IS_WINDOWS else [])
    joined = segs[0]
    for seg in segs[1:]:
        joined += rng.choice(seps) + seg
    if rng.random() < 0.5:
        return joined  # relative: must resolve against the project root
    return str(root) + rng.choice(["/", os.sep]) + joined


def test_review_normalisation_invariance(hook: ModuleType, root: Path, tmp_path: Path,
                                         monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # the cwd is not the root: relative paths must still resolve to it
    rng = random.Random(SEED + 1)
    for rel in GENERATED[:300]:
        canonical = granted(hook, str(root / rel))
        for _ in range(2):
            variant = _variant(rng, rel, root)
            assert granted(hook, variant) == canonical, (rel, variant)


def test_review_outside_root_is_blocked_for_every_role(
    hook: ModuleType, root: Path, tmp_path: Path
) -> None:
    rng = random.Random(SEED + 2)
    for rel in GENERATED[:200]:
        targets = [
            str(root.parent / rel),
            str(root.parent / (root.name + rng.choice(["_evil", " 2", "x", ".bak"])) / rel),
            str(root) + rng.choice(["_evil", "2", " copy"]) + "/" + rel,
            "../" * rng.randint(1, 3) + rel,
            "backend/../../" + rel,
            str(tmp_path / "other" / rel),
        ]
        for target in targets:
            for role in AGENT_ROLES:
                allowed, reason = hook.decide(role, write_payload(target))
                assert not allowed, (role, target)
                assert OUTSIDE_REASON in reason


def test_review_env_root_takes_precedence_over_payload_cwd(
    hook: ModuleType, root: Path, tmp_path: Path
) -> None:
    other = tmp_path / "other root"
    other.mkdir()
    payload = {"cwd": str(other), "tool_input": {"file_path": "backend/x.py"}}
    assert hook.decide("developer", payload) == (True, "backend/x.py")
    payload = {"cwd": str(other), "tool_input": {"file_path": str(other / "backend" / "x.py")}}
    allowed, reason = hook.decide("developer", payload)
    assert not allowed and OUTSIDE_REASON in reason


def test_review_cwd_is_used_when_env_is_absent(
    hook: ModuleType, root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR")
    monkeypatch.chdir(tmp_path)
    payload = {"cwd": str(root), "tool_input": {"file_path": str(root / "tests" / "review" / "x.py")}}
    assert hook.decide("reviewer", payload)[0]
    assert not hook.decide("developer", payload)[0]


@win_only
def test_review_root_in_other_case_is_inside(hook: ModuleType, root: Path) -> None:
    assert granted(hook, str(root).upper() + "\\backend\\x.py") == {"developer"}
    assert granted(hook, str(root).lower() + "/tests/review/x.py") == {"reviewer"}


@win_only
@pytest.mark.parametrize(
    ("alias", "canonical"),
    [
        ("tests/review./x.py", "tests/review/x.py"),
        ("tests/review::$INDEX_ALLOCATION/x.py", "tests/review/x.py"),
        ("tests/review/x.py.", "tests/review/x.py"),
        ("tests/review/x.py::$DATA", "tests/review/x.py"),
        ("workflow/tasks/DEV-001B/REVIEW.md.", "workflow/tasks/DEV-001B/REVIEW.md"),
        ("workflow/tasks/DEV-001B/REVIEW.md::$DATA", "workflow/tasks/DEV-001B/REVIEW.md"),
        ("workflow/tasks/DEV-001B/PLAN.md ", "workflow/tasks/DEV-001B/PLAN.md"),
        (".claude/hooks/enforce_file_ownership.py.", ".claude/hooks/enforce_file_ownership.py"),
        ("CLAUDE.md::$DATA", "CLAUDE.md"),
    ],
)
def test_review_ntfs_aliases_never_widen_ownership(
    hook: ModuleType, root: Path, alias: str, canonical: str
) -> None:
    """Windows aliases of an existing directory/file must not grant a role that the
    canonical path does not grant (for example, the developer writing into tests/review/)."""
    for rel in ("tests/review", "workflow/tasks/DEV-001B", ".claude/hooks"):
        (root / rel).mkdir(parents=True, exist_ok=True)
    allowed = granted(hook, str(root / alias))
    assert allowed <= granted(hook, str(root / canonical)), (alias, canonical, allowed)


# --------------------------------------------------------------------------- #
# 5. Fail-closed (DR-1 = A)
# --------------------------------------------------------------------------- #
def _rand_json(rng: random.Random, depth: int, leaf: Callable[[], Any]) -> Any:
    kinds = ["leaf", "int", "bool", "none", "float"] + (["list", "dict"] * 2 if depth > 0 else [])
    kind = rng.choice(kinds)
    if kind == "leaf":
        return leaf()
    if kind == "int":
        return rng.randint(-5, 5)
    if kind == "bool":
        return rng.random() < 0.5
    if kind == "none":
        return None
    if kind == "float":
        return rng.random()
    if kind == "list":
        return [_rand_json(rng, depth - 1, leaf) for _ in range(rng.randint(0, 3))]
    keys = ["tool_input", "file_path", "notebook_path", "path", "cwd", "content"]
    return {rng.choice(keys): _rand_json(rng, depth - 1, leaf) for _ in range(rng.randint(0, 3))}


def test_review_main_fuzz_only_exits_0_or_2(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch, workflow_rules: dict[str, list[Rule]]
) -> None:
    rng = random.Random(SEED + 3)

    def leaf() -> Any:
        rel = rng.choice(GENERATED)
        return rng.choice([
            str(root / rel), rel, "", "   ", "a\x00b", str(root / rel) + "\x00",
            "../" + rel, str(root) + "_evil/" + rel, 7, None,
        ])

    exits = {0: 0, 2: 0}
    for _ in range(400):
        shape = rng.randrange(4)
        if shape == 0:
            payload: Any = _rand_json(rng, 3, leaf)
        elif shape == 1:
            payload = {"tool_input": _rand_json(rng, 2, leaf)}
        else:
            key = rng.choice(["file_path", "notebook_path", "path", "content"])
            payload = {"tool_input": {key: leaf()}}
        data = json.dumps(payload, ensure_ascii=rng.random() < 0.5).encode("utf-8")
        if rng.random() < 0.1:
            data = data[: rng.randrange(len(data) + 1)]
        role = rng.choice(list(AGENT_ROLES) + ["Developer", "orchestrator", ""])
        argv = ["hook", role] if role else ["hook"]
        code, stderr = call_main(hook, monkeypatch, argv, data)
        assert code in (0, 2), (payload, code)
        exits[code] += 1
        if code == 2:
            assert stderr.strip(), payload
            continue
        # Allowed: there must be a string target inside the root that the docs give to the role.
        assert stderr == ""
        tool_input = payload["tool_input"]
        rels = []
        for key in ("file_path", "notebook_path", "path"):
            value = tool_input.get(key)
            if isinstance(value, str) and value.strip() and "\x00" not in value:
                rel = os.path.relpath(os.path.normpath(os.path.join(root, value)), root)
                rels.append(rel.replace(os.sep, "/"))
        assert any(
            not r.startswith("..") and documented_owner_allows(workflow_rules[role.lower()], r)
            for r in rels
        ), payload
    assert exits[0] > 0 and exits[2] > 0


@pytest.mark.parametrize(
    "data",
    [
        b"\xef\xbb\xbf" + b'{"tool_input": {"file_path": "backend/x.py"}}',  # BOM
        b'{"tool_input": {"file_path": "backend/x.py"}',  # truncated
        b'{"tool_input": {"file_path": 1' + b"0" * 5000 + b"}}",  # int beyond str limit
        b'{"tool_input": {"file_path": true}}',
        b'{"tool_input": {"file_path": {"nested": "backend/x.py"}}}',
        b"null",
        b"42",
        b'"backend/x.py"',
    ],
    ids=["bom", "truncated", "huge-int", "bool-path", "dict-path", "null", "number", "string"],
)
def test_review_malformed_input_exits_2_in_process(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch, data: bytes
) -> None:
    code, stderr = call_main(hook, monkeypatch, ["hook", "developer"], data)
    assert code == 2
    assert stderr.strip()


@pytest.mark.parametrize("role_arg", ["developer ", "developer,reviewer", "*", "orchestrator", "PLANNER\x00"])
def test_review_bad_role_argument_is_refused(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch, role_arg: str
) -> None:
    data = json.dumps(write_payload(str(root / "workflow/tasks/DEV-001B/PLAN.md"))).encode("utf-8")
    code, stderr = call_main(hook, monkeypatch, ["hook", role_arg], data)
    assert code == 2
    assert "unknown role" in stderr


def test_review_deeply_nested_json_fails_closed(root: Path, tmp_path: Path) -> None:
    """R-1 regression: the hook must exit 2, not crash with exit 1 (which Claude Code
    treats as a non-blocking error, so the write would proceed)."""
    depth = 100_000
    data = b'{"tool_input": ' + b"[" * depth + b"]" * depth + b"}"
    result = run_hook_process(
        [sys.executable, "-I", str(HOOK_FILE), "developer"], data, root, tmp_path
    )
    assert result.returncode == 2, result.stderr.decode("utf-8", "replace")[-300:]


# --------------------------------------------------------------------------- #
# 6. Non-ASCII end to end
# --------------------------------------------------------------------------- #
def test_review_hebrew_inside_root_subprocess(root: Path, tmp_path: Path) -> None:
    hook_argv = [sys.executable, "-I", str(HOOK_FILE)]
    owned = str(root / "tests" / "review" / "בדיקה עם רווח.py")
    ok = run_hook_process(hook_argv + ["reviewer"], json.dumps(write_payload(owned)).encode("ascii"),
                          root, tmp_path)  # \uXXXX-escaped JSON
    assert (ok.returncode, ok.stderr) == (0, b"")
    denied = run_hook_process(
        hook_argv + ["developer"],
        json.dumps(write_payload(owned), ensure_ascii=False).encode("utf-8"),
        root,
        tmp_path,
    )
    assert denied.returncode == 2
    message = denied.stderr.decode("utf-8")  # strict decoding
    assert "'tests/review/בדיקה עם רווח.py' is not owned by the developer agent" in message


# --------------------------------------------------------------------------- #
# 7. DR-1 documentation
# --------------------------------------------------------------------------- #
def test_review_dr1_documented_in_hook_and_workflow() -> None:
    hook_doc = _load_hook().__doc__ or ""
    assert "Fail-closed" in hook_doc and "cannot start" in hook_doc
    section8 = _doc_text(WORKFLOW_DOC).split("## 8.", 1)[1]
    assert "fails closed" in section8
    assert "cannot execute" in section8
    assert "write proceeds" in section8
