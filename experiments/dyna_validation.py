"""ALG-003 Phase 3: pre-registered Dyna-Q validation experiments (PLAN §4.3, D-082 Proposed).

OPT-IN and SIMULATION-ONLY. Nothing in `backend/` imports this module. Every profile, threshold, reward and
budget is a [SIM] value; nothing here is a clinical result. Outputs go to `results/alg003/` (git-ignored).

    python -m experiments.dyna_validation --pilot             # E0 timing pilot -> pilot.json
    python -m experiments.dyna_validation                     # full run (needs pilot.json; applies the reduction rule)
    python -m experiments.dyna_validation --smoke --out-dir D # tiny run used by the tests
    python -m experiments.dyna_validation --reanalyse --out-dir results/alg003   # rebuild outputs from raw.pkl, no training

Learners: `ql` (Q-Learning), `last_n{n}` (current Dyna-Q, last-observation model), `emp_n{n}` (empirical
model, `experiments.empirical_dyna`), n in {1, 5, 10, 20, 50, 100}; `empmean_n{n}` (mean-reward variant) only in
E1 (DR-2). Experiments: E1 reference MDPs (ENV-D, ENV-S, ENV-C), E2 simulator learning (SIM-B), E3 changing
patients (SIM-SW, SIM-GI), E4 online from the committed prior (read-only), E5 outlier twins, E6 model
prediction error against the exact set kernel, E7 safety counts, E8 cost. Hypotheses H0..H8 with the decision
rules of PLAN §4.3.5 are evaluated from the recorded CIs. `config.json` is written before any training.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import pickle
import platform
import sys
import time
import zlib
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Any

import numpy as np

from backend.core.actions import difficulty_direction
from backend.core.difficulty import DifficultyState, difficulty_index
from backend.core.performance import PerformanceLevel, performance_level, simulation_example_performance_config
from backend.core.transitions import apply_action
from backend.reward import RewardOutcome, reward_for_step
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, action_at, action_index
from backend.safety.constraints import SafetyContext
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import EpisodeLog, selection_mask
from experiments.analysis import bootstrap_ci, overall_verdict, paired_differences, paired_verdict
from experiments.console import use_utf8_output
from experiments.empirical_dyna import EmpiricalDynaQAgent
from experiments.version1 import V1_PRIOR_PATH
from experiments.mdp_validation import (
    CATEGORIES,
    REPORTED_DIFFICULTIES,
    capacity_nodes,
    exact_session_outcomes,
)
from experiments.q_learning_usefulness import (
    RecordingPatient,
    add_counts,
    completed,
    final_state,
    make_gate,
    metrics_of,
    new_counts,
    session_counts,
    training_config,
)

ROOT = Path(__file__).resolve().parents[1]
BANNER = "SIMULATION-ONLY. [SIM] profiles, reward, thresholds and budgets; synthetic results, not clinical."
TAG = 2003  # spawn-key tag of ALG-003 (disjoint from ALG-002's 2002)
DEFAULT_SEED = 2026
DEFAULT_OUT_DIR = Path("results") / "alg003"
# Version-1 historical research (commit 0f1b6f4): the version-1 prior, never the deployed one (experiments/version1.py).
PRIOR_PATH = V1_PRIOR_PATH
ALPHA, GAMMA = 0.1, 0.9
BUDGETS = (1, 5, 10, 20, 50, 100)
FAMILIES = ("last", "emp")
LEARNERS = ("ql",) + tuple(f"{f}_n{n}" for f in FAMILIES for n in BUDGETS)
E1_LEARNERS = LEARNERS + tuple(f"empmean_n{n}" for n in BUDGETS)
LONG_LEARNERS = ("ql", "last_n10", "last_n100", "emp_n10", "emp_n100")
RESAMPLES = 2000
CAP_MINUTES = 28.0  # the reduction rule stops at a projection <= 28 min (target 30, hard stop 35)
WORKERS = 2
WATCHDOG_FACTOR = 10.0  # D-077 proposal: log any job above 10x its pilot-projected time
REPRESENTATIVE_ACCURACY = {0: 0.3, 1: 0.7, 2: 0.95}  # [SIM] inside LOW / MEDIUM / HIGH, for per-state masks
ONLINE_EPSILON = 0.05  # D-047 item 4 [SIM]
NEEDS_EASIER_BELOW, NEEDS_HARDER_FROM = 0.6, 0.9  # = evaluate_web_agent constants [SIM] (asserted by a test)


# =====================================================================================================
# Settings, reduction rule
# =====================================================================================================


@dataclass(frozen=True)
class Settings:
    """All budgets of one run."""

    e1_seeds: int = 10
    e1_checkpoints: tuple[int, ...] = (100, 300, 1000, 3000)
    e1_episode_cap: int = 30
    e1_c_every: int = 25
    e2_seeds: int = 10
    e2_checkpoints: tuple[int, ...] = (1000, 3000, 10000)
    e2_eval_courses: int = 3
    e2_course_sessions: int = 20
    e2_long: bool = True
    e2_long_budget: int = 30000
    e2_long_seeds: int = 5
    e3_patients: int = 20
    e3_sessions: int = 40
    e3_switch: int = 20
    e4_patients: int = 30
    e4_sessions: int = 20
    e4_checkpoints: tuple[int, ...] = (1, 5, 20)
    e4_eval_sessions: int = 20
    e5_seeds: int = 10
    e5_continue: tuple[int, ...] = (1, 5)
    e6_seeds: int = 10
    e6_sessions: int = 400
    e6_mc_sessions: int = 4000
    e6_n: tuple[int, ...] = (1, 5, 20, 100, 1000)
    profiles: tuple[str, ...] = tuple(PROFILE_NAMES)


FULL = Settings()
SMOKE = Settings(
    e1_seeds=2, e1_checkpoints=(20, 60), e1_episode_cap=10, e1_c_every=10, e2_seeds=2, e2_checkpoints=(40, 80),
    e2_eval_courses=1, e2_course_sessions=3, e2_long=False, e3_patients=2, e3_sessions=8, e3_switch=4, e4_patients=2,
    e4_sessions=3, e4_checkpoints=(1, 3), e4_eval_sessions=3, e5_seeds=1, e5_continue=(1,), e6_seeds=2, e6_sessions=15,
    e6_mc_sessions=40, e6_n=(1, 5), profiles=("limited", "advanced"),
)
REDUCTIONS: tuple[tuple[str, Callable[[Settings], Settings]], ...] = (
    ("(1) drop the optional E2 long cell", lambda s: replace(s, e2_long=False)),
    ("(2) E1 seeds 10 -> 5", lambda s: replace(s, e1_seeds=5)),
    ("(3) E2 seeds 10 -> 7", lambda s: replace(s, e2_seeds=7)),
    ("(4) E3/E4 patients 20/30 -> 15/20", lambda s: replace(s, e3_patients=15, e4_patients=20)),
    ("(5) E2 largest checkpoint 10000 -> 6000", lambda s: replace(s, e2_checkpoints=(1000, 3000, 6000))),
    ("(6) E2 seeds 7 -> 5", lambda s: replace(s, e2_seeds=5)),
)


def project_minutes(pilot: Mapping[str, Any], s: Settings, workers: int = WORKERS) -> dict[str, float]:
    """Projected wall minutes per experiment from the pilot's unit times (linear in the budgets)."""
    u = pilot["units"]
    e1 = u["e1_per_seed_step"] * s.e1_seeds * max(s.e1_checkpoints)
    e2_train = sum(u["e2_train_per_step"][k] for k in LEARNERS) * max(s.e2_checkpoints) * s.e2_seeds
    e2_eval = u["e2_eval_per_session"] * len(LEARNERS) * s.e2_seeds * len(s.e2_checkpoints) * len(s.profiles) * s.e2_eval_courses * s.e2_course_sessions
    e2_long = 0.0
    if s.e2_long:
        e2_long = sum(u["e2_train_per_step"][k] for k in LONG_LEARNERS) * s.e2_long_budget * s.e2_long_seeds
        e2_long += u["e2_eval_per_session"] * len(LONG_LEARNERS) * s.e2_long_seeds * len(s.profiles) * s.e2_eval_courses * s.e2_course_sessions
    e3 = u["e3_per_patient"] * s.e3_patients * 3
    e4 = u["e4_per_patient"] * s.e4_patients * len(s.profiles)
    e5 = u["e5_per_seed"] * s.e5_seeds * len(s.profiles)
    e6 = (u["e6_per_session"] * (s.e6_seeds * s.e6_sessions + s.e6_mc_sessions)) * len(REPORTED_DIFFICULTIES) * len(s.profiles)
    parts = {"E1": e1, "E2": e2_train + e2_eval, "E2_long": e2_long, "E3": e3, "E4": e4, "E5": e5, "E6": e6}
    out = {k: v / workers / 60.0 for k, v in parts.items()}
    out["total"] = sum(out.values())
    return out


def apply_reduction_rule(pilot: Mapping[str, Any], base: Settings = FULL) -> tuple[Settings, list[str], dict[str, float]]:
    """PLAN §4.3.6: apply the reductions in order until the projection is <= 28 min."""
    s, applied = base, []
    projection = project_minutes(pilot, s)
    for name, cut in REDUCTIONS:
        if projection["total"] <= CAP_MINUTES:
            break
        s = cut(s)
        applied.append(name)
        projection = project_minutes(pilot, s)
    return s, applied, projection


# =====================================================================================================
# Seeds, learners
# =====================================================================================================


def seq(master: int, *keys: int) -> np.random.SeedSequence:
    """SeedSequence(master, spawn_key=(TAG, *keys))."""
    return np.random.SeedSequence(master, spawn_key=(TAG, *keys))


def streams(master: int, *keys: int) -> tuple[np.random.Generator, np.random.Generator, np.random.Generator]:
    """(environment/patient, exploration, planning) generators; identical for every learner of a replicate."""
    a, b, c = seq(master, *keys).spawn(3)
    return np.random.default_rng(a), np.random.default_rng(b), np.random.default_rng(c)


def parse_learner(key: str) -> tuple[str, int]:
    """'ql' -> ('ql', 0); 'last_n10' -> ('last', 10)."""
    if key == "ql":
        return "ql", 0
    family, n = key.split("_n")
    return family, int(n)


def make_learner(key: str, n_states: int, n_actions: int, config: QLearningConfig, exploration: np.random.Generator,
                 planning: np.random.Generator) -> QLearningAgent:
    """A fresh learner of the given key."""
    family, n = parse_learner(key)
    if family == "ql":
        return QLearningAgent(n_states, n_actions, config, exploration)
    if family == "last":
        return DynaQAgent(n_states, n_actions, config, DynaQConfig(n, ModelKind.LAST_OBSERVATION), exploration, planning)
    if family in ("emp", "empmean"):
        return EmpiricalDynaQAgent(n_states, n_actions, config, n, exploration, planning, mean_reward=family == "empmean")
    raise ValueError(f"unknown learner {key!r}")


def cell_rng(master: int, experiment: int, *labels: object) -> np.random.Generator:
    """Bootstrap generator of one cell: default_rng([master, 99, experiment, crc32(labels)])."""
    return np.random.default_rng([master, 99, experiment, zlib.crc32(repr(labels).encode())])


def ci(values: Sequence[float | None], master: int, experiment: int, *labels: object) -> tuple[float | None, float, float, int]:
    """(mean, ci_low, ci_high, n) of the defined values."""
    v = [x for x in values if x is not None and not math.isnan(x)]
    if not v:
        return None, math.nan, math.nan, 0
    low, high = bootstrap_ci(v, cell_rng(master, experiment, *labels), RESAMPLES)
    return float(np.mean(v)), low, high, len(v)


