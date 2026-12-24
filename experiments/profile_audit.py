"""ALG-003E Part 2: audit of the six synthetic patient profiles (SIMULATION-ONLY, [SIM]).

Every profile value is a simulation setting with no clinical or literature source
(`backend/simulation/profiles.py` l.3-5). This module documents each of the 13 parameters
(mathematical role with its line in `backend/simulation/patient.py`, quoted source or
"assumption, no source", expected effect) and checks with controlled computations whether each
profile behaves as it is named (PLAN §5.3). It changes no profile value (DR-5).

Tools: the exact set kernel of `experiments/mdp_validation.py` (`exact_session_outcomes`,
`capacity_nodes`, Gauss-Hermite over the day factor) and, only where the kernel has no closed form,
Monte Carlo with the real `SyntheticPatient` (seed family 32).

It also holds the kernel-based one-step reward helpers used by `experiments/root_causes.py` (E3).

Run:  .venv\\Scripts\\python.exe -m experiments.profile_audit [--quick] [--out-dir DIR]
Out:  results/alg003e/profiles/{profile_parameters.csv, profile_maps.csv, claims.csv, claims.json,
      band_map_set1.svg, timing.csv}   (results/ is git-ignored)
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from backend.core.actions import Action
from backend.core.difficulty import DifficultyConfig, DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import PerformanceLevel, PerformanceProxyConfig, simulation_example_performance_config
from backend.core.transitions import apply_action
from backend.reward.set_reward import ChallengeShapingConfig, RewardConfig, challenge_score
from backend.rl.spaces import StateSpace
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, PatientProfile, get_profile
from experiments.console import use_utf8_output
from experiments.mdp_validation import (
    QUADRATURE_NODES,
    capacity_nodes,
    exact_session_outcomes,
    exact_set_outcome,
    normal_cdf,
    poisson_binomial_pmf,
)
from experiments.svg_plot import BarGroup, bar_chart, write_svg

ROOT = Path(__file__).resolve().parents[1]
PATIENT_FILE = ROOT / "backend" / "simulation" / "patient.py"
DEFAULT_OUT_DIR = Path("results") / "alg003e" / "profiles"
BANNER = "SIMULATION-ONLY [SIM]. Synthetic profiles, not patient models; no clinical meaning."
MASTER_SEED = 2026
FAMILY_MC = 32  # Monte Carlo family of ALG-003E (PLAN §4.2)
FAMILY_BOOTSTRAP = 33
SETS = 5  # sets per session of the evaluation protocol (experiments/train_agent.py DEFAULT_SETS_PER_SESSION)
TOLERANCE = 1e-12
ASSUMPTION = "assumption, no source"

# ----------------------------------------------------------------------------------------------
# Sources that exist (quoted verbatim; PLAN §5.1). Nothing else is cited.
# ----------------------------------------------------------------------------------------------

SOURCES: dict[str, dict[str, str]] = {
    "S-A": {
        "where": "backend/simulation/profiles.py l.3-5",
        "quote": "The values were chosen only so that the profiles span the example difficulty configuration "
        "(D-027). They come from no clinical data and no literature, and they must never be presented as "
        "clinical values.",
    },
    "S-B": {
        "where": "docs/RESEARCH_NOTES.md §6 l.105-108",
        "quote": "No number comes from clinical data or literature, and none may be presented as a clinical "
        "value. The method (hand-defined probabilistic user models for developing the algorithm) is "
        "supported by Tsiakas §5; no value is.",
    },
    "S-C": {
        "where": "docs/DECISIONS.md D-032",
        "quote": "all profile values are [SIM] and not clinical; evaluation stays model-based.",
    },
    "S-D": {
        "where": "workflow/tasks/DEV-004/PLAN.md §4.5 l.244-249",
        "quote": "`limited` struggles above 60 deg and often quits at 150 deg; `intermediate` handles up to "
        "about 90-120 deg; `advanced` handles 150 deg; `fatigue_sensitive` degrades over long sets; "
        "`gradually_improving` moves from `limited`-like toward `intermediate`-like capacity over about 8 "
        "sessions; `variable` differs strongly between sessions.",
    },
    "S-E": {
        "where": "docs/RESEARCH_NOTES.md §6.4 item 4",
        "quote": "Profile parameters are fixed before any reward function or agent exists (DEV-005+).",
    },
}


@dataclass(frozen=True)
class ParameterSpec:
    """One simulator parameter: code name, symbol, role, the patient.py expression that uses it."""

    field: str
    symbol: str
    role: str
    snippet: str  # an exact substring of backend/simulation/patient.py (its line is looked up)
    sources: tuple[str, ...]
    effect: str


PARAMETERS: tuple[ParameterSpec, ...] = (
    ParameterSpec("reach_capacity_deg", "A0", "C_n = (A0 + g n) exp(sigma_day delta_n); A_k = C_n (1 - kappa F); d_k = theta / A_k; aim = min(theta, A_k)",
                  "capacity = (p.reach_capacity_deg + p.improvement_per_session_deg * n)", ("S-A", "S-D"),
                  "theta > A_k gives a systematic error theta - A_k (lower accuracy), strain d_k - 1 (quit risk) and time x d_k"),
    ParameterSpec("precision_sd_deg", "sigma", "spread of the reached angle: e_k = aim + sigma (1 + nu F) z", "reached = aim + p.precision_sd_deg", ("S-A",),
                  "per-repetition hit 2 Phi(tau / (sigma (1 + nu F))) - 1 when capacity does not bind; sets the zone level at which the 0.6-0.9 band is met"),
    ParameterSpec("fatigue_per_rep", "phi", "F <- min(1, F + phi d_k) after each repetition", "fatigue + p.fatigue_per_rep * demand", ("S-A", "S-D"),
                  "fatigue growth per repetition; drives kappa, nu and strain"),
    ParameterSpec("recovery_between_sets", "rho", "F <- (1 - rho) F before sets 2..N", "(1.0 - p.recovery_between_sets) * self._fatigue", ("S-A", "S-D"),
                  "carry-over of fatigue to later sets (set-index dependence)"),
    ParameterSpec("reach_loss_at_full_fatigue", "kappa", "A_k = C_n (1 - kappa F)", "(1.0 - p.reach_loss_at_full_fatigue * fatigue)", ("S-A",),
                  "capacity loss with fatigue: late-set accuracy loss and strain"),
    ParameterSpec("noise_increase_at_full_fatigue", "nu", "sd = sigma (1 + nu F)", "(1.0 + p.noise_increase_at_full_fatigue * fatigue)", ("S-A",),
                  "precision loss with fatigue; identical in all profiles, so profile contrasts never exercise it"),
    ParameterSpec("improvement_per_session_deg", "g", "C_n uses A0 + g n, n = sessions started", "p.improvement_per_session_deg * n", ("S-D",),
                  "exogenous linear capacity growth across sessions"),
    ParameterSpec("session_variability_sd", "sigma_day", "C_n = ... exp(sigma_day delta_n); sd(log C_n) = sigma_day", "p.session_variability_sd * delta", ("S-D",),
                  "day-to-day capacity factor"),
    ParameterSpec("seconds_per_rep", "T0", "t_k = T0 max(1, d_k) (1 + F) exp(sigma_T z_t)", "p.seconds_per_rep", ("S-A",),
                  "time per repetition; the reward's 4 s / 12 s thresholds lie on this scale (circularity caveat)"),
    ParameterSpec("time_noise_sd", "sigma_T", "lognormal time factor exp(sigma_T z_t)", "p.time_noise_sd * z_time", ("S-A",),
                  "time variability; E[exp(sigma_T z)] = exp(sigma_T^2 / 2)"),
    ParameterSpec("quality_noise_sd", "sigma_q", "q_k = clip(exp(-s_k) + sigma_q z_q, 0, 1)", "p.quality_noise_sd * z_quality", ("S-A",),
                  "noise of the movement-quality proxy (reward quality term only)"),
    ParameterSpec("quit_strain_tolerance", "s*", "p_k = min(1, lambda max(0, s_k - s*))", "max(0.0, strain - p.quit_strain_tolerance)", ("S-A",),
                  "strain tolerated before any quit risk"),
    ParameterSpec("quit_rate", "lambda", "p_k = min(1, lambda max(0, s_k - s*))", "min(1.0, p.quit_rate *", ("S-A",),
                  "quit probability per unit of excess strain; identical in all profiles"),
)


def role_line(snippet: str) -> int:
    """1-based line of `backend/simulation/patient.py` that contains `snippet` (ValueError if none)."""
    for number, line in enumerate(PATIENT_FILE.read_text(encoding="utf-8").splitlines(), start=1):
        if snippet in line:
            return number
    raise ValueError(f"snippet not found in patient.py: {snippet!r}")


def parameter_rows() -> list[dict[str, object]]:
    """One row per parameter: values of the six profiles read from `get_profile`, role, line, sources."""
    profiles = [get_profile(name) for name in PROFILE_NAMES]
    rows: list[dict[str, object]] = []
    for spec in PARAMETERS:
        values = {name: getattr(profile, spec.field) for name, profile in zip(PROFILE_NAMES, profiles)}
        rows.append({
            "symbol": spec.symbol, "field": spec.field, **values,
            "identical_in_all_profiles": len(set(values.values())) == 1,
            "role": spec.role, "role_file_line": f"backend/simulation/patient.py:{role_line(spec.snippet)}",
            "justification_tags": "+".join(spec.sources), "evidence": ASSUMPTION, "expected_effect": spec.effect,
        })
    return rows


# ----------------------------------------------------------------------------------------------
# Exact kernel maps
# ----------------------------------------------------------------------------------------------


def all_difficulties(config: DifficultyConfig | None = None) -> list[DifficultyState]:
    """The 60 difficulties in `StateSpace` order."""
    space = StateSpace(config or simulation_example_config())
    return [space.state_at(i) for i in range(space.size)]


def _rep_demands(profile: PatientProfile, capacity: float, fatigues: Sequence[float], theta: float) -> list[float]:
    return [theta / (capacity * (1.0 - profile.reach_loss_at_full_fatigue * f)) for f in fatigues]


def difficulty_map(
    profile: PatientProfile,
    state: DifficultyState,
    *,
    session_index: int = 0,
    sets: int = SETS,
    nodes: int = QUADRATURE_NODES,
    config: DifficultyConfig | None = None,
    performance: PerformanceProxyConfig | None = None,
) -> dict[str, np.ndarray]:
    """KEEP history at `state` for `sets` sets, integrated over C_n (exact kernel, Gauss-Hermite).

    Returns arrays over set index j = 1..sets: `categories` (sets, 4) = P(quit, LOW, MEDIUM, HIGH | sets
    1..j-1 completed), `fatigue_end` = E[F after set j | set j completed], `time_per_rep` = E[time per
    repetition | set j completed] in closed form T0 max(1, d_k)(1 + F_k) exp(sigma_T^2 / 2), averaged over k.
    """
    config = config or simulation_example_config()
    performance = performance or simulation_example_performance_config()
    settings = config.settings_for(state)
    capacities, weights = capacity_nodes(profile, session_index, nodes)
    joint = np.zeros((sets, 4))
    survival = np.zeros(sets)
    completed_weight = np.zeros(sets)
    fatigue_num = np.zeros(sets)
    time_num = np.zeros(sets)
    time_factor = math.exp(profile.time_noise_sd**2 / 2.0)
    for capacity, weight in zip(capacities, weights):
        reached = 1.0
        for j, outcome in enumerate(exact_session_outcomes(profile, float(capacity), [settings] * sets, performance)):
            joint[j] += weight * reached * outcome.as_array()
            survival[j] += weight * reached
            done = weight * reached * outcome.completion
            completed_weight[j] += done
            fatigue_num[j] += done * outcome.fatigue_end
            demands = _rep_demands(profile, float(capacity), outcome.terms.fatigue, settings.target_angle_deg)
            per_rep = [profile.seconds_per_rep * max(1.0, d) * (1.0 + f) * time_factor for d, f in zip(demands, outcome.terms.fatigue)]
            time_num[j] += done * math.fsum(per_rep) / len(per_rep)
            reached *= outcome.completion
    safe = np.where(survival > 0.0, survival, 1.0)
    done_safe = np.where(completed_weight > 0.0, completed_weight, 1.0)
    return {
        "categories": np.where(survival[:, None] > 0.0, joint / safe[:, None], 0.0),
        "reach": survival,
        "fatigue_end": np.where(completed_weight > 0.0, fatigue_num / done_safe, np.nan),
        "time_per_rep": np.where(completed_weight > 0.0, time_num / done_safe, np.nan),
    }


def outcome_map(profile: PatientProfile, *, session_index: int = 0, sets: int = SETS, nodes: int = QUADRATURE_NODES) -> np.ndarray:
    """Array (60, sets, 4): P(quit, LOW, MEDIUM, HIGH) per difficulty and set index (KEEP history)."""
    return np.stack([difficulty_map(profile, d, session_index=session_index, sets=sets, nodes=nodes)["categories"] for d in all_difficulties()])


# ----------------------------------------------------------------------------------------------
# One-step expected reward of the next set (E3 of root_causes; PLAN §4.3)
# ----------------------------------------------------------------------------------------------


def expected_clipped_normal(mu: float, sigma: float) -> float:
    """E[clip(mu + sigma Z, 0, 1)], Z ~ N(0, 1), in closed form; sigma = 0 gives clip(mu, 0, 1)."""
    if sigma == 0.0:
        return min(1.0, max(0.0, mu))
    a, b = -mu / sigma, (1.0 - mu) / sigma
    return mu * (normal_cdf(b) - normal_cdf(a)) + sigma * (_normal_pdf(a) - _normal_pdf(b)) + (1.0 - normal_cdf(b))


def _normal_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def exact_completed_terms(
    profile: PatientProfile, capacity: float, fatigue_start: float, settings: ExerciseSettings, challenge: ChallengeShapingConfig | None,
    performance: PerformanceProxyConfig | None = None,
) -> dict[str, float]:
    """Exact parts of the next set for a given capacity and starting fatigue (no Monte Carlo).

    p_complete = prod(1 - q_k); challenge_completed = p_complete * sum_k pmf(k) g(k / R);
    quality_completed = p_complete * mean_k E[clip(exp(-s_k) + sigma_q Z, 0, 1)].
    `challenge` is a ChallengeShapingConfig or None (then the challenge term is 0).
    """
    performance = performance or simulation_example_performance_config()
    outcome = exact_set_outcome(profile, capacity, fatigue_start, settings, performance)
    terms = outcome.terms
    r = settings.required_repetitions
    pmf = poisson_binomial_pmf(terms.hit_probabilities)
    g = 0.0 if challenge is None else math.fsum(pmf[k] * challenge_score(k / r, challenge) for k in range(r + 1))
    demands = _rep_demands(profile, capacity, terms.fatigue, settings.target_angle_deg)
    strains = [max(0.0, d - 1.0) + f for d, f in zip(demands, terms.fatigue)]
    quality = math.fsum(expected_clipped_normal(math.exp(-s), profile.quality_noise_sd) for s in strains) / r
    return {"p_complete": outcome.completion, "challenge_completed": outcome.completion * g,
            "quality_completed": outcome.completion * quality}


def conditional_capacity(
    profile: PatientProfile, settings: ExerciseSettings, decision: int, level: PerformanceLevel, *,
    session_index: int = 0, nodes: int = QUADRATURE_NODES, performance: PerformanceProxyConfig | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Capacity nodes, normalised weights and F at the start of set t+1 for decision t at level p.

    Pre-registered approximation (PLAN §4.3 E3): sets 1..t were played at `settings` (KEEP history);
    the weights condition on sets 1..t completed and set t at level p. Returns (C_i, w_i, F_i, reach)
    with reach = P(sets 1..t completed and set t at level p) under that history (w sums to 1, or all 0).
    """
    performance = performance or simulation_example_performance_config()
    capacities, prior = capacity_nodes(profile, session_index, nodes)
    weights = np.zeros(len(capacities))
    fatigue = np.zeros(len(capacities))
    for i, capacity in enumerate(capacities):
        outcomes = exact_session_outcomes(profile, float(capacity), [settings] * decision, performance)
        reach = math.prod(o.completion for o in outcomes[:-1])
        weights[i] = prior[i] * reach * outcomes[-1].as_array()[1 + level.value]
        fatigue[i] = (1.0 - profile.recovery_between_sets) * outcomes[-1].fatigue_end
    total = float(weights.sum())
    return capacities, (weights / total if total > 0.0 else weights), fatigue, total


