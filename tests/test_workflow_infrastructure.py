"""Infrastructure tests for the multi-agent workflow (DEV-001B).

These tests check the agent definitions in ``.claude/agents/``, the file-ownership
hook ``.claude/hooks/enforce_file_ownership.py``, the consistency of the ownership
documentation, the workflow templates, the pytest configuration that must keep
``tests/review/`` collected, and ``scripts/extract_docx_text.py``.

They contain no rehabilitation, RL or MDP behaviour. They use the standard library
and pytest only, never read ``references/``, never use the network, and write only
under ``tmp_path``. Every hook test sets or removes ``CLAUDE_PROJECT_DIR``
explicitly so the result does not depend on the Claude Code session.

Spec: ``workflow/tasks/DEV-001B/PLAN.md`` section 4.1 (groups A-J) plus the DR-4
collection checks approved at gate A (TASK.md, "Approvals log").
"""

from __future__ import annotations

import ast
import fnmatch
import importlib.util
import io
import itertools
import json
import os
import re
import shlex
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
AGENTS_DIR = REPO_ROOT / ".claude" / "agents"
HOOK_PATH = REPO_ROOT / ".claude" / "hooks" / "enforce_file_ownership.py"
EXTRACT_SCRIPT = REPO_ROOT / "scripts" / "extract_docx_text.py"
WORKFLOW_MD = REPO_ROOT / "workflow" / "WORKFLOW.md"
CLAUDE_MD = REPO_ROOT / "CLAUDE.md"
TEMPLATES_DIR = REPO_ROOT / "workflow" / "templates"
VENV_PYTHON = REPO_ROOT / ".venv" / "Scripts" / "python.exe"

ROLES = ("planner", "developer", "reviewer")
ALL_DOC_ROLES = ("orchestrator", "planner", "developer", "reviewer")
SUBPROCESS_TIMEOUT = 30
BLOCK_PREFIX = "BLOCKED by file-ownership policy:"

windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="Windows-specific check (DR-2)"
)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _load_module(name: str, path: Path) -> ModuleType:
    """Load a module from a file path (``.claude`` and ``scripts`` are not packages)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None, f"cannot load {path}"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def hook() -> ModuleType:
    """The file-ownership hook module, loaded in-process."""
    return _load_module("_dev001b_enforce_file_ownership", HOOK_PATH)


@pytest.fixture(scope="module")
def extractor() -> ModuleType:
    """The ``scripts/extract_docx_text.py`` module, loaded in-process."""
    return _load_module("_dev001b_extract_docx_text", EXTRACT_SCRIPT)


@pytest.fixture
def project_root(tmp_path: Path) -> Path:
    """A temporary project root whose path contains Hebrew characters and spaces."""
    root = tmp_path / "פרויקט סוף" / "proj root"
    root.mkdir(parents=True)
    return root


@pytest.fixture
def rooted(monkeypatch: pytest.MonkeyPatch, project_root: Path) -> Path:
    """Set ``CLAUDE_PROJECT_DIR`` to the Hebrew temporary project root."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project_root))
    return project_root


def read_text(path: Path) -> str:
    """Read a repository file as UTF-8."""
    return path.read_text(encoding="utf-8")


