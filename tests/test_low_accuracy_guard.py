"""Tests for the low-accuracy safety guard (D-048, Proposed). [SIM] values, not clinical."""

from dataclasses import replace
import math

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import simulation_example_performance_config
from backend.core.transitions import valid_actions
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import EpsilonSchedule
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_index
from backend.safety.constraints import NoHarderAfterLowAccuracyConstraint, SafetyContext
from backend.safety.gate import SafetyGate
from backend.training.model_b_runner import run_episode_model_b
from tests.test_training_runner import FakePatient, FakeResult, SpyAgent, greedy_config, training_config

DIFFICULTY = simulation_example_config()
THRESHOLD = 0.6  # [SIM] example, equal to the Model B LOW threshold
GUARD = NoHarderAfterLowAccuracyConstraint(THRESHOLD)
GATE = SafetyGate(DIFFICULTY, [GUARD])
HARDER = frozenset(a for a in Action if difficulty_direction(a) > 0)
ALL_STATES = [StateSpace(DIFFICULTY).state_at(i) for i in range(StateSpace(DIFFICULTY).size)]


def context(accuracy: float | None) -> SafetyContext:
    return SafetyContext(completed_sets=1, last_target_accuracy=accuracy)


@pytest.mark.parametrize("accuracy", [0.0, 0.3, 0.5999])
@pytest.mark.parametrize("state", ALL_STATES)
def test_low_accuracy_forbids_every_harder_action(state: DifficultyState, accuracy: float) -> None:
    permitted = GATE.permitted_actions(state, context(accuracy))
    assert not permitted & HARDER
    assert Action.KEEP in permitted  # a safe fallback always exists
    # Easier actions that are valid stay available.
    easier_valid = {a for a in valid_actions(state, DIFFICULTY) if difficulty_direction(a) < 0}
    assert easier_valid <= permitted


@pytest.mark.parametrize("accuracy", [0.6, 0.85, 1.0, None])
def test_accuracy_at_or_above_threshold_or_missing_leaves_the_gate_unchanged(accuracy: float | None) -> None:
    plain = SafetyGate(DIFFICULTY)
    for state in ALL_STATES:
        assert GATE.permitted_actions(state, context(accuracy)) == plain.permitted_actions(state, context(accuracy))


def test_review_overrides_a_harder_proposal_after_a_low_set() -> None:
    decision = GATE.review(DifficultyState(2, 1, 1), Action.INCREASE_ANGLE, context(0.2))
    assert decision.overridden
    assert difficulty_direction(decision.executed_action) <= 0


@pytest.mark.parametrize("bad", [0.0, -0.1, 1.5, math.nan, math.inf])
def test_guard_rejects_invalid_thresholds(bad: float) -> None:
    with pytest.raises(ValueError):
        NoHarderAfterLowAccuracyConstraint(bad)


def test_guard_rejects_non_numeric_threshold() -> None:
    with pytest.raises(TypeError):
        NoHarderAfterLowAccuracyConstraint("0.6")  # pyright: ignore[reportArgumentType]  # invalid-input: a string threshold must be rejected


@pytest.mark.parametrize("bad", [-0.01, 1.01, math.nan])
def test_context_rejects_invalid_accuracy(bad: float) -> None:
    with pytest.raises(ValueError):
        SafetyContext(completed_sets=1, last_target_accuracy=bad)


def test_context_accuracy_defaults_to_none() -> None:
    assert SafetyContext(completed_sets=2).last_target_accuracy is None


class LowAccuracyPatient(FakePatient):
    """Completes every set but hits only 1 target in 3 (accuracy below the guard)."""

    def perform_set(self, settings: ExerciseSettings) -> FakeResult:
        result = super().perform_set(settings)
        return FakeResult(replace(result.observation, target_accuracy=0.33))


def test_model_b_runner_never_executes_a_harder_action_after_a_low_set() -> None:
    """Spec section 4.10, functional test 3: repeated misses never lead to a harder exercise."""
    space = ModelBStateSpace(DIFFICULTY)
    explore = replace(greedy_config(), epsilon=EpsilonSchedule(1.0, 1.0, 0.0))  # fully random agent
    for seed in range(20):
        agent = SpyAgent(space.size, NUMBER_OF_ACTIONS, explore, np.random.default_rng(seed))
        log, _ = run_episode_model_b(
            agent, LowAccuracyPatient(), GATE, training_config(), simulation_example_performance_config(), 0
        )
        assert log.steps
        for step in log.steps:
            assert difficulty_direction(step.executed_action) <= 0
        # Bootstrap masks of non-terminal steps exclude harder actions too.
        for call in agent.calls:
            if call["next_mask"] is not None:
                assert not any(call["next_mask"][action_index(a)] for a in HARDER)


# --- D-055: no easier action after a high-accuracy set ----------------------------------------------

from backend.safety.constraints import NoEasierAfterHighAccuracyConstraint  # noqa: E402

HIGH = NoEasierAfterHighAccuracyConstraint(0.9)
BOTH = SafetyGate(DIFFICULTY, [GUARD, HIGH])
EASIER = frozenset(a for a in Action if difficulty_direction(a) < 0)


@pytest.mark.parametrize("accuracy", [0.9, 0.95, 1.0])
@pytest.mark.parametrize("state", ALL_STATES)
def test_high_accuracy_forbids_every_easier_action(state: DifficultyState, accuracy: float) -> None:
    permitted = BOTH.permitted_actions(state, context(accuracy))
    assert not permitted & EASIER
    assert Action.KEEP in permitted
    harder_valid = {a for a in valid_actions(state, DIFFICULTY) if difficulty_direction(a) > 0}
    assert harder_valid <= permitted


@pytest.mark.parametrize("accuracy", [0.6, 0.75, 0.8999])
def test_middle_accuracy_leaves_both_directions_open(accuracy: float) -> None:
    plain = SafetyGate(DIFFICULTY)
    for state in ALL_STATES:
        assert BOTH.permitted_actions(state, context(accuracy)) == plain.permitted_actions(state, context(accuracy))


def test_high_guard_without_accuracy_permits_everything() -> None:
    for state in ALL_STATES:
        assert BOTH.permitted_actions(state, context(None)) == SafetyGate(DIFFICULTY).permitted_actions(state, context(None))


@pytest.mark.parametrize("bad", [0.0, 1.5, math.nan])
def test_high_guard_rejects_invalid_thresholds(bad: float) -> None:
    with pytest.raises(ValueError):
        NoEasierAfterHighAccuracyConstraint(bad)


def test_review_overrides_an_easier_proposal_after_a_high_set() -> None:
    decision = BOTH.review(DifficultyState(2, 1, 1), Action.DECREASE_ANGLE, context(1.0))
    assert decision.overridden and difficulty_direction(decision.executed_action) >= 0
