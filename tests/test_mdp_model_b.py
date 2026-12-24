"""ALG-001 Phase 1: Model B state space, successor support, mask and level boundaries (PLAN section 8.2).

Deterministic checks plus short seeded runs of `run_episode_model_b`. Existing coverage that is not
repeated: `tests/test_model_b.py` (index bijection, level boundaries at a few points, runner basics)
and `tests/test_low_accuracy_guard.py` (each guard on its own).
"""

import itertools
import math
from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import (
    NUMBER_OF_PERFORMANCE_LEVELS,
    PerformanceLevel,
    performance_level,
    simulation_example_performance_config,
)
from backend.core.transitions import apply_action, valid_actions
from backend.reward import simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import (
    NoEasierAfterHighAccuracyConstraint,
    NoHarderAfterLowAccuracyConstraint,
    SafetyContext,
)
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import TrainingConfig, make_streams
from experiments.mdp_validation import empirical_model_b_kernel

CONFIG = simulation_example_config()
PERFORMANCE = simulation_example_performance_config()
SPACE_A = StateSpace(CONFIG)
SPACE_B = ModelBStateSpace(CONFIG)
REPETITION_COUNTS = CONFIG.repetition_counts  # (3, 5, 7, 10) [SIM]
MEDIUM_FROM = Fraction(3, 5)  # exact value of the [SIM] threshold 0.6
HIGH_FROM = Fraction(9, 10)  # exact value of the [SIM] threshold 0.9


def _gate(low: float = 0.6, high: float = 0.9) -> SafetyGate:
    return SafetyGate(CONFIG, [NoHarderAfterLowAccuracyConstraint(low), NoEasierAfterHighAccuracyConstraint(high)])


def _training_config(sets: int = 5) -> TrainingConfig:
    return TrainingConfig(
        difficulty=CONFIG, reward=simulation_example_reward_config(), initial_state=DifficultyState(2, 1, 1),
        sets_per_session=sets, episodes=1,
    )


def _accuracy_grid() -> list[float]:
    """0, 1, both thresholds, one ulp on each side of them, and every achievable k / R."""
    grid = {0.0, 1.0, 0.6, 0.9}
    for threshold in (0.6, 0.9):
        grid.add(math.nextafter(threshold, 0.0))
        grid.add(math.nextafter(threshold, 1.0))
    for count in REPETITION_COUNTS:
        grid.update(hits / count for hits in range(count + 1))
    return sorted(grid)


def test_model_b_sizes_and_valid_pair_count() -> None:
    """180 states; 978 = 3 x 326 valid (state, action) pairs; index_B // 3 = index_A, index_B % 3 = p."""
    assert SPACE_B.size == 180
    pairs = 0
    for index in range(SPACE_B.size):
        difficulty, level = SPACE_B.state_at(index)
        assert index // NUMBER_OF_PERFORMANCE_LEVELS == SPACE_A.index_of(difficulty)
        assert index % NUMBER_OF_PERFORMANCE_LEVELS == level.value
        pairs += len(valid_actions(difficulty, CONFIG))
    assert pairs == 978 == 3 * 326


@pytest.mark.parametrize("continue_across_sessions", [False, True])
def test_logged_successors_have_the_model_b_support(continue_across_sessions: bool) -> None:
    """Every logged step: s'_A = f(s_A, a_executed) and p' = level(accuracy of the next set); every
    empirical row P_hat(. | s, a) sums to 1 and lives on at most 3 states (one per level)."""
    streams = make_streams(11)
    agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(planning_steps=0),
                       streams.exploration, streams.planning)
    config = _training_config()
    logs = []
    for gate in (SafetyGate(CONFIG), _gate()):
        for name in PROFILE_NAMES:
            patient = SyntheticPatient(get_profile(name), streams.patient)
            state = config.initial_state
            for episode in range(12):
                log, levels = run_episode_model_b(agent, patient, gate, replace(config, initial_state=state), PERFORMANCE,
                                                  episode, continue_across_sessions=continue_across_sessions)
                logs.append(log)
                if log.steps:
                    state = log.steps[-1].next_state
                    assert len(levels) == len(log.steps) + 1
    steps = [step for log in logs for step in log.steps]
    assert len(steps) > 300
    for step in steps:
        assert step.state_index // 3 == SPACE_A.index_of(step.state)
        expected_next = apply_action(step.state, step.executed_action, CONFIG)
        assert step.next_state == expected_next
        assert step.next_state_index // 3 == SPACE_A.index_of(expected_next)
        assert step.next_state_index % 3 == performance_level(step.observation.target_accuracy, PERFORMANCE).value
    kernel = empirical_model_b_kernel(logs, SPACE_B.size)
    assert sum(int(row.sum()) for row in kernel.values()) == len(steps)
    for (state_index, action_index), row in kernel.items():
        probabilities = row / row.sum()
        assert math.isclose(float(probabilities.sum()), 1.0, abs_tol=1e-12)
        support = set(np.flatnonzero(row).tolist())
        difficulty, _ = SPACE_B.state_at(state_index)
        base = SPACE_A.index_of(apply_action(difficulty, Action(action_index), CONFIG)) * 3
        assert support <= {base, base + 1, base + 2}


