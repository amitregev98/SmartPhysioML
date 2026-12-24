"""Independent review tests for ALG-001 (Phase 1, MDP validation), review cycle 1.

Written by the Reviewer from `backend/simulation/patient.py` (`perform_set`), the profile table and
the ALG-001 plan, without reusing the Developer's kernel code: the reference kernel below has its own
normal CDF (erf), its own Poisson-binomial (polynomial convolution) and its own level rule on exact
rationals. Everything is [SIM]; nothing here is a clinical value.

Statistical rule (fixed before running): per-category 4-sigma bound |p_hat - p| <= 4 sqrt(p(1-p)/n).
"""

import itertools
import math
from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import simulation_example_performance_config
from backend.core.transitions import valid_actions
from backend.reward import simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import NoEasierAfterHighAccuracyConstraint, NoHarderAfterLowAccuracyConstraint
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, PatientProfile, get_profile
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import TrainingConfig
from experiments import mdp_validation as dev
from tests import test_reference_mdp_learning as dev_ref

CONFIG = simulation_example_config()
PERFORMANCE = simulation_example_performance_config()
MEDIUM_FROM, HIGH_FROM = Fraction(3, 5), Fraction(9, 10)  # the [SIM] thresholds as exact rationals


# ----- an independent reference kernel (order: QUIT, LOW, MEDIUM, HIGH) -------------------------


def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _level(hits: int, repetitions: int) -> int:
    """0 = LOW, 1 = MEDIUM, 2 = HIGH, on exact rationals (the code's >= semantics)."""
    accuracy = Fraction(hits, repetitions)
    return 2 if accuracy >= HIGH_FROM else 1 if accuracy >= MEDIUM_FROM else 0


def _independent_set(profile: PatientProfile, capacity: float, fatigue: float,
                     settings: ExerciseSettings) -> tuple[np.ndarray, float]:
    """Exact [QUIT, LOW, MEDIUM, HIGH] of one set and F after it (if completed), from patient.py."""
    theta, tau, reps = settings.target_angle_deg, settings.target_zone_tolerance_deg, settings.required_repetitions
    survive = 1.0
    polynomial = np.array([1.0])  # generating function of the hit count
    for _ in range(reps):
        a_k = capacity * (1.0 - profile.reach_loss_at_full_fatigue * fatigue)
        demand = theta / a_k
        strain = max(0.0, demand - 1.0) + fatigue
        survive *= 1.0 - min(1.0, profile.quit_rate * max(0.0, strain - profile.quit_strain_tolerance))
        mean = min(theta, a_k)  # reached angle ~ N(mean, sd^2); hit iff |reached - theta| <= tau
        sd = profile.precision_sd_deg * (1.0 + profile.noise_increase_at_full_fatigue * fatigue)
        hit = _phi((theta + tau - mean) / sd) - _phi((theta - tau - mean) / sd)
        polynomial = np.convolve(polynomial, [1.0 - hit, hit])
        fatigue = min(1.0, fatigue + profile.fatigue_per_rep * demand)
    levels = np.zeros(3)
    for hits, probability in enumerate(polynomial):
        levels[_level(hits, reps)] += probability
    return np.concatenate(([1.0 - survive], survive * levels)), fatigue


def _independent_chain(profile: PatientProfile, capacity: float, settings: list[ExerciseSettings]) -> list[np.ndarray]:
    """Set j's distribution given sets 1..j-1 completed; F <- (1 - rho) F between sets, F = 0 at the start."""
    fatigue, out = 0.0, []
    for j, setting in enumerate(settings):
        if j > 0:
            fatigue *= 1.0 - profile.recovery_between_sets
        distribution, fatigue = _independent_set(profile, capacity, fatigue, setting)
        out.append(distribution)
    return out


def _tv(p: np.ndarray, q: np.ndarray) -> float:
    return 0.5 * float(np.abs(p - q).sum())


def _no_day(name: str) -> PatientProfile:
    return replace(get_profile(name), session_variability_sd=0.0)