def frontmatter(role: str) -> str:
    """Return the YAML frontmatter (text between the first two ``---`` lines)."""
    lines = read_text(AGENTS_DIR / f"{role}.md").splitlines()
    assert lines and lines[0].strip() == "---", f"{role}.md must start with ---"
    end = next(
        (i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---"),
        None,
    )
    assert end is not None, f"{role}.md frontmatter is not closed"
    return "\n".join(lines[1:end])


def fm_field(fm: str, key: str) -> str | None:
    """Return the value of a top-level ``key:`` line in a frontmatter block."""
    match = re.search(rf"^{re.escape(key)}:[ \t]*(.*)$", fm, flags=re.MULTILINE)
    return match.group(1).strip() if match else None


def fm_tools(role: str) -> set[str]:
    """Return the ``tools:`` allowlist of an agent as a set."""
    value = fm_field(frontmatter(role), "tools")
    assert value, f"{role}.md has no tools: line"
    return {tool.strip() for tool in value.split(",") if tool.strip()}


def hook_commands(role: str) -> list[str]:
    """Return every hook ``command:`` value (single-quoted YAML) in the frontmatter."""
    return re.findall(r"^\s*command:\s*'(.*)'\s*$", frontmatter(role), re.MULTILINE)


def payload_for(path: str) -> dict[str, Any]:
    """A minimal PreToolUse payload for a Write to ``path``."""
    return {"tool_input": {"file_path": path}}


def allowed_roles(hook: ModuleType, root: Path, rel: str) -> set[str]:
    """Roles for which the hook allows a write to ``root / rel`` (in-process)."""
    target = str(root / rel)
    return {role for role in ROLES if hook.decide(role, payload_for(target))[0]}


def run_hook(
    args: list[str],
    stdin: bytes,
    root: Path | None,
    cwd: Path,
) -> subprocess.CompletedProcess[bytes]:
    """Run the hook as a subprocess with an explicit ``CLAUDE_PROJECT_DIR``."""
    env = dict(os.environ)
    env.pop("CLAUDE_PROJECT_DIR", None)
    if root is not None:
        env["CLAUDE_PROJECT_DIR"] = str(root)
    return subprocess.run(
        [sys.executable, "-I", str(HOOK_PATH), *args],
        input=stdin,
        capture_output=True,
        timeout=SUBPROCESS_TIMEOUT,
        check=False,
        env=env,
        cwd=str(cwd),
    )


def json_bytes(obj: Any) -> bytes:
    """Encode a payload as raw UTF-8 JSON (non-ASCII characters not escaped)."""
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def run_main_inprocess(
    hook: ModuleType, monkeypatch: pytest.MonkeyPatch, argv: list[str], stdin: bytes
) -> tuple[int, str]:
    """Run ``hook.main`` in-process with fake byte stdin; return (code, stderr)."""
    fake_in = io.TextIOWrapper(io.BytesIO(stdin), encoding="utf-8")
    fake_err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", fake_in)
    monkeypatch.setattr(sys, "stderr", fake_err)
    code = hook.main(argv)
    fake_err.flush()
    return code, fake_err.buffer.getvalue().decode("utf-8")


# --------------------------------------------------------------------------- #
# A. Agent definitions
# --------------------------------------------------------------------------- #
EXPECTED_TOOLS = {
    "planner": {"Read", "Glob", "Grep", "Write", "Edit"},
    "developer": {"Read", "Glob", "Grep", "Write", "Edit", "Bash"},
    "reviewer": {"Read", "Glob", "Grep", "Write", "Edit", "Bash"},
}
FORBIDDEN_TOOLS = {
    "Agent",
    "Task",
    "WebFetch",
    "WebSearch",
    "PowerShell",
    "NotebookEdit",
    "MultiEdit",
}


@pytest.mark.parametrize("role", ROLES)
def test_agent_file_exists_with_frontmatter(role: str) -> None:
    assert (AGENTS_DIR / f"{role}.md").is_file()
    assert frontmatter(role).strip()


@pytest.mark.parametrize("role", ROLES)
def test_agent_name_matches_file_stem(role: str) -> None:
    assert fm_field(frontmatter(role), "name") == role


@pytest.mark.parametrize("role", ROLES)
def test_agent_has_description(role: str) -> None:
    assert fm_field(frontmatter(role), "description")


@pytest.mark.parametrize("role", ROLES)
def test_agent_tool_allowlist(role: str) -> None:
    assert fm_tools(role) == EXPECTED_TOOLS[role]


@pytest.mark.parametrize("role", ROLES)
def test_no_agent_has_forbidden_tools(role: str) -> None:
    tools = fm_tools(role)
    assert not tools & FORBIDDEN_TOOLS
    assert not [t for t in tools if t.startswith("mcp__")]
    if role == "planner":
        assert "Bash" not in tools


@pytest.mark.parametrize("role", ROLES)
def test_agent_has_no_permission_mode(role: str) -> None:
    assert fm_field(frontmatter(role), "permissionMode") is None
    assert "bypassPermissions" not in read_text(AGENTS_DIR / f"{role}.md")


@pytest.mark.parametrize("role", ROLES)
def test_agent_hook_registration(role: str) -> None:
    fm = frontmatter(role)
    assert "PreToolUse:" in fm
    matchers = re.findall(r'matcher:\s*"([^"]*)"', fm)
    assert len(matchers) == 1
    assert {"Write", "Edit", "NotebookEdit"} <= set(matchers[0].split("|"))
    commands = hook_commands(role)
    assert len(commands) == 1, f"{role}.md must register exactly one hook command"
    command = commands[0]
    assert '"$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe"' in command
    assert " -I " in command
    assert '"$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py"' in command
    # The role argument must be the agent's own name (copy-paste guard).
    assert command.split()[-1] == fm_field(fm, "name") == role


@pytest.mark.parametrize("role", ROLES)
def test_hook_script_path_in_frontmatter_exists(role: str) -> None:
    quoted = re.findall(r'"\$CLAUDE_PROJECT_DIR/([^"]+)"', hook_commands(role)[0])
    scripts = [p for p in quoted if p.endswith(".py")]
    assert scripts == [".claude/hooks/enforce_file_ownership.py"]
    assert (REPO_ROOT / scripts[0]).is_file()


@windows_only
@pytest.mark.parametrize("role", ROLES)
def test_venv_python_path_in_frontmatter_exists(role: str) -> None:
    quoted = re.findall(r'"\$CLAUDE_PROJECT_DIR/([^"]+)"', hook_commands(role)[0])
    interpreters = [p for p in quoted if p.endswith("python.exe")]
    assert interpreters == [".venv/Scripts/python.exe"]
    assert (REPO_ROOT / interpreters[0]).is_file()
    assert VENV_PYTHON.is_file()


def test_hook_roles_match_agent_files(hook: ModuleType) -> None:
    stems = {p.stem for p in AGENTS_DIR.glob("*.md")}
    assert set(hook.OWNERSHIP) == set(ROLES) == stems


# --------------------------------------------------------------------------- #
# B. Claude Code settings
# --------------------------------------------------------------------------- #
def _walk_json(obj: Any) -> list[str]:
    """All keys and string values in a JSON document, recursively."""
    found: list[str] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            found.append(str(key))
            found.extend(_walk_json(value))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_walk_json(item))
    elif isinstance(obj, str):
        found.append(obj)
    return found


