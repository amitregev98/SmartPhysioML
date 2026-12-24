"""Tests for the progression rule of the decision layer (D-099, Proposed). [SIM] values."""

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyState, ExerciseSettings
from backend.core.performance import simulation_example_performance_config
from backend.rl.model_b import ModelBStateSpace
from backend.rl.progression import MIN_HIGH_STREAK, harder_mask, progression_mask
from backend.rl.spaces import NUMBER_OF_ACTIONS, action_at, action_mask
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.training.model_b_runner import run_episode_model_b
from tests.test_training_runner import FakePatient, FakeResult, SpyAgent, greedy_config, training_config

ALL = np.ones(NUMBER_OF_ACTIONS, dtype=bool)


def test_harder_mask_matches_the_actions() -> None:
    assert [action_at(i) for i in range(NUMBER_OF_ACTIONS) if harder_mask()[i]] == [
        a for a in (action_at(i) for i in range(NUMBER_OF_ACTIONS)) if difficulty_direction(a) > 0
    ]


@pytest.mark.parametrize("streak", [0, MIN_HIGH_STREAK - 1])
def test_below_the_streak_nothing_changes(streak: int) -> None:
    np.testing.assert_array_equal(progression_mask(ALL, streak), ALL)


@pytest.mark.parametrize("streak", [MIN_HIGH_STREAK, MIN_HIGH_STREAK + 3])
def test_after_the_streak_only_harder_actions(streak: int) -> None:
    np.testing.assert_array_equal(progression_mask(ALL, streak), harder_mask())


def test_without_a_permitted_harder_action_the_choice_is_unchanged() -> None:
    keep_only = action_mask([Action.KEEP])
    np.testing.assert_array_equal(progression_mask(keep_only, 5), keep_only)


def test_context_rejects_negative_streak() -> None:
    with pytest.raises(ValueError):
        SafetyContext(completed_sets=1, high_streak=-1)


class PerfectPatient(FakePatient):
    """Completes every set with every target reached."""

    def perform_set(self, settings: ExerciseSettings) -> FakeResult:
        from dataclasses import replace

        result = super().perform_set(settings)
        return type(result)(replace(result.observation, target_accuracy=1.0))


def test_runner_makes_it_harder_after_two_perfect_sets() -> None:
    space = ModelBStateSpace(training_config().difficulty)
    agent = SpyAgent(space.size, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(0))
    log, _ = run_episode_model_b(
        agent, PerfectPatient(), SafetyGate(training_config().difficulty), training_config(),
        simulation_example_performance_config(), 0, progression=True,
    )
    # decision t follows set t; from t = 2 on the streak is at least 2
    for step in log.steps:
        if step.decision >= MIN_HIGH_STREAK and any(
            difficulty_direction(a) > 0 for a in SafetyGate(training_config().difficulty).permitted_actions(
                step.state, SafetyContext(completed_sets=step.decision))
        ):
            assert difficulty_direction(step.executed_action) > 0


def _actions(progression: bool) -> list[Action]:
    space = ModelBStateSpace(training_config().difficulty)
    agent = SpyAgent(space.size, NUMBER_OF_ACTIONS, greedy_config(), np.random.default_rng(0))
    log, _ = run_episode_model_b(
        agent, PerfectPatient(), SafetyGate(training_config().difficulty), training_config(),
        simulation_example_performance_config(), 0, progression=progression,
    )
    return [step.executed_action for step in log.steps]


def test_runner_default_does_not_apply_the_rule() -> None:
    """Same agent and patient: without the rule the untrained agent does not always go harder."""
    without, with_rule = _actions(False), _actions(True)
    assert without != with_rule
    assert all(difficulty_direction(a) > 0 for a in with_rule[MIN_HIGH_STREAK - 1:])
