"""Cycle 2 review tests (DEV-001B): the hook's ``main`` must fail closed (DR-1 = A).

Written by the Reviewer to re-verify finding R-1 after the Orchestrator moved the
body of ``main`` into ``_run`` and wrapped it in ``try/except Exception``.
Expected behaviour comes from DR-1 = A ("fails closed on malformed or unexpected
input and on internal exceptions") and PLAN.md AC-7, not from the implementation:

- every exception raised while reading input, deciding or reporting gives exit 2;
- a broken stderr never turns a block into a crash;
- the normal allow/deny decisions for all three roles are unchanged.

Standard library and pytest only. ``CLAUDE_PROJECT_DIR`` is always set to a
temporary root; files are created only under ``tmp_path``.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK_FILE = REPO_ROOT / ".claude" / "hooks" / "enforce_file_ownership.py"
ROLES = ("planner", "developer", "reviewer")
TIMEOUT_S = 30

# One documented owned path per role (WORKFLOW.md section 1).
OWNED = {
    "planner": "workflow/tasks/DEV-001B/PLAN.md",
    "developer": "backend/rl/x.py",
    "reviewer": "tests/review/test_x.py",
}


def _load_hook() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_review_dev001b_hook_c2", HOOK_FILE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def hook() -> ModuleType:
    """A fresh private copy per test, so monkeypatching one copy cannot leak."""
    return _load_hook()


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    project = tmp_path / "תיקייה עם רווח" / "proj root"
    project.mkdir(parents=True)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project))
    return project


def payload_bytes(target: str) -> bytes:
    data = {"tool_name": "Write", "tool_input": {"file_path": target, "content": "x"}}
    return json.dumps(data, ensure_ascii=False).encode("utf-8")


def set_streams(monkeypatch: pytest.MonkeyPatch, data: bytes) -> io.BytesIO:
    err = io.BytesIO()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(data), encoding="utf-8"))
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(err, encoding="utf-8"))
    return err


def stderr_text(err: io.BytesIO) -> str:
    sys.stderr.flush()
    return err.getvalue().decode("utf-8")


def run_process(role: str, data: bytes, project: Path, cwd: Path) -> subprocess.CompletedProcess[bytes]:
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
    env["CLAUDE_PROJECT_DIR"] = str(project)
    return subprocess.run(
        [sys.executable, "-I", str(HOOK_FILE), role],
        input=data,
        capture_output=True,
        timeout=TIMEOUT_S,
        check=False,
        env=env,
        cwd=str(cwd),
    )


# --------------------------------------------------------------------------- #
# Exceptions at every stage of main
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "exc",
    [RuntimeError("boom"), RecursionError("deep"), MemoryError(), OSError(5, "io"),
     KeyError("k"), TypeError("t"), ValueError("v"), UnicodeError("u")],
    ids=lambda e: type(e).__name__,
)
def test_review_c2_exception_inside_decide_exits_2(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    def raising(role: str, payload: dict) -> tuple[bool, str]:
        raise exc

    monkeypatch.setattr(hook, "decide", raising)
    err = set_streams(monkeypatch, payload_bytes(str(root / OWNED["developer"])))
    assert hook.main(["hook", "developer"]) == 2
    message = stderr_text(err)
    assert "BLOCKED by file-ownership policy" in message
    assert "internal hook error" in message


@pytest.mark.parametrize("exc", [OSError(5, "read failed"), RuntimeError("closed"), MemoryError()],
                         ids=lambda e: type(e).__name__)
def test_review_c2_exception_reading_stdin_exits_2(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    class BrokenBuffer(io.RawIOBase):
        def read(self, size: int = -1) -> bytes:  # type: ignore[override]
            raise exc

        def readall(self) -> bytes:
            raise exc

    class BrokenStdin:
        buffer = BrokenBuffer()

    err = set_streams(monkeypatch, b"")
    monkeypatch.setattr(sys, "stdin", BrokenStdin())
    assert hook.main(["hook", "developer"]) == 2
    assert "internal hook error" in stderr_text(err)


def test_review_c2_stdin_without_buffer_exits_2(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    err = set_streams(monkeypatch, b"")
    monkeypatch.setattr(sys, "stdin", object())  # no .buffer -> AttributeError
    assert hook.main(["hook", "developer"]) == 2
    assert "BLOCKED" in stderr_text(err)


def test_review_c2_stderr_without_reconfigure_exits_2_without_raising(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``sys.stderr.reconfigure`` fails (StringIO has none); the handler then prints."""
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(payload_bytes("backend/x.py")),
                                                       encoding="utf-8"))
    fake = io.StringIO()
    monkeypatch.setattr(sys, "stderr", fake)
    assert hook.main(["hook", "developer"]) == 2
    assert "internal hook error" in fake.getvalue()


