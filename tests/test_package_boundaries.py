"""Static import-boundary test (CLAUDE.md section 4).

Each backend package has a list of module prefixes it must never import.
The source files are parsed with `ast`, so nothing is executed.
To add a rule, add a row to `FORBIDDEN_IMPORTS`.
"""

import ast
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"

CV_WEB_DB = ("mediapipe", "cv2", "fastapi", "starlette", "sqlalchemy", "sqlite3")

# package name -> import prefixes that this package must not use
FORBIDDEN_IMPORTS: dict[str, tuple[str, ...]] = {
    # CLAUDE.md section 4: backend.core must not depend on RL, CV, API or storage.
    "core": ("backend.rl", "backend.simulation", "backend.safety", *CV_WEB_DB),
    "rl": ("backend.simulation", *CV_WEB_DB),
    # The safety layer must stay independent of the agent: it may only use backend.core.
    "safety": ("backend.rl", "backend.simulation", *CV_WEB_DB),
    # The simulator must not know the agent, the safety layer or any reward module
    # (avoids circular validation); it may only use backend.core.
    "simulation": ("backend.rl", "backend.safety", "backend.reward", *CV_WEB_DB),
}


def module_name_of(path: Path) -> str:
    """Dotted module name of a file under backend/, e.g. backend.core.actions."""
    parts = list(path.relative_to(BACKEND_DIR.parent).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def resolve_from_import(package_parts: list[str], level: int, module: str | None) -> str:
    """Absolute module name of `from <dots><module> import ...`.

    `package_parts` is the package that contains the importing file. One dot means
    "this package", two dots mean "the parent package", and so on.
    """
    if level == 0:
        return module or ""
    kept = package_parts[: len(package_parts) - (level - 1)]
    return ".".join(kept + ([module] if module else []))


def imported_modules(path: Path) -> set[str]:
    """Names of all modules imported by a file (relative imports made absolute)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    package_parts = module_name_of(path).split(".")
    if path.name != "__init__.py":
        package_parts = package_parts[:-1]  # a plain module lives inside its package

    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_from_import(package_parts, node.level, node.module)
            found.add(base)
            # "from backend import rl" imports the module backend.rl
            found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


def uses_prefix(module: str, prefix: str) -> bool:
    return module == prefix or module.startswith(prefix + ".")


def test_relative_import_resolution() -> None:
    """Guard the helper itself: a relative import must not hide a forbidden import."""
    package = ["backend", "core"]
    assert resolve_from_import(package, 0, "numpy") == "numpy"
    assert resolve_from_import(package, 1, "actions") == "backend.core.actions"
    assert resolve_from_import(package, 1, None) == "backend.core"
    assert resolve_from_import(package, 2, "rl") == "backend.rl"
    assert resolve_from_import(package, 2, None) == "backend"


def test_simulation_code_never_names_reward_policy_or_agent() -> None:
    """Identifiers and comments of backend/simulation must not mention reward, policy,
    agent or q_table. Docstrings may (the circularity disclaimer says so on purpose)."""
    banned = ("reward", "policy", "agent", "q_table")
    problems = []
    for path in sorted((BACKEND_DIR / "simulation").rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        docstring_lines: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
                first = node.body[0] if node.body else None
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                        and isinstance(first.value.value, str):
                    docstring_lines.update(range(first.lineno, first.end_lineno + 1))
        for number, line in enumerate(source.splitlines(), start=1):
            if number not in docstring_lines and any(word in line.lower() for word in banned):
                problems.append(f"{path.name}:{number}: {line.strip()}")
    assert not problems, problems


@pytest.mark.parametrize("package", sorted(FORBIDDEN_IMPORTS))
def test_package_respects_import_boundaries(package: str) -> None:
    files = sorted((BACKEND_DIR / package).rglob("*.py"))
    assert files, f"no source files found for backend/{package}"
    violations = []
    for path in files:
        for module in imported_modules(path):
            for prefix in FORBIDDEN_IMPORTS[package]:
                if uses_prefix(module, prefix):
                    violations.append(f"{module_name_of(path)} imports {module}")
    assert not violations, violations