def simulate_next_set(
    profile: PatientProfile, capacities: np.ndarray, fatigue_start: np.ndarray, settings: ExerciseSettings,
    draws: dict[str, np.ndarray],
) -> dict[str, np.ndarray]:
    """Vectorised replay of `SyntheticPatient.perform_set` for given capacities (nodes) and shared draws.

    `draws` holds arrays (D, 10) named u, z_error, z_quality, z_time. Returns arrays (nodes, D): performed
    m, hits, quality sum and time sum. Fatigue is deterministic given C while the patient continues, so it
    is one value per node; quit draws are compared with the same p_k as the simulator.
    """
    theta, tau, r = settings.target_angle_deg, settings.target_zone_tolerance_deg, settings.required_repetitions
    cap = capacities[:, None]
    fatigue = fatigue_start[:, None].astype(np.float64)
    shape = (len(capacities), draws["u"].shape[0])
    alive = np.ones(shape, dtype=bool)
    performed = np.zeros(shape)
    hits = np.zeros(shape)
    quality = np.zeros(shape)
    seconds = np.zeros(shape)
    for k in range(r):
        effective = cap * (1.0 - profile.reach_loss_at_full_fatigue * fatigue)
        demand = theta / effective
        strain = np.maximum(0.0, demand - 1.0) + fatigue
        quit_probability = np.minimum(1.0, profile.quit_rate * np.maximum(0.0, strain - profile.quit_strain_tolerance))
        alive = alive & ~(draws["u"][None, :, k] < quit_probability)
        aim = np.minimum(theta, effective)
        reached = aim + profile.precision_sd_deg * (1.0 + profile.noise_increase_at_full_fatigue * fatigue) * draws["z_error"][None, :, k]
        hit = np.abs(reached - theta) <= tau
        q = np.clip(np.exp(-strain) + profile.quality_noise_sd * draws["z_quality"][None, :, k], 0.0, 1.0)
        t = profile.seconds_per_rep * np.maximum(1.0, demand) * (1.0 + fatigue) * np.exp(profile.time_noise_sd * draws["z_time"][None, :, k])
        performed += alive
        hits += alive & hit
        quality += np.where(alive, q, 0.0)
        seconds += np.where(alive, t, 0.0)
        fatigue = np.minimum(1.0, fatigue + profile.fatigue_per_rep * demand)
    return {"performed": performed, "hits": hits, "quality": quality, "seconds": seconds}


