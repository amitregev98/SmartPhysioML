"""Command-line tools on a legacy code page (INT-001 Cycle 2, review R-4; AUD-002 B-05/B-06 class).

On Windows a piped stdout uses the legacy code page (cp1255 on the owner's machine). Before
INT-001 Cycle 2, `scripts/evaluate_web_agent.py --help` exited with status 1 and a
`UnicodeEncodeError`, because its help text contains an arrow. These tests run every CLI's
`--help` in a fresh interpreter whose stdio is forced to cp1252, and check that it exits 0,
prints the usage, and writes nothing. They also check the shared helper directly.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

from experiments.console import use_utf8_output

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = sorted(path.name for path in (ROOT / "scripts").glob("*.py"))
EXPERIMENT_MODULES = (
    "demo_simulation", "dyna_validation", "mdp_validation", "reward_curves", "reward_term_analysis", "run_experiments", "state_representation",
    "train_agent", "root_causes", "profile_audit",
)
WATCHED = ("docs/js/model", "docs/tests/golden", "results", "docs")


def _legacy_env() -> dict[str, str]:
    env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0", PYTHONPATH=str(ROOT))
    env.pop("PYTHONSAFEPATH", None)
    return env


def _snapshot() -> dict[str, tuple[int, int]]:
    """(size, mtime) of every file in the watched folders and at the repository root."""
    files: dict[str, tuple[int, int]] = {}
    paths = [p for p in ROOT.iterdir() if p.is_file()]
    for folder in WATCHED:
        base = ROOT / folder
        if base.is_dir():
            paths.extend(p for p in base.rglob("*") if p.is_file())
    for path in paths:
        stat = path.stat()
        files[str(path.relative_to(ROOT))] = (stat.st_size, stat.st_mtime_ns)
    return files


def _check_help(command: list[str], cwd: Path) -> None:
    before = _snapshot()
    run = subprocess.run(command, cwd=cwd, env=_legacy_env(), capture_output=True, timeout=120)
    assert run.returncode == 0, run.stderr.decode("utf-8", errors="replace")
    assert b"usage" in run.stdout.lower()
    assert run.stdout.decode("utf-8")  # valid UTF-8
    assert list(cwd.iterdir()) == []  # nothing written to the working directory
    assert _snapshot() == before  # nothing written to the repository


def test_the_script_list_is_not_empty() -> None:
    assert "evaluate_web_agent.py" in SCRIPTS and len(SCRIPTS) >= 7


@pytest.mark.parametrize("script", SCRIPTS)
def test_script_help_works_on_a_legacy_code_page_and_writes_nothing(script: str, tmp_path: Path) -> None:
    _check_help([sys.executable, str(ROOT / "scripts" / script), "--help"], tmp_path)


@pytest.mark.parametrize("module", EXPERIMENT_MODULES)
def test_experiment_help_works_on_a_legacy_code_page_and_writes_nothing(module: str, tmp_path: Path) -> None:
    _check_help([sys.executable, "-m", f"experiments.{module}", "--help"], tmp_path)


def test_evaluate_web_agent_help_keeps_its_arrow(tmp_path: Path) -> None:
    run = subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate_web_agent.py"), "--help"], cwd=tmp_path,
                         env=_legacy_env(), capture_output=True, timeout=120)
    assert run.returncode == 0
    assert "→" in run.stdout.decode("utf-8")


def _legacy_stream() -> tuple[io.BytesIO, io.TextIOWrapper]:
    raw = io.BytesIO()
    return raw, io.TextIOWrapper(raw, encoding="cp1252", write_through=True)


def test_use_utf8_output_switches_legacy_streams(monkeypatch: pytest.MonkeyPatch) -> None:
    out_raw, out = _legacy_stream()
    err_raw, err = _legacy_stream()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    use_utf8_output()
    print("a → b – 5°")
    print("שלום", file=sys.stderr)
    monkeypatch.undo()
    assert out_raw.getvalue().decode("utf-8") == "a → b – 5°\n".replace("\n", os.linesep)
    assert err_raw.getvalue().decode("utf-8").strip() == "שלום"


def test_use_utf8_output_leaves_utf8_and_non_wrapper_streams_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    utf8 = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    plain = io.StringIO()
    monkeypatch.setattr(sys, "stdout", utf8)
    monkeypatch.setattr(sys, "stderr", plain)
    use_utf8_output()
    assert sys.stdout is utf8 and utf8.encoding == "utf-8" and utf8.errors == "strict"
    assert sys.stderr is plain


def test_ascii_output_is_byte_identical_after_the_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    """The experiments print ASCII only, so their default outputs do not change."""
    text = "SIMULATION-ONLY. mean 0.123 [0.1, 0.2]\n"
    raw_before, legacy = _legacy_stream()
    legacy.write(text)
    raw_after, switched = _legacy_stream()
    monkeypatch.setattr(sys, "stdout", switched)
    monkeypatch.setattr(sys, "stderr", io.StringIO())
    use_utf8_output()
    sys.stdout.write(text)
    monkeypatch.undo()
    assert raw_after.getvalue() == raw_before.getvalue()
