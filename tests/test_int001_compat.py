"""INT-001 compatibility of the recovered milestone-3 code with main (PLAN §4.4 C-1..C-11, §4.2).

C-1, C-3 and C-4 are covered in `tests/test_reward_strategies.py`, C-7 in
`tests/test_difficulty_index.py`, B-01/B-02 (formerly C-2/C-8) in `tests/test_int001_fixes.py`.
This file covers C-5 (Model B rejects strategies), C-11 (import order), the q_learning merge
(TypeGuard from QA-002 and `load_q_table` from main, D-053) and the typed greedy agent of the
Model B runner (suppression removed, PLAN §4.5).
"""

import subprocess
import sys
import typing
from pathlib import Path

import numpy as np
import pytest

from backend.core.performance import simulation_example_performance_config
from backend.reward import DifficultyWeightedReward
from backend.rl import q_learning
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import QLearningAgent
from backend.rl.spaces import NUMBER_OF_ACTIONS
from backend.training.model_b_runner import GreedyAgent, run_episode_model_b
from tests.test_training_runner import REWARD, FakePatient, greedy_config, plain_gate, training_config

ROOT = Path(__file__).resolve().parents[1]
PERFORMANCE = simulation_example_performance_config()


def model_b_agent(seed: int = 0) -> QLearningAgent:
    space = ModelBStateSpace(training_config().difficulty)
    return QLearningAgent(space.size, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(seed))


# --- C-5 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("learn", [True, False])
def test_model_b_runner_rejects_a_reward_strategy(learn: bool) -> None:
    config = training_config(reward_strategy=DifficultyWeightedReward(REWARD, kappa=0.0))
    patient = FakePatient()
    with pytest.raises(ValueError, match="reward strategies"):
        run_episode_model_b(model_b_agent(), patient, plain_gate(), config, PERFORMANCE, 0, learn=learn)
    assert patient.sessions == 0  # rejected before the session started


def test_model_b_runner_still_runs_without_a_strategy() -> None:
    log, levels = run_episode_model_b(model_b_agent(), FakePatient(), plain_gate(), training_config(), PERFORMANCE, 0)
    assert len(log.steps) == 4 and len(levels) == 5


# --- typed greedy agent (no suppression) ------------------------------------------------------------


class NoGreedyAgent:
    """Satisfies the learning protocol but has no greedy_action."""

    def __init__(self, inner: QLearningAgent) -> None:
        self._inner = inner

    @property
    def n_states(self) -> int:
        return self._inner.n_states

    @property
    def n_actions(self) -> int:
        return self._inner.n_actions

    @property
    def epsilon(self) -> float:
        return self._inner.epsilon

    def select_action(self, state: int, mask: np.ndarray) -> int:
        return self._inner.select_action(state, mask)

    def learn(self, state: int, action: int, reward: float, next_state: int, next_mask: np.ndarray | None,
              *, terminal: bool, truncated: bool) -> None:
        self._inner.learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)

    def decay_epsilon(self) -> None:
        self._inner.decay_epsilon()


def test_frozen_model_b_run_needs_a_greedy_agent() -> None:
    agent = NoGreedyAgent(model_b_agent())
    assert not isinstance(agent, GreedyAgent)
    with pytest.raises(TypeError, match="greedy_action"):
        run_episode_model_b(agent, FakePatient(), plain_gate(), training_config(), PERFORMANCE, 0, learn=False)
    # Learning runs do not need it.
    log, _ = run_episode_model_b(agent, FakePatient(), plain_gate(), training_config(), PERFORMANCE, 0)
    assert log.steps


def test_frozen_model_b_run_is_unchanged_for_a_real_agent() -> None:
    agent = model_b_agent()
    assert isinstance(agent, GreedyAgent)
    before = agent.q_table.copy()
    log, _ = run_episode_model_b(agent, FakePatient(), plain_gate(), training_config(), PERFORMANCE, 0, learn=False)
    assert log.steps and np.array_equal(agent.q_table, before)


# --- q_learning merge (PLAN §4.2) -----------------------------------------------------------------


def test_is_plain_int_is_a_type_guard() -> None:
    hints = typing.get_type_hints(q_learning._is_plain_int)
    assert hints["return"] == typing.TypeGuard[int]
    assert q_learning._is_plain_int(3) and not q_learning._is_plain_int(True) and not q_learning._is_plain_int(3.0)


def test_load_q_table_from_main_is_kept() -> None:
    agent = model_b_agent()
    table = np.arange(agent.n_states * agent.n_actions, dtype=float).reshape(agent.n_states, agent.n_actions)
    agent.load_q_table(table)
    assert np.array_equal(agent.q_table, table)
    with pytest.raises(ValueError, match="shape"):
        agent.load_q_table(np.zeros((2, 2)))
    with pytest.raises(ValueError, match="finite"):
        agent.load_q_table(np.full(table.shape, np.nan))


@pytest.mark.parametrize("bad", [True, 1.0, "1"])
def test_state_and_action_checks_still_reject_non_ints(bad: object) -> None:
    agent = model_b_agent()
    mask = np.ones(NUMBER_OF_ACTIONS, dtype=bool)
    with pytest.raises(TypeError):
        agent.select_action(bad, mask)  # pyright: ignore[reportArgumentType]  # invalid-input: non-int state must be rejected


# --- C-11 import order ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "module",
    [
        "backend.training.reward_dispatch",
        "backend.training.model_b_runner",
        "backend.training.runner",
        "backend.training.evaluation",
        "backend.reward.strategies",
        "experiments.analysis",
    ],
)
def test_each_module_imports_first_in_a_fresh_interpreter(module: str) -> None:
    result = subprocess.run(
        [sys.executable, "-W", "error", "-c", f"import {module}"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
