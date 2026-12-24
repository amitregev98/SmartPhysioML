"""ALG-001 Phase 1: Python training versus JavaScript inference, constants and summation (PLAN 5.7, 8.7).

Reads the committed generated files READ-ONLY (`docs/js/model/model_a.js`, `docs/js/model/dyna_q_prior.json`);
it never regenerates them. Not repeated here: `tests/test_web_model_export.py` already checks that
`model_a.js` equals the exporter's rendering of the backend values (so every constant of that file is
tied to Python), and the golden cases.

New here:
- D-072 (test-only invariant): the guard thresholds equal the Model B level thresholds, in Python
  (`scripts/pretrain_web_agent.py`) and in the file the app reads. This is what makes the app's mask a
  function of the Model B state (tests/test_mdp_model_b.py).
- The shipped prior matches the current pre-training constants (shape 180 x 7, finite, Model B,
  thresholds, planning steps, model kind, initial levels, sets per session).
- F-11: a verbatim Python port of the JS `fsum` (Neumaier) against `math.fsum`.
"""

import importlib.util
import json
import math
import sys
from pathlib import Path
from types import ModuleType

import numpy as np

from backend.core.performance import simulation_example_performance_config
from backend.rl.dyna_q import ModelKind
from backend.rl.model_b import ModelBStateSpace
from backend.rl.progression import MIN_HIGH_STREAK
from backend.rl.spaces import NUMBER_OF_ACTIONS
from backend.core.difficulty import simulation_example_config

ROOT = Path(__file__).resolve().parents[1]
MODEL_FILE = ROOT / "docs" / "js" / "model" / "model_a.js"
PRIOR_FILE = ROOT / "docs" / "js" / "model" / "dyna_q_prior.json"
PERFORMANCE = simulation_example_performance_config()