def settings_violations(settings: Any) -> list[str]:
    """Strings in a settings document that enable bypass mode or Agent Teams."""
    return [
        s
        for s in _walk_json(settings)
        if "bypassPermissions" in s or "AGENT_TEAMS" in s.upper()
    ]


def test_settings_checker_detects_violations() -> None:
    assert settings_violations({"permissions": {"defaultMode": "bypassPermissions"}})
    assert settings_violations({"env": {"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"}})
    assert not settings_violations({"permissions": {"allow": ["Read"]}})


def test_settings_do_not_bypass_permissions() -> None:
    for path in sorted((REPO_ROOT / ".claude").glob("settings*.json")):
        settings = json.loads(read_text(path))
        assert not settings_violations(settings), path.name


# --------------------------------------------------------------------------- #
# C. Hook decisions: ownership matrix
# --------------------------------------------------------------------------- #
OWNERSHIP_MATRIX: list[tuple[str, str | None]] = [
    ("workflow/tasks/DEV-001B/PLAN.md", "planner"),
    ("workflow/tasks/dev-001b/plan.md", "planner"),
    ("workflow/tasks/DEV-001B/IMPLEMENTATION.md", "developer"),
    ("workflow/tasks/DEV-001B/REVIEW.md", "reviewer"),
    ("workflow/tasks/DEV-001B/TASK.md", None),
    ("workflow/tasks/DEV-001B/sub/PLAN.md", None),
    ("workflow/tasks/PLAN.md", None),
    ("workflow/tasks/.hidden/PLAN.md", None),
    ("workflow/tasks/DEV-001B/PLAN.md.bak", None),
    ("workflow/STATUS.md", None),
    ("workflow/TASKS.md", None),
    ("workflow/WORKFLOW.md", None),
    ("workflow/templates/PLAN.md", None),
    ("backend/rl/x.py", "developer"),
    ("backend/_probe.py", "developer"),
    ("backend", None),
    ("tests/test_x.py", "developer"),
    ("tests/__init__.py", "developer"),
    ("tests/conftest.py", "developer"),
    ("tests/review.py", "developer"),
    ("tests/reviewer/x.py", "developer"),
    ("tests/review/test_x.py", "reviewer"),
    ("tests/review/__init__.py", "reviewer"),
    ("tests/review/sub/x.py", "reviewer"),
    ("tests/review/_probe.py", "reviewer"),
    ("tests/Review/test_x.py", "reviewer"),
    ("TESTS/REVIEW/x.py", "reviewer"),
    ("experiments/x.py", "developer"),
    ("scripts/x.py", "developer"),
    ("docs/DECISIONS.md", "developer"),
    ("README.md", "developer"),
    ("readme.md", "developer"),
    ("requirements.txt", "developer"),
    ("pyproject.toml", "developer"),
    ("sub/README.md", None),
    ("requirements-dev.txt", None),
    ("CLAUDE.md", None),
    (".claude/agents/planner.md", None),
    (".claude/hooks/enforce_file_ownership.py", None),
    (".claude/settings.json", None),
    ("references/x.txt", None),
    ("references/extracted/project_specification.txt", None),
    (".gitignore", None),
    (".venv/x", None),
    (".git/config", None),
    ("results/x.csv", None),
    ("backend/_ownership_probe_planner.md", "developer"),
]


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize(("rel", "owner"), OWNERSHIP_MATRIX)
def test_ownership_matrix(
    hook: ModuleType, rooted: Path, rel: str, owner: str | None, role: str
) -> None:
    allowed, reason = hook.decide(role, payload_for(str(rooted / rel)))
    assert allowed is (role == owner), f"{role} on {rel}: {reason}"
    if not allowed:
        assert "not owned by" in reason or "outside" in reason