def reward_terms(outcome: dict[str, np.ndarray], required: int, last_set: bool, changed: bool, config: RewardConfig) -> dict[str, np.ndarray]:
    """Per-draw reward terms of `backend.reward.reward_for_step`, vectorised (cross-checked in tests)."""
    m = outcome["performed"]
    some = m > 0
    safe_m = np.where(some, m, 1.0)
    accuracy = np.where(some, outcome["hits"] / safe_m, 0.0)
    quality = np.where(some, outcome["quality"] / safe_m, 0.0)
    per_rep = np.where(some, outcome["seconds"] / safe_m, 0.0)
    ok, zero = config.time_score.full_score_seconds_per_rep, config.time_score.zero_score_seconds_per_rep
    time_part = np.where(per_rep <= ok, 1.0, np.where(per_rep >= zero, 0.0, np.clip((zero - per_rep) / (zero - ok), 0.0, 1.0)))
    time_part = np.where(some, time_part, 0.0)
    completed = m == required
    challenge = np.zeros_like(accuracy)
    if config.challenge is not None:
        values, inverse = np.unique(accuracy, return_inverse=True)
        scores = np.array([challenge_score(float(v), config.challenge) for v in values])
        challenge = np.where(some, config.challenge.weight * scores[inverse].reshape(accuracy.shape), 0.0)
    terms = {
        "accuracy": config.accuracy_weight * accuracy,
        "quality": config.movement_quality_weight * quality,
        "time": config.time_weight * time_part,
        "completion": config.completion_weight * m / required,
        "bonus": np.where(completed & last_set, config.session_completion_bonus, 0.0),
        "challenge": challenge,
        "quit_penalty": np.where(completed, 0.0, -config.quit_penalty),
        "change_cost": np.full(m.shape, -config.change_cost if changed else 0.0),
    }
    total = np.zeros(m.shape)
    for values in terms.values():
        total = total + values
    terms["total"] = total
    return terms


