"""Tests for the spec-aligned reward options (D-050) and cross-session learning (D-052).

All values are [SIM] examples, not clinical.
"""

from dataclasses import replace
import math

import numpy as np
import pytest

from backend.core.performance import simulation_example_performance_config
from backend.reward import RewardOutcome, reward_for_step
from backend.reward.set_reward import (
    ChallengeShapingConfig,
    challenge_score,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import QLearningAgent
from backend.rl.spaces import NUMBER_OF_ACTIONS
from backend.safety.gate import SafetyGate
from backend.training.model_b_runner import run_episode_model_b
from tests.test_training_runner import FakeObservation, FakePatient, SpyAgent, greedy_config, training_config

SPEC = ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3, floor=-1.0, ramp_high=0.1)


def observation(accuracy: float, reps: int = 5) -> FakeObservation:
    return FakeObservation(
        required_repetitions=reps, completed_repetitions=reps, completed=True, early_termination=False,
        target_accuracy=accuracy, movement_quality=None, completion_time_s=3.0 * reps,
    )


@pytest.mark.parametrize(
    ("accuracy", "expected"),
    [(0.0, -1.0), (0.15, -0.5), (0.3, 0.0), (0.45, 0.5), (0.6, 1.0), (0.75, 1.0), (0.9, 1.0), (0.95, 0.5), (1.0, 0.0)],
)
def test_signed_challenge_score(accuracy: float, expected: float) -> None:
    assert challenge_score(accuracy, SPEC) == pytest.approx(expected)


def test_too_hard_is_negative_and_too_easy_is_near_zero() -> None:
    """Spec 4.4.3: negative reward when too difficult, near zero when too easy."""
    assert challenge_score(0.1, SPEC) < 0 <= challenge_score(1.0, SPEC) < challenge_score(0.75, SPEC)


def test_default_challenge_config_is_unchanged() -> None:
    original = simulation_example_challenge_config()
    assert original.floor == 0.0 and original.ramp_high == original.ramp
    for accuracy in (0.0, 0.2, 0.5, 0.75, 0.95, 1.0):
        assert 0.0 <= challenge_score(accuracy, original) <= 1.0


@pytest.mark.parametrize("bad", [-1.01, 0.01, math.nan])
def test_floor_must_be_in_minus_one_to_zero(bad: float) -> None:
    with pytest.raises(ValueError):
        ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3, floor=bad)


def test_ramp_high_must_be_positive() -> None:
    with pytest.raises(ValueError):
        ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3, ramp_high=0.0)


def test_change_cost_is_subtracted_only_when_the_difficulty_changed() -> None:
    config = replace(simulation_example_reward_config(), change_cost=0.25)
    keep = reward_for_step(observation(0.8), RewardOutcome.CONTINUE, config)
    change = reward_for_step(observation(0.8), RewardOutcome.CONTINUE, config, difficulty_changed=True)
    assert keep.change_cost == 0.0 and change.change_cost == 0.25
    assert keep.total - change.total == pytest.approx(0.25)


def test_change_cost_default_is_off() -> None:
    config = simulation_example_reward_config()
    a = reward_for_step(observation(0.8), RewardOutcome.CONTINUE, config)
    b = reward_for_step(observation(0.8), RewardOutcome.CONTINUE, config, difficulty_changed=True)
    assert a.total == b.total


def test_difficulty_changed_must_be_bool() -> None:
    with pytest.raises(TypeError):
        reward_for_step(observation(0.8), RewardOutcome.CONTINUE, simulation_example_reward_config(), difficulty_changed=1)  # pyright: ignore[reportArgumentType]  # invalid-input: an int flag must be rejected


def test_min_total_includes_change_cost_and_negative_challenge() -> None:
    config = replace(simulation_example_reward_config(), challenge=SPEC, change_cost=0.25)
    assert config.min_total == pytest.approx(-5.0 - 0.25 - 1.0)


def _session(continue_across_sessions: bool) -> SpyAgent:
    space = ModelBStateSpace(training_config().difficulty)
    agent = SpyAgent(space.size, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(0))
    run_episode_model_b(
        agent, FakePatient(), SafetyGate(training_config().difficulty), training_config(),
        simulation_example_performance_config(), 0, continue_across_sessions=continue_across_sessions,
    )
    return agent


def test_completed_session_bootstraps_into_the_next_session_when_enabled() -> None:
    last = _session(True).calls[-1]
    assert not last["terminal"] and last["truncated"]
    assert last["next_mask"] is not None and last["next_mask"].any()


def test_default_keeps_the_session_end_terminal() -> None:
    last = _session(False).calls[-1]
    assert last["terminal"] and not last["truncated"] and last["next_mask"] is None


def test_quit_stays_terminal_even_when_continuing() -> None:
    space = ModelBStateSpace(training_config().difficulty)
    agent = SpyAgent(space.size, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(0))
    run_episode_model_b(
        agent, FakePatient(quit_when=lambda session, set_number: set_number == 3), SafetyGate(training_config().difficulty),
        training_config(), simulation_example_performance_config(), 0, continue_across_sessions=True,
    )
    assert agent.calls[-1]["terminal"] and agent.calls[-1]["reward"] < 0


# --- D-053: loading a Q-table (ensemble prior) -------------------------------------------------------


def _agent() -> QLearningAgent:
    return QLearningAgent(4, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(0))


def test_load_q_table_replaces_values_with_a_copy() -> None:
    agent = _agent()
    table = np.arange(4 * NUMBER_OF_ACTIONS, dtype=float).reshape(4, NUMBER_OF_ACTIONS)
    agent.load_q_table(table)
    table[0, 0] = 99.0  # changing the source afterwards does not change the agent
    assert agent.q_table[0, 0] == 0.0 and agent.q_table[3, 6] == 27.0


def test_load_q_table_rejects_wrong_shape_and_non_finite_values() -> None:
    agent = _agent()
    with pytest.raises(ValueError):
        agent.load_q_table(np.zeros((3, NUMBER_OF_ACTIONS)))
    bad = np.zeros((4, NUMBER_OF_ACTIONS))
    bad[1, 2] = np.nan
    with pytest.raises(ValueError):
        agent.load_q_table(bad)
