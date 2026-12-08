"""Reviewer sentinel (DEV-001B, DR-4 option B).

This test exists so that the Reviewer can confirm from the output of the normal
full run (``.venv/Scripts/python.exe -m pytest -rA``) that tests under
``tests/review/`` are collected and executed with the project configuration.
If it ever disappears from that output, something (a conftest, ``addopts``,
``norecursedirs``, a ``-k``/``-m`` option...) is excluding the reviewer's tests.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_review_sentinel_is_collected_and_executed(request: pytest.FixtureRequest) -> None:
    """The reviewer tests run under the repository's own pytest configuration."""
    config = request.config
    assert Path(str(config.rootpath)).resolve() == REPO_ROOT
    assert config.inipath is not None
    assert Path(str(config.inipath)).resolve() == REPO_ROOT / "pyproject.toml"
    # The configuration that applies is the project one: warnings are errors.
    assert "error" in config.getini("filterwarnings")
    assert Path(__file__).resolve().parent == REPO_ROOT / "tests" / "review"