def test_review_c2_completely_broken_stderr_still_exits_2(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class BrokenErr:
        def reconfigure(self, **_: Any) -> None:
            raise OSError("reconfigure failed")

        def write(self, _: str) -> int:
            raise OSError("write failed")

        def flush(self) -> None:
            raise OSError("flush failed")

    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(payload_bytes("backend/x.py")),
                                                       encoding="utf-8"))
    monkeypatch.setattr(sys, "stderr", BrokenErr())
    assert hook.main(["hook", "developer"]) == 2


def test_review_c2_broken_stderr_on_deny_message_exits_2(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Deny path: printing the reason fails after a normal decision; still exit 2."""
    class WriteFails:
        def reconfigure(self, **_: Any) -> None:
            return None

        def write(self, _: str) -> int:
            raise OSError("write failed")

        def flush(self) -> None:
            return None

    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(
        io.BytesIO(payload_bytes(str(root / OWNED["reviewer"]))), encoding="utf-8"))
    monkeypatch.setattr(sys, "stderr", WriteFails())
    assert hook.main(["hook", "developer"]) == 2


# --------------------------------------------------------------------------- #
# Deeply nested JSON, in every position, for every role
# --------------------------------------------------------------------------- #
DEPTH = 100_000
NESTED = {
    "tool-input-list": b'{"tool_input": ' + b"[" * DEPTH + b"]" * DEPTH + b"}",
    "file-path-dicts": b'{"tool_input": {"file_path": ' + b'{"a":' * DEPTH + b"1" + b"}" * DEPTH + b"}}",
    "top-level-list": b"[" * DEPTH + b"]" * DEPTH,
    "extra-key": b'{"tool_input": {"file_path": "backend/x.py"}, "z": ' + b"[" * DEPTH + b"]" * DEPTH + b"}",
}


@pytest.mark.parametrize("name", sorted(NESTED))
def test_review_c2_deeply_nested_json_in_process(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    err = set_streams(monkeypatch, NESTED[name])
    assert hook.main(["hook", "developer"]) == 2
    assert stderr_text(err).strip()


@pytest.mark.parametrize("role", ROLES)
def test_review_c2_deeply_nested_json_subprocess_every_role(
    root: Path, tmp_path: Path, role: str
) -> None:
    result = run_process(role, NESTED["extra-key"], root, tmp_path)
    assert result.returncode == 2, result.stderr.decode("utf-8", "replace")[-300:]
    assert b"BLOCKED" in result.stderr


# --------------------------------------------------------------------------- #
# No regression of the normal allow/deny behaviour
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("owner", ROLES)
def test_review_c2_allow_deny_matrix_in_process(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch, role: str, owner: str
) -> None:
    err = set_streams(monkeypatch, payload_bytes(str(root / OWNED[owner])))
    code = hook.main(["hook", role])
    message = stderr_text(err)
    if role == owner:
        assert (code, message) == (0, "")
    else:
        assert code == 2
        assert f"is not owned by the {role} agent" in message
        assert "internal hook error" not in message


@pytest.mark.parametrize("role", ROLES)
def test_review_c2_allow_deny_subprocess(root: Path, tmp_path: Path, role: str) -> None:
    ok = run_process(role, payload_bytes(OWNED[role]), root, tmp_path)
    assert (ok.returncode, ok.stderr) == (0, b"")
    other = next(r for r in ROLES if r != role)
    denied = run_process(role, payload_bytes(OWNED[other]), root, tmp_path)
    assert denied.returncode == 2
    assert f"is not owned by the {role} agent".encode() in denied.stderr
    outside = run_process(role, payload_bytes(str(tmp_path / "outside.py")), root, tmp_path)
    assert outside.returncode == 2
    assert b"outside the project directory" in outside.stderr


def test_review_c2_exit_0_only_when_decide_allows(
    hook: ModuleType, root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``main`` returns 0 if and only if ``decide`` returned True."""
    for allowed, expected in ((True, 0), (False, 2)):
        monkeypatch.setattr(hook, "decide", lambda r, p, a=allowed: (a, "reason"))
        set_streams(monkeypatch, payload_bytes("backend/x.py"))
        assert hook.main(["hook", "developer"]) == expected
