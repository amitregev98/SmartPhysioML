"""ALG-002: does pure tabular Q-Learning learn USEFUL policies under the project's simulator? (PLAN 7, 8)

SIMULATION-ONLY. Every profile, reward weight and threshold used here is a [SIM] setting of the simulator,
not a clinical value. "Useful" means useful under THIS simulator, judged with outcome metrics that do not
come from the agent's own return (completion, time in the 0.6-0.9 accuracy band, appropriate adjustment,
difficulty reached). Nothing here is a clinical result.

Subcommands (all opt-in; outputs only under results/alg002/):
  curve  PLAN 7.1-7.5: QL-B and QL-A (pure Q-Learning, planning 0) trained as `pretrain_web_agent.pretrain`
         trains (courses of 20 sessions, D-051; D-052 for Model B; spec reward; level-bounds gate), frozen
         evaluation at budgets {0, 600, 3000, 9000, 30000} under both gates, the baselines fixed_start, rule
         and random, sanity checks SC-1..SC-3, criteria U1..U5 and the verdict; E-U0 (C-4 check).
  r12    PLAN 7.6: E-R12a (reward-optimal fixed difficulty), E-R12b (advanced only vs mixture),
         E-R12c (mean of the QL-B tables), E-R12d (committed prior, read-only), classification rule 4.1.
         Reads the Q-tables written by `curve` (--curve-dir).
  sweep  PLAN 8.2: one-at-a-time hyper-parameter screen around the defaults (descriptive; no default changes).

The training protocol and reward are taken from `scripts/pretrain_web_agent.py` (loaded with importlib, as
`scripts/evaluate_web_agent.py` does; only helpers and constants are used, nothing is written there).

Metric IV ("appropriate adjustment", spec 4.9 IV) keeps the EXISTING operational definition of
`scripts/evaluate_web_agent.py` as primary (`appropriate_all`: accuracy of set t < 0.6 or None -> easier
needed, >= 0.9 -> harder needed). `appropriate_feasible` (only decisions where the mask permits a change in
the needed direction) is a labelled SENSITIVITY ANALYSIS next to it (TASK.md Q-2).

    python -m experiments.q_learning_usefulness {curve,r12,sweep} [--seed 2026] [--out-dir DIR]
        [--workers 2] [--quick] [--no-svg] [--pilot]
"""

from __future__ import annotations

import argparse
import csv
import functools
import hashlib
import importlib.util
import json
import math
import statistics
import sys
import time
import zlib
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.actions import Action, difficulty_direction  # noqa: E402
from backend.core.difficulty import DifficultyState, difficulty_index  # noqa: E402
from backend.core.performance import PerformanceLevel, simulation_example_performance_config  # noqa: E402
from backend.core.transitions import apply_action  # noqa: E402
from backend.reward.set_reward import simulation_example_reward_config  # noqa: E402
from backend.rl.model_b import ModelBStateSpace  # noqa: E402
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config  # noqa: E402
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_at, action_index  # noqa: E402
from backend.safety.constraints import SafetyContext  # noqa: E402
from backend.safety.gate import SafetyGate  # noqa: E402
from backend.simulation.patient import SetResult, SyntheticPatient  # noqa: E402
from backend.simulation.profiles import PROFILE_NAMES, get_profile  # noqa: E402
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config  # noqa: E402
from backend.training.evaluation import (  # noqa: E402
    FAMILY_BOOTSTRAP,
    FAMILY_EVAL,
    FAMILY_TRAIN,
    EvaluationPolicy,
    FixedPolicy,
    GreedyAgentPolicy,
    greedy_path,
    run_policy_episode,
)
from backend.training.model_b_runner import run_episode_model_b  # noqa: E402
from backend.training.runner import EpisodeLog, TrainingConfig, make_streams, run_episode, selection_mask  # noqa: E402
from experiments.analysis import bootstrap_ci, paired_verdict  # noqa: E402
from experiments.mdp_validation import guard_mask  # noqa: E402
from experiments.svg_plot import BarGroup, Series, bar_chart, line_chart, write_svg  # noqa: E402
from experiments.version1 import V1_PRIOR_PATH, pin_version1  # noqa: E402

BANNER = "SIMULATION-ONLY. [SIM] profiles, reward and thresholds; not clinical results."
TAG = 2002
DEFAULT_SEED = 2026
OUT_ROOT = Path("results") / "alg002"
# Version-1 historical research (commit 0f1b6f4): the version-1 prior, never the deployed one (experiments/version1.py).
PRIOR_PATH = V1_PRIOR_PATH
FAMILY_R12A = 12  # E-R12a patients (common random numbers across difficulties)
FAMILY_RANDOM = 11  # generator of the random baseline
FAMILY_EU0 = 13
ARM_INDEX = {"QL-B": 0, "QL-A": 1, "QL-B-advanced": 20, "SWEEP": 100}
RESAMPLES = 2000
NEEDS_EASIER_BELOW = simulation_example_performance_config().medium_from  # 0.6 [SIM]
NEEDS_HARDER_FROM = simulation_example_performance_config().high_from  # 0.9 [SIM]
GATES = ("guarded", "unguarded")


@dataclass(frozen=True)
class Settings:
    """Budgets of one run (full or quick)."""

    profiles: tuple[str, ...]
    seeds: int
    budgets: tuple[int, ...]
    final_courses: int
    mid_courses: int
    course_sessions: int
    eu0_episodes: int
    r12a_courses: int
    r12b_budget: int
    sweep_budget: int
    sweep_seeds: int
    sweep_courses: int


FULL = Settings(tuple(PROFILE_NAMES), 5, (0, 600, 3000, 9000, 30000), 15, 6, 20, 300, 3, 9000, 9000, 3, 6)
QUICK = Settings(("limited", "advanced"), 2, (0, 120, 240), 1, 1, 20, 20, 1, 120, 120, 2, 1)