def mc_draws(rng: np.random.Generator, count: int) -> dict[str, np.ndarray]:
    """Shared draws (count, 10): u, z_error, z_quality, z_time (common random numbers across actions)."""
    return {"u": rng.random((count, 10)), "z_error": rng.standard_normal((count, 10)),
            "z_quality": rng.standard_normal((count, 10)), "z_time": rng.standard_normal((count, 10))}


@dataclass(frozen=True)
class StepRewards:
    """`reach` = P(the conditioning event); `cells[(reward name, action name)]` = mean terms, se, gain, gain_se."""

    reach: float
    cells: dict[tuple[str, str], dict[str, float]]


def expected_step_rewards(
    profile: PatientProfile, state: DifficultyState, level: PerformanceLevel, decision: int, actions: Sequence[Action],
    reward_configs: dict[str, RewardConfig], *, rng: np.random.Generator, draws: int = 4000, nodes: int = QUADRATURE_NODES,
    session_index: int = 0, sets: int = SETS, config: DifficultyConfig | None = None,
) -> StepRewards:
    """One-step expected reward of the next set (t+1) for every action, per reward config.

    Conditioning as in `conditional_capacity`; the next set is replayed with `simulate_next_set` on shared
    draws (common random numbers across actions and nodes). Returns {"reach": P(state), "cells": {(name,
    action): {term: mean, "se": se_total, "gain": mean(total - total_KEEP), "gain_se": se}}}.
    """
    config = config or simulation_example_config()
    capacities, weights, fatigue, reach = conditional_capacity(profile, config.settings_for(state), decision, level,
                                                               session_index=session_index, nodes=nodes)
    shared = mc_draws(rng, draws)
    cells: dict[tuple[str, str], dict[str, float]] = {}
    if reach <= 0.0:
        return StepRewards(reach, cells)
    last = decision + 1 == sets
    per_draw: dict[tuple[str, str], np.ndarray] = {}
    for action in actions:
        nxt = apply_action(state, action, config)
        settings = config.settings_for(nxt)
        outcome = simulate_next_set(profile, capacities, fatigue, settings, shared)
        for name, reward in reward_configs.items():
            terms = reward_terms(outcome, settings.required_repetitions, last, action is not Action.KEEP, reward)
            row = {term: float(weights @ values.mean(axis=1)) for term, values in terms.items()}
            values = weights @ terms["total"]  # (D,): per-draw total integrated over the nodes
            row["se"] = float(values.std(ddof=1) / math.sqrt(draws))
            row["p_quit"] = float(weights @ (outcome["performed"] < settings.required_repetitions).mean(axis=1))
            per_draw[(name, action.name)] = values
            cells[(name, action.name)] = row
    for (name, action_name), values in per_draw.items():
        keep = per_draw.get((name, Action.KEEP.name))
        if keep is not None:
            diff = values - keep
            cells[(name, action_name)]["gain"] = float(diff.mean())
            cells[(name, action_name)]["gain_se"] = float(diff.std(ddof=1) / math.sqrt(draws))
    return StepRewards(reach, cells)


