"""MDP validation (ALG-001, Phase 1): exact reference kernel of one simulated set, and measurements.

SIMULATION-ONLY and OPT-IN. Nothing in `backend/` imports this module (D-043), and no default
experiment output depends on it. Every number it produces is a property of the synthetic simulator
and of [SIM] settings; none is a clinical value or a clinical result.

1. Exact reference kernel (used by the tests of ALG-001)
-------------------------------------------------------
Given the session capacity C and the fatigue F at the start of a set, the simulator
(`backend/simulation/patient.py`, `SyntheticPatient.perform_set`; `docs/RESEARCH_NOTES.md` section
6.1) plays R repetitions. For repetition k = 1..R, with F_1 = F:

    A_k  = C (1 - kappa F_k)                       effective capacity
    d_k  = theta / A_k                             relative demand
    s_k  = max(0, d_k - 1) + F_k                   strain
    q_k  = min(1, lam max(0, s_k - s_star))        quit probability BEFORE repetition k
    mu_k = min(theta, A_k) - theta                 mean signed error of the reached angle
    sd_k = sigma (1 + nu F_k)                      its standard deviation
    h_k  = Phi((tau - mu_k) / sd_k) - Phi((-tau - mu_k) / sd_k)     hit probability
    F_{k+1} = min(1, F_k + phi d_k)                (only after a performed repetition)

F_{k+1} does not depend on any random draw, so, GIVEN that the set is completed, F_k is a
deterministic sequence. The quit draw u_k and the error draw z_e are independent, hence

    P(completed)              = prod_k (1 - q_k)
    hits | completed          ~ PoissonBinomial(h_1, ..., h_R)
    P(completed, level = L)   = P(completed) * sum over k with level(k / R) = L of pmf(k)

`level` is `backend.core.performance.performance_level`, so the >= semantics are the code's own.
Between two sets the simulator applies F <- (1 - rho) F; at a session start F = 0 and
C_n = (A0 + g n) exp(sigma_day delta_n), delta_n ~ N(0, 1). `exact_session_outcomes` chains sets for a
GIVEN capacity (use `session_variability_sd = 0` variants or pass C explicitly); the
`*_over_capacity` functions integrate over delta_n with Gauss-Hermite quadrature
(`numpy.polynomial.hermite_e.hermegauss`), which is exact up to the quadrature error.

2. Measurements (descriptive only, no pass/fail): `python -m experiments.mdp_validation`
---------------------------------------------------------------------------------------
[M-3]  history dependence of P(category of set 3 | d, p_2, KEEP) on p_1 (hidden capacity, H-3);
[H-4]  per-profile set-1 kernels at a few difficulties (latent patient type);
[5.6.3] predictive difference inside the MEDIUM level (A = 0.6 versus A = 0.8 at R = 5);
[5.6.4] information about the latent fatigue carried by the time per repetition;
[prior] read-only analysis of `docs/js/model/dyna_q_prior.json`: greedy action over the valid
        actions versus over the guard-permitted actions, and valid pairs with no update.

The difficulty of each Monte Carlo measurement is chosen BEFORE sampling by a deterministic rule on
the exact kernel (largest entropy of the set-1 category for the profile's sigma_day = 0 variant), so
no choice is tuned on a simulated sample. Seeds: every measurement uses
`numpy.random.default_rng([seed, measurement, profile_index, ...])`; bootstrap intervals use
`default_rng([seed, 99, measurement, profile_index])`.

Run (writes only under --out-dir, default results/alg001, git-ignored):

    .venv\\Scripts\\python.exe -m experiments.mdp_validation --seed 2026 --sessions 4000
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyConfig, DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import (
    NUMBER_OF_PERFORMANCE_LEVELS,
    PerformanceLevel,
    PerformanceProxyConfig,
    performance_level,
    simulation_example_performance_config,
)
from backend.core.transitions import valid_actions
from backend.reward import RewardConfig, RewardOutcome, reward_for_step, simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, spec_example_config
from backend.rl.spaces import StateSpace
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetObservation, SetResult, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, PatientProfile, get_profile
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import EpisodeLog, TrainingConfig, run_episode
from experiments.console import use_utf8_output

BANNER = "SIMULATION-ONLY. Descriptive measurements on the synthetic simulator; not clinical results."
DEFAULT_SEED = 2026
DEFAULT_SESSIONS = 4000  # [SIM] Monte Carlo sessions per measurement cell
DEFAULT_BOOTSTRAP = 1000  # bootstrap resamples per interval
DEFAULT_OUT_DIR = Path("results") / "alg001"
QUADRATURE_NODES = 80  # Gauss-Hermite nodes for the integral over delta_n
# Version-1 historical research (commit 0f1b6f4): the version-1 prior, never the deployed one (experiments/version1.py).
PRIOR_PATH = Path(__file__).resolve().parents[1] / "experiments" / "historical" / "v1_dyna_q_prior.json"

# Category order of a set outcome: the quit event first, then the three performance levels.
CATEGORIES = ("QUIT", "LOW", "MEDIUM", "HIGH")
QUIT_CATEGORY = 0

# Difficulties reported in the per-profile kernel table (H-4): easiest-angle, start, two harder cells.
REPORTED_DIFFICULTIES = ((0, 1, 0), (2, 1, 1), (3, 1, 2), (4, 0, 3))


# ----- exact kernel --------------------------------------------------------------------------


def normal_cdf(x: float) -> float:
    """Standard normal distribution function Phi(x) = 0.5 erfc(-x / sqrt(2)) (accurate in both tails)."""
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def _interval_probability(low: float, high: float) -> float:
    """P(low <= Z <= high) for a standard normal Z, low <= high, without cancellation in the tails."""
    if low > 0.0:  # both in the upper tail: difference of upper-tail probabilities
        return 0.5 * (math.erfc(low / math.sqrt(2.0)) - math.erfc(high / math.sqrt(2.0)))
    return 0.5 * (math.erfc(-high / math.sqrt(2.0)) - math.erfc(-low / math.sqrt(2.0)))


def poisson_binomial_pmf(probabilities: Sequence[float]) -> np.ndarray:
    """P(K = k), k = 0..n, for K = sum of independent Bernoulli(p_i). Length n + 1, sums to 1.

    Dynamic programme over the trials (no subtraction, so every entry stays in [0, 1]).
    ValueError for a probability outside [0, 1] or not finite.
    """
    pmf = np.zeros(len(probabilities) + 1, dtype=np.float64)
    pmf[0] = 1.0
    for count, p in enumerate(probabilities, start=1):
        p = float(p)
        if not math.isfinite(p) or not 0.0 <= p <= 1.0:
            raise ValueError(f"probabilities must be in [0, 1], got {p!r}")
        # After `count` trials: pmf_new[k] = pmf[k] (1 - p) + pmf[k - 1] p.
        shifted = np.concatenate(([0.0], pmf[: count]))
        pmf[: count + 1] = pmf[: count + 1] * (1.0 - p) + shifted * p
    return pmf


@dataclass(frozen=True)
class RepetitionTerms:
    """Per-repetition quantities of one set, GIVEN that every earlier repetition was performed."""

    fatigue: tuple[float, ...]  # F_k before repetition k
    quit_probabilities: tuple[float, ...]  # q_k
    hit_probabilities: tuple[float, ...]  # h_k
    fatigue_end: float  # F after the last repetition (if the set is completed)


@dataclass(frozen=True)
class SetOutcomeDistribution:
    """Exact distribution of one set's outcome category, plus the hit distribution given completion."""

    quit: float  # P(the set is not completed) = early termination
    low: float  # P(completed and level LOW)
    medium: float  # P(completed and level MEDIUM)
    high: float  # P(completed and level HIGH)
    fatigue_end: float  # F after the last repetition if completed (deterministic)
    hit_pmf: np.ndarray  # P(k hits | completed), k = 0..R; sums to 1
    terms: RepetitionTerms

    @property
    def completion(self) -> float:
        """P(completed) = prod (1 - q_k)."""
        return self.low + self.medium + self.high

    def as_array(self) -> np.ndarray:
        """[P(quit), P(LOW), P(MEDIUM), P(HIGH)] in `CATEGORIES` order."""
        return np.array([self.quit, self.low, self.medium, self.high], dtype=np.float64)