# The labels `analysis.overall_verdict` returns (ALG-003 review R-1): every consumer of an `overall` verdict compares
# against these, never against the per-cell paired labels "positive" / "negative".
FAVOURABLE, UNFAVOURABLE = "favourable", "unfavourable"
# Means closer than this are a tie in the best-budget table (review R-2: ENV-D n = 50 vs 100 differ at the float floor).
TIE_TOLERANCE = 1e-9


def finite_mean(values: Sequence[float | None]) -> float:
    """Mean of the finite values, NaN when there is none (explicit empty case: no 'Mean of empty slice' warning)."""
    v = [float(x) for x in values if x is not None and math.isfinite(float(x))]
    return float(np.mean(v)) if v else math.nan


def paired(a: Sequence[float | None], b: Sequence[float | None], master: int, experiment: int, *labels: object) -> dict[str, Any]:
    """Mean and CI of the per-replicate differences a - b and the verdict positive / negative / inconclusive."""
    d = paired_differences(list(a), list(b))
    mean, low, high, n = ci(d, master, experiment, *labels)
    return {"mean": mean, "low": low, "high": high, "n": n, "verdict": paired_verdict(low, high)}


def spearman(x: Sequence[float], y: Sequence[float]) -> float:
    """Spearman rank correlation (average ranks for ties); nan if a variable is constant."""
    def ranks(v: Sequence[float]) -> np.ndarray:
        arr = np.asarray(v, dtype=float)
        order = arr.argsort(kind="stable")
        r = np.empty(len(arr))
        r[order] = np.arange(len(arr), dtype=float)
        for value in np.unique(arr):
            idx = arr == value
            r[idx] = r[idx].mean()
        return r
    rx, ry = ranks(x), ranks(y)
    if rx.std() == 0 or ry.std() == 0:
        return math.nan
    return float(np.corrcoef(rx, ry)[0, 1])


# =====================================================================================================
# E1: reference MDPs (copies of tests/test_reference_mdp_learning.py R1 and R2)
# =====================================================================================================

Outcomes = list[tuple[float, float, int, str]]  # (probability, mean reward, next state, kind)
R1_MASKS = np.array([[1, 1, 0], [1, 1, 1], [1, 1, 1], [1, 1, 0], [1, 1, 1], [1, 0, 1]], dtype=bool)
R1_LEVEL = (0.0, 0.2, 0.5, 0.6, 1.0, 1.5)
R2_P = np.array([[[0.7, 0.2, 0.1], [0.1, 0.3, 0.6]], [[0.3, 0.4, 0.3], [0.2, 0.2, 0.6]], [[0.5, 0.25, 0.25], [0.1, 0.1, 0.8]]])
R2_MEAN = np.array([[1.5, 0.2], [0.3, 1.6], [1.4, 0.1]])
R2_MASKS = np.ones((3, 2), dtype=bool)
R2_NOISE = 0.5  # reward = mean +- 0.5 (fair coin)


def r1_model() -> dict[tuple[int, int], Outcomes]:
    """R1: deterministic, episodic, masked (UP from 4 terminal, KEEP at 1 truncated)."""
    model: dict[tuple[int, int], Outcomes] = {}
    for s, a in zip(*np.nonzero(R1_MASKS)):
        s, a = int(s), int(a)
        s2 = s if a == 0 else s + 1 if a == 1 else s - 1
        reward, kind = R1_LEVEL[s2] - (0.25 if a else 0.0), "continue"
        if (s, a) == (4, 1):
            reward, kind = 3.0, "terminal"
        if (s, a) == (1, 0):
            kind = "truncated"
        model[(s, a)] = [(1.0, reward, s2, kind)]
    return model


def r2_model(swapped: bool = False) -> dict[tuple[int, int], Outcomes]:
    """R2 (stochastic); `swapped` exchanges the two actions' kernels and mean rewards (ENV-C phase 2)."""
    out: dict[tuple[int, int], Outcomes] = {}
    for s in range(3):
        for a in range(2):
            src = 1 - a if swapped else a
            out[(s, a)] = [(float(R2_P[s, src, s2]), float(R2_MEAN[s, src]), s2, "continue") for s2 in range(3)]
    return out


def value_iteration(model: Mapping[tuple[int, int], Outcomes], masks: np.ndarray, gamma: float = GAMMA) -> np.ndarray:
    """Q* with the agent's masked max and terminal rule (truncated bootstraps), until max |delta| < 1e-12."""
    q = np.zeros(masks.shape)
    while True:
        new = np.zeros(masks.shape)
        for (s, a), outcomes in model.items():
            new[s, a] = math.fsum(p * (r + (0.0 if kind == "terminal" else gamma * float(q[s2][masks[s2]].max())))
                                  for p, r, s2, kind in outcomes)
        if float(np.abs(new - q).max()) < 1e-12:
            return new
        q = new


def action_gap(q: np.ndarray, masks: np.ndarray) -> float:
    """Smallest gap between the best and second-best permitted action."""
    gaps = []
    for s in range(len(q)):
        v = np.sort(q[s][masks[s]])[::-1]
        if len(v) > 1:
            gaps.append(float(v[0] - v[1]))
    return min(gaps)


def optimal_sets(q: np.ndarray, masks: np.ndarray) -> list[set[int]]:
    """Per state, the actions within 1e-9 of the optimum (equivalent optimal actions count as agreement)."""
    return [{int(a) for a in np.flatnonzero(masks[s]) if q[s, a] >= q[s][masks[s]].max() - 1e-9} for s in range(len(q))]


def q_metrics(agent: QLearningAgent, q_star: np.ndarray, masks: np.ndarray) -> dict[str, float]:
    """max and RMS |Q - Q*| over permitted pairs, and greedy agreement with the optimal sets."""
    err = (agent.q_table - q_star)[masks]
    policy = agent.greedy_policy(masks)
    opt = optimal_sets(q_star, masks)
    agree = float(np.mean([int(policy[s]) in opt[s] for s in range(len(opt))]))
    return {"max_err": float(np.abs(err).max()), "rms_err": float(np.sqrt(np.mean(err**2))), "agreement": agree}


ENVS = ("ENV-D", "ENV-S", "ENV-C")


def e1_job(args: tuple[int, int, str, int, Settings]) -> dict[str, Any]:
    """One (environment, setting, seed): every E1 learner sees the same environment seed (a: exact pairing)."""
    master, env_index, setting, seed, s = args
    env = ENVS[env_index]
    masks = R1_MASKS if env == "ENV-D" else R2_MASKS
    phase1 = r1_model() if env == "ENV-D" else r2_model()
    phase2 = r2_model(swapped=True) if env == "ENV-C" else phase1
    q1, q2 = value_iteration(phase1, masks), value_iteration(phase2, masks)
    total = max(s.e1_checkpoints)
    switch = total // 2 if env == "ENV-C" else None
    eps = 1.0 if setting == "a" else 0.1
    config = QLearningConfig(ALPHA, GAMMA, EpsilonSchedule(eps), 0.0)
    noisy = env != "ENV-D"
    out: dict[str, Any] = {"env": env, "setting": setting, "seed": seed, "learners": {}}
    start = time.perf_counter()
    for key in E1_LEARNERS:
        env_rng, exploration, planning = streams(master, 1, env_index, 0 if setting == "a" else 1, seed)
        agent = make_learner(key, masks.shape[0], masks.shape[1], config, exploration, planning)
        rec: dict[str, Any] = {"checkpoints": {}, "c_curve": [], "reward_sum": 0.0}
        state, steps_in_episode, t = int(env_rng.integers(masks.shape[0])), 0, 0
        t0 = time.perf_counter()
        while t < total:
            model = phase2 if (switch is not None and t >= switch) else phase1
            a = agent.select_action(state, masks[state])
            outs = model[(state, a)]
            i = int(env_rng.choice(len(outs), p=[o[0] for o in outs])) if len(outs) > 1 else 0
            _, mean_r, s2, kind = outs[i]
            r = mean_r + ((R2_NOISE if env_rng.random() < 0.5 else -R2_NOISE) if noisy else 0.0)
            agent.learn(state, a, float(r), s2, None if kind == "terminal" else masks[s2], terminal=kind == "terminal",
                        truncated=kind == "truncated")
            rec["reward_sum"] += r
            t += 1
            steps_in_episode += 1
            if kind == "terminal" or steps_in_episode >= s.e1_episode_cap:
                state, steps_in_episode = int(env_rng.integers(masks.shape[0])), 0
            else:
                state = s2
            current = q2 if (switch is not None and t >= switch) else q1
            if t in s.e1_checkpoints:
                rec["checkpoints"][t] = q_metrics(agent, current, masks) | {"reward_per_step": rec["reward_sum"] / t}
            if switch is not None and t == switch:
                rec["rms_at_switch"] = q_metrics(agent, q1, masks)["rms_err"]
            if switch is not None and t > switch and (t - switch) % s.e1_c_every == 0:
                rec["c_curve"].append((t - switch, q_metrics(agent, q2, masks)["rms_err"]))
        rec["seconds"] = time.perf_counter() - t0
        if switch is not None:
            rec["adapt_steps"] = next((dt for dt, rms in rec["c_curve"] if rms < rec["rms_at_switch"]), None)
        cps = sorted(rec["checkpoints"])
        stays = [c for c in cps if all(rec["checkpoints"][d]["agreement"] == 1.0 for d in cps if d >= c)]
        rec["first_stable_checkpoint"] = stays[0] if stays else None
        out["learners"][key] = rec
    out["seconds"] = time.perf_counter() - start
    return out


# =====================================================================================================
# Simulator helpers (E2-E7)
# =====================================================================================================


@dataclass
class Tally:
    """Counters of one evaluation or online cell (session_counts keys plus progression and safety)."""

    counts: dict[str, float]
    progression: list[list[float]]  # per session index: [sum of session D, sessions]
    outside_permitted: int = 0
    guard_violations: int = 0


def new_tally(sessions: int) -> Tally:
    return Tally(new_counts(), [[0.0, 0.0] for _ in range(sessions)])


def safety_of(log: EpisodeLog, accuracies: Sequence[float | None], gate: Any, config: Any) -> tuple[int, int]:
    """(executed actions outside the guarded permitted set, guard-direction violations) of one session."""
    outside = guard = 0
    for step in log.steps:
        acc = accuracies[step.decision - 1]
        context = SafetyContext(completed_sets=step.decision, last_target_accuracy=acc)
        mask = selection_mask(step.state, context, gate, config, config.mask_mode)
        outside += int(not mask[action_index(step.executed_action)])
        direction = difficulty_direction(step.executed_action)
        if acc is not None and ((acc < NEEDS_EASIER_BELOW and direction > 0) or (acc >= NEEDS_HARDER_FROM and direction < 0)):
            guard += 1
    return outside, guard


def record_session(tally: Tally, log: EpisodeLog, patient: RecordingPatient, k: int, gate: Any, config: Any) -> None:
    """Adds one played session to a tally."""
    part, _ = session_counts(log, patient.accuracies, gate, config, None, None)
    add_counts(tally.counts, part)
    if log.steps and k < len(tally.progression):
        tally.progression[k][0] += float(np.mean([difficulty_index(st.next_state, config.difficulty) for st in log.steps]))
        tally.progression[k][1] += 1
    o, g = safety_of(log, patient.accuracies, gate, config)
    tally.outside_permitted += o
    tally.guard_violations += g


