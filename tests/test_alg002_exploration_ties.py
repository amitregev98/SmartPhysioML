"""ALG-002: epsilon-greedy statistics, the epsilon schedule and its triggers, and tie-breaking (PLAN 5.5, 5.6).

Bounds are fixed in advance: |count - n p| <= 5 sqrt(n p (1 - p)) per action and a chi-square statistic below
the critical value at alpha = 1e-4. Existing coverage cited, not repeated: draw order
(tests/test_q_learning.py), Model A decay triggers (tests/test_training_runner.py: once per successful
episode, EVERY_EPISODE, first-set quit), Model B frozen run (tests/test_model_b.py).
"""

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState
from backend.core.performance import PerformanceLevel, simulation_example_performance_config
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import EpsilonDecayTrigger
from experiments.mdp_validation import chi_square_critical, guard_mask
from experiments.q_learning_usefulness import make_gate, training_config
from experiments.version1 import V1_PRIOR_PATH

ROOT = Path(__file__).resolve().parents[1]


def frequencies(eps: float, n: int, seed: int) -> np.ndarray:
    """Counts of 40 000 draws in a state with 4 allowed actions (unique greedy = 1) and one forbidden maximum."""
    ag = QLearningAgent(1, 5, QLearningConfig(0.1, 0.9, EpsilonSchedule(eps)), np.random.default_rng(seed))
    ag.load_q_table(np.array([[0.0, 2.0, 1.0, 1.0, 5.0]]))
    m = np.array([True, True, True, True, False])
    counts = np.zeros(5, dtype=int)
    for _ in range(n):
        counts[ag.select_action(0, m)] += 1
    return counts


@pytest.mark.parametrize("eps", [0.05, 0.3, 0.9, 1.0])
def test_epsilon_greedy_frequencies(eps: float) -> None:
    """P(greedy) = 1 - eps + eps/k and P(other allowed) = eps/k, k = 4 (exploration includes the greedy action)."""
    n = 40_000
    counts = frequencies(eps, n, seed=int(eps * 100))
    probs = np.full(4, eps / 4)
    probs[1] += 1 - eps
    assert counts[4] == 0
    for c, p in zip(counts[:4], probs):
        assert abs(c - n * p) <= 5 * math.sqrt(n * p * (1 - p))
    chi2 = float(((counts[:4] - n * probs) ** 2 / (n * probs)).sum())
    assert chi2 < chi_square_critical(1e-4, 3)


def test_epsilon_zero_never_explores() -> None:
    counts = frequencies(0.0, 5000, seed=1)
    assert counts.tolist() == [0, 5000, 0, 0, 0]


def test_schedule_values() -> None:
    schedule = spec_example_config().epsilon
    for k in (0, 1, 300, 30_000):
        expected = max(0.0, 0.9 * 0.9999**k)
        assert abs(schedule.value(k) - expected) <= 1e-15 * expected
    assert schedule.value(300) == pytest.approx(0.8734, abs=1e-4)
    assert schedule.value(30_000) == pytest.approx(0.0448, abs=1e-4)
    # C-5: sum_k 0.9 * 0.9999^k = 0.9 / (1 - 0.9999) = 9000 (finite total exploration; not GLIE)
    assert 0.9 / (1 - 0.9999) == pytest.approx(9000.0, rel=1e-9)


@dataclass(frozen=True)
class _Obs:
    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


@dataclass(frozen=True)
class _Played:
    observation: _Obs


class ScriptedPatient:
    """Completes every set with accuracy 0.8, except that it quits in set `quit_at` (1-based; None = never)."""

    def __init__(self, quit_at: int | None) -> None:
        self.quit_at = quit_at
        self.set_number = 0

    def start_session(self) -> None:
        self.set_number = 0

    def perform_set(self, settings) -> _Played:  # noqa: ANN001
        self.set_number += 1
        reps = settings.required_repetitions
        if self.set_number == self.quit_at:
            return _Played(_Obs(reps, 1, False, True, 0.0, 0.5, 3.0))
        return _Played(_Obs(reps, reps, True, False, 0.8, 0.7, 3.0 * reps))


