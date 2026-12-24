"""INT-001W independent review: runs the reviewer's node tests for the web-app fixes.

The checks live in ``tests/review/int001w_web.test.mjs`` (AUD-001 F-01, F-02, F-03, S-01, S-04,
service-worker list and main.js wiring). This wrapper runs them with node and is skipped when node
is not installed.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("int001w_web.test.mjs")


def test_int001w_web_review_tests_pass() -> None:
    """All reviewer node tests for INT-001W pass against the current docs/js."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    proc = subprocess.run(
        [node, str(SCRIPT)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "0 failed" in proc.stdout, proc.stdout