def test_thresholds_are_the_rationals_used_here() -> None:
    assert PERFORMANCE.medium_from == float(MEDIUM_FROM) and PERFORMANCE.high_from == float(HIGH_FROM)


@pytest.mark.parametrize("name", PROFILE_NAMES)
def test_developer_kernel_equals_the_independent_kernel_everywhere(name: str) -> None:
    """All 60 difficulties x 3 starting fatigues: both derivations agree to 1e-12 (and F_end exactly)."""
    profile = _no_day(name)
    for levels in itertools.product(range(5), range(3), range(4)):
        settings = CONFIG.settings_for(DifficultyState(*levels))
        for fatigue in (0.0, 0.35, 0.8):
            mine, fatigue_end = _independent_set(profile, profile.reach_capacity_deg, fatigue, settings)
            theirs = dev.exact_set_outcome(profile, profile.reach_capacity_deg, fatigue, settings, PERFORMANCE)
            assert np.abs(mine - theirs.as_array()).max() < 1e-12, (levels, fatigue)
            assert fatigue_end == pytest.approx(theirs.fatigue_end, abs=1e-15)


def test_hand_derived_example_intermediate_keep_at_the_start() -> None:
    """By hand: intermediate, (2,1,1) = 90 deg / 10 deg / 5 reps, C = 110, F_1 = 0.
    Rep 1: A = 110, d = 9/11, s = 0 < s* = 0.5 so q = 0; aim = 90 = theta, sd = 5, h_1 = P(|Z| <= 2) = erf(sqrt 2).
    F_2 = 0.02 * 9/11. No repetition reaches s >= 0.5 (s_k = F_k <= 5 * 0.02 < 0.5), so P(quit) = 0.
    HIGH at R = 5 needs 5/5 hits: P(HIGH) = prod h_k."""
    profile = _no_day("intermediate")
    settings = CONFIG.settings_for(DifficultyState(2, 1, 1))
    terms = dev.repetition_terms(profile, 110.0, 0.0, settings)
    assert terms.quit_probabilities == (0.0,) * 5
    assert terms.hit_probabilities[0] == pytest.approx(math.erf(math.sqrt(2.0)), abs=1e-15)
    assert terms.fatigue[1] == pytest.approx(0.02 * 90.0 / 110.0, abs=1e-15)
    fatigue, product = 0.0, 1.0
    for _ in range(5):
        capacity = 110.0 * (1.0 - 0.2 * fatigue)
        product *= math.erf(10.0 / (5.0 * (1.0 + fatigue)) / math.sqrt(2.0))  # aim = theta (90 < A_k)
        fatigue += 0.02 * 90.0 / capacity
    outcome = dev.exact_set_outcome(profile, 110.0, 0.0, settings, PERFORMANCE)
    assert outcome.quit == 0.0
    assert outcome.high == pytest.approx(product, abs=1e-14)
    assert outcome.high == pytest.approx(0.761895, abs=5e-7)  # the number reported in IMPLEMENTATION.md §5


def test_reported_markov_violation_sizes_from_the_independent_kernel() -> None:
    """IMPLEMENTATION.md §11 exact TVs (set index 0.614, history 0.44, improvement 0.91, D-052 0.644/0.077)."""
    keep = CONFIG.settings_for(DifficultyState(2, 1, 1))
    fs = _no_day("fatigue_sensitive")
    chain = _independent_chain(fs, fs.reach_capacity_deg, [keep] * 5)
    assert _tv(chain[1], chain[4]) == pytest.approx(0.614, abs=5e-4)
    easy = [CONFIG.settings_for(DifficultyState(1, 1, 1))] * 2 + [keep] * 2
    hard = [CONFIG.settings_for(DifficultyState(3, 1, 1))] * 2 + [keep] * 2
    gap = _tv(_independent_chain(fs, fs.reach_capacity_deg, easy)[3], _independent_chain(fs, fs.reach_capacity_deg, hard)[3])
    assert gap == pytest.approx(0.44, abs=5e-3)
    gi = _no_day("gradually_improving")
    first, _ = _independent_set(gi, 70.0, 0.0, keep)
    later, _ = _independent_set(gi, 70.0 + 19 * 5.0, 0.0, keep)
    assert _tv(first, later) == pytest.approx(0.91, abs=5e-3)
    for name, expected in (("fatigue_sensitive", 0.644), ("intermediate", 0.077)):
        profile = _no_day(name)
        fatigue = 0.0
        for j in range(5):
            if j:
                fatigue *= 1.0 - profile.recovery_between_sets
            _, fatigue = _independent_set(profile, profile.reach_capacity_deg, fatigue, keep)
        carried, _ = _independent_set(profile, profile.reach_capacity_deg, (1.0 - profile.recovery_between_sets) * fatigue, keep)
        fresh, _ = _independent_set(profile, profile.reach_capacity_deg, 0.0, keep)
        assert _tv(carried, fresh) == pytest.approx(expected, abs=5e-4), name