def _pretrain() -> ModuleType:
    spec = importlib.util.spec_from_file_location("pretrain_web_agent_alg001_js", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _model_a_js() -> dict[str, object]:
    """The JSON object inside `export const MODEL_A = Object.freeze(...);`."""
    text = MODEL_FILE.read_text(encoding="utf-8")
    start = text.index("Object.freeze(") + len("Object.freeze(")
    end = text.rindex(");")
    return json.loads(text[start:end])


def test_d072_guard_thresholds_equal_the_model_b_thresholds() -> None:
    pretrain = _pretrain()
    assert pretrain.LOW_ACCURACY_GUARD == PERFORMANCE.medium_from
    assert pretrain.HIGH_ACCURACY_GUARD == PERFORMANCE.high_from
    model = _model_a_js()
    performance, safety = model["performance"], model["safety"]
    assert isinstance(performance, dict) and isinstance(safety, dict)
    assert safety["noHarderBelowAccuracy"] == performance["mediumFrom"] == PERFORMANCE.medium_from
    assert safety["noEasierFromAccuracy"] == performance["highFrom"] == PERFORMANCE.high_from


def test_shipped_prior_matches_the_pre_training_constants() -> None:
    pretrain = _pretrain()
    prior = json.loads(PRIOR_FILE.read_text(encoding="utf-8"))
    q = np.asarray(prior["q"], dtype=np.float64)
    counts = np.asarray(prior["updateCounts"])
    n_states = ModelBStateSpace(simulation_example_config()).size
    assert prior["stateModel"] == "B" and prior["simulationOnly"] is True
    assert q.shape == counts.shape == (n_states, NUMBER_OF_ACTIONS) == (prior["nStates"], prior["nActions"])
    assert np.isfinite(q).all() and (counts >= 0).all()
    assert prior["performanceThresholds"] == {"mediumFrom": PERFORMANCE.medium_from, "highFrom": PERFORMANCE.high_from}
    settings = prior["settings"]
    assert settings["planningSteps"] == pretrain.PLANNING_STEPS
    assert settings["modelKind"] == ModelKind.LAST_OBSERVATION.value
    assert settings["lowAccuracyGuard"] == pretrain.LOW_ACCURACY_GUARD
    assert settings["highAccuracyGuard"] == pretrain.HIGH_ACCURACY_GUARD
    assert settings["initialLevels"] == list(pretrain.INITIAL_LEVELS)
    assert settings["setsPerSession"] == pretrain.DEFAULT_SETS_PER_SESSION
    assert settings["sessionsPerProfile"] == pretrain.SESSIONS_PER_PROFILE
    assert settings["ensembleSeeds"] == list(pretrain.ENSEMBLE_SEEDS)
    assert _model_a_js()["learning"] == {
        "learningRate": 0.1, "discount": 0.9, "initialQ": 0.0, "planningSteps": settings["planningSteps"],
        "modelKind": settings["modelKind"], "onlineEpsilon": 0.05, "continueAcrossSessions": pretrain.CONTINUE_ACROSS_SESSIONS,
        # PR #10 (D-099): the run-time progression rule, the Python constant when the rule is on
        "progressionMinHighStreak": MIN_HIGH_STREAK if pretrain.PROGRESSION else None,
    }


# ----- F-11: JS fsum (Neumaier) versus math.fsum ------------------------------------------------


def js_fsum(values: list[float]) -> float:
    """Verbatim port of `fsum` in docs/js/reward.js (one compensation term, Neumaier's branch on |sum| >= |v|)."""
    total, compensation = 0.0, 0.0
    for value in values:
        t = total + value
        compensation += (total - t) + value if abs(total) >= abs(value) else (value - t) + total
        total = t
    return total + compensation


def _reward_terms(rng: np.random.Generator) -> list[float]:
    """The 7 terms of `rewardForStep` on their realistic ranges ([SIM] configs: weights 0 or 1, bonus 0 or 1,
    challenge in [-1, 1] or 0, penalty 0 or 5; completion m / R with R in {3, 5, 7, 10})."""
    reps = int(rng.choice([3, 5, 7, 10]))
    return [
        float(rng.random()) * float(rng.choice([0.0, 1.0])),  # accuracy
        float(rng.random()),  # movement quality
        float(rng.random()),  # time score
        int(rng.integers(0, reps + 1)) / reps,  # completion
        float(rng.choice([0.0, 1.0])),  # session bonus
        float(rng.uniform(-1.0, 1.0)) * float(rng.choice([0.0, 1.0])),  # challenge
        -float(rng.choice([0.0, 5.0])),  # quit penalty
    ]


def test_f11_js_fsum_equals_math_fsum_on_realistic_reward_inputs() -> None:
    """No difference on 50000 seeded realistic reward vectors, also with the D-050 change cost applied after."""
    rng = np.random.default_rng(2026)
    for _ in range(50000):
        terms = _reward_terms(rng)
        assert js_fsum(terms) == math.fsum(terms), terms
        with_cost = [math.fsum(terms), -0.25]
        assert js_fsum([js_fsum(terms), -0.25]) == math.fsum(with_cost)


def test_f11_js_fsum_is_not_correctly_rounded_in_general() -> None:
    """Documents why the reward.js comment no longer says 'exactly the same number': a three-term input on
    which one compensation term loses the last bit (the compensation 2^-53 + 2^-106 is not representable)."""
    values = [1.0, 2.0**-53, 2.0**-106]
    assert math.fsum(values) == 1.0 + 2.0**-52
    assert js_fsum(values) == 1.0
    # A second, unstructured case found by a seeded random search (exact hexadecimal values).
    found = [float.fromhex(h) for h in ("0x1.dd00000000000p-70", "-0x1.f8c0000000000p+3", "-0x1.e700000000000p-2",
                                         "-0x1.1ec0000000000p+43", "-0x1.b9c0000000000p-72")]
    assert js_fsum(found) != math.fsum(found)
    assert abs(js_fsum(found) - math.fsum(found)) == math.ulp(math.fsum(found))


def test_f11_reward_js_comment_was_corrected() -> None:
    text = (ROOT / "docs" / "js" / "reward.js").read_text(encoding="utf-8")
    assert "to get exactly the same number" not in text
    assert "NOT\n * correctly rounded" in text or "NOT correctly rounded" in text.replace("\n * ", " ")