def tally_json(t: Tally) -> dict[str, Any]:
    return {"counts": t.counts, "progression": t.progression, "outside_permitted": t.outside_permitted,
            "guard_violations": t.guard_violations}


def frozen_eval(q: np.ndarray, master: int, family: int, keys: tuple[int, ...], profiles: Sequence[str], courses: int,
                course_sessions: int) -> dict[str, dict[str, Any]]:
    """Frozen greedy play with the GUARDED gate (as the app) on fresh patients; paired across learners by seed."""
    config, gate, perf = training_config(), make_gate(True), simulation_example_performance_config()
    agent = QLearningAgent(q.shape[0], q.shape[1], spec_example_config(), np.random.default_rng(0))
    agent.load_q_table(q)
    out: dict[str, dict[str, Any]] = {}
    for profile in profiles:
        tally = new_tally(course_sessions)
        p_index = PROFILE_NAMES.index(profile)
        for course in range(courses):
            patient = RecordingPatient(SyntheticPatient(get_profile(profile), np.random.default_rng(seq(master, family, *keys, p_index, course))))
            state = config.initial_state
            for k in range(course_sessions):
                log, _ = run_episode_model_b(agent, patient, gate, replace(config, initial_state=state), perf, k, learn=False)
                record_session(tally, log, patient, k, gate, config)
                state = final_state(log, state)
        out[profile] = tally_json(tally)
    return out


def pooled_metric(per_profile: Mapping[str, Mapping[str, Any]], metric: str, profiles: Sequence[str] | None = None) -> float | None:
    total = new_counts()
    for p, cell in per_profile.items():
        if profiles is None or p in profiles:
            add_counts(total, cell["counts"])
    return metrics_of(total)[metric]


def profile_metric(per_profile: Mapping[str, Mapping[str, Any]], profile: str, metric: str) -> float | None:
    return metrics_of(per_profile[profile]["counts"])[metric]


def guarded_state_masks() -> np.ndarray:
    """Guarded permitted mask of every Model B state (representative accuracy of its level; D-072)."""
    config, gate = training_config(), make_gate(True)
    space = ModelBStateSpace(config.difficulty)
    rows = []
    for index in range(space.size):
        state, level = space.state_at(index)
        context = SafetyContext(completed_sets=2, last_target_accuracy=REPRESENTATIVE_ACCURACY[level.value])
        rows.append(selection_mask(state, context, gate, config, config.mask_mode))
    return np.array(rows, dtype=bool)


def valid_state_masks() -> np.ndarray:
    """Level-bounds mask of every Model B state (the training gate)."""
    config, gate = training_config(), make_gate(False)
    space = ModelBStateSpace(config.difficulty)
    context = SafetyContext(completed_sets=2, last_target_accuracy=None)
    return np.array([selection_mask(space.state_at(i)[0], context, gate, config, config.mask_mode) for i in range(space.size)], dtype=bool)


def load_prior() -> np.ndarray:
    """The committed prior Q (read-only; DR-8)."""
    return np.array(json.loads(PRIOR_PATH.read_text(encoding="utf-8"))["q"], dtype=float)


def online_config() -> QLearningConfig:
    return replace(spec_example_config(), epsilon=EpsilonSchedule(ONLINE_EPSILON, 1.0))


# =====================================================================================================
# E2: simulator learning (pre-training protocol, reduced budget)
# =====================================================================================================


def e2_job(args: tuple[int, int, str, tuple[int, ...], Settings, bool]) -> dict[str, Any]:
    """Train one learner on one seed like `pretrain_web_agent.pretrain` and evaluate at each checkpoint."""
    master, seed, key, checkpoints, s, keep_agent = args
    config, gate, perf = training_config(), make_gate(False), simulation_example_performance_config()
    space = ModelBStateSpace(config.difficulty)
    patient_rng, exploration, planning = streams(master, 2, seed)
    agent = make_learner(key, space.size, NUMBER_OF_ACTIONS, spec_example_config(), exploration, planning)
    vmasks = valid_state_masks()
    out: dict[str, Any] = {"seed": seed, "learner": key, "checkpoints": {}, "curve": []}
    episode, reward_sum, train_s, train_cpu, eval_s = 0, 0.0, 0.0, 0.0, 0.0
    window: list[int] = []
    pending = list(checkpoints)
    prev_q, prev_policy = None, None
    while pending:
        patients = [SyntheticPatient(get_profile(name), patient_rng) for name in PROFILE_NAMES]
        states = [config.initial_state] * len(patients)
        for _ in range(s.e2_course_sessions):
            for i, patient in enumerate(patients):
                if not pending:
                    break
                t0, c0 = time.perf_counter(), time.process_time()
                before = agent.real_steps
                log, _ = run_episode_model_b(agent, patient, gate, replace(config, initial_state=states[i]), perf, episode,
                                             continue_across_sessions=True)
                train_s += time.perf_counter() - t0
                train_cpu += time.process_time() - c0
                reward_sum += sum(st.reward for st in log.steps)
                states[i] = final_state(log, states[i])
                episode += 1
                window.append(int(completed(log)))
                if agent.real_steps // 500 > before // 500:
                    out["curve"].append((agent.real_steps, float(np.mean(window))))
                    window = []
                if agent.real_steps >= pending[0]:
                    b = pending.pop(0)
                    q = agent.q_table
                    visited = agent.update_counts.sum(axis=1) > 0
                    policy = agent.greedy_policy(vmasks)
                    t1 = time.perf_counter()
                    ev = frozen_eval(q, master, 3, (seed,), s.profiles, s.e2_eval_courses, s.e2_course_sessions)
                    eval_s += time.perf_counter() - t1
                    out["checkpoints"][b] = {
                        "real_steps": agent.real_steps, "overshoot": agent.real_steps - b, "sessions": episode,
                        "reward_per_step": reward_sum / agent.real_steps, "eval": ev,
                        "policy_change_visited": None if prev_policy is None else float(np.mean((policy != prev_policy)[visited])),
                        "dq_inf": None if prev_q is None else float(np.abs(q - prev_q).max()),
                        "planning_updates": agent.planning_updates,
                    }
                    prev_q, prev_policy = q, policy
            if not pending:
                break
    out.update(train_seconds=train_s, train_cpu=train_cpu, eval_seconds=eval_s, real_steps=agent.real_steps,
               eval_sessions=len(checkpoints) * len(s.profiles) * s.e2_eval_courses * s.e2_course_sessions)
    if keep_agent:
        out["agent"] = pickle.dumps(agent)
    return out


# =====================================================================================================
# Online runs (E3, E4, E5)
# =====================================================================================================


def online_agent(key: str, prior: np.ndarray, exploration: np.random.Generator, planning: np.random.Generator) -> QLearningAgent:
    agent = make_learner(key.replace("_reset", ""), prior.shape[0], prior.shape[1], online_config(), exploration, planning)
    agent.load_q_table(prior)
    return agent


def reset_model(agent: QLearningAgent) -> QLearningAgent:
    """`last_n100_reset`: a new agent with the same Q and generators but an EMPTY model (session start)."""
    assert isinstance(agent, DynaQAgent)
    fresh = DynaQAgent(agent.n_states, agent.n_actions, agent.config, agent.dyna_config, agent._rng, agent._planning_rng)  # noqa: SLF001
    fresh.load_q_table(agent.q_table)
    return fresh


def play_online(agent: QLearningAgent, patient: RecordingPatient, state: Any, k: int) -> tuple[EpisodeLog, Any]:
    config, gate, perf = training_config(), make_gate(True), simulation_example_performance_config()
    log, _ = run_episode_model_b(agent, patient, gate, replace(config, initial_state=state), perf, k, continue_across_sessions=True)
    return log, final_state(log, state)


SCENARIOS = ("switch_limited_to_advanced", "switch_advanced_to_limited", "gradually_improving")


def e3_job(args: tuple[int, int, int, Settings]) -> dict[str, Any]:
    """One patient of one scenario; every learner starts from the prior with an empty model."""
    master, scenario_index, patient_index, s = args
    scenario = SCENARIOS[scenario_index]
    prior = load_prior()
    config, gate = training_config(), make_gate(True)
    out: dict[str, Any] = {"scenario": scenario, "patient": patient_index, "learners": {}}
    start = time.perf_counter()
    for key in LEARNERS:
        patient_rng, exploration, planning = streams(master, 4, scenario_index, patient_index)
        agent = online_agent(key, prior, exploration, planning)
        first, second = {"switch_limited_to_advanced": ("limited", "advanced"), "switch_advanced_to_limited": ("advanced", "limited"),
                         "gradually_improving": ("gradually_improving", None)}[scenario]
        patient = RecordingPatient(SyntheticPatient(get_profile(first), patient_rng))
        state = config.initial_state
        per_session = []
        outside = guard = 0
        for k in range(s.e3_sessions):
            if second is not None and k == s.e3_switch:
                patient = RecordingPatient(SyntheticPatient(get_profile(second), patient_rng))
            log, state = play_online(agent, patient, state, k)
            part, _ = session_counts(log, patient.accuracies, gate, config, None, None)
            m = metrics_of(part)
            o, g = safety_of(log, patient.accuracies, gate, config)
            outside, guard = outside + o, guard + g
            per_session.append({"completion": m["completion"], "appropriate": m["appropriate_all"], "wrong": m["wrong_direction"],
                                "D": m["D_mean"], "band": m["band_time"]})
        out["learners"][key] = {"sessions": per_session, "outside_permitted": outside, "guard_violations": guard}
    out["seconds"] = time.perf_counter() - start
    return out


def sessions_to_adapt(d: Sequence[float | None], switch: int, total: int) -> float | None:
    """Sessions after the switch until the 3-session rolling mean of D first reaches 90 % of the change between
    the pre-switch mean (sessions switch-5..switch-1) and the plateau (last 5 sessions); None = not adapted.
    A change below 1e-9 gives 0 (nothing to adapt)."""
    vals = [math.nan if x is None else float(x) for x in d]
    pre = finite_mean(vals[switch - 5:switch]) if switch >= 5 else finite_mean(vals[:switch])
    post = finite_mean(vals[total - 5:total])
    change = post - pre
    if not np.isfinite(change):
        return None
    if abs(change) < 1e-9:
        return 0.0
    for k in range(switch + 2, total):
        window = finite_mean(vals[k - 2:k + 1])
        if np.isfinite(window) and (window - pre) / change >= 0.9:
            return float(k - switch + 1)
    return None