def test_capacity_quadrature_agrees_with_the_simulator_with_day_to_day_variability() -> None:
    """Not covered by the Developer's tests (they check the quadrature only at sigma_day = 0): the full
    `variable` profile (sigma_day = 0.15), KEEP at (3, 2, 1) for 2 sets; set 2 is conditional on set 1
    completed. 6000 fresh patients, seed [2026, 17]."""
    profile = get_profile("variable")
    settings = CONFIG.settings_for(DifficultyState(3, 2, 1))
    exact = dev.session_outcomes_over_capacity(profile, [settings, settings], PERFORMANCE)
    rng = np.random.default_rng([2026, 17])
    counts = np.zeros((2, 4), dtype=np.int64)
    for _ in range(6000):
        patient = SyntheticPatient(profile, rng)
        patient.start_session()
        for j in range(2):
            observation = patient.perform_set(settings).observation
            counts[j, dev.category_of(observation, PERFORMANCE)] += 1
            if observation.early_termination:
                break
    for j in range(2):
        n = int(counts[j].sum())
        for category in range(4):
            p = float(exact[j, category])
            assert abs(counts[j, category] / n - p) <= 4.0 * math.sqrt(p * (1.0 - p) / n) + 1e-9, (j, category, counts[j], exact[j])


def test_valid_pair_counts_from_a_closed_form() -> None:
    """|Valid| = sum_s (1 + sum_d [l_d < n_d - 1] + [l_d > 0]) = 60 + 2 sum_d (n_d - 1) 60 / n_d = 326; Model B x 3."""
    counts = CONFIG.level_counts
    total = math.prod(counts)
    closed = total + 2 * sum((n - 1) * (total // n) for n in counts)
    assert closed == 326
    assert sum(len(valid_actions(s, CONFIG)) for s in StateSpace(CONFIG)) == closed
    space_b = ModelBStateSpace(CONFIG)
    assert sum(len(valid_actions(space_b.state_at(i)[0], CONFIG)) for i in range(space_b.size)) == 3 * closed == 978


# ----- reference MDPs: an independent value iteration ----------------------------------------


def _vi(n_states: int, n_actions: int, mask: np.ndarray, step: dict[tuple[int, int], tuple[float, int, bool]],
        gamma: float = 0.9) -> np.ndarray:
    q = np.zeros((n_states, n_actions))
    for _ in range(2000):
        new = np.zeros_like(q)
        for (s, a), (r, s2, terminal) in step.items():
            new[s, a] = r if terminal else r + gamma * max(q[s2, b] for b in range(n_actions) if mask[s2, b])
        q = new
    return q


def test_r1_optimum_is_unique_and_equals_the_developer_value_iteration() -> None:
    """R1 from its docstring: line 0..5, KEEP/UP/DOWN, bounds, DOWN forbidden at 3, reward level[s'] - 0.25 [a != KEEP],
    UP at 4 terminal with reward 3, KEEP at 1 truncated (bootstraps)."""
    mask = np.array([[1, 1, 0], [1, 1, 1], [1, 1, 1], [1, 1, 0], [1, 1, 1], [1, 0, 1]], dtype=bool)
    level = (0.0, 0.2, 0.5, 0.6, 1.0, 1.5)
    step = {}
    for s, a in zip(*np.nonzero(mask)):
        s, a = int(s), int(a)
        s2 = s + (0, 1, -1)[a]
        step[(s, a)] = (3.0, s2, True) if (s, a) == (4, 1) else (level[s2] - (0.25 if a else 0.0), s2, False)
    q = _vi(6, 3, mask, step)
    assert np.abs(q - dev_ref.R1_Q)[mask].max() < 1e-9
    for s in range(6):
        values = np.sort(q[s][mask[s]])[::-1]
        assert values[0] - values[1] > 0.2  # a unique greedy action in every state (no tie)
    assert np.array_equal(np.where(mask, q, -np.inf).argmax(axis=1), dev_ref.R1_POLICY)


def test_r3_numbers_by_hand() -> None:
    """By hand (u = 1, 0.7, 0.2; cost 0.1; bonus 3 on ending the 3rd decision in state 2; gamma 0.9):
    optimal from (s=1, t=1): DOWN (0.9), UP (0.6), UP (0.2 - 0.1 + 3 = 3.1): 0.9 + 0.54 + 2.511 = 3.951.
    Best stationary: UP at 1, DOWN at 2 -> 0.1 + 0.9 * 0.6 + 0.81 * 3.1 = 3.151."""
    optimum = float(dev_ref.R3_Q[1 * dev_ref.R3_H][dev_ref.R3_MASKS[1]].max())
    assert optimum == pytest.approx(3.951, abs=1e-12)
    values = [dev_ref._stationary_value(p, 1) for p in itertools.product(*(np.flatnonzero(m).tolist() for m in dev_ref.R3_MASKS))]
    assert max(values) == pytest.approx(3.151, abs=1e-12)
    # The optimal action at base state 1 changes with t: DOWN at t = 1, KEEP at t = 2, UP at t = 3 (unique).
    for t, expected in ((0, 2), (1, 0), (2, 1)):
        row = np.where(dev_ref.R3_AUG_MASKS[3 + t], dev_ref.R3_Q[3 + t], -np.inf)
        ordered = np.sort(row[np.isfinite(row)])[::-1]
        assert int(row.argmax()) == expected and ordered[0] - ordered[1] > 0.05


# ----- D-071: fails loudly BEFORE the bad sample reaches the agent ----------------------------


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
class _PlayedSet:
    observation: _Obs


class _MissingAccuracyAtSet:
    def __init__(self, missing_at: int) -> None:
        self.missing_at, self.sets = missing_at, 0

    def start_session(self) -> None:
        self.sets = 0

    def perform_set(self, settings: ExerciseSettings) -> _PlayedSet:
        self.sets += 1
        reps = settings.required_repetitions
        accuracy = None if self.sets == self.missing_at else 0.8
        return _PlayedSet(_Obs(reps, reps, True, False, accuracy, 0.7, 3.0 * reps))


def test_d071_raises_before_the_agent_learns_from_the_bad_set() -> None:
    gate = SafetyGate(CONFIG, [NoHarderAfterLowAccuracyConstraint(0.6), NoEasierAfterHighAccuracyConstraint(0.9)])
    config = TrainingConfig(difficulty=CONFIG, reward=simulation_example_reward_config(),
                            initial_state=DifficultyState(2, 1, 1), sets_per_session=5, episodes=1)
    agent = DynaQAgent(ModelBStateSpace(CONFIG).size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(planning_steps=5),
                       np.random.default_rng(1), np.random.default_rng(2))
    with pytest.raises(ValueError, match="set 3"):
        run_episode_model_b(agent, _MissingAccuracyAtSet(3), gate, config, PERFORMANCE, 0, continue_across_sessions=True)
    assert agent.real_steps == 1  # only the step into set 2 was learned; nothing from set 3
    assert len(agent.observed_pairs) == 1