# --------------------------------------------------------------------------- #
# D. Traversal, absolute, outside and odd payloads (in-process)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("rel", "owner"),
    [
        ("tests/review/../test_x.py", "developer"),
        ("tests/../tests/review/x.py", "reviewer"),
        ("backend/../CLAUDE.md", None),
        ("workflow/tasks/DEV-001B/../DEV-001B/PLAN.md", "planner"),
    ],
)
def test_traversal_is_normalised_before_matching(
    hook: ModuleType, rooted: Path, rel: str, owner: str | None
) -> None:
    expected = {owner} if owner else set()
    assert allowed_roles(hook, rooted, rel) == expected


def _outside_targets(root: Path) -> list[str]:
    return [
        str(root / "../outside.md"),
        str(root / "backend/../../x.py"),
        str(root.parents[1] / "outside.md"),
        str(root) + "_evil/backend/x.py",
        "../outside.md",
    ]


@pytest.mark.parametrize("index", range(5))
@pytest.mark.parametrize("role", ROLES)
def test_outside_root_is_blocked(
    hook: ModuleType, rooted: Path, role: str, index: int
) -> None:
    target = _outside_targets(rooted)[index]
    allowed, reason = hook.decide(role, payload_for(target))
    assert not allowed
    assert "outside the project directory" in reason


@windows_only
@pytest.mark.parametrize("role", ROLES)
def test_other_drive_is_blocked(hook: ModuleType, rooted: Path, role: str) -> None:
    drive = os.path.splitdrive(str(rooted))[0].upper()
    letter = next(c for c in "ZYXWVQ" if f"{c}:" != drive)
    allowed, reason = hook.decide(role, payload_for(f"{letter}:\\elsewhere\\backend\\x.py"))
    assert not allowed
    assert "outside the project directory" in reason