@functools.lru_cache(maxsize=1)
def pretrain_module() -> ModuleType:
    """`scripts/pretrain_web_agent.py` as a private module object (never run; nothing written), pinned to the
    version-1 protocol (`experiments.version1.pin_version1`: one target angle per set, no progression rule)."""
    spec = importlib.util.spec_from_file_location("alg002_pretrain_web_agent", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return pin_version1(module)


def training_config() -> TrainingConfig:
    """The pre-training session settings (spec reward, (2,1,1), 5 sets)."""
    return pretrain_module().training_config()


def make_gate(guarded: bool) -> SafetyGate:
    """Level bounds only, or with the D-048/D-055 run-time guards."""
    return pretrain_module().make_gate(training_config().difficulty, guarded)


def final_state(log: EpisodeLog, start: DifficultyState) -> DifficultyState:
    """Where the next session of the same patient starts."""
    return log.steps[-1].next_state if log.steps else start


def completed(log: EpisodeLog) -> bool:
    """True if the session ended SESSION_COMPLETED."""
    return (not log.first_set_quit) and bool(log.steps) and log.steps[-1].reward_outcome.name == "SESSION_COMPLETED"


def int_seed(master: int, *keys: int) -> int:
    """An int seed from `SeedSequence(master, spawn_key=keys)`."""
    return int(np.random.SeedSequence(master, spawn_key=tuple(keys)).generate_state(1)[0])


# ----- pure metric helpers ---------------------------------------------------------------------------


def tie_untrained_flags(q_row: np.ndarray, counts_row: np.ndarray, mask: np.ndarray, chosen: int) -> tuple[bool, bool]:
    """(tie, untrained) of one frozen decision (PLAN 5.11, C-3/C-4).

    tie: the chosen action's Q equals exactly the Q of another permitted action that is a maximiser.
    untrained: the chosen pair has update count 0.
    """
    best = q_row[mask].max()
    maximisers = np.flatnonzero(mask & (q_row == best))
    tie = bool(q_row[chosen] == best and len(maximisers) > 1)
    return tie, bool(counts_row[chosen] == 0)


def needed_direction(accuracy: float | None) -> int:
    """Existing metric IV interpretation (`scripts/evaluate_web_agent.py`): -1 easier, +1 harder, 0 none."""
    if accuracy is None or accuracy < NEEDS_EASIER_BELOW:
        return -1
    if accuracy >= NEEDS_HARDER_FROM:
        return +1
    return 0


DIRECTIONS = np.array([difficulty_direction(action_at(i)) for i in range(NUMBER_OF_ACTIONS)])

COUNT_KEYS = ("sessions", "completed", "first_set_quit", "quit_later", "decisions", "needed", "appropriate", "wrong",
              "needed_feasible", "appropriate_feasible", "adapted_sets", "band_sets", "d_sum", "above90_sets", "courses",
              "final_d_sum", "final_angle_sum", "ql_decisions", "ties", "untrained", "tie_or_untrained", "overrides")


def new_counts() -> dict[str, float]:
    """Zeroed counters for one (policy, gate, profile) cell."""
    return {k: 0.0 for k in COUNT_KEYS}


def add_counts(total: dict[str, float], part: Mapping[str, float]) -> None:
    """total += part, key by key."""
    for k in COUNT_KEYS:
        total[k] += part[k]


def _ratio(a: float, b: float) -> float | None:
    return a / b if b else None


def metrics_of(c: Mapping[str, float]) -> dict[str, float | None]:
    """PLAN 7.3 outcome metrics from the counters."""
    return {
        "completion": _ratio(c["completed"], c["sessions"]),
        "first_set_quit": _ratio(c["first_set_quit"], c["sessions"]),
        "quit": _ratio(c["quit_later"], c["sessions"]),
        "appropriate_all": _ratio(c["appropriate"], c["needed"]),
        "appropriate_feasible": _ratio(c["appropriate_feasible"], c["needed_feasible"]),
        "wrong_direction": _ratio(c["wrong"], c["needed"]),
        "band_time": _ratio(c["band_sets"], c["adapted_sets"]),
        "D_mean": _ratio(c["d_sum"], c["adapted_sets"]),
        "above90": _ratio(c["above90_sets"], c["adapted_sets"]),
        "final_D": _ratio(c["final_d_sum"], c["courses"]),
        "final_angle": _ratio(c["final_angle_sum"], c["courses"]),
        "tie_share": _ratio(c["ties"], c["ql_decisions"]),
        "untrained_share": _ratio(c["untrained"], c["ql_decisions"]),
        "tied_untrained": _ratio(c["tie_or_untrained"], c["ql_decisions"]),
        "overrides": c["overrides"],
    }


METRICS = ("completion", "first_set_quit", "quit", "appropriate_all", "appropriate_feasible", "wrong_direction", "band_time",
           "D_mean", "above90", "final_D", "final_angle", "tie_share", "untrained_share", "tied_untrained", "overrides")


class RecordingPatient:
    """Records the target accuracy of every set of the current session."""

    def __init__(self, patient: SyntheticPatient) -> None:
        self._patient = patient
        self.accuracies: list[float | None] = []

    def start_session(self) -> None:
        self.accuracies = []
        self._patient.start_session()

    def perform_set(self, settings) -> SetResult:  # noqa: ANN001 - ExerciseSettings
        result = self._patient.perform_set(settings)
        self.accuracies.append(result.observation.target_accuracy)
        return result


class RandomPolicy:
    """Uniform over the selection mask, with its own generator (the `random` baseline)."""

    def __init__(self, rng: np.random.Generator) -> None:
        self._rng = rng

    def propose(self, state: DifficultyState, mask: np.ndarray, last_observation: object, context: SafetyContext) -> Action:
        allowed = np.flatnonzero(mask)
        return action_at(int(allowed[self._rng.integers(len(allowed))]))


def session_counts(log: EpisodeLog, accuracies: Sequence[float | None], gate: SafetyGate, config: TrainingConfig,
                   q: np.ndarray | None, counts: np.ndarray | None) -> tuple[dict[str, float], list[object]]:
    """Counters of one evaluated session and its signature (for SC-1)."""
    c = new_counts()
    c["sessions"] = 1
    c["completed"] = float(completed(log))
    c["first_set_quit"] = float(log.first_set_quit)
    c["quit_later"] = float(bool(log.steps) and log.steps[-1].reward_outcome.name == "PATIENT_QUIT")
    signature: list[object] = [log.first_set_quit]
    for step in log.steps:
        c["decisions"] += 1
        c["overrides"] += float(step.overridden)
        accuracy = accuracies[step.decision - 1]
        need = needed_direction(accuracy)
        direction = difficulty_direction(step.executed_action)
        context = SafetyContext(completed_sets=step.decision, last_target_accuracy=accuracy)
        mask = selection_mask(step.state, context, gate, config, config.mask_mode)
        if need:
            c["needed"] += 1
            c["appropriate"] += direction == need
            c["wrong"] += direction == -need
            if bool(np.any(mask & (DIRECTIONS == need))):
                c["needed_feasible"] += 1
                c["appropriate_feasible"] += direction == need
        obs = step.observation
        acc = obs.target_accuracy
        c["adapted_sets"] += 1
        c["band_sets"] += (not obs.early_termination) and acc is not None and NEEDS_EASIER_BELOW <= acc < NEEDS_HARDER_FROM
        c["d_sum"] += difficulty_index(step.next_state, config.difficulty)
        c["above90_sets"] += step.next_state.target_angle_level >= 3
        if q is not None and counts is not None:
            chosen = action_index(step.proposed_action)
            tie, untrained = tie_untrained_flags(q[step.state_index], counts[step.state_index], mask, chosen)
            c["ql_decisions"] += 1
            c["ties"] += tie
            c["untrained"] += untrained
            c["tie_or_untrained"] += tie or untrained
        signature.append((step.executed_action.name, repr(step.reward), step.reward_outcome.name, repr(obs),
                          step.next_state.as_tuple()))
    return c, signature


def frozen_agent(q: np.ndarray) -> QLearningAgent:
    """A frozen agent holding `q` (greedy_action only; never learns)."""
    agent = QLearningAgent(q.shape[0], q.shape[1], spec_example_config(), np.random.default_rng(0))
    agent.load_q_table(q)
    return agent


@dataclass(frozen=True)
class Player:
    """What is evaluated: kind in {QL-B, QL-A, fixed_start, rule, random}."""

    kind: str
    q: np.ndarray | None = None
    counts: np.ndarray | None = None
    random_seed: int = 0


def evaluate(player: Player, guarded: bool, profiles: Sequence[str], courses: int, course_sessions: int, master: int,
             sig_courses: int = 0) -> tuple[dict[str, dict[str, float]], str]:
    """Frozen evaluation on fresh patients (one per course), paired across players by the patient seed.

    Patient of (profile, course): `SeedSequence(master, spawn_key=(2002, FAMILY_EVAL, profile_index, course))`.
    Returns counters per profile and a SHA-256 of the session signatures of the first `sig_courses` courses.
    """
    config = training_config()
    gate = make_gate(guarded)
    perf = simulation_example_performance_config()
    space_a = StateSpace(config.difficulty)
    agent = frozen_agent(player.q) if player.q is not None else None
    policy: EvaluationPolicy | None
    if player.kind == "QL-A":
        assert agent is not None
        policy = GreedyAgentPolicy(agent, space_a)
    elif player.kind == "fixed_start":
        policy = FixedPolicy()
    elif player.kind == "rule":
        policy = RuleBasedPolicy(simulation_example_rule_config())
    elif player.kind == "random":
        policy = RandomPolicy(np.random.default_rng(np.random.SeedSequence(master, spawn_key=(TAG, FAMILY_RANDOM, player.random_seed))))
    else:
        policy = None
    digest = hashlib.sha256()
    result: dict[str, dict[str, float]] = {}
    for profile in profiles:
        p_index = PROFILE_NAMES.index(profile)
        total = new_counts()
        for course in range(courses):
            rng = np.random.default_rng(np.random.SeedSequence(master, spawn_key=(TAG, FAMILY_EVAL, p_index, course)))
            patient = RecordingPatient(SyntheticPatient(get_profile(profile), rng))
            state = config.initial_state
            for k in range(course_sessions):
                session = replace(config, initial_state=state)
                if player.kind == "QL-B":
                    assert agent is not None
                    log, _ = run_episode_model_b(agent, patient, gate, session, perf, k, learn=False)
                else:
                    assert policy is not None
                    log = run_policy_episode(policy, patient, gate, session, k, space=space_a)
                part, sig = session_counts(log, patient.accuracies, gate, config, player.q, player.counts)
                add_counts(total, part)
                if course < sig_courses:
                    digest.update(repr((profile, course, k, sig)).encode())
                state = final_state(log, state)
            total["courses"] += 1
            total["final_d_sum"] += difficulty_index(state, config.difficulty)
            total["final_angle_sum"] += state.target_angle_level
        result[profile] = total
    return result, digest.hexdigest()


# ----- training -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Checkpoint:
    """A snapshot of a learner at a session budget."""

    budget: int
    q: np.ndarray
    counts: np.ndarray
    epsilon: float
    real_steps: int


def train(model: str, master: int, arm: str, seed: int, budgets: Sequence[int], profiles: Sequence[str], course_sessions: int,
          config: QLearningConfig | None = None) -> tuple[list[Checkpoint], list[int]]:
    """Pure Q-Learning trained like `pretrain(model)` with planning 0; snapshots at every budget.

    Round robin over `profiles`, a new patient per profile and course (D-051), courses of `course_sessions`,
    level-bounds gate (no guards), D-052 for Model B, terminal sessions for Model A. Returns the
    checkpoints and the 1/0 completion history of the training sessions.
    """
    pw = pretrain_module()
    tconfig = training_config()
    n_states = ModelBStateSpace(tconfig.difficulty).size if model == "B" else StateSpace(tconfig.difficulty).size
    streams = make_streams(int_seed(master, TAG, FAMILY_TRAIN, ARM_INDEX[arm], seed))
    agent = QLearningAgent(n_states, NUMBER_OF_ACTIONS, config or spec_example_config(), streams.exploration)
    gate = make_gate(False)
    perf = simulation_example_performance_config()
    per_round = len(profiles) * course_sessions
    if any(b % per_round for b in budgets):
        raise ValueError(f"budgets must be multiples of {per_round}")
    checkpoints: list[Checkpoint] = []
    history: list[int] = []
    episode = 0

    def snap() -> None:
        checkpoints.append(Checkpoint(episode, agent.q_table, agent.update_counts, agent.epsilon, agent.real_steps))

    if 0 in budgets:
        snap()
    while episode < max(budgets):
        patients = [SyntheticPatient(get_profile(name), streams.patient) for name in profiles]
        states = [tconfig.initial_state] * len(patients)
        for _ in range(course_sessions):
            for i, patient in enumerate(patients):
                session = replace(tconfig, initial_state=states[i])
                if model == "B":
                    log, _ = run_episode_model_b(agent, patient, gate, session, perf, episode,
                                                 continue_across_sessions=pw.CONTINUE_ACROSS_SESSIONS)
                else:
                    log = run_episode(agent, patient, gate, session, episode)
                states[i] = final_state(log, states[i])
                history.append(int(completed(log)))
                episode += 1
        if episode in budgets:
            snap()
    return checkpoints, history


def valid_masks(model: str) -> np.ndarray:
    """All-valid (level bounds) mask per state index of Model A or Model B."""
    config = training_config()
    gate = make_gate(False)
    space = StateSpace(config.difficulty)
    context = SafetyContext(completed_sets=1, last_target_accuracy=None)
    rows = [selection_mask(state, context, gate, config, config.mask_mode) for state in space.states()]
    table = np.array(rows, dtype=bool)
    return np.repeat(table, 3, axis=0) if model == "B" else table


def learner_state(cp: Checkpoint, previous: Checkpoint | None, masks: np.ndarray) -> dict[str, float]:
    """Pairs updated, Q range, epsilon and policy change since the previous checkpoint."""
    valid = masks
    counts = cp.counts[valid]
    agent = frozen_agent(cp.q)
    policy = agent.greedy_policy(masks)
    change = float("nan")
    if previous is not None:
        change = float(np.mean(policy != frozen_agent(previous.q).greedy_policy(masks)))
    return {"pairs_valid": float(valid.sum()), "pairs_updated_1": float((counts >= 1).sum()), "pairs_updated_10": float((counts >= 10).sum()),
            "q_min": float(cp.q.min()), "q_max": float(cp.q.max()), "epsilon": cp.epsilon, "policy_change": change,
            "real_steps": float(cp.real_steps), "update_count_sum": float(cp.counts.sum())}


# ----- tasks (process pool) ------------------------------------------------------------------------


def task_train_eval(args: tuple[str, int, int, Settings]) -> dict[str, Any]:
    """Train one QL arm and seed; evaluate every checkpoint under both gates."""
    arm, seed, master, s = args
    model = "B" if arm == "QL-B" else "A"
    start = time.perf_counter()
    checkpoints, history = train(model, master, arm, seed, s.budgets, s.profiles, s.course_sessions)
    masks = valid_masks(model)
    rows, states, sigs = [], [], {}
    previous = None
    for cp in checkpoints:
        courses = s.final_courses if cp.budget == max(s.budgets) else s.mid_courses
        for guarded in (True, False):
            counts, sig = evaluate(Player(arm, cp.q, cp.counts), guarded, s.profiles, courses, s.course_sessions, master,
                                   sig_courses=s.mid_courses if cp.budget == 0 else 0)
            if cp.budget == 0:
                sigs["guarded" if guarded else "unguarded"] = sig
            rows.append({"arm": arm, "seed": seed, "budget": cp.budget, "gate": "guarded" if guarded else "unguarded",
                         "courses": courses, "counts": counts})
        states.append(dict(arm=arm, seed=seed, budget=cp.budget, **learner_state(cp, previous, masks)))
        previous = cp
    saved = {cp.budget: {"q": cp.q.tolist(), "counts": cp.counts.tolist()} for cp in checkpoints
             if model == "B" and cp.budget in (max(s.budgets), s.r12b_budget)}
    return {"kind": "train", "arm": arm, "seed": seed, "rows": rows, "states": states, "history": history,
            "sc1": sigs, "saved": saved, "seconds": time.perf_counter() - start}


def task_baseline(args: tuple[str, int, int, Settings]) -> dict[str, Any]:
    """Evaluate one baseline (both gates) with the final number of courses."""
    kind, seed, master, s = args
    rows, sigs = [], {}
    for guarded in (True, False):
        counts, sig = evaluate(Player(kind, random_seed=seed), guarded, s.profiles, s.final_courses, s.course_sessions, master,
                               sig_courses=s.mid_courses)
        sigs["guarded" if guarded else "unguarded"] = sig
        rows.append({"arm": kind, "seed": seed, "budget": -1, "gate": "guarded" if guarded else "unguarded",
                     "courses": s.final_courses, "counts": counts})
    return {"kind": "baseline", "arm": kind, "seed": seed, "rows": rows, "sc1": sigs}


def task_eu0(args: tuple[str, int, int, Settings]) -> dict[str, Any]:
    """E-U0 (C-4): DEV-008-like QL-A, default reward, level-bounds gate, single sessions from (2,1,1)."""
    profile, seed, master, s = args
    base = training_config()
    config = TrainingConfig(difficulty=base.difficulty, reward=simulation_example_reward_config(), initial_state=DifficultyState(2, 1, 1),
                            sets_per_session=base.sets_per_session, episodes=s.eu0_episodes)
    streams = make_streams(int_seed(master, TAG, FAMILY_EU0, PROFILE_NAMES.index(profile), seed))
    agent = QLearningAgent(StateSpace(config.difficulty).size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    patient = SyntheticPatient(get_profile(profile), streams.patient)
    gate = make_gate(False)
    for e in range(s.eu0_episodes):
        run_episode(agent, patient, gate, config, e)
    space = StateSpace(config.difficulty)
    path = greedy_path(agent, config, gate, space)
    q, counts = agent.q_table, agent.update_counts
    flags = []
    for t, state in enumerate(path[:-1], start=1):
        mask = selection_mask(state, SafetyContext(completed_sets=t, last_target_accuracy=None), gate, config, config.mask_mode)
        idx = space.index_of(state)
        chosen = agent.greedy_action(idx, mask)
        tie, untrained = tie_untrained_flags(q[idx], counts[idx], mask, chosen)
        flags.append({"decision": t, "action": action_at(chosen).name, "tie": tie, "untrained": untrained})
    return {"kind": "eu0", "profile": profile, "seed": seed, "epsilon": agent.epsilon, "flags": flags}


def run_task(task: tuple[str, tuple]) -> dict[str, Any]:
    """Dispatcher for the process pool (top-level, picklable)."""
    name, args = task
    return {"train": task_train_eval, "baseline": task_baseline, "eu0": task_eu0, "r12a": task_r12a, "r12b": task_r12b,
            "sweep": task_sweep}[name](args)

def pool_map(tasks: Sequence[tuple[str, tuple]], workers: int) -> list[dict[str, Any]]:
    """Results in task order, independent of the worker count."""
    if workers > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(run_task, tasks))
    return [run_task(t) for t in tasks]


# ----- statistics ---------------------------------------------------------------------------------


def ci(values: Sequence[float | None], key: str, master: int) -> tuple[float, float]:
    """95 % percentile bootstrap CI of the mean (2000 resamples), generator keyed by the cell name."""
    rng = np.random.default_rng(np.random.SeedSequence(master, spawn_key=(TAG, FAMILY_BOOTSTRAP, zlib.crc32(key.encode()))))
    return bootstrap_ci(values, rng, RESAMPLES)


def pooled(counts: Mapping[str, Mapping[str, float]], profiles: Sequence[str]) -> dict[str, float]:
    """Counters summed over profiles."""
    total = new_counts()
    for p in profiles:
        add_counts(total, counts[p])
    return total


def cell_value(row: Mapping[str, Any], metric: str, profile: str, profiles: Sequence[str]) -> float | None:
    """Metric of one evaluation row for a profile or 'all' (pooled)."""
    counts = row["counts"]
    assert isinstance(counts, dict)
    c = pooled(counts, profiles) if profile == "all" else counts[profile]
    value = metrics_of(c)[metric]
    return None if value is None else float(value)


def diff_verdict(a: Sequence[float | None], b: Sequence[float | None], key: str, master: int) -> dict[str, Any]:
    """Paired difference a - b per seed: mean, CI, verdict (D-042 rule)."""
    diffs = [x - y for x, y in zip(a, b) if x is not None and y is not None]
    low, high = ci(diffs, key, master)
    return {"mean": statistics.fmean(diffs) if diffs else math.nan, "ci_low": low, "ci_high": high,
            "verdict": paired_verdict(low, high), "n": len(diffs)}


# ----- curve ----------------------------------------------------------------------------------------


def _csv(path: Path, columns: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow(["" if row.get(c) is None else (repr(row[c]) if isinstance(row.get(c), float) else row[c]) for c in columns])


def _json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=1, sort_keys=True, default=float) + "\n", encoding="utf-8", newline="\n")