def e4_job(args: tuple[int, int, int, Settings]) -> dict[str, Any]:
    """One patient of one profile: each learner (plus `last_n100_reset`) online from the prior for k sessions,
    then a frozen guarded evaluation of Q_k against the unchanged prior on the same fresh patient seed."""
    master, profile_index, patient_index, s = args
    profile = s.profiles[profile_index]
    p_global = PROFILE_NAMES.index(profile)
    prior = load_prior()
    gmasks = guarded_state_masks()
    prior_policy = QLearningAgent(prior.shape[0], prior.shape[1], spec_example_config(), np.random.default_rng(0))
    prior_policy.load_q_table(prior)
    prior_greedy = prior_policy.greedy_policy(gmasks)
    config, gate = training_config(), make_gate(True)
    keys = LEARNERS + ("last_n100_reset",)
    out: dict[str, Any] = {"profile": profile, "patient": patient_index, "learners": {}, "timing": {}}
    out["prior_eval"] = frozen_eval(prior, master, 6, (p_global, patient_index), [profile], 1, s.e4_eval_sessions)[profile]
    for key in keys:
        t0, c0 = time.perf_counter(), time.process_time()
        patient_rng, exploration, planning = streams(master, 5, p_global, patient_index)
        agent = online_agent(key, prior, exploration, planning)
        patient = RecordingPatient(SyntheticPatient(get_profile(profile), patient_rng))
        state = config.initial_state
        tally = new_tally(s.e4_sessions)
        visited: set[int] = set()
        executed: set[tuple[int, int]] = set()
        rec: dict[str, Any] = {"k": {}}
        for k in range(s.e4_sessions):
            if key.endswith("_reset") and k > 0:
                agent = reset_model(agent)
            log, state = play_online(agent, patient, state, k)
            record_session(tally, log, patient, k, gate, config)
            for st in log.steps:
                visited.add(st.state_index)
                executed.add((st.state_index, action_index(st.executed_action)))
            if k + 1 in s.e4_checkpoints:
                q = agent.q_table
                greedy = agent.greedy_policy(gmasks)
                same = greedy == prior_greedy
                dq = [abs(q[p] - prior[p]) for p in executed]
                rec["k"][k + 1] = {
                    "online": dict(metrics_of(tally.counts)),
                    "retention_all": float(np.mean(same)),
                    "retention_visited": float(np.mean([same[v] for v in visited])) if visited else None,
                    "greedy_flips": int((~same).sum()),
                    "dq_mean": float(np.mean(dq)) if dq else None, "dq_max": float(np.max(dq)) if dq else None,
                    "eval": frozen_eval(q, master, 6, (p_global, patient_index), [profile], 1, s.e4_eval_sessions)[profile],
                }
        rec["outside_permitted"], rec["guard_violations"] = tally.outside_permitted, tally.guard_violations
        rec["real_steps"] = agent.real_steps
        out["learners"][key] = rec
        out["timing"][key] = (time.perf_counter() - t0, time.process_time() - c0)
    return out


# =====================================================================================================
# E5: outlier twins
# =====================================================================================================


def e5_job(args: tuple[int, int, int, Settings, dict[str, bytes]]) -> dict[str, Any]:
    """Twins after set 1 of a session: control learns the real observation, the outlier twin an injected one."""
    master, profile_index, seed, s, e2_agents = args
    profile = s.profiles[profile_index]
    p_global = PROFILE_NAMES.index(profile)
    prior = load_prior()
    gmasks = guarded_state_masks()
    config, gate, perf = training_config(), make_gate(True), simulation_example_performance_config()
    space = ModelBStateSpace(config.difficulty)
    out: dict[str, Any] = {"profile": profile, "seed": seed, "cells": []}
    for key in LEARNERS:
        for base in ("a", "b", "c"):
            if base == "c" and key not in e2_agents:
                continue
            patient_rng, exploration, planning = streams(master, 7, p_global, seed)
            if base == "c":
                agent = pickle.loads(e2_agents[key])
                agent._rng, agent._planning_rng = exploration, planning  # noqa: SLF001 - fresh streams per replicate
                agent._config = online_config()  # noqa: SLF001 - online epsilon, as the app
            else:
                agent = online_agent(key, prior, exploration, planning)
            patient = RecordingPatient(SyntheticPatient(get_profile(profile), patient_rng))
            state = config.initial_state
            if base == "a":
                _, state = play_online(agent, patient, state, 0)
            # set 1 and the first decision of the next session, as the runner does
            patient.start_session()
            first = patient.perform_set(config.difficulty.settings_for(state))
            if first.observation.early_termination or first.observation.target_accuracy is None:
                continue
            acc = first.observation.target_accuracy
            level = performance_level(acc, perf)
            context = SafetyContext(completed_sets=1, last_target_accuracy=acc)
            mask = selection_mask(state, context, gate, config, config.mask_mode)
            s_index = space.index_of(state, level)
            chosen = agent.select_action(s_index, mask)
            executed = gate.review(state, action_at(chosen), context).executed_action
            next_state = apply_action(state, executed, config.difficulty)
            played = patient.perform_set(config.difficulty.settings_for(next_state))
            real = played.observation
            control = copy.deepcopy(agent)
            outlier_twins = {"O1": copy.deepcopy(agent), "O2": copy.deepcopy(agent)}
            changed = executed.name != "KEEP"

            def learn_obs(target: QLearningAgent, obs: Any, quit_: bool) -> None:
                outcome = RewardOutcome.PATIENT_QUIT if quit_ else RewardOutcome.CONTINUE
                r = reward_for_step(obs, outcome, config.reward, difficulty_changed=changed).total
                nl = performance_level(obs.target_accuracy, perf)
                ctx = SafetyContext(completed_sets=2, last_target_accuracy=obs.target_accuracy)
                nm = None if quit_ else selection_mask(next_state, ctx, gate, config, config.mask_mode)
                target.learn(s_index, action_index(executed), float(r), space.index_of(next_state, nl), nm, terminal=quit_, truncated=False)

            learn_obs(control, real, real.early_termination)
            learn_obs(outlier_twins["O1"], replace(real, completed_repetitions=0, completed=False, early_termination=True,
                                                   target_accuracy=None, mean_target_error_deg=None, movement_quality=None,
                                                   completion_time_s=0.0), True)
            learn_obs(outlier_twins["O2"], replace(real, completed_repetitions=real.required_repetitions, completed=True,
                                                   early_termination=False, target_accuracy=0.0), False)

            def compare(a: QLearningAgent, b: QLearningAgent) -> dict[str, float]:
                d = a.q_table - b.q_table
                return {"dq_pair": float(d[s_index, action_index(executed)]), "linf": float(np.abs(d).max()),
                        "l1": float(np.abs(d).sum()), "greedy_diff": int((a.greedy_policy(gmasks) != b.greedy_policy(gmasks)).sum())}

            for name, twin in outlier_twins.items():
                cell = {"learner": key, "base": base, "outlier": name, "after": {0: compare(twin, control)}}
                ctl, tw = copy.deepcopy(control), twin
                # continue: the control twin plays; the outlier twin learns the SAME transitions (identical inputs)
                ctl_patient = RecordingPatient(SyntheticPatient(get_profile(profile), np.random.default_rng(seq(master, 17, p_global, seed))))
                st = next_state
                transitions: list[tuple] = []
                original_learn = ctl.learn

                def recording_learn(*a: Any, **kw: Any) -> None:
                    transitions.append((a, kw))
                    original_learn(*a, **kw)

                setattr(ctl, "learn", recording_learn)  # instance attribute shadows the method for this twin only
                for k in range(max(s.e5_continue)):
                    transitions.clear()
                    _, st = play_online(ctl, ctl_patient, st, k + 1)
                    for a_, kw in transitions:
                        tw.learn(*a_, **kw)
                    if k + 1 in s.e5_continue:
                        cell["after"][k + 1] = compare(tw, ctl)
                out["cells"].append(cell)
    return out


# =====================================================================================================
# E6: model prediction error against the exact set kernel
# =====================================================================================================

N_CAT = 7  # QUIT, then (LOW, MEDIUM, HIGH) x (continue, truncated)


def category_of(level: int, terminal: bool, truncated: bool) -> int:
    return 0 if terminal else 1 + level + (3 if truncated else 0)


def exact_pair_target(profile_name: str, difficulty: tuple[int, int, int], level: int, sets: int = 5) -> np.ndarray:
    """P(c | (d, L), KEEP): visit-weighted mixture over decision positions t = 1..sets-1 (PLAN §4.3.3 E6)."""
    config, perf = training_config(), simulation_example_performance_config()
    settings =config.difficulty.settings_for(DifficultyState(*difficulty))
    profile = get_profile(profile_name)
    caps, weights = capacity_nodes(profile, 0)
    num, den = np.zeros(N_CAT), 0.0
    for c, w in zip(caps, weights):
        outs = exact_session_outcomes(profile, float(c), [settings] * sets, perf)
        reach = 1.0
        for t in range(1, sets):  # decision after set t; outcome = set t+1
            cur, nxt = outs[t - 1].as_array(), outs[t].as_array()
            p_level = cur[1 + level]
            weight = w * reach * p_level
            if weight > 0:
                den += weight
                num[0] += weight * nxt[0]
                for lv in range(3):
                    num[category_of(lv, False, t + 1 == sets)] += weight * nxt[1 + lv]
            reach *= outs[t - 1].completion
    return num / den if den > 0 else np.full(N_CAT, math.nan)


class KeepRecorder:
    """A LearningAgent that always proposes KEEP and records every (s, r, category) it learns from."""

    def __init__(self, n_states: int) -> None:
        self.n_states, self.n_actions, self.epsilon = n_states, NUMBER_OF_ACTIONS, 0.0
        self.records: list[tuple[int, float, int]] = []
        self._space = ModelBStateSpace(training_config().difficulty)

    def select_action(self, state: int, mask: np.ndarray) -> int:
        return 0  # KEEP

    def learn(self, state: int, action: int, reward: float, next_state: int, next_mask: np.ndarray | None, *, terminal: bool,
              truncated: bool) -> None:
        level = self._space.state_at(next_state)[1].value
        self.records.append((state, float(reward), category_of(level, terminal, truncated)))

    def decay_epsilon(self) -> None:
        return None


def keep_stream(profile: str, difficulty: tuple[int, int, int], rng: np.random.Generator, sessions: int) -> list[tuple[int, float, int]]:
    """Transitions of ((d, p_t), KEEP): a fresh patient per session (session index 0), 5 sets, D-052."""
    config, gate, perf = training_config(), make_gate(False), simulation_example_performance_config()
    rec = KeepRecorder(ModelBStateSpace(config.difficulty).size)
    start = replace(config, initial_state=DifficultyState(*difficulty))
    for k in range(sessions):
        run_episode_model_b(rec, SyntheticPatient(get_profile(profile), rng), gate, start, perf, k, continue_across_sessions=True)
    return rec.records


def e6_job(args: tuple[int, int, Settings]) -> dict[str, Any]:
    master, profile_index, s = args
    profile = s.profiles[profile_index]
    p_global = PROFILE_NAMES.index(profile)
    space = ModelBStateSpace(training_config().difficulty)
    out: dict[str, Any] = {"profile": profile, "cells": []}
    t0 = time.perf_counter()
    sessions_played = 0
    for d_index, d in enumerate(REPORTED_DIFFICULTIES):
        mc = keep_stream(profile, d, np.random.default_rng(seq(master, 9, p_global, d_index)), s.e6_mc_sessions)
        seed_streams = [keep_stream(profile, d, np.random.default_rng(seq(master, 8, p_global, d_index, i)), s.e6_sessions)
                        for i in range(s.e6_seeds)]
        sessions_played += s.e6_mc_sessions + s.e6_seeds * s.e6_sessions
        for level in range(3):
            pair = space.index_of(DifficultyState(*d), PerformanceLevel(level))
            target = exact_pair_target(profile, d, level)
            obs = [(r, c) for st, r, c in mc if st == pair]
            cell: dict[str, Any] = {"difficulty": list(d), "level": level, "target": target.tolist(), "mc_n": len(obs)}
            if obs and np.all(np.isfinite(target)):
                cats = np.array([c for _, c in obs])
                freq = np.bincount(cats, minlength=N_CAT) / len(cats)
                cell["mc_freq"] = freq.tolist()
                cell["mc_reward_mean"] = float(np.mean([r for r, _ in obs]))
                cell["mc_last_tv_mean"] = float(np.mean([1.0 - target[c] for c in cats]))
                cell["last_tv_formula"] = float(1.0 - np.sum(target**2))
                cell["mc_tv"] = float(0.5 * np.abs(freq - target).sum())
                per_n: dict[str, Any] = {}
                for n in s.e6_n:
                    emp_tv, last_tv, emp_term, last_term, emp_r, last_r = [], [], [], [], [], []
                    for stream in seed_streams:
                        seen = [(r, c) for st, r, c in stream if st == pair]
                        if len(seen) < n:
                            continue
                        first = seen[:n]
                        f = np.bincount([c for _, c in first], minlength=N_CAT) / n
                        last_c = first[-1][1]
                        emp_tv.append(0.5 * float(np.abs(f - target).sum()))
                        last_tv.append(1.0 - float(target[last_c]))
                        emp_term.append(abs(float(f[0]) - float(target[0])))
                        last_term.append(abs(float(last_c == 0) - float(target[0])))
                        emp_r.append(abs(float(np.mean([r for r, _ in first])) - cell["mc_reward_mean"]))
                        last_r.append(abs(first[-1][0] - cell["mc_reward_mean"]))
                    per_n[str(n)] = {"replicates": len(emp_tv), "emp_tv": emp_tv, "last_tv": last_tv, "emp_terminal_err": emp_term,
                                     "last_terminal_err": last_term, "emp_reward_err": emp_r, "last_reward_err": last_r}
                cell["by_n"] = per_n
            out["cells"].append(cell)
    out["seconds"] = time.perf_counter() - t0
    out["sessions"] = sessions_played
    return out


