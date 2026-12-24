"""ALG-002: the web app's Q-Learning (docs/js/rl.js, learner.js; planning 0) against the oracle and the PLAN rules.

JS parts of PLAN 5.2, 5.3, 5.4, 5.5, 5.6, 5.8 and 5.10. Uses `tests/js/alg002_rl_checks.mjs` (read-only).
Skipped with a reason when node is not installed. C-9/C-10 tests pin CURRENT behaviour (D-080 Proposed):
changing it needs approval.
"""

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from experiments.mdp_validation import chi_square_critical
from experiments.q_learning_validation import oracle_update
from experiments.version1 import V1_PRIOR_PATH

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "tests" / "js" / "alg002_rl_checks.mjs"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def node(mode: str, payload: dict) -> dict:
    """Run one helper mode with `payload` on stdin and return its JSON output."""
    out = subprocess.run(["node", str(HELPER), mode], input=json.dumps(payload), capture_output=True, text=True,
                         check=True, cwd=ROOT, encoding="utf-8")
    return json.loads(out.stdout)


def random_transitions(n: int, n_states: int, n_actions: int, seed: int) -> tuple[list[list[bool]], list[list[Any]]]:
    """Random transitions as in PLAN 5.2: fixed random masks (index 0 always allowed), kinds 0.6/0.2/0.2."""
    rng = np.random.default_rng(seed)
    masks = [[True] + [bool(x) for x in rng.random(n_actions - 1) < 0.6] for _ in range(n_states)]
    out = []
    for _ in range(n):
        s = int(rng.integers(n_states))
        allowed = [a for a in range(n_actions) if masks[s][a]]
        a = allowed[int(rng.integers(len(allowed)))]
        s2 = int(rng.integers(n_states))
        r = float(rng.uniform(-10, 10))
        u = rng.random()
        terminal, truncated = bool(u < 0.2), bool(0.2 <= u < 0.4)
        out.append([s, a, r, s2, None if terminal else masks[s2], terminal, truncated])
    return masks, out


def test_js_update_is_bit_equal_to_the_oracle() -> None:
    _, transitions = random_transitions(2000, 7, 5, seed=2002)
    js = node("replay", {"nS": 7, "nA": 5, "alpha": 0.1, "gamma": 0.9, "q0": 0.0, "transitions": transitions})
    q = [[0.0] * 5 for _ in range(7)]
    deltas = [oracle_update(q, s, a, r, s2, m, t, tr, 0.1, 0.9) for s, a, r, s2, m, t, tr in transitions]
    assert js["deltas"] == deltas
    assert js["q"] == q and js["qLearn"] == q
    assert js["realSteps"] == 2000


def test_js_kinds_masks_and_overflow() -> None:
    out = node("kinds", {})
    # Q0 = 1, alpha 0.5, gamma 0.5, Q[1] = [1, 1, 3]: continue/truncated y = 1 + 0.5 * max(1, 3) = 2.5; terminal y = 1
    assert out["continue"] == 2.5 and out["truncated"] == 2.5 and out["terminal"] == 1
    assert out["terminalIgnoresMask"] == 1
    assert out["bothFlagsThrow"] and out["nullMaskThrows"] and out["emptyMaskThrows"] and out["emptySelectThrows"]
    assert out["forbiddenIgnored"] == 1.5  # r = 0: y = 0.5 * 3; the forbidden entry 1e6 never enters the target
    assert out["forbiddenSelected"] == 0 and out["greedyWithForbiddenMax"] == 2
    assert out["afterFirst"] == 0.1 * 1.7e308
    assert out["overflowThrows"] and out["afterOverflow"] == out["afterFirst"]


def test_js_epsilon_rates_and_tie_break() -> None:
    n = 40_000
    out = node("explore", {"epsilons": [0.05, 0.3, 0.9, 0.0, 1.0], "n": n})
    for eps in (0.05, 0.3, 0.9, 0.0, 1.0):
        counts = out[str(eps) if eps not in (0.0, 1.0) else str(int(eps))]["counts"]
        explored = out[str(eps) if eps not in (0.0, 1.0) else str(int(eps))]["explored"]
        assert counts[4] == 0  # forbidden
        assert abs(explored - n * eps) <= 5 * math.sqrt(n * eps * (1 - eps)) + 1e-9
        probs = [eps / 4] * 4
        probs[1] += 1 - eps
        for c, p in zip(counts[:4], probs):
            assert abs(c - n * p) <= 5 * math.sqrt(n * p * (1 - p)) + 1e-9
        if eps > 0:
            chi2 = sum((c - n * p) ** 2 / (n * p) for c, p in zip(counts[:4], probs))
            assert chi2 < chi_square_critical(1e-4, 3)
    ties = out["ties"]
    assert ties["greedy"] == 0 and ties["counts"][3] == 0 and ties["counts"][4] == 0
    chi2 = sum((c - n / 3) ** 2 / (n / 3) for c in ties["counts"][:3])
    assert chi2 < chi_square_critical(1e-4, 2)


def test_js_state_27_of_the_prior_is_an_untrained_tie() -> None:
    """C-3 on the version-1 prior (commit 0f1b6f4; historical research, experiments/version1.py)."""
    n = 10_000
    out = node("state27", {"n": n, "priorPath": str(V1_PRIOR_PATH)})
    assert out["mask"] == [True, False, False, False, False, False, True]  # KEEP and DECREASE_REPS only
    assert out["row"][0] == 0.0 and out["row"][6] == 0.0
    assert out["greedy"] == 0  # frozen-evaluation rule: lowest index -> KEEP
    assert sum(out["counts"]) == n and out["counts"][0] + out["counts"][6] == n
    assert abs(out["counts"][0] - n / 2) <= 5 * math.sqrt(n / 4)  # the app's selectAction: 50/50


def test_js_persistence_round_trip_and_c10_characterisation() -> None:
    _, transitions = random_transitions(300, 180, 7, seed=7)
    transitions = [[s, a, r, s2, (None if m is None else [True] * 7), t, tr] for s, a, r, s2, m, t, tr in transitions]
    out = node("persistence", {"transitions": transitions})
    assert out["maxDiff"] <= 5e-7
    assert out["idempotent"] and out["modelEqual"] and out["makeRestoresSaved"]
    assert out["counters"][0] == out["counters"][2] == 300 and out["counters"][1] == out["counters"][3] == 0
    # C-10 (current behaviour, D-080 Proposed): a saved agent with a wrong Q length is silently replaced by the prior;
    # fromJSON turns null into 0 and keeps NaN.
    assert out["wrongLengthGivesPrior"] is True
    assert out["nullBecomes"] == 0 and out["nanStaysNaN"] is True