def run_curve(out_dir: Path, master: int, s: Settings, workers: int, svg: bool) -> dict[str, Any]:
    """PLAN 7.1-7.5 and E-U0. Writes config.json BEFORE training, then the results."""
    out_dir.mkdir(parents=True, exist_ok=True)
    _json(out_dir / "config.json", {"banner": BANNER, "settings": s.__dict__, "master_seed": master, "tag": TAG,
                                    "reward_config": repr(pretrain_module().reward_config()),
                                    "criteria": {"U1": "vs random: completion and band_time both positive",
                                                 "U2": "30000 vs budget 0 (= fixed_start, SC-1): completion positive, or completion not negative and band_time positive",
                                                 "U3": "per profile completion vs fixed_start not negative",
                                                 "U4": "D_mean(advanced) - D_mean(limited) positive",
                                                 "U5": "descriptive: appropriate_all (primary) / appropriate_feasible (sensitivity) vs rule and 0.9; above90 advanced",
                                                 "verdict": "useful if U1-U4; partly useful if U1 and U2 only; else not shown"},
                                    "metric_iv": "appropriate_all = existing definition (primary); appropriate_feasible = sensitivity analysis"})
    tasks: list[tuple[str, tuple]] = [("train", (arm, seed, master, s)) for arm in ("QL-B", "QL-A") for seed in range(s.seeds)]
    tasks += [("baseline", (kind, 0, master, s)) for kind in ("fixed_start", "rule")]
    tasks += [("baseline", ("random", seed, master, s)) for seed in range(s.seeds)]
    tasks += [("eu0", (p, seed, master, s)) for p in s.profiles for seed in range(s.seeds)]
    started = time.perf_counter()
    results = pool_map(tasks, workers)
    wall = time.perf_counter() - started
    rows = [row for r in results if r["kind"] in ("train", "baseline") for row in r["rows"]]
    final_budget = max(s.budgets)
    # cells.csv: every metric of every evaluation row, per profile and pooled
    cell_rows = []
    for row in rows:
        for profile in list(s.profiles) + ["all"]:
            entry = {k: row[k] for k in ("arm", "seed", "budget", "gate", "courses")}
            entry["profile"] = profile
            for m in METRICS:
                entry[m] = cell_value(row, m, profile, s.profiles)
            cell_rows.append(entry)
    _csv(out_dir / "cells.csv", ("arm", "seed", "budget", "gate", "courses", "profile") + METRICS, cell_rows)
    states = [st for r in results if r["kind"] == "train" for st in r["states"]]
    _csv(out_dir / "learner_state.csv", ("arm", "seed", "budget", "pairs_valid", "pairs_updated_1", "pairs_updated_10", "q_min", "q_max",
                                          "epsilon", "policy_change", "real_steps", "update_count_sum"), states)
    # summary per arm x budget x gate x profile: mean, sd, CI over seeds
    def values(arm: str, budget: int, gate: str, metric: str, profile: str) -> list[float | None]:
        sel = [r for r in rows if r["arm"] == arm and r["budget"] == budget and r["gate"] == gate]
        sel.sort(key=lambda r: r["seed"])
        return [cell_value(r, metric, profile, s.profiles) for r in sel]

    summary = []
    keys = sorted({(r["arm"], r["budget"], r["gate"]) for r in rows}, key=lambda k: (str(k[0]), int(k[1]), str(k[2])))
    for arm, budget, gate in keys:
        for profile in list(s.profiles) + ["all"]:
            for m in METRICS:
                v = [x for x in values(arm, budget, gate, m, profile) if x is not None]
                if not v:
                    continue
                low, high = ci(v, f"{arm}|{budget}|{gate}|{profile}|{m}", master)
                summary.append({"arm": arm, "budget": budget, "gate": gate, "profile": profile, "metric": m, "n": len(v),
                                "mean": statistics.fmean(v), "sd": statistics.stdev(v) if len(v) > 1 else None, "ci_low": low, "ci_high": high})
    _csv(out_dir / "summary.csv", ("arm", "budget", "gate", "profile", "metric", "n", "mean", "sd", "ci_low", "ci_high"), summary)
    # sanity checks
    sc1 = {}
    fixed = next(r for r in results if r["kind"] == "baseline" and r["arm"] == "fixed_start")
    for r in results:
        if r["kind"] == "train":
            for gate in GATES:
                sc1[f"{r['arm']}/seed{r['seed']}/{gate}"] = r["sc1"][gate] == fixed["sc1"][gate]
    sc2 = sum(cell_value(row, "overrides", "all", s.profiles) or 0.0 for row in rows)
    sc3 = all(st["real_steps"] == st["update_count_sum"] for st in states)
    sanity = {"SC-1": all(sc1.values()), "SC-1_detail": sc1, "SC-2_overrides": sc2, "SC-2": sc2 == 0, "SC-3": sc3}
    # U criteria (QL-B guarded at the final budget, pooled)
    def ql(arm: str, gate: str, metric: str, profile: str = "all") -> list[float | None]:
        return values(arm, final_budget, gate, metric, profile)

    def base(kind: str, gate: str, metric: str, profile: str = "all") -> list[float | None]:
        v = values(kind, -1, gate, metric, profile)
        return v * s.seeds if len(v) == 1 else v

    def criteria(arm: str, gate: str) -> dict[str, Any]:
        out: dict[str, Any] = {}
        k = f"{arm}|{gate}"
        u1c = diff_verdict(ql(arm, gate, "completion"), base("random", gate, "completion"), k + "|U1c", master)
        u1b = diff_verdict(ql(arm, gate, "band_time"), base("random", gate, "band_time"), k + "|U1b", master)
        out["U1"] = {"completion": u1c, "band_time": u1b, "pass": u1c["verdict"] == "positive" and u1b["verdict"] == "positive"}
        u2c = diff_verdict(ql(arm, gate, "completion"), base("fixed_start", gate, "completion"), k + "|U2c", master)
        u2b = diff_verdict(ql(arm, gate, "band_time"), base("fixed_start", gate, "band_time"), k + "|U2b", master)
        out["U2"] = {"completion": u2c, "band_time": u2b,
                     "pass": u2c["verdict"] == "positive" or (u2c["verdict"] != "negative" and u2b["verdict"] == "positive")}
        per = {p: diff_verdict(ql(arm, gate, "completion", p), base("fixed_start", gate, "completion", p), k + f"|U3|{p}", master)
               for p in s.profiles}
        out["U3"] = {"per_profile": per, "pass": all(v["verdict"] != "negative" for v in per.values())}
        if "advanced" in s.profiles and "limited" in s.profiles:
            u4 = diff_verdict(ql(arm, gate, "D_mean", "advanced"), ql(arm, gate, "D_mean", "limited"), k + "|U4", master)
            out["U4"] = {"difference": u4, "pass": u4["verdict"] == "positive"}
        else:
            out["U4"] = {"pass": False, "note": "advanced or limited not evaluated"}
        u5 = {}
        for m in ("appropriate_all", "appropriate_feasible"):
            v = [x for x in ql(arm, gate, m) if x is not None]
            r = [x for x in base("rule", gate, m)[:1] if x is not None]
            u5[m] = {"ql_mean": statistics.fmean(v) if v else None, "ql_ci": ci(v, k + f"|U5|{m}", master),
                     "rule": r[0] if r else None, "spec_target": 0.9,
                     "vs_rule": diff_verdict(ql(arm, gate, m), base("rule", gate, m), k + f"|U5r|{m}", master)}
        adv = [x for x in ql(arm, gate, "above90", "advanced")] if "advanced" in s.profiles else []
        u5["above90_advanced"] = [x for x in adv]
        out["U5"] = u5
        u1, u2, u3, u4 = (bool(out[u]["pass"]) for u in ("U1", "U2", "U3", "U4"))
        out["verdict"] = ("learns a useful policy under this simulator" if u1 and u2 and u3 and u4
                          else "partly useful" if u1 and u2 else "not shown")
        return out

    crit = {"QL-B guarded (primary)": criteria("QL-B", "guarded"), "QL-B unguarded": criteria("QL-B", "unguarded"),
            "QL-A unguarded": criteria("QL-A", "unguarded"), "QL-A guarded (secondary)": criteria("QL-A", "guarded")}
    eu0 = [r for r in results if r["kind"] == "eu0"]
    decisions = [f for r in eu0 for f in r["flags"]]
    eu0_summary = {"runs": len(eu0), "decisions": len(decisions),
                   "keep_share": sum(f["action"] == "KEEP" for f in decisions) / max(len(decisions), 1),
                   "tie_share": sum(f["tie"] for f in decisions) / max(len(decisions), 1),
                   "untrained_share": sum(f["untrained"] for f in decisions) / max(len(decisions), 1),
                   "tie_or_untrained_share": sum(f["tie"] or f["untrained"] for f in decisions) / max(len(decisions), 1),
                   "keep_and_tie_or_untrained": sum(f["action"] == "KEEP" and (f["tie"] or f["untrained"]) for f in decisions),
                   "keep_decisions": sum(f["action"] == "KEEP" for f in decisions),
                   "epsilon_mean": statistics.fmean(float(r["epsilon"]) for r in eu0) if eu0 else None,
                   "per_run": eu0}
    curve = {}
    for r in results:
        if r["kind"] == "train":
            h = r["history"]
            assert isinstance(h, list)
            curve[f"{r['arm']}/{r['seed']}"] = [statistics.fmean(h[i:i + 600]) for i in range(0, len(h) - 599, 600)]
    _json(out_dir / "results.json", {"banner": BANNER, "sanity": sanity, "criteria": crit, "eu0": eu0_summary,
                                     "training_completion_per_600": curve,
                                     "caveats": ["n = 5 training seeds: percentile CIs are coarse; no multiple-comparison correction",
                                                 "evaluation pairing across policies is exact for set 1 only (DEV-004 R-2)",
                                                 "wrong_direction is 0 by construction under the guarded gate",
                                                 "[SIM] simulator, reward and thresholds; not clinical"]})
    saved = {f"{r['arm']}/{r['seed']}": r["saved"] for r in results if r["kind"] == "train" and r["arm"] == "QL-B"}
    _json(out_dir / "qtables.json", saved)
    if svg:
        _curve_plots(out_dir, rows, s)
    _csv(out_dir / "timing.csv", ("part", "seconds"), [{"part": f"wall (workers={workers})", "seconds": round(wall, 3)}] +
         [{"part": f"train {r['arm']} seed {r['seed']}", "seconds": round(float(r["seconds"]), 3)} for r in results if r["kind"] == "train"])
    _summary_md(out_dir, sanity, crit, eu0_summary, summary, s)
    return {"sanity": sanity, "criteria": crit, "eu0": eu0_summary, "wall": wall}