# ----------------------------------------------------------------------------------------------
# Claim checks (PLAN §5.3)
# ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ClaimResult:
    """One profile claim with its numbers and verdict."""

    claim_id: str
    claim: str
    method: str
    kind: str
    verdict: str
    values: dict[str, object]


def _ok(categories: np.ndarray) -> float:
    """P(completed and accuracy >= 0.6) = P(MEDIUM) + P(HIGH) of a (4,) category row."""
    return float(categories[2] + categories[3])


def _settings(angle: int, zone: int, reps: int) -> DifficultyState:
    return DifficultyState(angle, zone, reps)


def _total_variation(a: np.ndarray, b: np.ndarray) -> float:
    return 0.5 * float(np.abs(a - b).sum())


def compute_maps(nodes: int) -> dict[str, list[dict[str, np.ndarray]]]:
    """PA-2: the exact map of every profile (session 0), one entry per difficulty in StateSpace order."""
    return {name: [difficulty_map(get_profile(name), d, nodes=nodes) for d in all_difficulties()] for name in PROFILE_NAMES}


def _mc_capacity_exogeneity(patients: int, rng_seed: int) -> tuple[dict[str, object], float, float]:
    """C-gi-3: mean C_n per session index for gradually_improving under fixed_start vs the rule."""
    from dataclasses import replace

    from experiments import root_causes

    pw = root_causes.pretrain_module()
    config = pw.training_config()
    plain = pw.make_gate(config.difficulty, guard=False)
    space = StateSpace(config.difficulty)
    from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config
    from backend.training.evaluation import FixedPolicy, run_policy_episode

    per_policy: dict[str, np.ndarray] = {}
    for name, policy in (("fixed_start", FixedPolicy()), ("rule_baseline", RuleBasedPolicy(simulation_example_rule_config()))):
        capacities = np.zeros((patients, pw.COURSE_SESSIONS))
        for j in range(patients):
            patient = root_causes.CapacityRecorder(SyntheticPatient(get_profile("gradually_improving"), np.random.default_rng([rng_seed, 1, j])))
            state = config.initial_state
            for k in range(pw.COURSE_SESSIONS):
                log = run_policy_episode(policy, patient, plain, replace(config, initial_state=state), k, space=space)
                capacities[j, k] = patient.capacity
                state = pw.final_state(log, state)
        per_policy[name] = capacities
    diff = per_policy["rule_baseline"].mean(axis=1) - per_policy["fixed_start"].mean(axis=1)
    boot = np.random.default_rng([int(np.random.SeedSequence(MASTER_SEED, spawn_key=(FAMILY_BOOTSTRAP, 90)).generate_state(1)[0])])
    idx = boot.integers(0, patients, size=(10000, patients))
    low, high = np.quantile(diff[idx].mean(axis=1), [0.025, 0.975])
    values: dict[str, object] = {
        "patients": patients, "seed_key": f"default_rng([{rng_seed}, 1, j]) (same patient seed under both policies)",
        "mean_C_per_session_fixed": [round(float(x), 4) for x in per_policy["fixed_start"].mean(axis=0)],
        "mean_C_per_session_rule": [round(float(x), 4) for x in per_policy["rule_baseline"].mean(axis=0)],
        "mean_difference_rule_minus_fixed": float(diff.mean()), "ci95": [float(low), float(high)],
    }
    return values, float(low), float(high)


