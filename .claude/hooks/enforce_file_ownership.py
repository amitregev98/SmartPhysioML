"""PreToolUse hook: enforce per-agent file ownership for Write/Edit/NotebookEdit.

Usage (from an agent's frontmatter):
    python -I .claude/hooks/enforce_file_ownership.py <role>

Claude Code passes the tool call as JSON on stdin. The hook exits with:
    0 -> the target path is owned by <role>; the call proceeds
         (normal permission rules still apply).
    2 -> the call is blocked; the reason on stderr is shown to the agent.

Scope and limits (see workflow/WORKFLOW.md, "Enforcement"):
- It guards only the file-editing tools. A Bash command can still write files.
  Bash is therefore withheld from the Planner, and for the Developer and Reviewer
  every Bash call still goes through Claude Code's normal permission checks.
- Fail-closed (DR-1, DEV-001B): any input the hook cannot interpret (invalid
  UTF-8 or JSON, a non-object payload, a non-object ``tool_input``, a non-string
  or empty path, a path containing NUL) and any unexpected exception while
  reading, deciding or reporting exit with 2, i.e. the call is blocked.
- Remaining limitation: if this script cannot start at all (e.g. ``.venv``
  missing, ``$CLAUDE_PROJECT_DIR`` not expanded, the interpreter crashing before
  ``main`` runs), Claude Code treats the hook error as non-blocking and the
  write proceeds. The infrastructure test suite checks that the interpreter and
  this script exist where the agents' frontmatter expects them.
"""

from __future__ import annotations

import json
import os
import re
import sys

TASK_DIR = r"workflow/tasks/[A-Za-z0-9][A-Za-z0-9._-]*/"

# Paths are project-relative, POSIX-style; matching is case-insensitive.
OWNERSHIP: dict[str, list[str]] = {
    "planner": [
        TASK_DIR + r"PLAN\.md",
    ],
    "developer": [
        r"backend/.+",
        r"tests/(?!review/).+",
        r"experiments/.+",
        r"scripts/.+",
        r"docs/.+",
        r"learning/(?!MORNING_REPORT\.md$).+",
        r"README\.md",
        r"requirements\.txt",
        r"pyproject\.toml",
        TASK_DIR + r"IMPLEMENTATION\.md",
    ],
    "reviewer": [
        r"tests/review/.+",
        TASK_DIR + r"REVIEW\.md",
    ],
}

PATH_KEYS = ("file_path", "notebook_path", "path")


def project_root(payload: dict) -> str:
    """Return the project root: $CLAUDE_PROJECT_DIR, else the hook's cwd."""
    return os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()


def relative_target(target: str, root: str) -> str | None:
    """Return target as a POSIX path relative to root, or None if outside root."""
    abs_target = os.path.realpath(os.path.join(root, target))
    abs_root = os.path.realpath(root)
    try:
        rel = os.path.relpath(abs_target, abs_root)
    except ValueError:  # different drive on Windows
        return None
    rel = rel.replace(os.sep, "/")
    if rel == ".." or rel.startswith("../") or os.path.isabs(rel):
        return None
    return rel


def is_allowed(role: str, rel_path: str) -> bool:
    """True if rel_path matches one of the role's ownership patterns."""
    patterns = OWNERSHIP.get(role, [])
    return any(re.fullmatch(p, rel_path, flags=re.IGNORECASE) for p in patterns)


def decide(role: str, payload: dict) -> tuple[bool, str]:
    """Return (allowed, reason) for one tool call."""
    if role not in OWNERSHIP:
        return False, f"unknown role '{role}' (hook misconfigured)"
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return False, "tool_input is missing or not a JSON object"
    target = next((tool_input[k] for k in PATH_KEYS if tool_input.get(k)), None)
    if not isinstance(target, str) or not target.strip():
        return False, "could not determine the target file path"
    if "\x00" in target:
        return False, "target file path contains a NUL character"
    root = project_root(payload)
    if not isinstance(root, str) or not root:
        return False, "could not determine the project root"
    rel = relative_target(target, root)
    if rel is None:
        return False, f"'{target}' is outside the project directory"
    if is_allowed(role, rel):
        return True, rel
    return False, (
        f"'{rel}' is not owned by the {role} agent. Allowed patterns: "
        + ", ".join(OWNERSHIP[role])
        + ". Report the needed change to the Orchestrator instead."
    )


def _run(argv: list[str]) -> int:
    """Read the hook input, decide, report; return the exit code."""
    # Claude Code sends UTF-8 JSON; do not rely on the Windows locale encoding
    # (the project path contains non-ASCII characters).
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    role = argv[1].lower() if len(argv) > 1 else ""
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("hook input is not a JSON object")
    except (UnicodeDecodeError, ValueError) as exc:
        print(f"File-ownership hook: invalid hook input ({exc}).", file=sys.stderr)
        return 2
    allowed, reason = decide(role, payload)
    if allowed:
        return 0
    print(f"BLOCKED by file-ownership policy: {reason}", file=sys.stderr)
    return 2


def main(argv: list[str]) -> int:
    """Entry point. Fails closed: any unexpected exception yields exit 2 (DR-1)."""
    try:
        return _run(argv)
    except Exception as exc:  # e.g. RecursionError on deeply nested JSON
        try:
            print(
                f"BLOCKED by file-ownership policy: internal hook error "
                f"({type(exc).__name__}: {exc}).",
                file=sys.stderr,
            )
        except Exception:
            pass
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