# =====================================================================================================
# E8 microbenchmark
# =====================================================================================================


def microbenchmark() -> dict[str, float]:
    """Seconds per plan(100) call for m in {1, 10, 100} observed pairs (last-observation and empirical)."""
    out: dict[str, float] = {}
    mask = np.ones(NUMBER_OF_ACTIONS, dtype=bool)
    for m in (1, 10, 100):
        for family in ("last", "emp"):
            agent = make_learner(f"{family}_n0", 200, NUMBER_OF_ACTIONS, spec_example_config(), np.random.default_rng(0), np.random.default_rng(1))
            for i in range(m):
                agent.learn(i, i % NUMBER_OF_ACTIONS, 0.1, (i + 1) % 200, mask, terminal=False, truncated=False)
            assert isinstance(agent, (DynaQAgent, EmpiricalDynaQAgent))
            t0 = time.perf_counter()
            for _ in range(20):
                agent.plan(100)
            out[f"{family}_m{m}"] = (time.perf_counter() - t0) / 20
    return out


# =====================================================================================================
# Running
# =====================================================================================================


JOBS: dict[str, Callable[[Any], dict[str, Any]]] = {"e1": e1_job, "e2": e2_job, "e3": e3_job, "e4": e4_job, "e5": e5_job, "e6": e6_job}


def _run_task(task: tuple[str, tuple]) -> dict[str, Any]:
    kind, args = task
    t0 = time.perf_counter()
    result = JOBS[kind](args)
    result["_wall"] = time.perf_counter() - t0
    result["_kind"] = kind
    return result


def pool_map(tasks: Sequence[tuple[str, tuple]], workers: int) -> list[dict[str, Any]]:
    if workers <= 1:
        return [_run_task(t) for t in tasks]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_run_task, tasks, chunksize=1))


def run_all(master: int, s: Settings, workers: int, log: Callable[[str], None]) -> dict[str, Any]:
    """Runs E1-E6 (E7/E8 are derived) and returns the raw records."""
    raw: dict[str, Any] = {}
    stamp = time.perf_counter()
    raw["e1"] = pool_map([("e1", (master, e, st, seed, s)) for e in range(3) for st in ("a", "b") for seed in range(1, s.e1_seeds + 1)], workers)
    log(f"E1 done ({time.perf_counter() - stamp:.0f} s)")
    e2_tasks = [("e2", (master, seed, key, s.e2_checkpoints, s, seed == 1)) for seed in range(1, s.e2_seeds + 1) for key in LEARNERS]
    if s.e2_long:
        e2_tasks += [("e2", (master, 100 + seed, key, (s.e2_long_budget,), s, False)) for seed in range(1, s.e2_long_seeds + 1) for key in LONG_LEARNERS]
    raw["e2"] = pool_map(e2_tasks, workers)
    log(f"E2 done ({time.perf_counter() - stamp:.0f} s)")
    e2_agents = {r["learner"]: r.pop("agent") for r in raw["e2"] if "agent" in r}
    raw["e3"] = pool_map([("e3", (master, sc, p, s)) for sc in range(3) for p in range(s.e3_patients)], workers)
    log(f"E3 done ({time.perf_counter() - stamp:.0f} s)")
    raw["e4"] = pool_map([("e4", (master, pi, p, s)) for pi in range(len(s.profiles)) for p in range(s.e4_patients)], workers)
    log(f"E4 done ({time.perf_counter() - stamp:.0f} s)")
    raw["e5"] = pool_map([("e5", (master, pi, seed, s, e2_agents)) for pi in range(len(s.profiles)) for seed in range(s.e5_seeds)], workers)
    log(f"E5 done ({time.perf_counter() - stamp:.0f} s)")
    raw["e6"] = pool_map([("e6", (master, pi, s)) for pi in range(len(s.profiles))], workers)
    log(f"E6 done ({time.perf_counter() - stamp:.0f} s)")
    raw["e8_micro"] = microbenchmark()
    return raw


def run_pilot(master: int, workers: int) -> dict[str, Any]:
    """E0: one seed, every learner, about 10 % of each budget; unit times for the projection."""
    p = replace(FULL, e1_seeds=1, e1_checkpoints=(100, 300), e2_seeds=1, e2_checkpoints=(100, 300, 1000), e2_eval_courses=1,
                e2_course_sessions=20, e2_long=False, e3_patients=1, e4_patients=1, e5_seeds=1, e6_seeds=1, e6_sessions=40,
                e6_mc_sessions=400)
    t0 = time.perf_counter()
    e1 = pool_map([("e1", (master + 1, e, st, 1, p)) for e in range(3) for st in ("a", "b")], workers)
    e2 = pool_map([("e2", (master + 1, 1, key, p.e2_checkpoints, p, True)) for key in LEARNERS], workers)
    agents = {r["learner"]: r.pop("agent") for r in e2 if "agent" in r}
    e3 = pool_map([("e3", (master + 1, sc, 0, p)) for sc in range(3)], workers)
    e4 = pool_map([("e4", (master + 1, pi, 0, p)) for pi in range(len(p.profiles))], workers)
    e5 = pool_map([("e5", (master + 1, pi, 0, p, agents)) for pi in range(len(p.profiles))], workers)
    e6 = pool_map([("e6", (master + 1, 0, p))], 1)
    units = {
        "e1_per_seed_step": sum(r["_wall"] for r in e1) / max(p.e1_checkpoints),
        "e2_train_per_step": {r["learner"]: r["train_seconds"] / r["real_steps"] for r in e2},
        "e2_eval_per_session": sum(r["eval_seconds"] for r in e2) / sum(r["eval_sessions"] for r in e2),
        "e3_per_patient": float(np.mean([r["_wall"] for r in e3])),
        "e4_per_patient": float(np.mean([r["_wall"] for r in e4])),
        "e5_per_seed": float(np.mean([r["_wall"] for r in e5])),
        "e6_per_session": e6[0]["_wall"] / e6[0]["sessions"],
    }
    job_max = {
        "e1": max(r["_wall"] for r in e1) * max(FULL.e1_checkpoints) / max(p.e1_checkpoints),
        "e2": max(r["_wall"] for r in e2) * max(FULL.e2_checkpoints) / max(p.e2_checkpoints) + units["e2_eval_per_session"] * 3 * 6 * 3 * 20,
        "e3": max(r["_wall"] for r in e3), "e4": max(r["_wall"] for r in e4), "e5": max(r["_wall"] for r in e5),
        "e6": e6[0]["_wall"] * (FULL.e6_seeds * FULL.e6_sessions + FULL.e6_mc_sessions) / (p.e6_seeds * p.e6_sessions + p.e6_mc_sessions) / 4 * 4,
    }
    job_max["e2_long"] = max(units["e2_train_per_step"].values()) * FULL.e2_long_budget
    pilot: dict[str, Any] = {"units": units, "job_max_projected_seconds": job_max, "pilot_seconds": time.perf_counter() - t0,
                             "pilot_settings": asdict(p), "machine": machine()}
    pilot["projection_full_minutes"] = project_minutes(pilot, FULL, workers)
    return pilot


def machine() -> dict[str, Any]:
    return {"platform": platform.platform(), "processor": platform.processor(), "cpu_count": os.cpu_count(),
            "python": sys.version.split()[0], "numpy": np.__version__}