@pytest.mark.parametrize(
    "quit_at, trigger, learn, expected",
    [
        (None, EpsilonDecayTrigger.SUCCESSFUL_EPISODE, True, 1),  # completed session -> +1
        (3, EpsilonDecayTrigger.SUCCESSFUL_EPISODE, True, 0),  # quit in a later set -> 0
        (1, EpsilonDecayTrigger.SUCCESSFUL_EPISODE, True, 0),  # first-set quit -> 0 (default)
        (1, EpsilonDecayTrigger.EVERY_EPISODE, True, 1),  # first-set quit -> +1 with EVERY_EPISODE
        (3, EpsilonDecayTrigger.EVERY_EPISODE, True, 1),
        (None, EpsilonDecayTrigger.SUCCESSFUL_EPISODE, False, 0),  # frozen run never decays
        (None, EpsilonDecayTrigger.EVERY_EPISODE, False, 0),
    ],
)
def test_model_b_decay_triggers(quit_at: int | None, trigger: EpsilonDecayTrigger, learn: bool, expected: int) -> None:
    config = replace(training_config(), epsilon_decay_trigger=trigger)
    ag = QLearningAgent(ModelBStateSpace(config.difficulty).size, 7, spec_example_config(), np.random.default_rng(4))
    run_episode_model_b(ag, ScriptedPatient(quit_at), make_gate(False), config, simulation_example_performance_config(), 0,
                        learn=learn, continue_across_sessions=True)
    assert ag.decay_count == expected


def test_random_tie_break_is_uniform_and_reporting_takes_the_lowest_index() -> None:
    """eps = 0, allowed {0, 1, 2, 3}; 0, 1, 2 tie at the maximum and the FORBIDDEN 4 equals it."""
    n = 30_000
    ag = QLearningAgent(1, 5, QLearningConfig(0.1, 0.9, EpsilonSchedule(0.0)), np.random.default_rng(12))
    ag.load_q_table(np.array([[3.0, 3.0, 3.0, 0.0, 3.0]]))
    m = np.array([True, True, True, True, False])
    counts = np.bincount([ag.select_action(0, m) for _ in range(n)], minlength=5)
    assert counts[3] == 0 and counts[4] == 0
    for c in counts[:3]:
        assert abs(c - n / 3) <= 5 * math.sqrt(n * (1 / 3) * (2 / 3))
    assert float(((counts[:3] - n / 3) ** 2 / (n / 3)).sum()) < chi_square_critical(1e-4, 2)
    assert ag.greedy_action(0, m) == 0
    assert ag.greedy_policy(m[None, :]).tolist() == [0]


def _prior() -> np.ndarray:
    """The version-1 prior (commit 0f1b6f4) that C-3 / F2-4 describe: historical research, experiments/version1.py.
    The deployed version-2 prior is checked in tests/test_version1_pin.py."""
    return np.array(json.loads(V1_PRIOR_PATH.read_text(encoding="utf-8"))["q"])


def test_state_27_of_the_committed_prior_is_an_untrained_tie() -> None:
    """C-3 (R-7a): ((0,2,1), LOW): the guarded mask is {KEEP, DECREASE_REPS}, both Q = 0 exactly.

    Frozen evaluation (`greedy_action`, lowest index) picks KEEP; the app's random tie-break picks each
    with probability 1/2 when it exploits. Documented behaviour (D-038, D-078 Proposed), not a bug.
    """
    config = training_config()
    space = ModelBStateSpace(config.difficulty)
    state = DifficultyState(0, 2, 1)
    assert space.index_of(state, PerformanceLevel.LOW) == 27
    m = guard_mask(state, PerformanceLevel.LOW, config.difficulty)
    assert np.flatnonzero(m).tolist() == [0, 6]
    q = _prior()
    assert q[27, 0] == 0.0 and q[27, 6] == 0.0
    ag = QLearningAgent(180, 7, QLearningConfig(0.1, 0.9, EpsilonSchedule(0.0)), np.random.default_rng(27))
    ag.load_q_table(q)
    assert ag.greedy_action(27, m) == 0
    n = 10_000
    picks = np.bincount([ag.select_action(27, m) for _ in range(n)], minlength=7)
    assert picks[0] + picks[6] == n and abs(picks[0] - n / 2) <= 5 * math.sqrt(n / 4)


def guarded_tie_counts(q: np.ndarray) -> tuple[list[int], list[int]]:
    """States (all 180, guarded masks) whose maximum is an exact tie, and whose top two differ by < 1e-6."""
    config = training_config()
    space = ModelBStateSpace(config.difficulty)
    exact, near = [], []
    for idx in range(space.size):
        m = guard_mask(*space.state_at(idx), config.difficulty)
        values = np.sort(q[idx][m])[::-1]
        if len(values) > 1:
            if values[0] == values[1]:
                exact.append(idx)
            elif values[0] - values[1] < 1e-6:
                near.append(idx)
    return exact, near


def test_tie_and_near_tie_counts_of_the_prior() -> None:
    """Structural assertion only: state 27 is an exact tie (the counts are recorded in IMPLEMENTATION.md)."""
    exact, near = guarded_tie_counts(_prior())
    assert 27 in exact
    assert len(exact) + len(near) <= 180