def _masks_by_level(gate: SafetyGate) -> list[DifficultyState]:
    """Difficulties where two accuracies of the same level give different permitted sets."""
    broken = []
    for difficulty in SPACE_A:
        seen: dict[PerformanceLevel, frozenset[Action]] = {}
        for accuracy in _accuracy_grid():
            level = performance_level(accuracy, PERFORMANCE)
            permitted = gate.permitted_actions(difficulty, SafetyContext(completed_sets=1, last_target_accuracy=accuracy))
            if seen.setdefault(level, permitted) != permitted:
                broken.append(difficulty)
                break
    return broken


def test_guarded_mask_is_a_function_of_the_model_b_state() -> None:
    """M-5 / H-6: with guard thresholds equal to the level thresholds, the accuracy enters the mask only through p."""
    assert _masks_by_level(_gate(PERFORMANCE.medium_from, PERFORMANCE.high_from)) == []


def test_negative_control_unequal_guard_threshold_breaks_the_property() -> None:
    """D-072: with a test-only guard threshold 0.5 != 0.6 the mask is no longer a function of (s_A, p)."""
    broken = _masks_by_level(_gate(low=0.5, high=0.9))
    assert broken, "the property must fail when the thresholds differ (otherwise the test above is vacuous)"


@pytest.mark.parametrize("repetitions", REPETITION_COUNTS)
def test_levels_and_guards_use_the_same_exact_boundaries(repetitions: int) -> None:
    """For every achievable k / R: the float level equals the level from exact rational comparison, and
    the D-048 guard fires exactly for LOW, the D-055 guard exactly for HIGH."""
    low_guard, high_guard = NoHarderAfterLowAccuracyConstraint(0.6), NoEasierAfterHighAccuracyConstraint(0.9)
    state = DifficultyState(2, 1, 1)
    for hits in range(repetitions + 1):
        exact = Fraction(hits, repetitions)
        expected = (PerformanceLevel.HIGH if exact >= HIGH_FROM
                    else PerformanceLevel.MEDIUM if exact >= MEDIUM_FROM else PerformanceLevel.LOW)
        accuracy = hits / repetitions
        assert performance_level(accuracy, PERFORMANCE) is expected
        context = SafetyContext(completed_sets=1, last_target_accuracy=accuracy)
        low_fires = low_guard.permitted_actions(state, CONFIG, context) != frozenset(Action)
        high_fires = high_guard.permitted_actions(state, CONFIG, context) != frozenset(Action)
        assert low_fires == (expected is PerformanceLevel.LOW)
        assert high_fires == (expected is PerformanceLevel.HIGH)


def test_granularity_of_the_performance_level_per_repetition_count() -> None:
    """F-13: the accuracies in MEDIUM and HIGH per R; HIGH means 'every repetition hit' unless R = 10."""
    expected = {
        3: ({Fraction(2, 3)}, {Fraction(1)}),
        5: ({Fraction(3, 5), Fraction(4, 5)}, {Fraction(1)}),
        7: ({Fraction(5, 7), Fraction(6, 7)}, {Fraction(1)}),
        10: ({Fraction(6, 10), Fraction(7, 10), Fraction(8, 10)}, {Fraction(9, 10), Fraction(1)}),
    }
    assert set(expected) == set(REPETITION_COUNTS)
    for repetitions, (medium, high) in expected.items():
        by_level: dict[PerformanceLevel, set[Fraction]] = {level: set() for level in PerformanceLevel}
        for hits in range(repetitions + 1):
            by_level[performance_level(hits / repetitions, PERFORMANCE)].add(Fraction(hits, repetitions))
        assert by_level[PerformanceLevel.MEDIUM] == medium
        assert by_level[PerformanceLevel.HIGH] == high


