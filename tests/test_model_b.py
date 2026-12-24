"""Tests for Model B (D-047, Proposed): performance proxy, state space and session runner.

All thresholds are [SIM] simulation examples, not clinical values.
"""

from dataclasses import replace
import math

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.performance import (
    NUMBER_OF_PERFORMANCE_LEVELS,
    PerformanceLevel,
    PerformanceProxyConfig,
    performance_level,
    simulation_example_performance_config,
)
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.training.model_b_runner import run_episode_model_b
from tests.test_training_runner import FakePatient, SpyAgent, greedy_config, training_config

DIFFICULTY = simulation_example_config()
PERF = simulation_example_performance_config()
SPACE_B = ModelBStateSpace(DIFFICULTY)


# --- performance proxy -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("accuracy", "expected"),
    [
        (None, PerformanceLevel.LOW),
        (0.0, PerformanceLevel.LOW),
        (0.5999, PerformanceLevel.LOW),
        (0.6, PerformanceLevel.MEDIUM),  # boundary belongs to the upper level
        (0.8999, PerformanceLevel.MEDIUM),
        (0.9, PerformanceLevel.HIGH),
        (1.0, PerformanceLevel.HIGH),
    ],
)
def test_performance_level_boundaries(accuracy: float | None, expected: PerformanceLevel) -> None:
    assert performance_level(accuracy, PERF) is expected


@pytest.mark.parametrize("bad", [-0.01, 1.01, math.nan, math.inf])
def test_performance_level_rejects_out_of_range_accuracy(bad: float) -> None:
    with pytest.raises(ValueError):
        performance_level(bad, PERF)


def test_performance_level_rejects_non_numbers() -> None:
    with pytest.raises(TypeError):
        performance_level("0.5", PERF)  # pyright: ignore[reportArgumentType]  # invalid-input: a string accuracy must be rejected


@pytest.mark.parametrize(("medium", "high"), [(0.0, 0.5), (0.7, 0.6), (0.5, 1.1), (math.nan, 0.9)])
def test_proxy_config_rejects_invalid_thresholds(medium: float, high: float) -> None:
    with pytest.raises(ValueError):
        PerformanceProxyConfig(medium_from=medium, high_from=high)


def test_three_performance_levels() -> None:
    assert NUMBER_OF_PERFORMANCE_LEVELS == 3 == len(PerformanceLevel)


# --- state space -----------------------------------------------------------------------------------


def test_model_b_has_three_times_model_a_states() -> None:
    assert SPACE_B.size == len(SPACE_B) == 3 * StateSpace(DIFFICULTY).size == 180


def test_model_b_index_is_a_bijection_and_extends_model_a() -> None:
    space_a = StateSpace(DIFFICULTY)
    seen = set()
    for index in range(SPACE_B.size):
        state, level = SPACE_B.state_at(index)
        assert SPACE_B.index_of(state, level) == index
        assert index == space_a.index_of(state) * 3 + level.value
        seen.add(index)
    assert seen == set(range(180))


@pytest.mark.parametrize("bad", [-1, 180])
def test_model_b_rejects_out_of_range_index(bad: int) -> None:
    with pytest.raises(IndexError):
        SPACE_B.state_at(bad)


# --- runner ----------------------------------------------------------------------------------------


def spy_b(seed: int = 0) -> SpyAgent:
    return SpyAgent(SPACE_B.size, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(seed))


def test_runner_rejects_a_model_a_sized_agent() -> None:
    agent = QLearningAgent(60, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(0))
    with pytest.raises(ValueError):
        run_episode_model_b(agent, FakePatient(), SafetyGate(DIFFICULTY), training_config(), PERF, 0)


def test_full_session_learns_four_steps_last_one_terminal() -> None:
    agent = spy_b()
    log, levels = run_episode_model_b(agent, FakePatient(), SafetyGate(DIFFICULTY), training_config(), PERF, 0)
    assert len(agent.calls) == 4
    assert [c["terminal"] for c in agent.calls] == [False, False, False, True]
    assert all(not c["truncated"] for c in agent.calls)
    # FakePatient always scores 0.8 → MEDIUM in every state the agent sees
    assert levels == (PerformanceLevel.MEDIUM,) * 5
    assert all(c["state"] % 3 == PerformanceLevel.MEDIUM.value for c in agent.calls)
    assert agent.calls[-1]["next_mask"] is None


def test_quit_is_terminal_with_negative_reward() -> None:
    agent = spy_b()
    patient = FakePatient(quit_when=lambda session, set_number: set_number == 3)
    run_episode_model_b(agent, patient, SafetyGate(DIFFICULTY), training_config(), PERF, 0)
    assert len(agent.calls) == 2
    assert agent.calls[-1]["terminal"] and agent.calls[-1]["reward"] < 0


def test_quit_in_first_set_learns_nothing() -> None:
    agent = spy_b()
    log, levels = run_episode_model_b(
        agent, FakePatient(quit_when=lambda s, n: n == 1), SafetyGate(DIFFICULTY), training_config(), PERF, 0
    )
    assert log.first_set_quit and agent.calls == [] and levels == ()


def test_frozen_evaluation_does_not_learn_or_decay() -> None:
    agent = spy_b()
    before = agent.q_table.copy()
    epsilon = agent.epsilon
    run_episode_model_b(agent, FakePatient(), SafetyGate(DIFFICULTY), training_config(), PERF, 0, learn=False)
    assert agent.calls == []
    assert agent.epsilon == epsilon
    np.testing.assert_array_equal(agent.q_table, before)


def test_executed_actions_always_permitted_by_the_gate() -> None:
    """Fully random agent from a corner state: every executed action is valid there."""
    gate = SafetyGate(DIFFICULTY)
    config = training_config(initial_state=DifficultyState(4, 0, 3))
    explore = replace(greedy_config(), epsilon=EpsilonSchedule(1.0, 1.0, 0.0))
    for seed in range(20):
        agent = SpyAgent(SPACE_B.size, NUMBER_OF_ACTIONS, explore, np.random.default_rng(seed))
        log, _ = run_episode_model_b(agent, FakePatient(), gate, config, PERF, 0)
        for step in log.steps:
            assert step.executed_action in gate.permitted_actions(step.state, SafetyContext(completed_sets=step.decision))
            assert SPACE_B.state_at(step.state_index)[0] == step.state