def _mc_between_sessions(patients: int, rng_seed: int, sessions: int = 20) -> tuple[dict[str, object], float, dict[str, object], float]:
    """C-var-1 / C-var-2: KEEP at (2, 1, 1) for whole sessions with the real simulator."""
    config = simulation_example_config()
    settings = config.settings_for(DifficultyState(2, 1, 1))
    out: dict[str, dict[str, np.ndarray]] = {}
    for p_index, name in enumerate(("intermediate", "variable")):
        share = np.zeros(patients)
        quality: list[float] = []
        for j in range(patients):
            patient = SyntheticPatient(get_profile(name), np.random.default_rng([rng_seed, 2, p_index, j]))
            means: list[float] = []
            all_acc: list[float] = []
            for _ in range(sessions):
                patient.start_session()
                acc: list[float] = []
                for _ in range(SETS):
                    result = patient.perform_set(settings)
                    if result.observation.target_accuracy is not None:
                        acc.append(result.observation.target_accuracy)
                    if result.observation.movement_quality is not None and result.latent.set_index == 1:
                        quality.append(result.observation.movement_quality)
                    if not result.observation.completed:
                        break
                if acc:
                    means.append(float(np.mean(acc)))
                    all_acc.extend(acc)
            total = float(np.var(all_acc)) if len(all_acc) > 1 else 0.0
            share[j] = float(np.var(means)) / total if total > 0.0 else 0.0
        out[name] = {"share": share, "quality": np.array(quality)}
    diff = out["variable"]["share"] - out["intermediate"]["share"]
    boot = np.random.default_rng([int(np.random.SeedSequence(MASTER_SEED, spawn_key=(FAMILY_BOOTSTRAP, 91)).generate_state(1)[0])])
    idx = boot.integers(0, patients, size=(10000, patients))
    low, high = np.quantile(diff[idx].mean(axis=1), [0.025, 0.975])
    q_int, q_var = out["intermediate"]["quality"], out["variable"]["quality"]
    qb = np.random.default_rng([int(np.random.SeedSequence(MASTER_SEED, spawn_key=(FAMILY_BOOTSTRAP, 92)).generate_state(1)[0])])
    sd_diffs = []
    for _ in range(2000):
        sd_diffs.append(float(qb.choice(q_var, len(q_var)).std(ddof=1) - qb.choice(q_int, len(q_int)).std(ddof=1)))
    q_low, q_high = np.quantile(sd_diffs, [0.025, 0.975])
    share_values: dict[str, object] = {
        "patients": patients, "sessions": sessions, "difficulty": [2, 1, 1],
        "between_session_share_intermediate": float(out["intermediate"]["share"].mean()),
        "between_session_share_variable": float(out["variable"]["share"].mean()),
        "share_difference_ci95": [float(low), float(high)],
    }
    quality_values: dict[str, object] = {
        "sd_set1_quality_intermediate": float(q_int.std(ddof=1)), "sd_set1_quality_variable": float(q_var.std(ddof=1)),
        "sd_quality_difference_ci95": [float(q_low), float(q_high)], "sessions_per_profile": patients * sessions,
    }
    return share_values, float(low), quality_values, float(q_low)