def watchdog(raw: Mapping[str, Any], pilot: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """D-077 proposal: every job above 10x its pilot-projected maximum is logged (never filtered)."""
    if not pilot:
        return []
    ceilings = pilot["job_max_projected_seconds"]
    flagged = []
    for exp in ("e1", "e2", "e3", "e4", "e5", "e6"):
        for r in raw.get(exp, []):
            limit = WATCHDOG_FACTOR * ceilings["e2_long" if exp == "e2" and r.get("seed", 0) > 100 else exp]
            if r["_wall"] > limit:
                flagged.append({"experiment": exp, "wall": r["_wall"], "limit": limit,
                                "job": {k: r.get(k) for k in ("env", "setting", "seed", "learner", "scenario", "patient", "profile")}})
    return flagged


# =====================================================================================================
# Analysis
# =====================================================================================================

PRIMARY_E2 = ("completion", "appropriate_all")


def analyse(raw: Mapping[str, Any], s: Settings, master: int) -> dict[str, Any]:
    """Every cell with mean and bootstrap CI; paired comparisons; hypotheses H0-H8; best budgets."""
    res: dict[str, Any] = {}
    # ---------------- E1 ----------------
    e1 = raw["e1"]
    e1_cells, e1_vals = [], {}
    for env in ENVS:
        for setting in ("a", "b"):
            runs = sorted([r for r in e1 if r["env"] == env and r["setting"] == setting], key=lambda r: r["seed"])
            for key in E1_LEARNERS:
                for t in s.e1_checkpoints:
                    for metric in ("rms_err", "max_err", "agreement", "reward_per_step"):
                        vals = [r["learners"][key]["checkpoints"][t][metric] for r in runs]
                        e1_vals[(env, setting, key, t, metric)] = vals
                        m, lo, hi, n = ci(vals, master, 1, env, setting, key, t, metric)
                        e1_cells.append({"env": env, "setting": setting, "learner": key, "T": t, "metric": metric, "mean": m, "low": lo, "high": hi, "n": n})
                if env == "ENV-C":
                    vals = [r["learners"][key].get("adapt_steps") for r in runs]
                    e1_vals[(env, setting, key, "adapt")] = vals
                    m, lo, hi, n = ci(vals, master, 1, env, setting, key, "adapt")
                    e1_cells.append({"env": env, "setting": setting, "learner": key, "T": "adapt", "metric": "adapt_steps", "mean": m,
                                     "low": lo, "high": hi, "n": n, "not_adapted": sum(v is None for v in vals)})
                stable = [r["learners"][key]["first_stable_checkpoint"] for r in runs]
                e1_cells.append({"env": env, "setting": setting, "learner": key, "T": "stable", "metric": "first_stable_checkpoint",
                                 "values": stable})
    res["e1"] = e1_cells
    t_mid = 1000 if 1000 in s.e1_checkpoints else s.e1_checkpoints[-1]
    t_end = s.e1_checkpoints[-1]
    h1 = {n: paired(e1_vals[("ENV-D", "a", "ql", t_mid, "rms_err")], e1_vals[("ENV-D", "a", f"last_n{n}", t_mid, "rms_err")], master, 11, n)
          for n in BUDGETS if n >= 5}
    h1_v = "supported" if all(c["verdict"] == "positive" for c in h1.values()) else "refuted" if any(c["verdict"] == "negative" for c in h1.values()) else "inconclusive"
    h2 = {n: {"vs_ql": paired(e1_vals[("ENV-S", "a", f"last_n{n}", t_end, "rms_err")], e1_vals[("ENV-S", "a", "ql", t_end, "rms_err")], master, 12, n, "ql"),
              "vs_emp": paired(e1_vals[("ENV-S", "a", f"last_n{n}", t_end, "rms_err")], e1_vals[("ENV-S", "a", f"emp_n{n}", t_end, "rms_err")], master, 12, n, "emp")}
          for n in BUDGETS if n >= 10}
    h2_v = "supported" if all(c["vs_ql"]["verdict"] == "positive" and c["vs_emp"]["verdict"] == "positive" for c in h2.values()) else (
        "refuted" if any(c["vs_ql"]["verdict"] == "negative" or c["vs_emp"]["verdict"] == "negative" for c in h2.values()) else "inconclusive")
    # ---------------- E2 ----------------
    e2 = [r for r in raw["e2"] if r["seed"] < 100]
    b_max = max(s.e2_checkpoints)
    seeds = sorted({r["seed"] for r in e2})
    by = {(r["seed"], r["learner"]): r for r in e2}

    def e2_val(seed: int, key: str, b: int, metric: str, profile: str | None = None) -> float | None:
        ev = by[(seed, key)]["checkpoints"][b]["eval"]
        return pooled_metric(ev, metric) if profile is None else profile_metric(ev, profile, metric)

    e2_cells = []
    for key in LEARNERS:
        for b in s.e2_checkpoints:
            for metric in ("completion", "appropriate_all", "wrong_direction", "band_time", "D_mean"):
                for profile in (None, *s.profiles):
                    vals = [e2_val(sd, key, b, metric, profile) for sd in seeds]
                    m, lo, hi, n = ci(vals, master, 2, key, b, metric, profile)
                    e2_cells.append({"learner": key, "B": b, "metric": metric, "profile": profile or "pooled", "mean": m, "low": lo, "high": hi, "n": n})
            for metric in ("reward_per_step", "policy_change_visited", "dq_inf", "overshoot"):
                vals = [by[(sd, key)]["checkpoints"][b][metric] for sd in seeds]
                m, lo, hi, n = ci(vals, master, 2, key, b, metric, "train")
                e2_cells.append({"learner": key, "B": b, "metric": metric, "profile": "training", "mean": m, "low": lo, "high": hi, "n": n})
    res["e2"] = e2_cells

    def overall(a_key: str, b_key: str, metric: str, seed_list: Sequence[int], label: str) -> dict[str, Any]:
        cells = {p: paired([e2_val(sd, a_key, b_max, metric, p) for sd in seed_list], [e2_val(sd, b_key, b_max, metric, p) for sd in seed_list],
                           master, 20, label, a_key, b_key, metric, p) for p in s.profiles}
        pooled = paired([e2_val(sd, a_key, b_max, metric) for sd in seed_list], [e2_val(sd, b_key, b_max, metric) for sd in seed_list],
                        master, 20, label, a_key, b_key, metric, "pooled")
        verdict = overall_verdict([c["verdict"] for c in cells.values()], "positive", "negative")
        return {"profiles": cells, "pooled": pooled, "overall": verdict}

    h3 = {n: {m: overall(f"last_n{n}", "ql", m, seeds, "H3") for m in PRIMARY_E2} for n in BUDGETS}

    def improves(block: Mapping[str, Mapping[str, Any]]) -> str:
        v = [block[m]["overall"] for m in PRIMARY_E2]
        good, bad = FAVOURABLE in v, UNFAVOURABLE in v
        return "improves" if good and not bad else "worse" if bad and not good else "inconclusive" if not bad else "mixed"

    h3_v = {n: improves(h3[n]) for n in BUDGETS}
    half = len(seeds) // 2
    select, confirm = seeds[:half] if len(seeds) < 10 else seeds[:5], seeds[half:] if len(seeds) < 10 else seeds[5:]

    def score(key: str, seed_list: Sequence[int]) -> float:
        vals = [np.mean([e2_val(sd, key, b_max, m) or 0.0 for m in PRIMARY_E2]) for sd in seed_list]
        return float(np.mean(vals))

    h4: dict[str, Any] = {"exploratory": len(seeds) < 10, "selection_seeds": list(select), "confirmation_seeds": list(confirm)}
    for fam in FAMILIES:
        best = max(BUDGETS, key=lambda n: score(f"{fam}_n{n}", select))
        block = {m: overall(f"{fam}_n{best}", "ql", m, confirm, "H4") for m in PRIMARY_E2}
        h4[fam] = {"best_n": best, "verdicts": block, "verdict": improves(block)}
    h5_e2 = {n: {m: overall(f"emp_n{n}", f"last_n{n}", m, seeds, "H5")["overall"] for m in PRIMARY_E2} for n in BUDGETS}
    # ---------------- E3 ----------------
    e3 = raw["e3"]
    e3_cells, h7 = [], {}
    adapt_values: dict[tuple[str, str], list[float | None]] = {}
    for scenario in SCENARIOS:
        runs = sorted([r for r in e3 if r["scenario"] == scenario], key=lambda r: r["patient"])
        for key in LEARNERS:
            d_series = [[x["D"] for x in r["learners"][key]["sessions"]] for r in runs]
            for metric in ("completion", "appropriate", "wrong", "D", "band"):
                vals = [finite_mean([x[metric] for x in r["learners"][key]["sessions"]]) for r in runs]
                m, lo, hi, n = ci(vals, master, 3, scenario, key, metric)
                e3_cells.append({"scenario": scenario, "learner": key, "metric": metric, "mean": m, "low": lo, "high": hi, "n": n})
            if scenario != "gradually_improving":
                vals = [sessions_to_adapt(d, s.e3_switch, s.e3_sessions) for d in d_series]
                adapt_values[(scenario, key)] = vals
                m, lo, hi, n = ci(vals, master, 3, scenario, key, "adapt")
                e3_cells.append({"scenario": scenario, "learner": key, "metric": "sessions_to_adapt", "mean": m, "low": lo, "high": hi, "n": n,
                                 "not_adapted": sum(v is None for v in vals)})
            else:
                slopes = []
                for d in d_series:
                    y = np.array([np.nan if v is None else v for v in d], dtype=float)
                    ok = np.isfinite(y)
                    slopes.append(float(np.polyfit(np.arange(len(y))[ok], y[ok], 1)[0]) if ok.sum() > 2 else None)
                m, lo, hi, n = ci(slopes, master, 3, scenario, key, "slope")
                e3_cells.append({"scenario": scenario, "learner": key, "metric": "D_slope_per_session", "mean": m, "low": lo, "high": hi, "n": n})
    cap = float(s.e3_sessions - s.e3_switch + 1)
    for scenario in SCENARIOS[:2]:
        for fam in FAMILIES:
            keys = ["ql"] + [f"{fam}_n{n}" for n in BUDGETS]
            ns = [0] + list(BUDGETS)
            mat = np.array([[cap if v is None else v for v in adapt_values[(scenario, k)]] for k in keys])
            point = spearman(ns, mat.mean(axis=1))
            rng = cell_rng(master, 7, scenario, fam)
            boots = []
            for _ in range(RESAMPLES):
                idx = rng.integers(0, mat.shape[1], size=mat.shape[1])
                boots.append(spearman(ns, mat[:, idx].mean(axis=1)))
            b = np.array([x for x in boots if not math.isnan(x)])
            lo, hi = (float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))) if len(b) else (math.nan, math.nan)
            h7[f"{scenario}/{fam}"] = {"rho": point, "low": lo, "high": hi, "not_adapted_cap": cap}
    h7_v = "supported" if all(h7[f"{sc}/last"]["high"] < 0 for sc in SCENARIOS[:2]) else (
        "refuted" if any(h7[f"{sc}/last"]["low"] > 0 for sc in SCENARIOS[:2]) else "inconclusive")
    res["e3"] = e3_cells
    # ---------------- E4 ----------------
    e4 = raw["e4"]
    e4_keys = LEARNERS + ("last_n100_reset",)
    e4_cells = []

    def e4_vals(key: str, k: int, metric: str, profile: str | None = None) -> list[float | None]:
        rows = sorted([r for r in e4 if profile is None or r["profile"] == profile], key=lambda r: (r["profile"], r["patient"]))
        out = []
        for r in rows:
            cell = r["learners"][key]["k"][k]
            if metric in ("completion", "appropriate_all", "wrong_direction", "band_time", "D_mean"):
                out.append(cell["online"][metric])
            elif metric.startswith("improve_"):
                m = metric[len("improve_"):]
                a_, b_ = metrics_of(cell["eval"]["counts"])[m], metrics_of(r["prior_eval"]["counts"])[m]
                out.append(None if a_ is None or b_ is None else a_ - b_)
            else:
                out.append(cell[metric])
        return out

    e4_metrics = ("completion", "appropriate_all", "wrong_direction", "band_time", "D_mean", "retention_all", "retention_visited",
                  "greedy_flips", "dq_mean", "dq_max", "improve_completion", "improve_appropriate_all")
    for key in e4_keys:
        for k in s.e4_checkpoints:
            for metric in e4_metrics:
                for profile in (None, *s.profiles):
                    m, lo, hi, n = ci(e4_vals(key, k, metric, profile), master, 4, key, k, metric, profile)
                    e4_cells.append({"learner": key, "k": k, "metric": metric, "profile": profile or "pooled", "mean": m, "low": lo, "high": hi, "n": n})
    res["e4"] = e4_cells
    k_last, k_first = max(s.e4_checkpoints), min(s.e4_checkpoints)

    def e4_overall(a_key: str, b_key: str, metric: str, k: int, label: str) -> dict[str, Any]:
        cells = {p: paired(e4_vals(a_key, k, metric, p), e4_vals(b_key, k, metric, p), master, 40, label, a_key, b_key, metric, k, p) for p in s.profiles}
        return {"profiles": cells, "pooled": paired(e4_vals(a_key, k, metric), e4_vals(b_key, k, metric), master, 40, label, a_key, b_key, metric, k),
                "overall": overall_verdict([c["verdict"] for c in cells.values()], "positive", "negative")}

    h6 = paired(e4_vals("last_n100", k_first, "retention_all"), e4_vals("ql", k_first, "retention_all"), master, 16, "H6")
    h6_v = "confirmed" if h6["verdict"] == "negative" else "not confirmed"
    e4_vs_ql = {n: {m: e4_overall(f"last_n{n}", "ql", m, k_last, "E4") for m in ("completion", "appropriate_all")} for n in BUDGETS}
    e4_improve = {key: {m: ci(e4_vals(key, k_last, f"improve_{m}"), master, 41, key, m) for m in PRIMARY_E2} for key in e4_keys}
    h5_e4 = {n: {m: e4_overall(f"emp_n{n}", f"last_n{n}", m, k_last, "H5")["overall"] for m in ("completion", "appropriate_all")} for n in BUDGETS}
    reset_vs = {m: e4_overall("last_n100_reset", "last_n100", m, k_last, "reset") for m in ("completion", "appropriate_all", "retention_all")}
    # ---------------- H0 ----------------
    a_ = any(h3[100][m]["overall"] == UNFAVOURABLE for m in PRIMARY_E2)
    b_list = []
    for n in BUDGETS[:-1]:
        v = {m: overall(f"last_n{n}", "last_n100", m, seeds, "H0b")["overall"] for m in PRIMARY_E2}
        if any(v[m] == FAVOURABLE and v[o] != UNFAVOURABLE for m, o in (PRIMARY_E2, PRIMARY_E2[::-1])):
            b_list.append(n)
    improve_pos = [ci_ for ci_ in e4_improve["last_n100"].values() if ci_[0] is not None and ci_[1] > 0]
    c_ = any(e4_vs_ql[100][m]["overall"] == UNFAVOURABLE for m in ("completion", "appropriate_all")) or (h6_v == "confirmed" and not improve_pos)
    support = any(h3[100][m]["overall"] == FAVOURABLE for m in PRIMARY_E2) and any(e4_vs_ql[100][m]["overall"] == FAVOURABLE for m in ("completion", "appropriate_all"))
    h0 = "rejected" if (a_ or b_list or c_) else "supported" if support else "not contradicted / inconclusive"
    # ---------------- E5 / H8 ----------------
    e5_rows = [dict(cell, profile=r["profile"], seed=r["seed"]) for r in raw["e5"] for cell in r["cells"]]
    e5_cells, h8 = [], {}
    for base in ("a", "b", "c"):
        for outlier in ("O1", "O2"):
            for key in LEARNERS:
                rows = [x for x in e5_rows if x["base"] == base and x["outlier"] == outlier and x["learner"] == key]
                for after in sorted({int(a) for x in rows for a in x["after"]}):
                    for metric in ("linf", "l1", "greedy_diff", "dq_pair"):
                        vals = [x["after"].get(after, x["after"].get(str(after), {})).get(metric) for x in rows]
                        m, lo, hi, n = ci(vals, master, 5, base, outlier, key, after, metric)
                        e5_cells.append({"base": base, "outlier": outlier, "learner": key, "after": after, "metric": metric, "mean": m, "low": lo, "high": hi, "n": n})
            for fam in FAMILIES:
                keys = ["ql"] + [f"{fam}_n{n}" for n in BUDGETS]
                ns = [0] + list(BUDGETS)
                ids = sorted({(x["profile"], x["seed"]) for x in e5_rows if x["base"] == base and x["outlier"] == outlier})
                lookup = {(x["profile"], x["seed"], x["learner"]): x["after"][0]["linf"] for x in e5_rows if x["base"] == base and x["outlier"] == outlier}
                ids = [i for i in ids if all((i[0], i[1], k) in lookup for k in keys)]
                if not ids:
                    continue
                mat = np.array([[lookup[(i[0], i[1], k)] for i in ids] for k in keys])
                rng = cell_rng(master, 8, base, outlier, fam)
                boots = [spearman(ns, mat[:, rng.integers(0, len(ids), size=len(ids))].mean(axis=1)) for _ in range(RESAMPLES)]
                b = np.array([x for x in boots if not math.isnan(x)])
                h8[f"{base}/{outlier}/{fam}"] = {"rho": spearman(ns, mat.mean(axis=1)), "low": float(np.quantile(b, 0.025)) if len(b) else math.nan,
                                                  "high": float(np.quantile(b, 0.975)) if len(b) else math.nan, "replicates": len(ids)}
    res["e5"] = e5_cells
    h8_keys = [f"a/{o}/last" for o in ("O1", "O2")]
    h8_v = "supported" if all(k in h8 and h8[k]["low"] > 0 for k in h8_keys) else (
        "refuted" if any(k in h8 and h8[k]["high"] < 0 for k in h8_keys) else "inconclusive")
    # ---------------- E6 ----------------
    e6_cells = []
    for r in raw["e6"]:
        for cell in r["cells"]:
            row: dict[str, Any] = {k: cell.get(k) for k in ("difficulty", "level", "target", "mc_n", "mc_freq", "mc_tv", "mc_reward_mean", "mc_last_tv_mean", "last_tv_formula")}
            row["profile"] = r["profile"]
            row["target_sum"] = float(np.nansum(cell["target"])) if cell.get("target") else None
            for n, block in (cell.get("by_n") or {}).items():
                for metric in ("emp_tv", "last_tv", "emp_terminal_err", "last_terminal_err", "emp_reward_err", "last_reward_err"):
                    m, lo, hi, cnt = ci(block[metric], master, 6, r["profile"], tuple(cell["difficulty"]), cell["level"], n, metric)
                    row[f"N{n}_{metric}"] = {"mean": m, "low": lo, "high": hi, "n": cnt}
            e6_cells.append(row)
    res["e6"] = e6_cells
    # ---------------- E7 / E8 ----------------
    e7 = {"e2_eval": [sum(p["outside_permitted"] for cp in r["checkpoints"].values() for p in cp["eval"].values()) for r in raw["e2"]],
          "e2_eval_guard": [sum(p["guard_violations"] for cp in r["checkpoints"].values() for p in cp["eval"].values()) for r in raw["e2"]],
          "e3": [sum(L["outside_permitted"] + L["guard_violations"] for L in r["learners"].values()) for r in e3],
          "e4": [sum(L["outside_permitted"] + L["guard_violations"] for L in r["learners"].values()) for r in e4]}
    res["e7"] = {k: int(sum(v)) for k, v in e7.items()}
    cost = {}
    for key in LEARNERS:
        rows = [r for r in raw["e2"] if r["learner"] == key and r["seed"] < 100]
        cost[key] = {"e2_wall_ms_per_step": 1000 * sum(r["train_seconds"] for r in rows) / sum(r["real_steps"] for r in rows),
                     "e2_cpu_ms_per_step": 1000 * sum(r["train_cpu"] for r in rows) / sum(r["real_steps"] for r in rows)}
        steps = sum(r["learners"][key]["real_steps"] for r in e4)
        cost[key]["e4_wall_ms_per_step"] = 1000 * sum(r["timing"][key][0] for r in e4) / max(steps, 1)
    res["e8"] = {"per_learner": cost, "micro_plan100_seconds": raw.get("e8_micro"), "machine": machine()}
    # ---------------- E2 long cell ----------------
    long_rows = [r for r in raw["e2"] if r["seed"] > 100]
    if long_rows:
        res["e2_long"] = [{"learner": key, "metric": m, **dict(zip(("mean", "low", "high", "n"), ci(
            [pooled_metric(r["checkpoints"][s.e2_long_budget]["eval"], m) for r in long_rows if r["learner"] == key], master, 21, key, m)))}
            for key in LONG_LEARNERS for m in PRIMARY_E2]
    # ---------------- best budget per condition ----------------
    best = []

    def best_row(condition: str, fam: str, values: Mapping[int, Sequence[float | None]], higher: bool, *,
                 conditional_on_adapting: bool = False) -> None:
        """One best-budget row (review R-2). Means within TIE_TOLERANCE of the best are ties (no single winner); when no
        planning budget (n >= 1) has a defined mean, the row says so instead of naming n = 0 (Q-Learning) as best; rows of
        "steps/sessions to adapt" carry the not-adapted count per budget, because their means are over adapters only."""
        means = {n: finite_mean(vals) for n, vals in values.items()}
        not_adapted = {n: sum(v is None for v in vals) for n, vals in values.items()} if conditional_on_adapting else None
        notes = []
        if conditional_on_adapting:
            notes.append("means and ranking are conditional on adapting; see not_adapted")
        finite = {n: m for n, m in means.items() if np.isfinite(m)}
        if not any(n >= 1 for n in finite):
            best.append({"condition": condition, "family": fam, "best_n": None, "best_mean": None, "indistinguishable": [], "means": means,
                         "single_winner": False, "tied_within_tolerance": [], "not_adapted": not_adapted,
                         "note": "; ".join([f"no {fam} planning budget is defined/adapts (n = 0 is Q-Learning)"] + notes)})
            return
        top = max(finite, key=lambda n: finite[n] if higher else -finite[n])
        tied = [n for n in finite if abs(finite[n] - finite[top]) <= TIE_TOLERANCE]
        same = [n for n in values if n in tied or paired(values[n], values[top], master, 30, condition, fam, n)["verdict"] == "inconclusive"]
        if len(tied) > 1:
            notes.append(f"means within {TIE_TOLERANCE:g} of the best are a numerical tie: {tied}")
        best.append({"condition": condition, "family": fam, "best_n": top, "best_mean": finite[top], "indistinguishable": same, "means": means,
                     "single_winner": len(same) == 1 and len(tied) == 1, "tied_within_tolerance": tied, "not_adapted": not_adapted,
                     "note": "; ".join(notes)})

    for fam in FAMILIES:
        def keys_of(n: int) -> str:
            return "ql" if n == 0 else f"{fam}_n{n}"
        grid = (0,) + BUDGETS
        best_row(f"E1 ENV-D RMS@T{t_mid} (a)", fam, {n: e1_vals[("ENV-D", "a", keys_of(n), t_mid, "rms_err")] for n in grid}, False)
        best_row(f"E1 ENV-S RMS@T{t_end} (a)", fam, {n: e1_vals[("ENV-S", "a", keys_of(n), t_end, "rms_err")] for n in grid}, False)
        best_row("E1 ENV-C adaptation steps (a)", fam, {n: e1_vals[("ENV-C", "a", keys_of(n), "adapt")] for n in grid}, False,
                 conditional_on_adapting=True)
        for m in PRIMARY_E2:
            best_row(f"E2 pooled {m}@B{b_max}", fam, {n: [e2_val(sd, keys_of(n), b_max, m) for sd in seeds] for n in grid}, True)
            best_row(f"E4 online {m}@k{k_last}", fam, {n: e4_vals(keys_of(n), k_last, m) for n in grid}, True)
        best_row(f"E4 retention_all@k{k_first}", fam, {n: e4_vals(keys_of(n), k_first, "retention_all") for n in grid}, True)
        for sc in SCENARIOS[:2]:
            best_row(f"E3 {sc} sessions-to-adapt", fam, {n: adapt_values[(sc, keys_of(n))] for n in grid}, False,
                     conditional_on_adapting=True)
    res["best_budget"] = best
    res["hypotheses"] = {
        "H0": {"verdict": h0, "a_last100_unfavourable_vs_ql_E2": a_, "b_smaller_n_favourable_vs_n100": b_list, "c_E4_condition": c_,
               "support_condition": support},
        "H1": {"verdict": h1_v, "T": t_mid, "cells": h1}, "H2": {"verdict": h2_v, "T": t_end, "cells": h2},
        "H3": {"verdict_per_n": h3_v, "cells": h3}, "H4": h4,
        "H5": {"E2": h5_e2, "E4": h5_e4}, "H6": {"verdict": h6_v, "cell": h6},
        "H7": {"verdict": h7_v, "cells": h7}, "H8": {"verdict": h8_v, "cells": h8},
        "E4_vs_ql": e4_vs_ql, "E4_improvement_vs_prior": e4_improve, "E4_reset_vs_persist": reset_vs,
        "comparisons_note": "descriptive, no multiple-comparison correction (as DEV-008)",
    }
    return res