def repetition_terms(
    profile: PatientProfile, capacity_deg: float, fatigue_start: float, settings: ExerciseSettings
) -> RepetitionTerms:
    """q_k, h_k and F_k of one set for a given capacity and starting fatigue (module docstring)."""
    if not math.isfinite(capacity_deg) or capacity_deg <= 0.0:
        raise ValueError(f"capacity_deg must be finite and > 0, got {capacity_deg!r}")
    if not 0.0 <= fatigue_start <= 1.0:
        raise ValueError(f"fatigue_start must be in [0, 1], got {fatigue_start!r}")
    theta = settings.target_angle_deg
    tau = settings.target_zone_tolerance_deg
    fatigue = float(fatigue_start)
    fatigues: list[float] = []
    quits: list[float] = []
    hits: list[float] = []
    for _ in range(settings.required_repetitions):
        capacity = capacity_deg * (1.0 - profile.reach_loss_at_full_fatigue * fatigue)  # A_k
        demand = theta / capacity  # d_k
        strain = max(0.0, demand - 1.0) + fatigue  # s_k
        quit_probability = min(1.0, profile.quit_rate * max(0.0, strain - profile.quit_strain_tolerance))
        mean_error = min(theta, capacity) - theta  # mu_k <= 0
        spread = profile.precision_sd_deg * (1.0 + profile.noise_increase_at_full_fatigue * fatigue)  # sd_k
        hit = _interval_probability((-tau - mean_error) / spread, (tau - mean_error) / spread)
        fatigues.append(fatigue)
        quits.append(quit_probability)
        hits.append(hit)
        fatigue = min(1.0, fatigue + profile.fatigue_per_rep * demand)  # F_{k+1}
    return RepetitionTerms(tuple(fatigues), tuple(quits), tuple(hits), fatigue)


