"""Version-1 protocol of the Phase 1-3 algorithm validation research (historical record).

SIMULATION-ONLY. Phases 1-3 (ALG-001, ALG-002, ALG-003, ALG-003E; `ALGORITHM_AUDIT.md`) were run on
version 1 of the system (commit 0f1b6f4): one target angle per set, no progression rule and the D-056
ensemble prior. PR #10 (version 2) then made `scripts/pretrain_web_agent.py` use mixed targets (D-098)
and the run-time progression rule (D-099), and replaced the deployed prior.

The owner decided (2026-12-24) to keep Phases 1-3 as version-1 historical research instead of re-running
them. The research experiments therefore:
- load a private copy of `scripts/pretrain_web_agent.py` and switch off exactly the two version-2
  switches (`pin_version1`); every other setting is still read from the script, so any further change of
  the protocol is still detected by the equality tests;
- read the version-1 prior from `experiments/historical/v1_dyna_q_prior.json`, a verbatim copy of
  `docs/js/model/dyna_q_prior.json` at commit 0f1b6f4 (never the deployed version-2 prior).

Nothing here changes the app, the deployed prior or the default protocol.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]

V1_COMMIT = "0f1b6f4"
V1_PRIOR_PATH = ROOT / "experiments" / "historical" / "v1_dyna_q_prior.json"
# SHA-256 of the prior file at commit 0f1b6f4 with line endings normalised to LF (the git blob content).
V1_PRIOR_SHA256_LF = "80da747580ec8e8368bb98f27e5b6e4e7902ee3a7f4531fcc2f0db1cbce1d706"

# The module constants of `scripts/pretrain_web_agent.py` that PR #10 added, at their version-1 values.
V1_SWITCHES: dict[str, bool] = {"MIXED_TARGETS": False, "PROGRESSION": False}


def pin_version1(pretrain: ModuleType) -> ModuleType:
    """Set the version-2 switches of a private `pretrain_web_agent` module instance to version 1.

    Raises AttributeError if a switch no longer exists (the protocol changed again: re-check the pin).
    """
    for name, value in V1_SWITCHES.items():
        if not hasattr(pretrain, name):
            raise AttributeError(f"pretrain_web_agent has no {name}; the version-1 pin must be re-checked")
        setattr(pretrain, name, value)
    return pretrain


def prior_sha256_lf(path: Path = V1_PRIOR_PATH) -> str:
    """SHA-256 of a prior file with CR bytes removed (independent of the git line-ending setting)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r", b"")).hexdigest()