# =====================================================================================================
# Output
# =====================================================================================================


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        return None if not math.isfinite(float(obj)) else float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, bytes):
        return f"<{len(obj)} bytes>"
    return obj


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(_jsonable(data), indent=1), encoding="utf-8")


def write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    import csv
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    columns: list[str] = []
    for r in rows:
        for k in r:
            if k not in columns:
                columns.append(k)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for r in rows:
            w.writerow({k: json.dumps(_jsonable(v)) if isinstance(v, (dict, list, tuple)) else _jsonable(v) for k, v in r.items()})


def write_svgs(out_dir: Path, res: Mapping[str, Any], s: Settings) -> list[str]:
    from experiments.svg_plot import Series, line_chart, write_svg
    files = []
    for env, t in (("ENV-D", None), ("ENV-S", None)):
        series = []
        for key in ("ql", "last_n10", "last_n100", "emp_n10", "emp_n100"):
            pts = [(float(c["T"]), c["mean"]) for c in res["e1"] if c["env"] == env and c["setting"] == "a" and c["learner"] == key and c["metric"] == "rms_err" and isinstance(c["T"], int)]
            series.append(Series(key, pts))
        name = f"e1_{env.lower().replace('-', '_')}_rms.svg"
        write_svg(out_dir / name, line_chart(f"E1 {env}: RMS |Q - Q*| (setting a)", "real steps", "RMS error", series))
        files.append(name)
        del t
    b_max = max(s.e2_checkpoints)
    for metric in PRIMARY_E2:
        series = []
        for fam in FAMILIES:
            pts, band = [], []
            for n in (0,) + BUDGETS:
                key = "ql" if n == 0 else f"{fam}_n{n}"
                c = next(c for c in res["e2"] if c["learner"] == key and c["B"] == b_max and c["metric"] == metric and c["profile"] == "pooled")
                x = math.log10(n + 1)
                pts.append((x, c["mean"]))
                band.append((x, c["low"], c["high"]))
            series.append(Series(fam, pts, band))
        name = f"e2_{metric}_vs_n.svg"
        write_svg(out_dir / name, line_chart(f"E2 pooled {metric} at B={b_max} vs planning n", "log10(n + 1)", metric, series))
        files.append(name)
    k_first = min(s.e4_checkpoints)
    series = []
    for fam in FAMILIES:
        pts = []
        for n in (0,) + BUDGETS:
            key = "ql" if n == 0 else f"{fam}_n{n}"
            c = next(c for c in res["e4"] if c["learner"] == key and c["k"] == k_first and c["metric"] == "retention_all" and c["profile"] == "pooled")
            pts.append((math.log10(n + 1), c["mean"]))
        series.append(Series(fam, pts))
    write_svg(out_dir / "e4_retention_vs_n.svg", line_chart(f"E4 retention of the prior's greedy policy after k={k_first}", "log10(n + 1)", "share unchanged", series))
    files.append("e4_retention_vs_n.svg")
    return files