def level_masks(required_repetitions: int, performance: PerformanceProxyConfig) -> np.ndarray:
    """Boolean array (3, R + 1): row L marks the hit counts k with performance_level(k / R) = L."""
    masks = np.zeros((NUMBER_OF_PERFORMANCE_LEVELS, required_repetitions + 1), dtype=bool)
    for hits in range(required_repetitions + 1):
        # The simulator computes the accuracy as hits / performed with performed = R for a completed set.
        masks[performance_level(hits / required_repetitions, performance).value, hits] = True
    return masks


def exact_set_outcome(
    profile: PatientProfile,
    capacity_deg: float,
    fatigue_start: float,
    settings: ExerciseSettings,
    performance: PerformanceProxyConfig,
) -> SetOutcomeDistribution:
    """Exact outcome distribution of one set (quit, LOW, MEDIUM, HIGH) for a given C and starting F."""
    terms = repetition_terms(profile, capacity_deg, fatigue_start, settings)
    completion = math.prod(1.0 - q for q in terms.quit_probabilities)
    pmf = poisson_binomial_pmf(terms.hit_probabilities)
    masks = level_masks(settings.required_repetitions, performance)
    low, medium, high = (completion * math.fsum(pmf[masks[level]]) for level in range(NUMBER_OF_PERFORMANCE_LEVELS))
    return SetOutcomeDistribution(
        quit=1.0 - completion, low=low, medium=medium, high=high,
        fatigue_end=terms.fatigue_end, hit_pmf=pmf, terms=terms,
    )


def exact_session_outcomes(
    profile: PatientProfile,
    capacity_deg: float,
    settings_per_set: Sequence[ExerciseSettings],
    performance: PerformanceProxyConfig,
    *,
    fatigue_start: float = 0.0,
) -> tuple[SetOutcomeDistribution, ...]:
    """Set j's distribution CONDITIONAL on sets 1..j-1 completed, for a fixed capacity.

    `fatigue_start` is F at the start of set 1 (0 at a session start). Between sets F <- (1 - rho) F,
    applied to the deterministic F after a completed set.
    """
    outcomes: list[SetOutcomeDistribution] = []
    fatigue = float(fatigue_start)
    for index, settings in enumerate(settings_per_set):
        if index > 0:
            fatigue = (1.0 - profile.recovery_between_sets) * fatigue
        outcome = exact_set_outcome(profile, capacity_deg, fatigue, settings, performance)
        outcomes.append(outcome)
        fatigue = outcome.fatigue_end
    return tuple(outcomes)


def capacity_nodes(profile: PatientProfile, session_index: int = 0, nodes: int = QUADRATURE_NODES) -> tuple[np.ndarray, np.ndarray]:
    """Capacities C(delta_i) and probability weights w_i (sum 1) of a Gauss-Hermite rule over delta ~ N(0, 1)."""
    base = profile.reach_capacity_deg + profile.improvement_per_session_deg * session_index
    if profile.session_variability_sd == 0.0:
        return np.array([base]), np.array([1.0])
    points, weights = np.polynomial.hermite_e.hermegauss(nodes)
    weights = weights / weights.sum()  # the probabilists' rule integrates exp(-x^2/2); normalise to N(0, 1)
    return base * np.exp(profile.session_variability_sd * points), weights


def session_outcomes_over_capacity(
    profile: PatientProfile,
    settings_per_set: Sequence[ExerciseSettings],
    performance: PerformanceProxyConfig,
    *,
    session_index: int = 0,
    nodes: int = QUADRATURE_NODES,
) -> np.ndarray:
    """Array (sets, 4): set j's category distribution conditional on sets 1..j-1 completed, averaged over C_n.

    P(set j = c | earlier completed) = E[P(earlier completed | C) P(set j = c | C)] / E[P(earlier completed | C)].
    """
    capacities, weights = capacity_nodes(profile, session_index, nodes)
    joint = np.zeros((len(settings_per_set), len(CATEGORIES)))
    survival = np.zeros(len(settings_per_set))
    for capacity, weight in zip(capacities, weights):
        reached = 1.0  # P(sets 1..j-1 completed | C)
        for j, outcome in enumerate(exact_session_outcomes(profile, float(capacity), settings_per_set, performance)):
            joint[j] += weight * reached * outcome.as_array()
            survival[j] += weight * reached
            reached *= outcome.completion
    # A set that is reached with probability 0 has no conditional distribution: report zeros.
    safe = np.where(survival > 0.0, survival, 1.0)
    return np.where(survival[:, None] > 0.0, joint / safe[:, None], 0.0)