def _curve_plots(out_dir: Path, rows: Sequence[Mapping[str, Any]], s: Settings) -> None:
    for metric in ("completion", "band_time", "appropriate_all", "appropriate_feasible", "above90", "tied_untrained", "D_mean"):
        series = []
        for arm, gate in (("QL-B", "guarded"), ("QL-B", "unguarded"), ("QL-A", "unguarded")):
            points, band = [], []
            for b in s.budgets:
                v = [cell_value(r, metric, "all", s.profiles) for r in rows if r["arm"] == arm and r["budget"] == b and r["gate"] == gate]
                v2 = [x for x in v if x is not None]
                if v2:
                    points.append((float(b), statistics.fmean(v2)))
                    band.append((float(b), min(v2), max(v2)))
            series.append(Series(f"{arm} {gate}", points, band))
        for kind in ("fixed_start", "rule", "random"):
            v = [cell_value(r, metric, "all", s.profiles) for r in rows if r["arm"] == kind and r["gate"] == "guarded"]
            v2 = [x for x in v if x is not None]
            if v2:
                m = statistics.fmean(v2)
                series.append(Series(f"{kind} guarded", [(float(min(s.budgets)), m), (float(max(s.budgets)), m)], (), True))
        write_svg(out_dir / f"curve_{metric}.svg", line_chart(f"Pure Q-Learning: {metric} vs training sessions (pooled profiles)",
                                                              "training sessions", f"{metric} (mean; band = min..max over seeds)", series))