def test_relative_path_resolves_against_root_not_cwd(
    hook: ModuleType, rooted: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    assert hook.decide("developer", payload_for("backend/x.py")) == (True, "backend/x.py")
    assert hook.decide("reviewer", payload_for("tests/review/x.py"))[0]
    assert not hook.decide("developer", payload_for("tests/review/x.py"))[0]


@windows_only
@pytest.mark.parametrize("rel", ["tests/review/x.py", "backend/rl/x.py", "CLAUDE.md"])
def test_both_separators_give_same_decision(
    hook: ModuleType, rooted: Path, rel: str
) -> None:
    forward = str(rooted).replace("\\", "/") + "/" + rel
    backward = str(rooted) + "\\" + rel.replace("/", "\\")
    for role in ROLES:
        assert (
            hook.decide(role, payload_for(forward))[0]
            == hook.decide(role, payload_for(backward))[0]
        )


@pytest.mark.parametrize("key", ["notebook_path", "path"])
def test_alternative_path_keys_are_honoured(
    hook: ModuleType, rooted: Path, key: str
) -> None:
    payload = {"tool_input": {key: str(rooted / "backend" / "x.ipynb")}}
    assert hook.decide("developer", payload)[0]
    assert not hook.decide("reviewer", payload)[0]


@pytest.mark.parametrize(
    "tool_input",
    [{}, {"file_path": ""}, {"file_path": "   "}, {"content": "x"}, {"file_path": 123}],
)
def test_missing_or_empty_target_is_blocked(
    hook: ModuleType, rooted: Path, tool_input: dict[str, Any]
) -> None:
    for role in ROLES:
        allowed, reason = hook.decide(role, {"tool_input": tool_input})
        assert not allowed
        assert "could not determine the target file path" in reason


@pytest.mark.parametrize("tool_input", ["backend/x.py", ["backend/x.py"], None, 5])
def test_non_object_tool_input_is_blocked_in_process(
    hook: ModuleType, rooted: Path, tool_input: Any
) -> None:
    allowed, reason = hook.decide("developer", {"tool_input": tool_input})
    assert not allowed
    assert "tool_input" in reason


def test_nul_in_path_is_blocked_in_process(hook: ModuleType, rooted: Path) -> None:
    allowed, reason = hook.decide("developer", payload_for(str(rooted / "backend") + "/x\x00.py"))
    assert not allowed
    assert "NUL" in reason


def test_cwd_fallback_when_env_unset(
    hook: ModuleType,
    project_root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    payload = {"cwd": str(project_root), "tool_input": {"file_path": "backend/x.py"}}
    assert hook.decide("developer", payload) == (True, "backend/x.py")
    absolute = {"cwd": str(project_root), "tool_input": {"file_path": str(project_root / "CLAUDE.md")}}
    assert not hook.decide("developer", absolute)[0]


def test_invalid_project_root_is_blocked(
    hook: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    allowed, reason = hook.decide("developer", {"cwd": 123, "tool_input": {"file_path": "backend/x.py"}})
    assert not allowed
    assert "project root" in reason


def test_relative_target_is_posix(hook: ModuleType, project_root: Path) -> None:
    rel = hook.relative_target(str(project_root / "backend" / "rl" / "x.py"), str(project_root))
    assert rel == "backend/rl/x.py"
    assert "\\" not in rel


def test_unknown_role_is_blocked_in_process(hook: ModuleType, rooted: Path) -> None:
    allowed, reason = hook.decide("orchestrator", payload_for(str(rooted / "CLAUDE.md")))
    assert not allowed
    assert "unknown role" in reason


# --------------------------------------------------------------------------- #
# E. Hook end-to-end (subprocess) and fail-closed main()
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("role", "rel"),
    [
        ("planner", "workflow/tasks/DEV-001B/PLAN.md"),
        ("developer", "tests/test_x.py"),
        ("reviewer", "tests/review/test_x.py"),
    ],
)
def test_subprocess_allowed_write(
    project_root: Path, tmp_path: Path, role: str, rel: str
) -> None:
    result = run_hook([role], json_bytes(payload_for(str(project_root / rel))), project_root, tmp_path)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert result.stderr == b""


def test_subprocess_denied_write(project_root: Path, tmp_path: Path) -> None:
    target = str(project_root / "tests" / "review" / "x.py")
    result = run_hook(["developer"], json_bytes(payload_for(target)), project_root, tmp_path)
    assert result.returncode == 2
    assert result.stderr.decode("utf-8").startswith(BLOCK_PREFIX)


def test_subprocess_outside_hebrew_path_is_reported_intact(
    project_root: Path, tmp_path: Path
) -> None:
    target = str(tmp_path / "מחוץ לפרויקט" / "קובץ.md")
    result = run_hook(["developer"], json_bytes(payload_for(target)), project_root, tmp_path)
    assert result.returncode == 2
    stderr = result.stderr.decode("utf-8")  # strict: must be valid UTF-8
    assert stderr.startswith(BLOCK_PREFIX)
    assert target in stderr
    assert "outside the project directory" in stderr


@pytest.mark.parametrize(
    ("rel", "expected"),
    [
        ("backend/_ownership_probe_planner.md", 2),
        ("workflow/tasks/DEV-001B/PLAN.md", 0),
    ],
)
def test_subprocess_real_repo_root(tmp_path: Path, rel: str, expected: int) -> None:
    """The real root contains Hebrew and spaces. The hook only decides; it writes nothing."""
    target = str(REPO_ROOT / rel)
    result = run_hook(["planner"], json_bytes(payload_for(target)), REPO_ROOT, tmp_path)
    assert result.returncode == expected, result.stderr.decode("utf-8", "replace")


@pytest.mark.parametrize(
    "stdin",
    [b"not json at all", b'["tool_input"]', b"\xff\xfe", b""],
    ids=["non-json", "json-array", "invalid-utf8", "empty"],
)
def test_subprocess_invalid_input_fails_closed(
    project_root: Path, tmp_path: Path, stdin: bytes
) -> None:
    result = run_hook(["developer"], stdin, project_root, tmp_path)
    assert result.returncode == 2
    assert "invalid hook input" in result.stderr.decode("utf-8")


@pytest.mark.parametrize("args", [["orchestrator"], []], ids=["unknown", "missing"])
def test_subprocess_bad_role_fails_closed(
    project_root: Path, tmp_path: Path, args: list[str]
) -> None:
    target = str(project_root / "backend" / "x.py")
    result = run_hook(args, json_bytes(payload_for(target)), project_root, tmp_path)
    assert result.returncode == 2
    assert "unknown role" in result.stderr.decode("utf-8")


def test_subprocess_upper_case_role(project_root: Path, tmp_path: Path) -> None:
    target = str(project_root / "workflow" / "tasks" / "DEV-001B" / "PLAN.md")
    result = run_hook(["PLANNER"], json_bytes(payload_for(target)), project_root, tmp_path)
    assert result.returncode == 0


@pytest.mark.parametrize(
    "payload",
    [{"tool_input": "backend/x.py"}, {"tool_input": {"file_path": "backend/x\u0000.py"}}],
    ids=["tool_input-string", "nul-in-path"],
)
def test_subprocess_fail_closed_dr1(
    project_root: Path, tmp_path: Path, payload: dict[str, Any]
) -> None:
    """DR-1 = A: these cases must exit 2 (no xfail)."""
    result = run_hook(["developer"], json_bytes(payload), project_root, tmp_path)
    assert result.returncode == 2
    assert result.stderr.decode("utf-8").startswith(BLOCK_PREFIX)


@pytest.mark.parametrize(
    "payload",
    [
        {"tool_input": ["backend/x.py"]},
        {"tool_input": None},
        {"tool_input": 7},
        {},
        {"tool_input": {"file_path": ""}},
        {"tool_input": {"file_path": 42}},
        {"tool_input": {"file_path": ["backend/x.py"]}},
    ],
    ids=["list", "null", "number", "absent", "empty-path", "int-path", "list-path"],
)
def test_main_fail_closed_dr1(
    hook: ModuleType,
    rooted: Path,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    code, stderr = run_main_inprocess(hook, monkeypatch, ["hook", "developer"], json_bytes(payload))
    assert code == 2
    assert stderr.startswith(BLOCK_PREFIX)


def test_main_invalid_project_root_fails_closed(
    hook: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    monkeypatch.chdir(tmp_path)
    payload = {"cwd": ["not", "a", "path"], "tool_input": {"file_path": "backend/x.py"}}
    code, stderr = run_main_inprocess(hook, monkeypatch, ["hook", "developer"], json_bytes(payload))
    assert code == 2
    assert "project root" in stderr


@pytest.mark.parametrize("target_attr", ["decide", "relative_target", "is_allowed"])
def test_main_internal_exception_fails_closed(
    hook: ModuleType,
    rooted: Path,
    monkeypatch: pytest.MonkeyPatch,
    target_attr: str,
) -> None:
    def boom(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(hook, target_attr, boom)
    payload = payload_for(str(rooted / "backend" / "x.py"))
    code, stderr = run_main_inprocess(hook, monkeypatch, ["hook", "developer"], json_bytes(payload))
    assert code == 2
    assert stderr.startswith(BLOCK_PREFIX)
    assert "internal hook error" in stderr


def test_main_allows_owned_path(
    hook: ModuleType, rooted: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = payload_for(str(rooted / "backend" / "x.py"))
    code, stderr = run_main_inprocess(hook, monkeypatch, ["hook", "developer"], json_bytes(payload))
    assert (code, stderr) == (0, "")


# --------------------------------------------------------------------------- #
# F. Ownership invariants
# --------------------------------------------------------------------------- #
GENERATED_PREFIXES = ["", "backend/", "tests/", "tests/review/", "workflow/tasks/X-1/", "docs/", ".claude/"]
GENERATED_NAMES = ["PLAN.md", "IMPLEMENTATION.md", "REVIEW.md", "TASK.md", "x.py", "README.md"]


def test_no_path_owned_by_two_roles(hook: ModuleType, rooted: Path) -> None:
    paths = [rel for rel, _ in OWNERSHIP_MATRIX]
    paths += [
        "tests/review/../test_x.py",
        "tests/../tests/review/x.py",
        "workflow/tasks/DEV-001B/../DEV-001B/PLAN.md",
    ]
    paths += [p + n for p, n in itertools.product(GENERATED_PREFIXES, GENERATED_NAMES)]
    for rel in paths:
        owners = allowed_roles(hook, rooted, rel)
        assert len(owners) <= 1, f"{rel} owned by {owners}"


ORCHESTRATOR_PATHS = [
    "CLAUDE.md",
    ".claude/agents/planner.md",
    ".claude/agents/new.md",
    ".claude/hooks/enforce_file_ownership.py",
    ".claude/settings.json",
    ".claude/settings.local.json",
    "workflow/STATUS.md",
    "workflow/TASKS.md",
    "workflow/tasks/DEV-001B/TASK.md",
    "workflow/tasks/RES-002/TASK.md",
    "workflow/WORKFLOW.md",
    "workflow/templates/PLAN.md",
    "workflow/templates/sub/x.md",
    "references/extracted/project_specification.txt",
]


@pytest.mark.parametrize("rel", ORCHESTRATOR_PATHS)
def test_orchestrator_paths_unwritable_by_agents(
    hook: ModuleType, rooted: Path, rel: str
) -> None:
    assert allowed_roles(hook, rooted, rel) == set()


# --------------------------------------------------------------------------- #
# G. Documentation consistency
# --------------------------------------------------------------------------- #
def table_row(doc: Path, role: str) -> list[str]:
    """Cells of the unique table row whose first cell is ``role`` (case-insensitive)."""
    rows = []
    for line in read_text(doc).splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0].strip("`").strip().lower() == role:
            rows.append(cells)
    assert len(rows) == 1, f"{doc.name}: expected one row for {role}, found {len(rows)}"
    return rows[0]


def owns_cell(doc: Path, role: str) -> str:
    """The ownership cell (last column) of a role's row."""
    return table_row(doc, role)[-1]


def backticked(text: str) -> set[str]:
    return set(re.findall(r"`([^`]+)`", text))


def normalise_token(token: str) -> str:
    """Drop a trailing ``/**`` or ``/`` so ``tests/review/**`` == ``tests/review/``."""
    return re.sub(r"/(\*\*)?$", "", token)


EXPECTED_DOC_TOKENS = {
    "planner": {"workflow/tasks/<ID>/PLAN.md"},
    "developer": {
        "backend/**",
        "tests/**",
        "experiments/**",
        "scripts/**",
        "docs/**",
        "README.md",
        "requirements.txt",
        "pyproject.toml",
        "workflow/tasks/<ID>/IMPLEMENTATION.md",
    },
    "reviewer": {"tests/review/**", "workflow/tasks/<ID>/REVIEW.md"},
}


@pytest.mark.parametrize("doc", [WORKFLOW_MD, CLAUDE_MD], ids=["WORKFLOW", "CLAUDE"])
@pytest.mark.parametrize("role", ROLES)
def test_documented_ownership_tokens(doc: Path, role: str) -> None:
    cell = owns_cell(doc, role)
    assert EXPECTED_DOC_TOKENS[role] <= backticked(cell)
    if role == "developer":
        assert "tests/review" in cell  # the exclusion is stated


@pytest.mark.parametrize("role", ALL_DOC_ROLES)
def test_ownership_rows_match_between_documents(role: str) -> None:
    """DR-3 = A: all four rows list the same paths in WORKFLOW.md and CLAUDE.md."""
    workflow_tokens = {normalise_token(t) for t in backticked(owns_cell(WORKFLOW_MD, role))}
    claude_tokens = {normalise_token(t) for t in backticked(owns_cell(CLAUDE_MD, role))}
    assert workflow_tokens == claude_tokens


def what_you_own(role: str) -> str:
    text = read_text(AGENTS_DIR / f"{role}.md")
    match = re.search(r"^## What you own\n(.*?)(?=^## )", text, flags=re.MULTILINE | re.DOTALL)
    assert match, f"{role}.md has no 'What you own' section"
    return match.group(1)


@pytest.mark.parametrize("role", ROLES)
def test_agent_what_you_own_matches_docs(role: str) -> None:
    section = backticked(what_you_own(role))
    expected = {t.replace("<ID>", "<TASK-ID>") for t in EXPECTED_DOC_TOKENS[role]}
    assert expected <= section
    if role == "developer":
        assert "tests/review/**" in section


def sample_path(token: str) -> str:
    return token.replace("<ID>", "DEV-001B").replace("**", "x.py")


@pytest.mark.parametrize("role", ROLES)
def test_documented_tokens_map_to_hook_patterns(
    hook: ModuleType, rooted: Path, role: str
) -> None:
    for token in EXPECTED_DOC_TOKENS[role]:
        rel = sample_path(token)
        assert allowed_roles(hook, rooted, rel) == {role}, rel
    if role == "developer":
        assert "developer" not in allowed_roles(hook, rooted, "tests/review/x.py")


def test_workflow_limits_correction_cycles_and_reviewer_verdicts() -> None:
    assert "three correction cycles" in read_text(WORKFLOW_MD)
    reviewer = read_text(AGENTS_DIR / "reviewer.md")
    for verdict in ("APPROVED", "CHANGES_REQUIRED", "BLOCKED"):
        assert verdict in reviewer


# --------------------------------------------------------------------------- #
# H. Templates and layout
# --------------------------------------------------------------------------- #
TEMPLATE_REQUIREMENTS = {
    "TASK.md": ["Approvals log"],
    "PLAN.md": [
        "Acceptance criteria",
        "Decisions required",
        "Developer handoff prompt",
        "Reviewer handoff prompt",
    ],
    "IMPLEMENTATION.md": ["Cycle", "Reviewer prompt"],
    "REVIEW.md": ["Cycle", "Verdict", "APPROVED", "CHANGES_REQUIRED", "BLOCKED"],
}


@pytest.mark.parametrize("name", sorted(TEMPLATE_REQUIREMENTS))
def test_template_has_required_sections(name: str) -> None:
    path = TEMPLATES_DIR / name
    assert path.is_file()
    text = read_text(path)
    for needle in TEMPLATE_REQUIREMENTS[name]:
        assert needle in text, f"{name} lacks {needle!r}"


@pytest.mark.parametrize(
    "rel",
    ["workflow/WORKFLOW.md", "workflow/STATUS.md", "workflow/TASKS.md", "tests/review/__init__.py"],
)
def test_workflow_layout_exists(rel: str) -> None:
    assert (REPO_ROOT / rel).is_file()


# --------------------------------------------------------------------------- #
# I. Existing architectural guard and pytest configuration
# --------------------------------------------------------------------------- #
def pytest_config() -> dict[str, Any]:
    with (REPO_ROOT / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)["tool"]["pytest"]["ini_options"]


def test_smoke_forbidden_import_guard_present() -> None:
    source = read_text(REPO_ROOT / "tests" / "test_smoke.py")
    tree = ast.parse(source)
    funcs = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
    }
    func = funcs.get("test_rl_package_has_no_forbidden_dependencies")
    assert func is not None
    body = ast.get_source_segment(source, func) or ""
    for name in ("mediapipe", "cv2", "fastapi", "sqlalchemy"):
        assert f'"{name}"' in body


def test_pyproject_treats_warnings_as_errors() -> None:
    config = pytest_config()
    assert "error" in config["filterwarnings"]
    assert "tests" in config["testpaths"]


# DR-4: nothing may exclude or deselect tests/review/.
def test_pytest_config_does_not_exclude_review_tests() -> None:
    config = pytest_config()
    testpaths = [p.rstrip("/") for p in config.get("testpaths", [])]
    assert "tests" in testpaths or "tests/review" in testpaths
    for pattern in config.get("norecursedirs", []):
        for candidate in ("review", "tests/review"):
            assert not fnmatch.fnmatch(candidate, pattern), pattern
    addopts = config.get("addopts", "")
    tokens = shlex.split(addopts) if isinstance(addopts, str) else list(addopts)
    for token in tokens:
        assert "review" not in token.lower(), f"addopts mentions review: {token}"
        assert not token.startswith(("--ignore", "--deselect", "-k", "-m")), token
    python_files = config.get("python_files")
    if python_files is not None:
        patterns = python_files.split() if isinstance(python_files, str) else python_files
        assert any(fnmatch.fnmatch("test_review_x.py", p) for p in patterns)


def test_no_other_pytest_config_file_overrides_pyproject() -> None:
    assert not (REPO_ROOT / "pytest.ini").exists()
    assert not (REPO_ROOT / ".pytest.ini").exists()
    tox = REPO_ROOT / "tox.ini"
    if tox.exists():
        assert "[pytest]" not in read_text(tox)
    setup_cfg = REPO_ROOT / "setup.cfg"
    if setup_cfg.exists():
        assert "[tool:pytest]" not in read_text(setup_cfg)


COLLECTION_HOOKS = ("collect_ignore", "pytest_ignore_collect")
SELECTION_HOOKS = ("pytest_collection_modifyitems", "pytest_deselected", "deselect")


def test_conftests_do_not_exclude_review_tests() -> None:
    conftests = [
        p for p in (REPO_ROOT / "tests").rglob("conftest.py") if "__pycache__" not in p.parts
    ]
    rootconf = REPO_ROOT / "conftest.py"
    if rootconf.exists():
        conftests.append(rootconf)
    for path in conftests:
        text = read_text(path)
        for name in COLLECTION_HOOKS:
            assert name not in text, f"{path}: {name}"
        if any(name in text for name in SELECTION_HOOKS):
            assert "review" not in text.lower(), f"{path} deselects using 'review'"


def test_review_directory_collects_without_error(tmp_path: Path) -> None:
    python = str(VENV_PYTHON) if VENV_PYTHON.is_file() else sys.executable
    env = dict(os.environ)
    env.pop("CLAUDE_PROJECT_DIR", None)
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [python, "-I", "-B", "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests/review"],
        capture_output=True,
        timeout=120,
        check=False,
        env=env,
        cwd=str(REPO_ROOT),
    )
    output = (result.stdout + result.stderr).decode("utf-8", "replace")
    # 0 = tests collected; 5 = no tests collected yet. Anything else is an error.
    assert result.returncode in (0, 5), output


# --------------------------------------------------------------------------- #
# J. scripts/extract_docx_text.py (synthetic input only)
# --------------------------------------------------------------------------- #
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
DOCUMENT_XML = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_NS}"><w:body>
<w:p><w:r><w:t>First</w:t><w:tab/><w:t>tabbed</w:t></w:r></w:p>
<w:p><w:r><w:t>Line one</w:t><w:br/><w:t>line two</w:t></w:r></w:p>
<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell text</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
<w:p/><w:p/><w:p/><w:p/>
<w:p><w:r><w:t>שלום עולם</w:t></w:r></w:p>
</w:body></w:document>
"""
EXPECTED_DOCX_TEXT = "First\ttabbed\nLine one\nline two\nCell text\n\nשלום עולם\n"


def make_docx(path: Path) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", DOCUMENT_XML.encode("utf-8"))
    return path


def test_extract_text_synthetic_docx(extractor: ModuleType, tmp_path: Path) -> None:
    text = extractor.extract_text(make_docx(tmp_path / "sample.docx"))
    assert text == EXPECTED_DOCX_TEXT
    assert "\n\n\n" not in text
    assert text.endswith("\n") and not text.endswith("\n\n")


def test_extract_main_writes_utf8_to_nested_dir(
    extractor: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = make_docx(tmp_path / "מסמך.docx")
    output = tmp_path / "out dir" / "nested" / "spec.txt"
    assert extractor.main([str(source), str(output)]) == 0
    assert output.read_text(encoding="utf-8") == EXPECTED_DOCX_TEXT
    assert "Wrote" in capsys.readouterr().out