def chi_square_survival(statistic: float, degrees_of_freedom: int) -> float:
    """P(X >= x) for a chi-square variable with an integer number of degrees of freedom (closed forms).

    Even df = 2m:  exp(-x/2) * sum_{k=0}^{m-1} (x/2)^k / k!
    Odd df = 2m+1: erfc(sqrt(x/2)) + exp(-x/2) * sum_{k=1}^{m} (x/2)^(k-1/2) / Gamma(k + 1/2)
    """
    if degrees_of_freedom < 1:
        raise ValueError(f"degrees_of_freedom must be >= 1, got {degrees_of_freedom}")
    if statistic <= 0.0:
        return 1.0
    half = statistic / 2.0
    if degrees_of_freedom % 2 == 0:
        return math.exp(-half) * math.fsum(half**k / math.factorial(k) for k in range(degrees_of_freedom // 2))
    terms = (half ** (k - 0.5) / math.gamma(k + 0.5) for k in range(1, (degrees_of_freedom - 1) // 2 + 1))
    return math.erfc(math.sqrt(half)) + math.exp(-half) * math.fsum(terms)


def chi_square_critical(alpha: float, degrees_of_freedom: int) -> float:
    """The x with P(X >= x) = alpha, by bisection on `chi_square_survival` (decreasing in x)."""
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    low, high = 0.0, 1.0
    while chi_square_survival(high, degrees_of_freedom) > alpha:
        high *= 2.0
    for _ in range(200):
        middle = 0.5 * (low + high)
        if chi_square_survival(middle, degrees_of_freedom) > alpha:
            low = middle
        else:
            high = middle
    return 0.5 * (low + high)


def total_variation(first: np.ndarray, second: np.ndarray) -> float:
    """Total-variation distance 0.5 * sum |p - q| of two distributions on the same categories."""
    return 0.5 * float(np.abs(np.asarray(first, dtype=np.float64) - np.asarray(second, dtype=np.float64)).sum())


def entropy(distribution: np.ndarray) -> float:
    """Shannon entropy in nats (0 log 0 = 0)."""
    positive = distribution[distribution > 0.0]
    return float(-(positive * np.log(positive)).sum())


# ----- empirical Model B kernel ---------------------------------------------------------------


def empirical_model_b_kernel(logs: Iterable[EpisodeLog], n_states: int) -> dict[tuple[int, int], np.ndarray]:
    """Counts of the logged next Model B state per (state index, executed action index).

    Every logged step counts, including quit steps (their next index is (f(d, a), LOW)). Divide a row by
    its sum to get the empirical P(s' | s, a).
    """
    counts: dict[tuple[int, int], np.ndarray] = {}
    for log in logs:
        for step in log.steps:
            key = (step.state_index, step.executed_action.value)
            row = counts.setdefault(key, np.zeros(n_states, dtype=np.int64))
            row[step.next_state_index] += 1
    return counts


# ----- reference MDP R4: a patient whose observation does not depend on the settings -----------


@dataclass(frozen=True)
class ConstantObservation:
    """A completed set with fixed accuracy, quality and time per repetition (R4; test settings, [SIM])."""

    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


@dataclass(frozen=True)
class ConstantPlayed:
    """What `perform_set` returns: the runners read only `observation`."""

    observation: ConstantObservation


class ConstantPatient:
    """Never quits; every set is completed with the same accuracy, quality and seconds per repetition.

    With a reward whose session bonus is 0, the reward of every step is r0 - c [a != KEEP] for every
    state and set index, so the optimal values are known in closed form (reference MDP R4).
    """

    def __init__(self, accuracy: float = 0.8, quality: float = 0.7, seconds_per_repetition: float = 3.0) -> None:
        self.accuracy = accuracy
        self.quality = quality
        self.seconds_per_repetition = seconds_per_repetition

    def start_session(self) -> None:
        """Nothing to reset."""

    def perform_set(self, settings: ExerciseSettings) -> ConstantPlayed:
        reps = settings.required_repetitions
        return ConstantPlayed(ConstantObservation(reps, reps, True, False, self.accuracy, self.quality,
                                                  self.seconds_per_repetition * reps))


def r4_reward_config() -> RewardConfig:
    """[SIM] test reward of R4: the default weights, session bonus 0 and change cost 0.25 (as in D-050)."""
    return replace(simulation_example_reward_config(), session_completion_bonus=0.0, change_cost=0.25)


def r4_descriptive(seed: int, sessions: int = 2000) -> dict[str, object]:
    """R4 (b) and (c), descriptive: Model B with D-052 and Model A with a terminal last step.

    Both use the ConstantPatient (accuracy 0.8 = MEDIUM, so no guard fires), the R4 reward, epsilon = 1
    (uniform exploration) and N = 5. Model B (D-052 on, Dyna-Q n = 100, then 60000 extra planning
    updates): every step bootstraps, Q*(s, KEEP) = r0 / (1 - gamma), Q*(s, change) = Q*(s, KEEP) - c.
    Model A (D-023, Q-Learning): the last step is terminal and the set index is hidden, so the learned
    values mix CONTINUE and terminal targets (F-1); KEEP need not be greedy everywhere.
    """
    config = simulation_example_config()
    reward = r4_reward_config()
    patient = ConstantPatient()
    r0 = reward_for_step(patient.perform_set(config.settings_for(DifficultyState(2, 1, 1))).observation,
                         RewardOutcome.CONTINUE, reward).total
    cost = reward.change_cost
    discount = spec_example_config().discount
    explore = replace(spec_example_config(), epsilon=EpsilonSchedule(initial=1.0))
    training = TrainingConfig(difficulty=config, reward=reward, initial_state=DifficultyState(2, 1, 1),
                              sets_per_session=5, episodes=1)
    gate = SafetyGate(config)
    space = StateSpace(config)
    result: dict[str, object] = {"r0": r0, "change_cost": cost, "sessions": sessions}

    agent_b = DynaQAgent(space.size * NUMBER_OF_PERFORMANCE_LEVELS, len(Action), explore, DynaQConfig(planning_steps=100),
                         np.random.default_rng([seed, 41]), np.random.default_rng([seed, 42]))
    state = training.initial_state
    for episode in range(sessions // 4):  # Dyna-Q is slower per step; a quarter of the sessions suffices
        log, _ = run_episode_model_b(agent_b, patient, gate, replace(training, initial_state=state),
                                     simulation_example_performance_config(), episode, continue_across_sessions=True)
        state = log.steps[-1].next_state
    agent_b.plan(60000)
    q_b = agent_b.q_table
    errors = [abs(q_b[s, a] - (r0 / (1 - discount) - (cost if a else 0.0))) for s, a in agent_b.observed_pairs]
    result["model_b_d052"] = {"observed_pairs": len(errors), "max_abs_error": round(max(errors), 4)}

    agent_a = QLearningAgent(space.size, len(Action), explore, np.random.default_rng([seed, 43]))
    state = training.initial_state
    for episode in range(sessions):
        log = run_episode(agent_a, patient, gate, replace(training, initial_state=state), episode)
        state = log.steps[-1].next_state
    counts = agent_a.update_counts
    masks = np.array([valid_mask(s, config) for s in space])
    greedy = agent_a.greedy_policy(masks)
    well = [i for i in range(space.size) if (counts[i][masks[i]] >= 20).all()]
    not_keep = [space.state_at(i).as_tuple() for i in well if greedy[i] != Action.KEEP.value]
    result["model_a_terminal_last_step"] = {
        "well_visited_states": len(well), "states_where_greedy_is_not_keep": not_keep,
        "q_keep_range": [round(float(q), 3) for q in (agent_a.q_table[well, 0].min(), agent_a.q_table[well, 0].max())],
        "infinite_horizon_q_keep": round(r0 / (1 - discount), 3), "four_step_q_keep": round(r0 * (1 - discount**4) / (1 - discount), 3),
    }
    return result


# ----- measurements (descriptive) -------------------------------------------------------------


def category_of(observation: SetObservation, performance: PerformanceProxyConfig) -> int:
    """0 = quit (early termination), 1 + level otherwise (`CATEGORIES` order)."""
    if observation.early_termination:
        return QUIT_CATEGORY
    return 1 + performance_level(observation.target_accuracy, performance).value


def no_variability(profile: PatientProfile) -> PatientProfile:
    """[SIM] test variant: the same profile with sigma_day = 0 (capacity exactly A0 + g n)."""
    return replace(profile, session_variability_sd=0.0)


def most_mixed_difficulty(profile: PatientProfile, config: DifficultyConfig, performance: PerformanceProxyConfig,
                          *, repetitions_level: int | None = None) -> DifficultyState:
    """The difficulty with the largest entropy of the exact set-1 category (sigma_day = 0 variant).

    A deterministic selection rule applied before any sampling. Ties go to the lowest state index.
    """
    variant = no_variability(profile)
    best: tuple[float, DifficultyState] | None = None
    n_angle, n_zone, n_reps = config.level_counts
    for a in range(n_angle):
        for z in range(n_zone):
            for r in range(n_reps):
                if repetitions_level is not None and r != repetitions_level:
                    continue
                state = DifficultyState(a, z, r)
                outcome = exact_set_outcome(variant, variant.reach_capacity_deg, 0.0, config.settings_for(state), performance)
                value = entropy(outcome.as_array())
                if best is None or value > best[0] + 1e-12:
                    best = (value, state)
    assert best is not None
    return best[1]


def _distribution(categories: np.ndarray) -> np.ndarray:
    return np.bincount(categories, minlength=len(CATEGORIES)) / max(len(categories), 1)


def _bootstrap_tv(first: np.ndarray, second: np.ndarray, rng: np.random.Generator, resamples: int) -> tuple[float, float]:
    """Percentile 95 % interval of the TV between two category samples (resampled within each group)."""
    values = np.empty(resamples)
    for i in range(resamples):
        a = first[rng.integers(len(first), size=len(first))]
        b = second[rng.integers(len(second), size=len(second))]
        values[i] = total_variation(_distribution(a), _distribution(b))
    low, high = np.percentile(values, [2.5, 97.5])
    return float(low), float(high)


def _keep_sessions(profile: PatientProfile, settings: ExerciseSettings, sets: int, sessions: int,
                   rng: np.random.Generator) -> list[list[SetResult]]:
    """Play `sessions` fresh sessions at a fixed difficulty (KEEP every decision); return the set results."""
    results = []
    for _ in range(sessions):
        patient = SyntheticPatient(profile, rng)
        patient.start_session()
        played: list[SetResult] = []
        for _ in range(sets):
            result = patient.perform_set(settings)
            played.append(result)
            if result.observation.early_termination:
                break
        results.append(played)
    return results


def measure_history_dependence(profile_index: int, seed: int, sessions: int, resamples: int,
                               config: DifficultyConfig, performance: PerformanceProxyConfig) -> dict[str, object]:
    """M-3: P(category of set 3 | d, p_2, KEEP) split by p_1 = HIGH versus not, per p_2 level."""
    profile = get_profile(PROFILE_NAMES[profile_index])
    state = most_mixed_difficulty(profile, config, performance)
    settings = config.settings_for(state)
    played = _keep_sessions(profile, settings, 3, sessions, np.random.default_rng([seed, 3, profile_index]))
    rows = [(category_of(s[0].observation, performance), category_of(s[1].observation, performance),
             category_of(s[2].observation, performance)) for s in played if len(s) == 3]
    boot = np.random.default_rng([seed, 99, 3, profile_index])
    splits = []
    for p2 in (1, 2, 3):  # p_2 = LOW, MEDIUM, HIGH (category index)
        high = np.array([c3 for c1, c2, c3 in rows if c2 == p2 and c1 == 3], dtype=np.int64)
        other = np.array([c3 for c1, c2, c3 in rows if c2 == p2 and c1 in (1, 2)], dtype=np.int64)
        if len(high) < 100 or len(other) < 100:
            splits.append({"p2": CATEGORIES[p2], "n_prev_high": len(high), "n_prev_not_high": len(other),
                           "note": "fewer than 100 in a group: not reported"})
            continue
        low_ci, high_ci = _bootstrap_tv(high, other, boot, resamples)
        splits.append({
            "p2": CATEGORIES[p2], "n_prev_high": len(high), "n_prev_not_high": len(other),
            "next_given_prev_high": _distribution(high).round(4).tolist(),
            "next_given_prev_not_high": _distribution(other).round(4).tolist(),
            "tv": round(total_variation(_distribution(high), _distribution(other)), 4),
            "tv_ci95": [round(low_ci, 4), round(high_ci, 4)],
        })
    return {"profile": profile.name, "difficulty": state.as_tuple(), "sessions": sessions, "splits": splits}


def measure_profile_kernels(config: DifficultyConfig, performance: PerformanceProxyConfig) -> dict[str, object]:
    """H-4: exact set-1 category distribution (integrated over C_n) per profile at the reported difficulties."""
    table: dict[str, object] = {}
    for levels in REPORTED_DIFFICULTIES:
        settings = config.settings_for(DifficultyState(*levels))
        per_profile = {name: session_outcomes_over_capacity(get_profile(name), [settings], performance)[0]
                       for name in PROFILE_NAMES}
        largest = max(
            (total_variation(per_profile[a], per_profile[b]), a, b)
            for i, a in enumerate(PROFILE_NAMES) for b in PROFILE_NAMES[i + 1 :]
        )
        table[str(levels)] = {
            "per_profile": {name: dist.round(4).tolist() for name, dist in per_profile.items()},
            "largest_pairwise_tv": [round(largest[0], 4), largest[1], largest[2]],
        }
    return table


def measure_within_medium(profile_index: int, seed: int, sessions: int, resamples: int,
                          config: DifficultyConfig, performance: PerformanceProxyConfig) -> dict[str, object]:
    """5.6 item 3: at R = 5 (MEDIUM = {0.6, 0.8}), P(category of set 3 | p_2 = MEDIUM) split by A_2."""
    profile = get_profile(PROFILE_NAMES[profile_index])
    state = most_mixed_difficulty(profile, config, performance, repetitions_level=1)
    settings = config.settings_for(state)
    played = _keep_sessions(profile, settings, 3, sessions, np.random.default_rng([seed, 4, profile_index]))
    lower, upper = [], []
    for sets in played:
        if len(sets) < 3:
            continue
        accuracy = sets[1].observation.target_accuracy
        if accuracy is None or performance_level(accuracy, performance) is not PerformanceLevel.MEDIUM:
            continue
        target = lower if accuracy < 0.7 else upper
        target.append(category_of(sets[2].observation, performance))
    result: dict[str, object] = {"profile": profile.name, "difficulty": state.as_tuple(), "sessions": sessions,
                                 "n_accuracy_0_6": len(lower), "n_accuracy_0_8": len(upper)}
    if len(lower) >= 100 and len(upper) >= 100:
        a, b = np.array(lower, dtype=np.int64), np.array(upper, dtype=np.int64)
        result.update({
            "next_given_0_6": _distribution(a).round(4).tolist(),
            "next_given_0_8": _distribution(b).round(4).tolist(),
            "tv": round(total_variation(_distribution(a), _distribution(b)), 4),
            "tv_ci95": [round(v, 4) for v in _bootstrap_tv(a, b, np.random.default_rng([seed, 99, 4, profile_index]), resamples)],
        })
    else:
        result["note"] = "fewer than 100 in a group: not reported"
    return result


def measure_time_fatigue(profile_index: int, seed: int, sessions: int, resamples: int,
                         config: DifficultyConfig) -> dict[str, object]:
    """5.6 item 4: Pearson r between log(time per repetition of set j / of set 1) and the latent F_start(j)."""
    profile = get_profile(PROFILE_NAMES[profile_index])
    state = DifficultyState(2, 1, 1)  # the experiments' initial difficulty [SIM]
    played = _keep_sessions(profile, config.settings_for(state), 5, sessions, np.random.default_rng([seed, 5, profile_index]))
    xs, ys = [], []
    for sets in played:
        first = sets[0].observation
        if first.early_termination:
            continue
        base = first.completion_time_s / first.completed_repetitions
        for result in sets[1:]:
            observation = result.observation
            if observation.early_termination:
                break
            xs.append(math.log(observation.completion_time_s / observation.completed_repetitions / base))
            ys.append(result.latent.fatigue_start)
    x, y = np.array(xs), np.array(ys)
    if len(x) < 3 or float(np.std(y)) == 0.0:
        return {"profile": profile.name, "pairs": len(x), "note": "not enough variation"}
    rng = np.random.default_rng([seed, 99, 5, profile_index])
    boot = np.empty(resamples)
    for i in range(resamples):
        index = rng.integers(len(x), size=len(x))
        boot[i] = float(np.corrcoef(x[index], y[index])[0, 1])
    low, high = np.percentile(boot, [2.5, 97.5])
    return {"profile": profile.name, "difficulty": state.as_tuple(), "pairs": len(x),
            "pearson_r": round(float(np.corrcoef(x, y)[0, 1]), 4), "r_ci95": [round(float(low), 4), round(float(high), 4)]}


def guard_mask(state: DifficultyState, level: PerformanceLevel, config: DifficultyConfig) -> np.ndarray:
    """Mask of the run-time gate (level bounds + D-048 + D-055 with thresholds equal to the Model B levels).

    With equal thresholds the guards depend on the accuracy only through p (tested in tests/test_mdp_model_b.py):
    LOW removes every harder action, HIGH every easier action, MEDIUM removes nothing.
    """
    mask = np.zeros(len(Action), dtype=bool)
    for action in valid_actions(state, config):
        direction = difficulty_direction(action)
        if level is PerformanceLevel.LOW and direction > 0:
            continue
        if level is PerformanceLevel.HIGH and direction < 0:
            continue
        mask[action.value] = True
    return mask


def valid_mask(state: DifficultyState, config: DifficultyConfig) -> np.ndarray:
    mask = np.zeros(len(Action), dtype=bool)
    for action in valid_actions(state, config):
        mask[action.value] = True
    return mask


def _greedy(row: np.ndarray, mask: np.ndarray) -> int:
    """Lowest allowed index that maximises the row (the rule of `QLearningAgent.greedy_action`)."""
    return int(np.flatnonzero(mask & (row == row[mask].max()))[0])


def analyse_prior(prior: dict[str, object], config: DifficultyConfig) -> dict[str, object]:
    """Read-only analysis of the shipped prior (F-8, PLAN 5.7): mask mismatch and untrained valid pairs."""
    q = np.asarray(prior["q"], dtype=np.float64)
    counts = np.asarray(prior["updateCounts"], dtype=np.int64)
    n_angle, n_zone, n_reps = config.level_counts
    states = [DifficultyState(a, z, r) for a in range(n_angle) for z in range(n_zone) for r in range(n_reps)]
    differ, valid_pairs, zero_pairs, untrained_permitted_states = [], 0, [], []
    for index_a, state in enumerate(states):
        valid = valid_mask(state, config)
        for level in PerformanceLevel:
            index_b = index_a * NUMBER_OF_PERFORMANCE_LEVELS + level.value
            permitted = guard_mask(state, level, config)
            if _greedy(q[index_b], valid) != _greedy(q[index_b], permitted):
                differ.append(index_b)
            valid_pairs += int(valid.sum())
            zero_pairs.extend((index_b, int(a)) for a in np.flatnonzero(valid & (counts[index_b] == 0)))
            if not (counts[index_b][permitted] > 0).any():
                untrained_permitted_states.append(index_b)
    return {
        "q_shape": list(q.shape), "q_min": round(float(q.min()), 3), "q_max": round(float(q.max()), 3),
        "states_where_greedy_over_valid_differs_from_greedy_over_permitted": len(differ),
        "those_states": differ,
        "valid_pairs": valid_pairs,
        "valid_pairs_with_zero_updates": [list(pair) for pair in zero_pairs],
        "states_whose_permitted_actions_are_all_untrained": untrained_permitted_states,
    }


def exact_examples(config: DifficultyConfig, performance: PerformanceProxyConfig) -> dict[str, object]:
    """Worked numbers for the specification (sigma_day = 0 variants, KEEP at (2, 1, 1), 5 sets)."""
    settings = config.settings_for(DifficultyState(2, 1, 1))
    examples: dict[str, object] = {}
    for name in ("intermediate", "fatigue_sensitive", "limited"):
        variant = no_variability(get_profile(name))
        sets = exact_session_outcomes(variant, variant.reach_capacity_deg, [settings] * 5, performance)
        examples[name] = {
            "per_set_given_earlier_completed": [s.as_array().round(6).tolist() for s in sets],
            "fatigue_start_per_set": [round(s.terms.fatigue[0], 6) for s in sets],
        }
    return examples


def run(seed: int, sessions: int, resamples: int) -> dict[str, object]:
    """All measurements; returns a JSON-serialisable report."""
    config = simulation_example_config()
    performance = simulation_example_performance_config()
    report: dict[str, object] = {
        "banner": BANNER, "seed": seed, "sessions": sessions, "bootstrap": resamples,
        "categories": list(CATEGORIES),
        "exact_examples": exact_examples(config, performance),
        "history_dependence_M3": [measure_history_dependence(PROFILE_NAMES.index(name), seed, sessions, resamples, config, performance)
                                  for name in ("variable", "intermediate", "fatigue_sensitive")],
        "profile_kernels_H4": measure_profile_kernels(config, performance),
        "within_medium_5_6_3": [measure_within_medium(PROFILE_NAMES.index(name), seed, sessions, resamples, config, performance)
                                for name in ("variable", "intermediate")],
        "time_fatigue_5_6_4": [measure_time_fatigue(i, seed, sessions, resamples, config) for i in range(len(PROFILE_NAMES))],
        "reference_mdp_R4_descriptive": r4_descriptive(seed),
    }
    if PRIOR_PATH.is_file():
        report["prior_F8"] = analyse_prior(json.loads(PRIOR_PATH.read_text(encoding="utf-8")), config)
    return report


def main(argv: Sequence[str] | None = None) -> int:
    use_utf8_output()
    parser = argparse.ArgumentParser(description="ALG-001 MDP validation measurements (SIMULATION-ONLY, descriptive).")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="master seed of every generator")
    parser.add_argument("--sessions", type=int, default=DEFAULT_SESSIONS, help="Monte Carlo sessions per cell")
    parser.add_argument("--bootstrap", type=int, default=DEFAULT_BOOTSTRAP, help="bootstrap resamples per interval")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="output directory (git-ignored results/)")
    args = parser.parse_args(argv)
    if args.seed < 0 or args.sessions < 1 or args.bootstrap < 1:
        parser.error("--seed must be >= 0, --sessions and --bootstrap >= 1")
    report = run(args.seed, args.sessions, args.bootstrap)
    text = json.dumps(report, indent=2)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / "mdp_validation.json"
    out.write_text(text + "\n", encoding="utf-8")
    print(BANNER)
    print(text)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
