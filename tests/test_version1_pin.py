"""Version-1 pin of the Phase 1-3 research, and version-2 regression checks (merge of PR #10).

Phases 1-3 are kept as version-1 historical research (owner decision, 2026-12-24; `experiments/version1.py`).
These tests make sure that:
- the research experiments use the version-1 protocol and prior, and the pin changes nothing but the two
  version-2 switches (so any later protocol change is still caught by the equality tests);
- the deployed app protocol and prior are version 2, and the version-1 facts that no longer hold for it
  are recorded as such (state 27 is no longer an untrained tie).
All values are [SIM].
"""

from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState
from backend.core.performance import PerformanceLevel
from backend.rl.model_b import ModelBStateSpace
from experiments import dyna_validation as dv
from experiments import mdp_validation as mv
from experiments import q_learning_usefulness as qu
from experiments import root_causes as rc
from experiments.mdp_validation import guard_mask
from experiments.version1 import V1_PRIOR_PATH, V1_PRIOR_SHA256_LF, V1_SWITCHES, pin_version1, prior_sha256_lf

ROOT = Path(__file__).resolve().parents[1]
DEPLOYED_PRIOR = ROOT / "docs" / "js" / "model" / "dyna_q_prior.json"


def _fresh_pretrain() -> ModuleType:
    spec = importlib.util.spec_from_file_location("pretrain_web_agent_v1_pin", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _q(path: Path) -> tuple[np.ndarray, np.ndarray]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return np.asarray(data["q"], dtype=float), np.asarray(data["updateCounts"])


# ----------------------------------------------------------------- the version-1 pin ---------------------------------


def test_v1_prior_copy_is_the_prior_of_commit_0f1b6f4() -> None:
    assert prior_sha256_lf(V1_PRIOR_PATH) == V1_PRIOR_SHA256_LF


def test_research_experiments_read_the_v1_prior_not_the_deployed_one() -> None:
    for path in (qu.PRIOR_PATH, dv.PRIOR_PATH, rc.PRIOR_PATH, mv.PRIOR_PATH):
        assert Path(path).resolve() == V1_PRIOR_PATH.resolve()


def test_deployed_prior_is_version_2() -> None:
    assert prior_sha256_lf(DEPLOYED_PRIOR) != V1_PRIOR_SHA256_LF


def test_deployed_protocol_is_version_2() -> None:
    pw = _fresh_pretrain()
    assert pw.MIXED_TARGETS is True and pw.PROGRESSION is True
    assert pw.training_config().difficulty.mixed_targets is True


def test_pin_changes_only_the_two_version_2_switches() -> None:
    v2, v1 = _fresh_pretrain(), pin_version1(_fresh_pretrain())
    assert (v1.MIXED_TARGETS, v1.PROGRESSION) == (False, False)
    c1, c2 = v1.training_config(), v2.training_config()
    assert c1.difficulty.mixed_targets is False
    assert replace(c1, difficulty=replace(c1.difficulty, mixed_targets=True)) == c2
    assert v1.reward_config() == v2.reward_config()
    names = ("PLANNING_STEPS", "SESSIONS_PER_PROFILE", "ENSEMBLE_SEEDS", "INITIAL_LEVELS", "EVALUATION_SEED")
    assert all(getattr(v1, n) == getattr(v2, n) for n in names)


def test_research_modules_use_the_pinned_protocol() -> None:
    assert qu.training_config().difficulty.mixed_targets is False
    assert dv.training_config().difficulty.mixed_targets is False
    pw = rc.pretrain_module()
    assert pw.PROGRESSION is False and pw.training_config().difficulty.mixed_targets is False
    evaluate = rc.load_script("evaluate_web_agent")
    assert evaluate._pretrain_module().PROGRESSION is False


def test_pin_refuses_a_script_without_the_switches() -> None:
    stand_in = ModuleType("pretrain_without_progression")
    setattr(stand_in, "MIXED_TARGETS", True)
    with pytest.raises(AttributeError):
        pin_version1(stand_in)
    assert set(V1_SWITCHES) == {"MIXED_TARGETS", "PROGRESSION"}


# ------------------------------------------------------ version-2 regression (facts that changed) --------------------


def test_state_27_is_an_untrained_tie_in_v1_but_trained_in_v2() -> None:
    """C-3 / F2-4 is a version-1 fact. In the deployed version-2 prior both permitted actions of state 27
    ((0,2,1), LOW; KEEP and DECREASE_REPS under the guards) are trained and the greedy choice is unique."""
    config = qu.training_config()
    space = ModelBStateSpace(config.difficulty)
    state = DifficultyState(0, 2, 1)
    assert space.index_of(state, PerformanceLevel.LOW) == 27
    permitted = np.flatnonzero(guard_mask(state, PerformanceLevel.LOW, config.difficulty)).tolist()
    assert permitted == [0, 6]
    q1, _ = _q(V1_PRIOR_PATH)
    assert q1[27, 0] == q1[27, 6] == 0.0
    q2, counts2 = _q(DEPLOYED_PRIOR)
    assert all(counts2[27, a] > 0 for a in permitted)
    assert q2[27, 0] != q2[27, 6]


def test_v2_prior_has_the_shape_and_finiteness_of_v1() -> None:
    q1, c1 = _q(V1_PRIOR_PATH)
    q2, c2 = _q(DEPLOYED_PRIOR)
    assert q1.shape == q2.shape == c1.shape == c2.shape == (180, 7)
    assert np.isfinite(q2).all() and (c2 >= 0).all()