def claim_checks(*, nodes: int = QUADRATURE_NODES, mc_patients: int = 2000, pa4_courses: int | None = None,
                 maps: dict[str, list[dict[str, np.ndarray]]] | None = None) -> list[ClaimResult]:
    """Run the 15 checks of PLAN §5.3 (verdict rules pre-registered in root_causes preregistration)."""
    maps = maps if maps is not None else compute_maps(nodes)
    states = all_difficulties()
    index = {d.as_tuple(): i for i, d in enumerate(states)}
    lim, inter, adv = get_profile("limited"), get_profile("intermediate"), get_profile("advanced")
    fs, gi = get_profile("fatigue_sensitive"), get_profile("gradually_improving")
    performance = simulation_example_performance_config()
    config = simulation_example_config()
    results: list[ClaimResult] = []

    set1 = {name: np.array([m["categories"][0] for m in maps[name]]) for name in PROFILE_NAMES}
    results.append(ClaimResult("PA-2", "map of every profile", "exact kernel, 80-node Gauss-Hermite over C_n", "exact, descriptive", "descriptive",
                               {"set1_p_medium_max": {n: float(set1[n][:, 2].max()) for n in PROFILE_NAMES},
                                "set1_p_quit_max": {n: float(set1[n][:, 0].max()) for n in PROFILE_NAMES}}))

    q_ge = int(np.sum(set1["limited"][:, 0] >= set1["intermediate"][:, 0] - TOLERANCE))
    ok_le = int(np.sum([_ok(a) <= _ok(b) + TOLERANCE for a, b in zip(set1["limited"], set1["intermediate"])]))
    strict = int(np.sum([(_ok(a) < _ok(b) - TOLERANCE) or (a[0] > b[0] + TOLERANCE) for a, b in zip(set1["limited"], set1["intermediate"])]))
    results.append(ClaimResult("C-lim-1", "limited is weaker than intermediate", "exact, set 1, 60 difficulties", "exact",
                               "behaves as named" if q_ge == 60 and ok_le == 60 else "does not behave as named",
                               {"quit_ge_count": q_ge, "ok_le_count": ok_le, "strict_count": strict, "of": 60}))

    lim60 = {f"zone{z}_reps{r}": _ok(set1["limited"][index[(1, z, r)]]) for z in range(3) for r in range(4)}
    lim90 = {f"zone{z}_reps{r}": _ok(set1["limited"][index[(2, z, r)]]) for z in range(3) for r in range(4)}
    lim150 = {f"zone{z}_reps{r}": float(set1["limited"][index[(4, z, r)]][0]) for z in range(3) for r in range(4)}
    results.append(ClaimResult("C-lim-2", "limited struggles above 60 deg, often quits at 150 deg", "exact, set 1", "exact, descriptive", "descriptive",
                               {"p_ok_60deg": lim60, "p_ok_90deg": lim90, "p_quit_150deg": lim150}))

    c_int = {}
    for angle in (2, 3, 4):
        cats = maps["intermediate"][index[(angle, 1, 1)]]["categories"]
        c_int[f"{config.target_angles_deg[angle]}deg_set1"] = _ok(cats[0])
        c_int[f"{config.target_angles_deg[angle]}deg_set5"] = _ok(cats[4])
    results.append(ClaimResult("C-int", "intermediate handles up to about 90-120 deg", "exact, zone 10 deg, 5 reps, sets 1 and 5 (KEEP history)",
                               "exact, descriptive", "descriptive", {"p_ok": c_int}))

    hit_ok, hit_cells = 0, 0
    for d in states:
        s = config.settings_for(d)
        for f in (0.0, 0.25, 0.5):
            a = exact_set_outcome(adv, adv.reach_capacity_deg, f, s, performance).terms.hit_probabilities[0]
            b = exact_set_outcome(inter, inter.reach_capacity_deg, f, s, performance).terms.hit_probabilities[0]
            hit_cells += 1
            hit_ok += a >= b - TOLERANCE
    max_quit = max(float(m["categories"][:, 0].max()) for m in maps["advanced"])
    results.append(ClaimResult("C-adv-1", "advanced handles 150 deg", "exact: first-rep hit at C = A0 and F in {0, 0.25, 0.5}; integrated P(quit) sets 1..5",
                               "exact", "behaves as named" if hit_ok == hit_cells and max_quit < 1e-6 else "does not behave as named",
                               {"hit_ge_cells": hit_ok, "of": hit_cells, "max_p_quit": max_quit}))

    corner = maps["advanced"][index[(4, 0, 3)]]["categories"][:, 3]
    start = maps["advanced"][index[(2, 1, 1)]]["categories"][:, 3]
    results.append(ClaimResult("C-adv-2", "advanced P(HIGH) at the hardest corner and at the start", "exact, sets 1..5", "exact, descriptive", "descriptive",
                               {"p_high_4_0_3_sets1to5": [float(x) for x in corner], "p_high_2_1_1_sets1to5": [float(x) for x in start]}))

    fs_ge, fs_strict_needed, fs_strict, cells = 0, 0, 0, 0
    for d in states:
        s = config.settings_for(d)
        a = exact_session_outcomes(fs, 110.0, [s] * SETS, performance)
        b = exact_session_outcomes(inter, 110.0, [s] * SETS, performance)
        for oa, ob in zip(a, b):
            cells += 1
            fs_ge += oa.fatigue_end >= ob.fatigue_end - TOLERANCE
            if ob.fatigue_end < 1.0 - TOLERANCE:
                fs_strict_needed += 1
                fs_strict += oa.fatigue_end > ob.fatigue_end + TOLERANCE
    results.append(ClaimResult("C-fs-1", "fatigue_sensitive fatigues faster", "exact at C = 110 (both A0), KEEP history, 60 x 5 cells; phi ratio analytic",
                               "exact (analytic + kernel)",
                               "behaves as named" if fs_ge == cells and fs_strict == fs_strict_needed else "does not behave as named",
                               {"phi_ratio": fs.fatigue_per_rep / inter.fatigue_per_rep, "f_end_ge_cells": fs_ge, "of": cells,
                                "strict_where_intermediate_below_1": fs_strict, "of_strict": fs_strict_needed}))

    eligible, holds, strict_c = 0, 0, 0
    for i in range(len(states)):
        ci = maps["intermediate"][i]["categories"]
        cf = maps["fatigue_sensitive"][i]["categories"]
        if 1.0 - ci[0][0] >= 0.5:
            eligible += 1
            d_int = (1.0 - ci[4][0]) - (1.0 - ci[0][0])
            d_fs = (1.0 - cf[4][0]) - (1.0 - cf[0][0])
            holds += d_fs <= d_int + TOLERANCE
            strict_c += d_fs < d_int - TOLERANCE
    results.append(ClaimResult("C-fs-2", "fatigue_sensitive degrades over long sets",
                               "exact: P(complete set 5 | 1-4 completed) - P(complete set 1), vs intermediate, where intermediate completes set 1 with P >= 0.5",
                               "exact", "behaves as named" if holds == eligible and strict_c >= 1 else "does not behave as named",
                               {"eligible": eligible, "holds": holds, "strict": strict_c}))

    mean_c = [(gi.reach_capacity_deg + gi.improvement_per_session_deg * n) * math.exp(gi.session_variability_sd**2 / 2) for n in range(20)]
    p_ok_n = [_ok(difficulty_map(gi, DifficultyState(2, 1, 1), session_index=n, sets=1, nodes=nodes)["categories"][0]) for n in range(20)]
    increasing = all(b > a for a, b in zip(mean_c, mean_c[1:]))
    nondecreasing = all(b >= a - TOLERANCE for a, b in zip(p_ok_n, p_ok_n[1:]))
    results.append(ClaimResult("C-gi-1", "gradually_improving improves across sessions", "analytic E[C_n]; exact set-1 P(ok) at (2,1,1), n = 0..19",
                               "exact", "behaves as named" if increasing and nondecreasing else "does not behave as named",
                               {"mean_capacity": [round(x, 4) for x in mean_c], "p_ok_2_1_1": [round(x, 6) for x in p_ok_n]}))

    tv = {}
    for d in ((2, 1, 1), (3, 1, 1)):
        a = difficulty_map(gi, DifficultyState(*d), session_index=8, sets=1, nodes=nodes)["categories"][0]
        b = difficulty_map(inter, DifficultyState(*d), session_index=0, sets=1, nodes=nodes)["categories"][0]
        tv[str(d)] = _total_variation(a, b)
    results.append(ClaimResult("C-gi-2", "toward intermediate-like capacity over about 8 sessions", "analytic + exact TV of set-1 kernels",
                               "exact, descriptive", "descriptive",
                               {"n_capacity_110": (110 - gi.reach_capacity_deg) / gi.improvement_per_session_deg,
                                "n_capacity_160": (160 - gi.reach_capacity_deg) / gi.improvement_per_session_deg,
                                "capacity_at_n19": gi.reach_capacity_deg + 19 * gi.improvement_per_session_deg,
                                "tv_gi_n8_vs_intermediate_n0": tv}))

    mc_seed = int(np.random.SeedSequence(MASTER_SEED, spawn_key=(FAMILY_MC, 1)).generate_state(1)[0])
    exo, low, high = _mc_capacity_exogeneity(mc_patients, mc_seed)
    results.append(ClaimResult("C-gi-3", "improvement is exogenous (D-032)", f"MC, {mc_patients} patients per policy, family 32",
                               "MC", "behaves as named" if low <= 0.0 <= high else "does not behave as named", exo))

    share_values, s_low, quality_values, q_low = _mc_between_sessions(mc_patients, mc_seed)
    results.append(ClaimResult("C-var-1", "variable differs strongly between sessions", f"analytic sd(log C_n); MC {mc_patients} patients x 20 sessions at (2,1,1)",
                               "analytic + MC", "behaves as named" if s_low > 0.0 else "does not behave as named",
                               {"sd_log_capacity": {n: get_profile(n).session_variability_sd for n in PROFILE_NAMES}, **share_values}))
    results.append(ClaimResult("C-var-2", "variable has noisier time and quality", "analytic sd(log time) = sigma_T at fixed F; MC sd of set-1 quality",
                               "analytic + MC", "behaves as named" if q_low > 0.0 else "does not behave as named",
                               {"sd_log_time": {n: get_profile(n).time_noise_sd for n in PROFILE_NAMES}, **quality_values}))

    from experiments import root_causes

    pa4 = root_causes.needed_shares(courses=pa4_courses)
    results.append(ClaimResult("PA-4", "needed decisions per profile under fixed_start and the rule (seed 77)", "MC (evaluation protocol)",
                               "MC", "descriptive", pa4))

    identical = {spec.field: len({getattr(get_profile(n), spec.field) for n in PROFILE_NAMES}) == 1 for spec in PARAMETERS}
    results.append(ClaimResult("PA-5", "parameters never contrasted between profiles", "code reading (get_profile)", "code reading",
                               "holds" if identical["noise_increase_at_full_fatigue"] and identical["quit_rate"] else "fails",
                               {"identical_in_all_profiles": [k for k, v in identical.items() if v]}))
    return results