def summary_md(res: Mapping[str, Any], meta: Mapping[str, Any]) -> str:
    h = res["hypotheses"]
    lines = [f"# ALG-003 Dyna-Q validation (seed {meta['seed']})", "", BANNER, "",
             f"Wall time: {meta['wall_seconds']:.1f} s; reductions: {meta['reductions'] or 'none'}; watchdog flags: {len(meta['watchdog'])}", "",
             "## Hypotheses", ""]
    for k in ("H0", "H1", "H2", "H6", "H7", "H8"):
        lines.append(f"- {k}: **{h[k]['verdict']}**")
    lines.append(f"- H3 per n: {h['H3']['verdict_per_n']}")
    lines.append(f"- H4: last best n={h['H4']['last']['best_n']} -> {h['H4']['last']['verdict']}; emp best n={h['H4']['emp']['best_n']} -> {h['H4']['emp']['verdict']} (exploratory={h['H4']['exploratory']})")
    lines.append(f"- H5 (E2): {h['H5']['E2']}")
    lines.append(f"- H5 (E4): {h['H5']['E4']}")
    lines += ["", "## Safety (E7)", "", json.dumps(res["e7"]), "", "## Best budget per condition", ""]
    for b in res["best_budget"]:
        head = (f"- {b['condition']} [{b['family']}]: no best n" if b["best_n"] is None else
                f"- {b['condition']} [{b['family']}]: best n={b['best_n']} ({b['best_mean']:.4g}); indistinguishable {b['indistinguishable']}")
        extra = [f"not adapted per n {b['not_adapted']}"] if b.get("not_adapted") is not None else []
        extra += [b["note"]] if b.get("note") else []
        lines.append(head + "".join(f"; {x}" for x in extra))
    return "\n".join(lines) + "\n"


def keep_awake(on: bool) -> bool:
    """Windows only: ask the OS not to enter sleep while this process runs (SetThreadExecutionState,
    ES_CONTINUOUS | ES_SYSTEM_REQUIRED); released when `on` is False or the process ends. The first ALG-003 run
    lost about 24 h of wall time to Modern Standby. Modern Standby with a closed lid may still suspend the machine.
    Returns True if the request was made."""
    if sys.platform != "win32":
        return False
    import ctypes

    flags = 0x80000000 | (0x00000001 if on else 0)
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(flags)) and on


def run(out_dir: Path, master: int, mode: str, workers: int, svg: bool = True) -> int:
    """mode: 'pilot', 'full' or 'smoke'."""
    out_dir.mkdir(parents=True, exist_ok=True)
    print(BANNER)
    if mode == "pilot":
        pilot = run_pilot(master, workers)
        settings, applied, projection = apply_reduction_rule(pilot)
        pilot["reduction_rule_outcome"] = {"applied": applied, "projection_minutes": projection, "settings": asdict(settings)}
        write_json(out_dir / "pilot.json", pilot)
        print(json.dumps(_jsonable(pilot["reduction_rule_outcome"]), indent=1))
        return 0
    pilot = None
    if mode == "smoke":
        settings, applied, projection = SMOKE, [], {}
    else:
        pilot_path = out_dir / "pilot.json"
        if not pilot_path.exists():
            print("run --pilot first (pilot.json not found)")
            return 2
        pilot = json.loads(pilot_path.read_text(encoding="utf-8"))
        settings, applied, projection = apply_reduction_rule(pilot)
        if projection["total"] > CAP_MINUTES:
            print(f"BLOCKER: projection {projection['total']:.1f} min after every reduction; not running (PLAN §4.3.6)")
            return 3
    config = {"seed": master, "mode": mode, "settings": asdict(settings), "reductions": applied, "projection_minutes": projection,
              "learners": LEARNERS, "e1_learners": E1_LEARNERS, "budgets": BUDGETS, "alpha": ALPHA, "gamma": GAMMA,
              "online_epsilon": ONLINE_EPSILON, "resamples": RESAMPLES, "workers": workers, "prior": str(PRIOR_PATH.relative_to(ROOT)),
              "hypotheses": "PLAN §4.3.5 (H0..H8) as implemented in analyse()", "machine": machine(), "written": time.strftime("%Y-%m-%d %H:%M:%S")}
    write_json(out_dir / "config.json", config)  # pre-registration record, before any training
    t0 = time.perf_counter()
    awake = keep_awake(mode != "smoke")
    try:
        raw = run_all(master, settings, workers, lambda msg: print(msg, flush=True))
    finally:
        keep_awake(False) if awake else None
    wall = time.perf_counter() - t0
    with (out_dir / "raw.pkl").open("wb") as f:  # every per-job record, so the analysis can be re-checked
        pickle.dump(raw, f)
    meta = {"seed": master, "wall_seconds": wall, "reductions": applied, "watchdog": watchdog(raw, pilot), "settings": asdict(settings),
            "command": " ".join(sys.argv), "machine": machine()}
    write_outputs(out_dir, raw, analyse(raw, settings, master), meta, settings, svg)
    print(f"done in {wall:.1f} s -> {out_dir}")
    return 0


def write_outputs(out_dir: Path, raw: Mapping[str, Any], res: Mapping[str, Any], meta: Mapping[str, Any], settings: Settings, svg: bool) -> None:
    """Every analysed output: dyna_validation.json, the CSVs, hypotheses.json, the SVGs and summary.md (never raw.pkl or
    config.json)."""
    job_walls = {exp: [r["_wall"] for r in raw[exp]] for exp in ("e1", "e2", "e3", "e4", "e5", "e6")}
    write_json(out_dir / "dyna_validation.json", {"meta": meta, "results": res, "job_walls": job_walls, "raw": {k: raw[k] for k in ("e1", "e3", "e6")},
                                                  "raw_e2_curves": [{"seed": r["seed"], "learner": r["learner"], "curve": r["curve"]} for r in raw["e2"]]})
    for name in ("e1", "e2", "e3", "e4", "e5", "e6", "best_budget"):
        write_csv(out_dir / f"{name}.csv", res[name])
    write_json(out_dir / "hypotheses.json", res["hypotheses"])
    if svg:
        write_svgs(out_dir, res, settings)
    (out_dir / "summary.md").write_text(summary_md(res, meta), encoding="utf-8")


def settings_from_config(config: Mapping[str, Any]) -> Settings:
    """The Settings recorded in config.json (JSON lists back to tuples)."""
    recorded: Mapping[str, Any] = config["settings"]
    kwargs: dict[str, Any] = {}
    for f in fields(Settings):
        value: Any = recorded[f.name]
        kwargs[f.name] = tuple(value) if isinstance(value, list) else value
    return Settings(**kwargs)


def reanalyse(out_dir: Path, svg: bool = True) -> int:
    """Rebuild every analysed output from `raw.pkl` and `config.json` WITHOUT retraining (ALG-003 review). Neither input
    is modified; the run metadata (wall time, watchdog) is kept from the existing dyna_validation.json and marked."""
    raw_path, config_path = out_dir / "raw.pkl", out_dir / "config.json"
    if not raw_path.exists() or not config_path.exists():
        print(f"raw.pkl and config.json are needed in {out_dir}")
        return 2
    config = json.loads(config_path.read_text(encoding="utf-8"))
    settings = settings_from_config(config)
    with raw_path.open("rb") as f:
        raw = pickle.load(f)
    old_path = out_dir / "dyna_validation.json"
    old_meta = json.loads(old_path.read_text(encoding="utf-8"))["meta"] if old_path.exists() else {}
    master = int(config["seed"])
    meta = {"seed": master, "wall_seconds": old_meta.get("wall_seconds", math.nan), "reductions": config["reductions"],
            "watchdog": old_meta.get("watchdog", []), "settings": asdict(settings), "command": old_meta.get("command", ""),
            "machine": old_meta.get("machine", machine()), "reanalysed": {"command": " ".join(sys.argv), "at": time.strftime("%Y-%m-%d %H:%M:%S")}}
    write_outputs(out_dir, raw, analyse(raw, settings, master), meta, settings, svg)
    print(f"re-analysed {raw_path} -> {out_dir}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    use_utf8_output()
    parser = argparse.ArgumentParser(description="ALG-003 Dyna-Q validation experiments (opt-in, simulation-only).")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--pilot", action="store_true", help="E0 timing pilot only (writes pilot.json)")
    parser.add_argument("--smoke", action="store_true", help="tiny settings (used by the tests)")
    parser.add_argument("--workers", type=int, default=WORKERS)
    parser.add_argument("--no-svg", action="store_true")
    parser.add_argument("--reanalyse", action="store_true",
                        help="rebuild every output in --out-dir from raw.pkl and config.json without retraining")
    args = parser.parse_args(argv)
    if args.reanalyse:
        print(BANNER)
        return reanalyse(args.out_dir, svg=not args.no_svg)
    mode = "pilot" if args.pilot else "smoke" if args.smoke else "full"
    return run(args.out_dir, args.seed, mode, max(1, min(args.workers, WORKERS)), svg=not args.no_svg)


if __name__ == "__main__":
    raise SystemExit(main())