def _summary_md(out_dir: Path, sanity: Mapping[str, Any], crit: Mapping[str, Mapping[str, Any]], eu0: Mapping[str, Any],
                summary: Sequence[Mapping[str, Any]], s: Settings) -> None:
    lines = ["# ALG-002 usefulness of pure Q-Learning under the simulator", "", BANNER, "",
             f"Sanity: SC-1 {sanity['SC-1']}, SC-2 overrides {sanity['SC-2_overrides']}, SC-3 {sanity['SC-3']}", ""]
    for name, c in crit.items():
        lines.append(f"## {name}: {c['verdict']}")
        for u in ("U1", "U2", "U3", "U4"):
            lines.append(f"- {u}: pass = {c[u]['pass']}")
        lines.append("")
    lines += [f"E-U0: {json.dumps({k: v for k, v in eu0.items() if k != 'per_run'}, default=float)}", "",
              "## Pooled metrics at the final budget (mean [95 % CI] over seeds)", "", "| arm | gate | metric | mean | CI |", "|---|---|---|---|---|"]
    for row in summary:
        if row["profile"] == "all" and row["budget"] in (max(s.budgets), -1, 0):
            lines.append(f"| {row['arm']} (budget {row['budget']}) | {row['gate']} | {row['metric']} | {float(row['mean']):.4f} | "
                         f"[{float(row['ci_low']):.4f}, {float(row['ci_high']):.4f}] |")
    lines += ["", "Caveats: n = 5 seeds (coarse percentile CIs, no multiplicity correction); pairing exact for set 1 only; "
              "[SIM] settings only.", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


# ----- r12 ------------------------------------------------------------------------------------------


def task_r12a(args: tuple[str, int, int, Settings]) -> dict[str, Any]:
    """E-R12a for one profile: KEEP-only courses at each of the 60 difficulties (common random patients)."""
    profile, _, master, s = args
    config = training_config()
    gate = make_gate(False)
    space = StateSpace(config.difficulty)
    p_index = PROFILE_NAMES.index(profile)
    cells = []
    for d in space.states():
        per_course = []
        for course in range(s.r12a_courses):
            rng = np.random.default_rng(np.random.SeedSequence(master, spawn_key=(TAG, FAMILY_R12A, p_index, course)))
            patient = SyntheticPatient(get_profile(profile), rng)
            rewards, returns, done = [], [], 0
            for k in range(s.course_sessions):
                log = run_policy_episode(FixedPolicy(), patient, gate, replace(config, initial_state=d), k, space=space)
                rewards += [st.reward for st in log.steps]
                returns.append(sum(0.9**i * st.reward for i, st in enumerate(log.steps)))
                done += completed(log)
            per_course.append({"mean_step_reward": statistics.fmean(rewards) if rewards else math.nan,
                               "discounted_return": statistics.fmean(returns), "completion": done / s.course_sessions})
        cells.append({"difficulty": d.as_tuple(), "courses": per_course})
    return {"kind": "r12a", "profile": profile, "cells": cells}


def task_r12b(args: tuple[str, int, int, Settings]) -> dict[str, Any]:
    """E-R12b: QL-B trained on `advanced` only (courses, D-052, unguarded) for one seed; evaluated on advanced."""
    _, seed, master, s = args
    checkpoints, _ = train("B", master, "QL-B-advanced", seed, (s.r12b_budget,), ("advanced",), s.course_sessions)
    cp = checkpoints[-1]
    evals = {}
    for guarded in (True, False):
        counts, _ = evaluate(Player("QL-B", cp.q, cp.counts), guarded, ("advanced",), s.final_courses, s.course_sessions, master)
        evals["guarded" if guarded else "unguarded"] = metrics_of(counts["advanced"])
    return {"kind": "r12b", "seed": seed, "q": cp.q.tolist(), "counts": cp.counts.tolist(), "evals": evals}


def angle2_pairs(q: np.ndarray, counts: np.ndarray) -> dict[str, float]:
    """INCREASE_ANGLE at angle level 2, p in {MEDIUM, HIGH}: coverage, mean Q gap to the guarded max, greedy share."""
    config = training_config()
    space_b = ModelBStateSpace(config.difficulty)
    inc = action_index(Action.INCREASE_ANGLE)
    gaps, covered, greedy = [], 0, 0
    states = [st for st in space_b.difficulty_space.states() if st.target_angle_level == 2]
    for st in states:
        for level in (PerformanceLevel.MEDIUM, PerformanceLevel.HIGH):
            idx = space_b.index_of(st, level)
            mask = guard_mask(st, level, config.difficulty)
            best = q[idx][mask].max()
            gaps.append(float(q[idx, inc] - best))
            covered += counts[idx, inc] >= 1
            greedy += int(np.flatnonzero(mask & (q[idx] == best))[0]) == inc
    n = len(gaps)
    return {"pairs": n, "covered_share": covered / n, "mean_gap": statistics.fmean(gaps), "max_gap": max(gaps), "greedy_share": greedy / n}


def prior_analysis(master_seed: int = 2027, patients: int = 15, course: int = 20) -> dict[str, Any]:
    """E-R12d: the committed prior, read-only, replayed as in ALG-001A T3 (seed [2027, profile, j], guarded)."""
    prior = json.loads(PRIOR_PATH.read_text(encoding="utf-8"))
    q = np.array(prior["q"], dtype=float)
    counts = np.array(prior["updateCounts"], dtype=np.int64)
    config = training_config()
    space_b = ModelBStateSpace(config.difficulty)
    agent = frozen_agent(q)
    gate = make_gate(True)
    perf = simulation_example_performance_config()
    visits = np.zeros(space_b.size, dtype=np.int64)
    decisions = 0
    above = 0
    for pi, name in enumerate(PROFILE_NAMES):
        for j in range(patients):
            patient = SyntheticPatient(get_profile(name), np.random.default_rng([master_seed, pi, j]))
            state = config.initial_state
            for k in range(course):
                log, _ = run_episode_model_b(agent, patient, gate, replace(config, initial_state=state), perf, k, learn=False)
                for step in log.steps:
                    visits[step.state_index] += 1
                    decisions += 1
                    above += step.next_state.target_angle_level >= 3
                state = final_state(log, state)
    inc = action_index(Action.INCREASE_ANGLE)
    rows = []
    for idx in np.flatnonzero(visits):
        st, level = space_b.state_at(int(idx))
        if st.target_angle_level != 2 or level is PerformanceLevel.LOW:
            continue
        mask = guard_mask(st, level, config.difficulty)
        succ = apply_action(st, Action.INCREASE_ANGLE, config.difficulty)
        succ_v = {lv.name: float(q[space_b.index_of(succ, lv)][guard_mask(succ, lv, config.difficulty)].max()) for lv in PerformanceLevel}
        rows.append({"state": int(idx), "difficulty": st.as_tuple(), "p": level.name, "visits": int(visits[idx]),
                     "q_inc_minus_max": float(q[idx, inc] - q[idx][mask].max()), "count_inc": int(counts[idx, inc]),
                     "count_state": int(counts[idx].sum()), "greedy": action_at(int(np.flatnonzero(mask & (q[idx] == q[idx][mask].max()))[0])).name,
                     "v_angle3_successor": succ_v})
    return {"decisions": decisions, "above90_decisions": above, "visited_states": int((visits > 0).sum()), "angle2_rows": rows}


def run_r12(out_dir: Path, curve_dir: Path, master: int, s: Settings, workers: int) -> dict[str, Any]:
    """E-R12a..d and the PLAN 4.1 classification."""
    out_dir.mkdir(parents=True, exist_ok=True)
    _json(out_dir / "config.json", {"banner": BANNER, "settings": s.__dict__, "master_seed": master,
                                    "rule": {"i": "E-R12a: no angle >= 3 cell beats the best angle <= 2 cell for advanced (CI of the difference not > 0) -> reward / Phase 4",
                                             "ii": "E-R12a CI > 0 and single-profile QL (E-R12b) goes above 90 deg (above90 > 0, guarded) in >= 3/5 seeds -> ALG-003E",
                                             "iii": "E-R12a CI > 0 and E-R12b < 3/5 seeds -> investigate coverage; undetermined if unresolved"},
                                    "r12a_primary_metric": "mean_step_reward (course-level paired bootstrap)"})
    tasks: list[tuple[str, tuple]] = [("r12b", ("advanced", seed, master, s)) for seed in range(s.seeds)]
    tasks += [("r12a", (p, 0, master, s)) for p in s.profiles]
    started = time.perf_counter()
    results = pool_map(tasks, workers)
    # E-R12a
    r12a = {}
    for r in (x for x in results if x["kind"] == "r12a"):
        cells = r["cells"]
        assert isinstance(cells, list)

        def mean_of(cell: Mapping[str, Any], key: str = "mean_step_reward") -> float:
            return statistics.fmean(c[key] for c in cell["courses"])
        best = max(cells, key=mean_of)
        low = max((c for c in cells if c["difficulty"][0] <= 2), key=mean_of)
        high = max((c for c in cells if c["difficulty"][0] >= 3), key=mean_of)
        diffs = [h["mean_step_reward"] - lo["mean_step_reward"] for h, lo in zip(high["courses"], low["courses"])]
        lo_ci, hi_ci = ci(diffs, f"r12a|{r['profile']}", master)
        r12a[str(r["profile"])] = {"best": best["difficulty"], "best_value": mean_of(best),
                                   "best_low_angle": low["difficulty"], "best_low_value": mean_of(low),
                                   "best_high_angle": high["difficulty"], "best_high_value": mean_of(high),
                                   "difference": statistics.fmean(diffs), "ci": (lo_ci, hi_ci),
                                   "completion_best_low": mean_of(low, "completion"), "completion_best_high": mean_of(high, "completion"),
                                   "cells": [{"difficulty": c["difficulty"], "mean_step_reward": mean_of(c),
                                              "discounted_return": mean_of(c, "discounted_return"), "completion": mean_of(c, "completion")}
                                             for c in cells]}
    # E-R12b
    r12b_runs = [x for x in results if x["kind"] == "r12b"]
    r12b = {"advanced_only": [{"seed": x["seed"], "evals": x["evals"],
                               "angle2_increase": angle2_pairs(np.array(x["q"]), np.array(x["counts"]))} for x in r12b_runs]}
    saved = json.loads((curve_dir / "qtables.json").read_text(encoding="utf-8"))
    mixture = []
    final_tables = []
    for key in sorted(saved):
        tables = saved[key]
        if str(s.r12b_budget) in tables:
            q, c = np.array(tables[str(s.r12b_budget)]["q"]), np.array(tables[str(s.r12b_budget)]["counts"])
            evals = {}
            for guarded in (True, False):
                counts, _ = evaluate(Player("QL-B", q, c), guarded, ("advanced",), s.final_courses, s.course_sessions, master)
                evals["guarded" if guarded else "unguarded"] = metrics_of(counts["advanced"])
            mixture.append({"run": key, "evals": evals, "angle2_increase": angle2_pairs(q, c)})
        final_tables.append((np.array(tables[str(max(s.budgets))]["q"]), np.array(tables[str(max(s.budgets))]["counts"])))
    r12b["mixture"] = mixture
    seeds_above = sum(1 for x in r12b_runs if (x["evals"]["guarded"]["above90"] or 0) > 0)    # E-R12c
    mean_q = np.mean([q for q, _ in final_tables], axis=0)
    counts_all = np.array([c for _, c in final_tables])
    masks = valid_masks("B")
    seen = (counts_all >= 1).sum(axis=0)
    some_not_all = int(((seen > 0) & (seen < len(final_tables)) & masks).sum())
    summed = counts_all.sum(axis=0)
    r12c = {"pairs_updated_in_some_not_all_seeds": some_not_all, "valid_pairs": int(masks.sum()), "evals": {}}
    for guarded in (True, False):
        counts, _ = evaluate(Player("QL-B", mean_q, summed), guarded, s.profiles, s.final_courses, s.course_sessions, master)
        r12c["evals"]["guarded" if guarded else "unguarded"] = {p: metrics_of(counts[p]) for p in s.profiles} | {
            "all": metrics_of(pooled(counts, s.profiles))}
    # E-R12d
    r12d = prior_analysis()
    # classification
    adv = r12a.get("advanced")
    if adv is None:
        klass = "undetermined (advanced not evaluated)"
    elif not adv["ci"][0] > 0:
        klass = "(i) reward / Phase 4"
    elif seeds_above >= 3:
        klass = "(ii) ALG-003E (mixture / ensemble / planning)"
    else:
        klass = "(iii) investigate Q-Learning coverage; undetermined"
    out = {"banner": BANNER, "r12a": r12a, "r12b": r12b, "r12b_seeds_above90_guarded": seeds_above, "r12c": r12c, "r12d": r12d,
           "classification": klass, "wall_seconds_excluded_from_comparison": None}
    _json(out_dir / "results.json", out)
    _csv(out_dir / "timing.csv", ("part", "seconds"), [{"part": f"wall (workers={workers})", "seconds": round(time.perf_counter() - started, 3)}])
    lines = ["# ALG-002 R-12 diagnostics", "", BANNER, "", f"Classification: **{klass}**", "", "| profile | best | best angle<=2 | best angle>=3 | diff (high - low) | CI |",
             "|---|---|---|---|---|---|"]
    for p, v in r12a.items():
        lines.append(f"| {p} | {v['best']} {v['best_value']:.3f} | {v['best_low_angle']} {v['best_low_value']:.3f} | "
                     f"{v['best_high_angle']} {v['best_high_value']:.3f} | {v['difference']:.3f} | [{v['ci'][0]:.3f}, {v['ci'][1]:.3f}] |")
    lines += ["", f"E-R12b seeds with above90 > 0 (guarded): {seeds_above}/{len(r12b_runs)}", ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return out


# ----- sweep ----------------------------------------------------------------------------------------


def sweep_settings() -> dict[str, QLearningConfig]:
    """Default + the 10 one-at-a-time alternatives of PLAN 8.2."""
    d = spec_example_config()
    eps = d.epsilon
    return {
        "default": d,
        "alpha=0.05": replace(d, learning_rate=0.05), "alpha=0.2": replace(d, learning_rate=0.2), "alpha=0.5": replace(d, learning_rate=0.5),
        "gamma=0.5": replace(d, discount=0.5), "gamma=0.99": replace(d, discount=0.99),
        "eps=const0.05": replace(d, epsilon=EpsilonSchedule(0.05)), "eps=const0.2": replace(d, epsilon=EpsilonSchedule(0.2)),
        "eps=0.9*0.999^k": replace(d, epsilon=EpsilonSchedule(eps.initial, 0.999, 0.0)),
        "Q0=+50": replace(d, initial_q=50.0), "Q0=-62.5": replace(d, initial_q=-62.5),
    }


def task_sweep(args: tuple[str, int, int, Settings]) -> dict[str, Any]:
    """Train QL-B with one setting and seed (shared training seed key across settings) and evaluate guarded."""
    name, seed, master, s = args
    checkpoints, _ = train("B", master, "SWEEP", seed, (s.sweep_budget,), s.profiles, s.course_sessions, sweep_settings()[name])
    cp = checkpoints[-1]
    counts, _ = evaluate(Player("QL-B", cp.q, cp.counts), True, s.profiles, s.sweep_courses, s.course_sessions, master)
    masks = valid_masks("B")
    return {"kind": "sweep", "name": name, "seed": seed, "metrics": metrics_of(pooled(counts, s.profiles)),
            "q_min": float(cp.q.min()), "q_max": float(cp.q.max()), "untrained_valid_pairs": int(((cp.counts == 0) & masks).sum())}


def run_sweep(out_dir: Path, master: int, s: Settings, workers: int) -> dict[str, Any]:
    """PLAN 8.2 screen and its pre-registered reading."""
    out_dir.mkdir(parents=True, exist_ok=True)
    names = list(sweep_settings())
    _json(out_dir / "config.json", {"banner": BANNER, "settings": s.__dict__, "master_seed": master, "alternatives": names,
                                    "reading": "default not contradicted unless an alternative is positive vs default on >= 2 of "
                                               "{completion, band_time, appropriate_feasible} and negative on none (paired by seed)"})
    started = time.perf_counter()
    results = pool_map([("sweep", (n, seed, master, s)) for n in names for seed in range(s.sweep_seeds)], workers)
    by = {(r["name"], r["seed"]): r for r in results}
    rows, dominating = [], []
    for n in names:
        row: dict[str, Any] = {"setting": n}
        positives = negatives = 0
        for m in ("completion", "band_time", "appropriate_feasible", "appropriate_all", "D_mean", "tied_untrained"):
            a = [by[(n, k)]["metrics"][m] for k in range(s.sweep_seeds)]
            b =[by[("default", k)]["metrics"][m] for k in range(s.sweep_seeds)]
            row[f"{m}_mean"] = statistics.fmean(x for x in a if x is not None) if any(x is not None for x in a) else None
            if n != "default":
                dv = diff_verdict(a, b, f"sweep|{n}|{m}", master)
                row[f"{m}_diff"], row[f"{m}_verdict"] = dv["mean"], dv["verdict"]
                if m in ("completion", "band_time", "appropriate_feasible"):
                    positives += dv["verdict"] == "positive"
                    negatives += dv["verdict"] == "negative"
        row["q_min"] = min(float(by[(n, k)]["q_min"]) for k in range(s.sweep_seeds))
        row["q_max"] = max(float(by[(n, k)]["q_max"]) for k in range(s.sweep_seeds))
        row["untrained_valid_pairs_mean"] = statistics.fmean(float(by[(n, k)]["untrained_valid_pairs"]) for k in range(s.sweep_seeds))
        if n != "default" and positives >= 2 and negatives == 0:
            dominating.append(n)
        rows.append(row)
    reading = ("default not contradicted in this screen" if not dominating
               else "alternative(s) " + ", ".join(dominating) + " dominate in this screen, to be investigated (not a recommendation to change the spec value)")
    cols = sorted({k for r in rows for k in r if k != "setting"})
    _csv(out_dir / "sweep.csv", ["setting"] + cols, rows)
    _json(out_dir / "results.json", {"banner": BANNER, "rows": rows, "reading": reading, "runs": results,
                                     "caveat": f"{s.sweep_seeds} seeds: most cells are expected to be inconclusive"})
    _csv(out_dir / "timing.csv", ("part", "seconds"), [{"part": f"wall (workers={workers})", "seconds": round(time.perf_counter() - started, 3)}])
    return {"reading": reading, "rows": rows}


# ----- pilot / CLI ----------------------------------------------------------------------------------


def pilot(master: int) -> dict[str, float]:
    """Seconds per training session (Model B, Model A) and per evaluation session, measured on 1200 / 600 sessions."""
    out = {}
    for model, arm in (("B", "QL-B"), ("A", "QL-A")):
        start = time.perf_counter()
        cps, _ = train(model, master, arm, 99, (1200,), PROFILE_NAMES, 20)
        out[f"train_{model}_per_session"] = (time.perf_counter() - start) / 1200
        start = time.perf_counter()
        evaluate(Player(arm, cps[-1].q, cps[-1].counts), True, PROFILE_NAMES, 5, 20, master)
        out[f"eval_{model}_per_session"] = (time.perf_counter() - start) / 600
    return out


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("curve", "r12", "sweep", "pilot"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--curve-dir", type=Path, default=None, help="where `curve` wrote qtables.json (for r12)")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--no-svg", action="store_true")
    args = parser.parse_args(argv)
    s = QUICK if args.quick else FULL
    print(BANNER)
    if args.command == "pilot":
        print(json.dumps(pilot(args.seed), indent=1))
        return 0
    defaults = {"curve": "usefulness", "r12": "r12", "sweep": "sweep"}
    out_dir = args.out_dir or OUT_ROOT / defaults[args.command]
    if args.command == "curve":
        result = run_curve(out_dir, args.seed, s, args.workers, not args.no_svg)
        print(json.dumps({"sanity": {k: v for k, v in result["sanity"].items() if k != "SC-1_detail"},
                          "verdicts": {k: v["verdict"] for k, v in result["criteria"].items()}}, indent=1, default=float))
    elif args.command == "r12":
        result = run_r12(out_dir, args.curve_dir or OUT_ROOT / "usefulness", args.seed, s, args.workers)
        print(result["classification"])
    else:
        result = run_sweep(out_dir, args.seed, s, args.workers)
        print(result["reading"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
