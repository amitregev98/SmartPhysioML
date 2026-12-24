"""ALG-003: pytest wrappers for the node tests of the web app's Dyna-Q and persistence code, and PY-3.

- `docs/tests/dyna_validation.test.mjs`: C-1, C-2 (a, c), C-6, C-8, C-14 on `docs/js/rl.js` / `learner.js`.
- `docs/tests/persistence.test.mjs`: P-1..P-13 with the real `docs/js` modules against the in-memory Firebase
  fake (`docs/tests/fakes/`, D-085 Proposed). The Firebase Emulator is not available, so the Firestore SDK, its
  offline cache and `firestore.rules` are not tested (P-13 is a static text check only).
- PY-3: a Python-built Dyna-Q model in the app's saved format is restored by `DynaQAgent.fromJSON` (JS) and the
  same explicit planning sequence gives the same Q table (max |dQ| <= 1e-12).

Skipped with a reason when node is not installed. Nothing is written; the committed model and golden files are
checked byte-unchanged.
"""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import EpsilonSchedule, QLearningConfig

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def _digest(folder: str) -> dict[str, str]:
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT / folder).rglob("*")) if p.is_file()}


def _run(script: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    assert NODE is not None
    return subprocess.run([NODE, script], cwd=ROOT, input=stdin, capture_output=True, text=True, encoding="utf-8", timeout=300)


@pytest.mark.parametrize("script", ["docs/tests/dyna_validation.test.mjs", "docs/tests/persistence.test.mjs"])
def test_node_suite_passes_and_writes_nothing(script: str) -> None:
    before = (_digest("docs/js/model"), _digest("docs/tests/golden"))
    run = _run(script)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "FAILED" not in run.stdout and "tests passed" in run.stdout
    assert (_digest("docs/js/model"), _digest("docs/tests/golden")) == before


def _mask_bits(mask: np.ndarray | None) -> int:
    return -1 if mask is None else sum(1 << i for i, m in enumerate(mask) if m)


def test_py3_python_model_restored_in_js_plans_identically() -> None:
    """PY-3: terminal, truncated and continuing outcomes with several masks; same planPair sequence."""
    n_states, n_actions = 9, 4
    config = QLearningConfig(0.1, 0.9, EpsilonSchedule(initial=0.0), 0.0)
    agent = DynaQAgent(n_states, n_actions, config, DynaQConfig(0, ModelKind.LAST_OBSERVATION), np.random.default_rng(0),
                       np.random.default_rng(1))
    rng = np.random.default_rng(2026)
    agent.load_q_table(rng.normal(0.0, 3.0, size=(n_states, n_actions)))
    for _ in range(60):
        s, a, s2 = int(rng.integers(n_states)), int(rng.integers(n_actions)), int(rng.integers(n_states))
        kind = int(rng.integers(3))  # 0 continue, 1 terminal, 2 truncated
        mask = rng.random(n_actions) < 0.6
        mask[int(rng.integers(n_actions))] = True
        agent.learn(s, a, float(rng.normal()), s2, None if kind == 1 else mask, terminal=kind == 1, truncated=kind == 2)
    flat: list[float | int] = []
    for s, a in agent.observed_pairs:
        o = agent.model_outcomes(s, a)[0]
        flat += [s, a, o.reward, o.next_state, _mask_bits(o.next_mask), (1 if o.terminal else 0) | (2 if o.truncated else 0)]
    q_start = agent.q_table
    payload = {
        "nStates": n_states, "nActions": n_actions, "alpha": 0.1, "gamma": 0.9,
        "agent": {"v": 1, "q": q_start.ravel().tolist(), "model": flat, "realSteps": agent.real_steps, "planningUpdates": 0},
        "sequence": [list(agent.observed_pairs[int(i)]) for i in rng.integers(len(agent.observed_pairs), size=400)],
    }
    deltas = [agent.plan_pair(s, a) for s, a in payload["sequence"]]
    run = _run("docs/tests/py3_model_import.mjs", json.dumps(payload))
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert [tuple(p) for p in out["pairs"]] == list(agent.observed_pairs)
    assert float(np.abs(np.array(out["q"]) - agent.q_table).max()) <= 1e-12
    assert float(np.abs(np.array(out["deltas"]) - np.array(deltas)).max()) <= 1e-12
    assert any(o.terminal for p in agent.observed_pairs for o in agent.model_outcomes(*p))
    assert any(o.truncated for p in agent.observed_pairs for o in agent.model_outcomes(*p))