# ----- F-6 / D-071 ----------------------------------------------------------------------------


@dataclass(frozen=True)
class _Observation:
    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


@dataclass(frozen=True)
class _Played:
    observation: _Observation


class _NoAccuracyPatient:
    """Stub: completes every set but reports no target accuracy from set `missing_from` on (F-6)."""

    def __init__(self, missing_from: int) -> None:
        self.missing_from = missing_from
        self.sets = 0

    def start_session(self) -> None:
        self.sets = 0

    def perform_set(self, settings: ExerciseSettings) -> _Played:
        self.sets += 1
        reps = settings.required_repetitions
        accuracy = None if self.sets >= self.missing_from else 0.8
        return _Played(_Observation(reps, reps, True, False, accuracy, 0.7, 3.0 * reps))


def test_f6_aliasing_of_a_missing_accuracy_at_component_level() -> None:
    """F-6 (documents the mechanism): None maps to p = LOW, but the guards then permit harder actions,
    unlike any real LOW accuracy. So a completed set without accuracy would break 'mask = function of (s_A, p)'."""
    state = DifficultyState(2, 1, 1)
    gate = _gate()
    assert performance_level(None, PERFORMANCE) is PerformanceLevel.LOW
    none_mask = gate.permitted_actions(state, SafetyContext(completed_sets=1, last_target_accuracy=None))
    low_mask = gate.permitted_actions(state, SafetyContext(completed_sets=1, last_target_accuracy=0.0))
    assert any(difficulty_direction(a) > 0 for a in none_mask)
    assert none_mask != low_mask


@pytest.mark.parametrize("missing_from", [1, 3])
def test_f6_model_b_runner_rejects_a_completed_set_without_accuracy(missing_from: int) -> None:
    """D-071 regression test (fails on the code before ALG-001, which silently used p = LOW with an
    inactive guard): a completed set without accuracy raises ValueError, on set 1 and on a later set."""
    agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(planning_steps=0),
                       np.random.default_rng(1), np.random.default_rng(2))
    with pytest.raises(ValueError, match="no target accuracy"):
        run_episode_model_b(agent, _NoAccuracyPatient(missing_from), _gate(), _training_config(), PERFORMANCE, 0)


def test_f6_quit_set_without_accuracy_is_still_accepted() -> None:
    """The validation is only for completed sets: a quit with 0 repetitions (accuracy None) stays a PATIENT_QUIT."""

    class _QuitOnSetTwo(_NoAccuracyPatient):
        def perform_set(self, settings: ExerciseSettings) -> _Played:
            self.sets += 1
            reps = settings.required_repetitions
            if self.sets == 2:
                return _Played(_Observation(reps, 0, False, True, None, None, 0.0))
            return _Played(_Observation(reps, reps, True, False, 0.8, 0.7, 3.0 * reps))

    agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(planning_steps=0),
                       np.random.default_rng(1), np.random.default_rng(2))
    log, _ = run_episode_model_b(agent, _QuitOnSetTwo(99), _gate(), _training_config(), PERFORMANCE, 0)
    assert len(log.steps) == 1 and log.steps[0].reward_outcome.name == "PATIENT_QUIT"


def test_every_completed_simulated_set_has_an_accuracy() -> None:
    """H-10: SyntheticPatient never produces the F-6 case (A is None iff m = 0), for all six profiles."""
    settings = [CONFIG.settings_for(DifficultyState(*levels)) for levels in itertools.product(range(5), range(3), range(4))]
    for profile_index, name in enumerate(PROFILE_NAMES):
        patient = SyntheticPatient(get_profile(name), np.random.default_rng([7, profile_index]))
        for setting in settings:
            patient.start_session()
            observation = patient.perform_set(setting).observation
            assert (observation.target_accuracy is None) == (observation.completed_repetitions == 0)
            if not observation.early_termination:
                assert observation.target_accuracy is not None