# ----------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: (f"{v:.10g}" if isinstance(v, float) else v) for k, v in row.items()})


def _json_default(value: object) -> object:
    """JSON encoding of numpy scalars and arrays (claims may hold them)."""
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"not JSON serialisable: {type(value).__name__}")


@dataclass(frozen=True)
class AuditResult:
    """Claims and exact maps of one audit run."""

    claims: list[ClaimResult]
    maps: dict[str, list[dict[str, np.ndarray]]]


def run(out_dir: Path, *, quick: bool = False) -> AuditResult:
    """Write the parameter table, the exact maps and the claim checks."""
    started = time.perf_counter()
    timing: list[dict[str, object]] = []
    nodes = 8 if quick else QUADRATURE_NODES
    _write_csv(out_dir / "profile_parameters.csv", parameter_rows())
    t0 = time.perf_counter()
    maps = compute_maps(nodes)
    timing.append({"step": "maps", "seconds": round(time.perf_counter() - t0, 3)})
    rows = []
    states = all_difficulties()
    for name in PROFILE_NAMES:
        for d, m in zip(states, maps[name]):
            for j in range(SETS):
                cats = m["categories"][j]
                rows.append({"label": "SYNTHETIC_NON_CLINICAL", "profile": name, "angle_level": d.target_angle_level, "zone_level": d.target_zone_level,
                             "reps_level": d.repetitions_level, "set_index": j + 1, "reach": float(m["reach"][j]), "p_quit": float(cats[0]),
                             "p_low": float(cats[1]), "p_medium": float(cats[2]), "p_high": float(cats[3]),
                             "fatigue_end_given_completed": float(m["fatigue_end"][j]), "time_per_rep_given_completed": float(m["time_per_rep"][j])})
    _write_csv(out_dir / "profile_maps.csv", rows)
    t0 = time.perf_counter()
    claims = claim_checks(nodes=nodes, mc_patients=40 if quick else 2000, pa4_courses=1 if quick else None, maps=maps)
    timing.append({"step": "claims", "seconds": round(time.perf_counter() - t0, 3)})
    _write_csv(out_dir / "claims.csv", [{"claim_id": c.claim_id, "claim": c.claim, "method": c.method, "kind": c.kind, "verdict": c.verdict,
                                         "values": json.dumps(c.values, sort_keys=True, default=_json_default)} for c in claims])
    (out_dir / "claims.json").write_text(json.dumps({"banner": BANNER, "quick": quick, "nodes": nodes, "sources": SOURCES,
                                                     "claims": [c.__dict__ for c in claims]}, indent=1, sort_keys=True, default=_json_default) + "\n",
                                         encoding="utf-8")
    labels = [f"{d.target_angle_level}{d.target_zone_level}{d.repetitions_level}" for d in states]
    groups = [BarGroup(name, [float(m["categories"][0][2]) for m in maps[name]]) for name in PROFILE_NAMES]
    write_svg(out_dir / "band_map_set1.svg", bar_chart("Set-1 P(MEDIUM band) per difficulty (angle,zone,reps levels) [SIM]", "probability", labels, groups, width=1800))
    timing.append({"step": "total", "seconds": round(time.perf_counter() - started, 3)})
    _write_csv(out_dir / "timing.csv", timing)
    return AuditResult(claims, maps)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Options; `--help` prints this text and writes nothing."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="output folder (default results/alg003e/profiles)")
    parser.add_argument("--quick", action="store_true", help="small node count and Monte Carlo sizes (tests only)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the profile audit."""
    use_utf8_output()
    args = parse_args(argv)
    print(BANNER)
    result = run(args.out_dir, quick=args.quick)
    for claim in result.claims:
        print(f"{claim.claim_id:8s} {claim.verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
