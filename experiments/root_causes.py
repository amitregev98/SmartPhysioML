"""ALG-003E Part 1: root causes of the web-agent evaluation results (SIMULATION-ONLY, [SIM]).

Opt-in experiments E0-E8 of `workflow/tasks/ALG-003E/PLAN.md` §4. Nothing here changes a default, the
reward, the metric of `scripts/evaluate_web_agent.py`, the guards, a profile or the deployed prior
(`docs/js/model/dyna_q_prior.json` is only read; its SHA-256 is recorded before and after).

The ORIGINAL metric (spec §4.9 IV as interpreted in `scripts/evaluate_web_agent.py` l.95-140) is
always reported first. Variants S1-S3 are SENSITIVITY analyses only (D-091, Proposed); S4 is not run
(DR-3). The reference policy R* is constructed to probe the metric's ceiling and is not deployable
(DR-7). E4 patients are counterfactual patients, not simulator profiles (DR-2).

Run:  .venv\\Scripts\\python.exe -m experiments.root_causes [--quick] [--out-dir DIR] [--workers 2]
Out:  results/alg003e/root_causes/  (git-ignored): preregistration.json, runs.csv, summary.csv,
      differences.csv, hypotheses.csv, attribution.csv, timing.csv, e0.json, e1_*.csv, e3_reward.csv,
      e4_band_map.csv, e6_ensembles.csv, e7_untrained.csv, e8_state_representation.csv, *.svg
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
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Protocol, TypeVar

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.actions import Action, difficulty_direction  # noqa: E402
from backend.core.difficulty import (  # noqa: E402
    DIMENSIONS,
    HARDER_DIRECTION,
    DifficultyConfig,
    DifficultyState,
    ExerciseSettings,
    difficulty_index,
)
from backend.core.performance import PerformanceLevel, performance_level, simulation_example_performance_config  # noqa: E402
from backend.core.transitions import valid_actions  # noqa: E402
from backend.reward.set_reward import simulation_example_reward_config  # noqa: E402
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind  # noqa: E402
from backend.rl.model_b import ModelBStateSpace  # noqa: E402
from backend.rl.q_learning import spec_example_config  # noqa: E402
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_index  # noqa: E402
from backend.safety.constraints import NoEasierAfterHighAccuracyConstraint, NoHarderAfterLowAccuracyConstraint, SafetyContext  # noqa: E402
from backend.safety.gate import SafetyGate  # noqa: E402
from backend.simulation.patient import SetResult, SyntheticPatient  # noqa: E402
from backend.simulation.profiles import PROFILE_NAMES, PatientProfile, get_profile  # noqa: E402
from backend.training.baselines import EASIER_ORDER, HARDER_ORDER, RuleBasedPolicy, simulation_example_rule_config  # noqa: E402
from backend.training.evaluation import EvaluationPolicy, FixedPolicy, run_policy_episode  # noqa: E402
from backend.training.model_b_runner import run_episode_model_b  # noqa: E402
from backend.training.runner import make_streams  # noqa: E402
from experiments.analysis import bootstrap_ci, paired_differences, paired_verdict  # noqa: E402
from experiments.console import use_utf8_output  # noqa: E402
from experiments.mdp_validation import exact_set_outcome, guard_mask, valid_mask  # noqa: E402
from experiments.svg_plot import BarGroup, Series, bar_chart, line_chart, write_svg  # noqa: E402
from experiments.version1 import V1_PRIOR_PATH, pin_version1  # noqa: E402

# Version-1 historical research (commit 0f1b6f4): the version-1 prior, never the deployed one (experiments/version1.py).
PRIOR_PATH = V1_PRIOR_PATH
DEFAULT_OUT_DIR = Path("results") / "alg003e" / "root_causes"
BANNER = "SIMULATION-ONLY [SIM]. Synthetic patients; no clinical meaning. Original metric first; SENSITIVITY columns are not the spec metric."
LABEL = "SYNTHETIC_NON_CLINICAL"
MASTER_SEED = 2026
FAMILY_TRAIN_NEW, FAMILY_EVAL_EXTRA, FAMILY_MC, FAMILY_BOOTSTRAP = 30, 31, 32, 33  # PLAN §4.2
PRIMARY_EVAL_SEED = 77  # pretrain_web_agent.EVALUATION_SEED, key [77, profile_index, j]
RESAMPLES = 10_000
CHECKPOINTS = (7_500, 15_000, 30_000)  # total training sessions (nested, one run per seed)
BUDGET_PER_PROFILE = 5_000  # = pretrain_web_agent.SESSIONS_PER_PROFILE (30,000 sessions)
COMPUTE_CAP_SECONDS = 1_800  # about 30 minutes (Orchestrator handoff)
WATCHDOG_FACTOR = 10  # a run longer than 10x its pilot projection is logged (D-077 proposal)
GATES = ("none", "d048", "d055", "both")
SWAP_FIELDS = ("reach_capacity_deg", "precision_sd_deg", "fatigue_per_rep", "seconds_per_rep")
GI_SESSION_INDEX = 10  # E3 capacity of gradually_improving: course midpoint (pre-registered approximation)

# Published columns of docs/WEB_AGENT_EVALUATION.md l.45-89 (PROFILE_NAMES order, then "all"). Model A is
# excluded (stale numbers, PLAN §3.3 M4).
PUBLISHED: dict[str, dict[str, tuple[float, ...]]] = {
    "dyna_q_model_b_ensemble": {
        "completion": (1.00, 1.00, 1.00, 0.99, 1.00, 1.00, 1.00),
        "difficulty": (0.38, 0.48, 0.44, 0.47, 0.40, 0.43, 0.43),
        "appropriate": (0.71, 0.85, 0.01, 0.86, 0.80, 0.82, 0.68),
        "wrong_direction": (0.0,) * 7,
    },
    "rule_baseline": {
        "completion": (0.87, 1.00, 1.00, 0.69, 0.99, 0.96, 0.92),
        "difficulty": (0.13, 0.27, 0.98, 0.23, 0.33, 0.27, 0.37),
        "appropriate": (1.00, 1.00, 0.14, 1.00, 1.00, 1.00, 0.86),
        "wrong_direction": (0.0,) * 7,
    },
    "fixed_start": {
        "completion": (0.30, 1.00, 1.00, 0.39, 1.00, 1.00, 0.78),
        "difficulty": (0.44,) * 7,
        "appropriate": (0.0,) * 7,
        "wrong_direction": (0.0,) * 7,
    },
}
METRICS = ("appropriate", "wrong_direction", "completion", "difficulty")
RATIOS: dict[str, tuple[str, str]] = {  # metric -> (numerator count, denominator count)
    "appropriate": ("appropriate", "needed"),
    "wrong_direction": ("wrong", "needed"),
    "completion": ("completed", "sessions"),
    "difficulty": ("difficulty_sum", "steps"),
    "SENSITIVITY_S1_feasible_only": ("appropriate", "needed_feasible"),
    "SENSITIVITY_S3_t1to3": ("appropriate_t123", "needed_t123"),
    "SENSITIVITY_S3_t4": ("appropriate_t4", "needed_t4"),
    "infeasible_share": ("infeasible", "needed"),
    "harder_needed_share": ("needed_harder", "needed"),
    "consequence_next_completed": ("appropriate_harder_next_completed", "appropriate_harder"),
    "guard_changed_share": ("guard_changed", "decisions"),
}
COUNT_FIELDS = (
    "sessions", "completed", "steps", "difficulty_sum", "decisions", "needed", "needed_harder", "needed_easier",
    "needed_feasible", "infeasible", "infeasible_harder", "infeasible_easier", "appropriate", "appropriate_harder",
    "appropriate_easier", "wrong", "keep_needed", "accuracy_none", "overridden", "guard_changed", "needed_t123",
    "appropriate_t123", "wrong_t123", "needed_t4", "appropriate_t4", "wrong_t4", "harder_moves", "easier_moves",
    "appropriate_harder_next_completed", "medium_decisions", "changes_at_medium", "room_start",
)


# ----------------------------------------------------------------------------------------------
# Script modules (read through importlib, never modified on disk)
# ----------------------------------------------------------------------------------------------


def load_script(name: str) -> ModuleType:
    """A fresh module instance of `scripts/<name>.py` (as `evaluate_web_agent._pretrain_module`), pinned to the
    version-1 protocol: `pretrain_web_agent` directly, and the `_pretrain_module` of a script that loads it."""
    spec = importlib.util.spec_from_file_location(f"alg003e_{name}", ROOT / "scripts" / f"{name}.py")
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if name == "pretrain_web_agent":
        return pin_version1(module)
    loader = getattr(module, "_pretrain_module", None)
    if callable(loader):

        def pinned_loader() -> ModuleType:
            loaded = loader()
            if not isinstance(loaded, ModuleType):
                raise TypeError(f"{name}._pretrain_module() did not return a module")
            return pin_version1(loaded)

        setattr(module, "_pretrain_module", pinned_loader)
    return module


def pretrain_module() -> ModuleType:
    """A fresh instance of `scripts/pretrain_web_agent.py`."""
    return load_script("pretrain_web_agent")


def family_seed(family: int, *keys: int) -> int:
    """`int(SeedSequence(2026, spawn_key=(family, *keys)).generate_state(1)[0])`."""
    return int(np.random.SeedSequence(MASTER_SEED, spawn_key=(family, *keys)).generate_state(1)[0])


def evaluation_seeds(quick: bool = False) -> tuple[int, ...]:
    """77 (primary), 2027 and three seeds of family 31 (PLAN §4.2)."""
    seeds = (PRIMARY_EVAL_SEED, 2027, *(family_seed(FAMILY_EVAL_EXTRA, r) for r in range(3)))
    return seeds[:2] if quick else seeds


def new_training_seeds(count: int = 5) -> tuple[int, ...]:
    """Training seeds of family 30 (PLAN §4.2)."""
    return tuple(family_seed(FAMILY_TRAIN_NEW, r) for r in range(count))


def sha256(path: Path) -> str:
    """SHA-256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ----------------------------------------------------------------------------------------------
# Metric (PLAN §3.2, §6.3)
# ----------------------------------------------------------------------------------------------


def default_thresholds() -> tuple[float, float]:
    """(easier below, harder from) = (medium_from, high_from) of the performance config (0.6, 0.9 [SIM])."""
    performance = simulation_example_performance_config()
    return performance.medium_from, performance.high_from


def needed_direction(accuracy: float | None, thresholds: tuple[float, float] | None = None) -> int:
    """-1 easier needed (None or A < low), +1 harder needed (A >= high), 0 otherwise (evaluate_web_agent l.126-133)."""
    low, high = thresholds if thresholds is not None else default_thresholds()
    if accuracy is None or accuracy < low:
        return -1
    if accuracy >= high:
        return +1
    return 0


@functools.lru_cache(maxsize=4096)
def feasible_directions(state: DifficultyState, difficulty: DifficultyConfig) -> frozenset[int]:
    """Directions with at least one VALID action at `state` (level bounds only).

    Cached: a pure function of two frozen (hashable) values, so the cache cannot change a result."""
    return frozenset(difficulty_direction(a) for a in valid_actions(state, difficulty))


def room(state: DifficultyState, difficulty: DifficultyConfig) -> int:
    """Number of one-level harder moves left: L1 distance to the hardest corner (Proposition M5)."""
    total = 0
    for dimension in DIMENSIONS:
        level, count = state.level(dimension), difficulty.level_count(dimension)
        total += (count - 1 - level) if HARDER_DIRECTION[dimension] == +1 else level
    return total


@dataclass(frozen=True)
class DecisionRecord:
    """One logged decision with everything the metric needs."""

    profile: str
    course: int
    session: int
    decision: int  # t = 1..N-1
    state: DifficultyState
    level: PerformanceLevel | None
    accuracy: float | None
    proposed: Action
    executed: Action
    overridden: bool
    next_completed: bool
    state_index: int | None = None  # Model B index (agents only)
    greedy_valid: Action | None = None  # the agent's greedy action under level bounds only (agents only)


@dataclass(frozen=True)
class SessionRecord:
    """One session: completion and the difficulty of its played sets."""

    profile: str
    course: int
    session: int
    completed: int
    difficulties: tuple[float, ...]


@dataclass(frozen=True)
class DecisionClass:
    """Classification of one decision (PLAN §6.3)."""

    needed: int
    executed: int
    feasible: bool
    appropriate: bool
    wrong: bool


def classify(record: DecisionRecord, difficulty: DifficultyConfig, thresholds: tuple[float, float] | None = None) -> DecisionClass:
    """Needed direction, executed direction, feasibility (a valid action exists in the needed direction)."""
    needed = needed_direction(record.accuracy, thresholds)
    executed = difficulty_direction(record.executed)
    feasible = needed == 0 or needed in feasible_directions(record.state, difficulty)
    return DecisionClass(needed, executed, feasible, needed != 0 and executed == needed, needed != 0 and executed == -needed)


class RecordingPatient:
    """Wraps a patient; records every set of the current session (accuracy and completion)."""

    def __init__(self, patient: SyntheticPatient) -> None:
        self._patient = patient
        self.accuracies: list[float | None] = []
        self.completed: list[bool] = []

    def start_session(self) -> None:
        self.accuracies, self.completed = [], []
        self._patient.start_session()

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = self._patient.perform_set(settings)
        self.accuracies.append(result.observation.target_accuracy)
        self.completed.append(result.observation.completed)
        return result


class CapacityRecorder(RecordingPatient):
    """Also records C_n of the current session (latent; used only by the profile audit C-gi-3)."""

    capacity: float = math.nan

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = super().perform_set(settings)
        self.capacity = result.latent.session_capacity_deg
        return result


class ReferencePolicy:
    """R*: the rule, plus 'at a MEDIUM decision take the first valid easier action'.

    CONSTRUCTED TO PROBE THE METRIC'S CEILING; NOT DEPLOYABLE (DR-7). Deterministic.
    """

    def __init__(self) -> None:
        self._rule = RuleBasedPolicy(simulation_example_rule_config())
        self._low, self._high = default_thresholds()

    def propose(self, state: DifficultyState, mask: np.ndarray, last_observation: object, context: SafetyContext) -> Action:
        accuracy = getattr(last_observation, "target_accuracy", None)
        if accuracy is not None and self._low <= accuracy < self._high:
            for action in EASIER_ORDER:
                if mask[action_index(action)]:
                    return action
            return Action.KEEP
        return self._rule.propose(state, mask, last_observation, context)


@dataclass
class Player:
    """A frozen Model B agent (greedy) or an evaluation policy."""

    name: str
    agent: DynaQAgent | None = None
    policy: EvaluationPolicy | None = None


def frozen_agent(q: np.ndarray) -> DynaQAgent:
    """A Model B Dyna-Q agent with planning off holding `q` (as evaluate_web_agent l.166-170)."""
    pw = pretrain_module()
    agent = DynaQAgent(ModelBStateSpace(pw.training_config().difficulty).size, NUMBER_OF_ACTIONS, spec_example_config(),
                       DynaQConfig(planning_steps=0), np.random.default_rng(0), np.random.default_rng(1))
    agent.load_q_table(q)
    return agent


def load_committed_prior(path: Path = PRIOR_PATH) -> DynaQAgent:
    """Read-only: the committed prior's `q` field into a frozen agent. ValueError on a wrong shape."""
    with path.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    q = np.asarray(document["q"], dtype=np.float64)
    n_states = ModelBStateSpace(pretrain_module().training_config().difficulty).size
    if q.shape != (n_states, NUMBER_OF_ACTIONS):
        raise ValueError(f"prior q must have shape ({n_states}, {NUMBER_OF_ACTIONS}), got {q.shape}")
    return frozen_agent(q)


def make_gate_variant(pw: ModuleType, difficulty: DifficultyConfig, which: str) -> SafetyGate:
    """'none' (level bounds), 'd048', 'd055' or 'both' (= pretrain_web_agent.make_gate(guard=True))."""
    if which == "none":
        return pw.make_gate(difficulty, guard=False)
    if which == "both":
        return pw.make_gate(difficulty, guard=True)
    if which == "d048":
        return SafetyGate(difficulty, [NoHarderAfterLowAccuracyConstraint(pw.LOW_ACCURACY_GUARD)])
    if which == "d055":
        return SafetyGate(difficulty, [NoEasierAfterHighAccuracyConstraint(pw.HIGH_ACCURACY_GUARD)])
    raise ValueError(f"unknown gate {which!r}")


ProfileSpec = tuple[int, str, PatientProfile]  # (index used in the patient seed key, label, profile)


def real_profiles(names: Iterable[str] = PROFILE_NAMES) -> list[ProfileSpec]:
    """The simulator's profiles with their PROFILE_NAMES index (the seed key of evaluate_web_agent l.110)."""
    return [(PROFILE_NAMES.index(name), name, get_profile(name)) for name in names]


def counterfactual_advanced(swaps: Sequence[str]) -> PatientProfile:
    """COUNTERFACTUAL PATIENT (DR-2): advanced with the `swaps` fields set to intermediate's values."""
    advanced, intermediate = get_profile("advanced"), get_profile("intermediate")
    unknown = set(swaps) - set(SWAP_FIELDS)
    if unknown:
        raise ValueError(f"only {SWAP_FIELDS} may be swapped, got {sorted(unknown)}")
    label = "+".join(swaps) if swaps else "none"
    return replace(advanced, name=f"counterfactual_advanced[{label}]", **{f: getattr(intermediate, f) for f in swaps})


def evaluate_policy(
    player: Player,
    *,
    gate: SafetyGate,
    evaluation_seed: int,
    profiles: Sequence[ProfileSpec] | None = None,
    courses: int | None = None,
    pw: ModuleType | None = None,
) -> tuple[list[DecisionRecord], list[SessionRecord]]:
    """Frozen evaluation exactly as `evaluate_web_agent._evaluate` (courses of COURSE_SESSIONS, D-051)."""
    pw = pw or pretrain_module()
    config = pw.training_config()
    performance = simulation_example_performance_config()
    space_a = StateSpace(config.difficulty)
    profiles = profiles if profiles is not None else real_profiles()
    n_courses: int = courses if courses is not None else int(pw.EVALUATION_SESSIONS // pw.COURSE_SESSIONS)
    decisions: list[DecisionRecord] = []
    sessions: list[SessionRecord] = []
    for profile_index, label, profile in profiles:
        for j in range(n_courses):
            patient = RecordingPatient(SyntheticPatient(profile, np.random.default_rng([evaluation_seed, profile_index, j])))
            state = config.initial_state
            for k in range(pw.COURSE_SESSIONS):
                session = replace(config, initial_state=state)
                if player.agent is not None:
                    log, _ = run_episode_model_b(player.agent, patient, gate, session, performance, k, learn=False)
                elif player.policy is not None:
                    log = run_policy_episode(player.policy, patient, gate, session, k, space=space_a)
                else:
                    raise ValueError("a player needs an agent or a policy")
                for step in log.steps:
                    accuracy = patient.accuracies[step.decision - 1]
                    greedy = None
                    if player.agent is not None:
                        greedy = Action(player.agent.greedy_action(step.state_index, valid_mask(step.state, config.difficulty)))
                    decisions.append(DecisionRecord(
                        label, j, k, step.decision, step.state,
                        None if accuracy is None else performance_level(accuracy, performance), accuracy,
                        step.proposed_action, step.executed_action, step.overridden, step.observation.completed,
                        step.state_index if player.agent is not None else None, greedy,
                    ))
                sessions.append(SessionRecord(label, j, k, pw._completed(log),
                                              tuple(difficulty_index(s.next_state, config.difficulty) for s in log.steps)))
                state = pw.final_state(log, state)
    return decisions, sessions


@dataclass
class EvalResult:
    """Course-level counts {(profile, course): counts}, optional breakdowns."""

    courses: dict[tuple[str, int], dict[str, float]]
    breakdown: Counter = field(default_factory=Counter)
    visits: Counter = field(default_factory=Counter)


def aggregate(decisions: Sequence[DecisionRecord], sessions: Sequence[SessionRecord], difficulty: DifficultyConfig,
              initial_state: DifficultyState, *, detail: bool = False) -> EvalResult:
    """Course-level counts of every §3.2 quantity (plus breakdowns when `detail`)."""
    courses: dict[tuple[str, int], dict[str, float]] = defaultdict(lambda: {name: 0 for name in COUNT_FIELDS})
    start_room = room(initial_state, difficulty)
    for s in sessions:
        c = courses[(s.profile, s.course)]
        c["sessions"] += 1
        c["completed"] += s.completed
        c["steps"] += len(s.difficulties)
        c["difficulty_sum"] += math.fsum(s.difficulties)
        c["room_start"] = start_room
    breakdown: Counter = Counter()
    visits: Counter = Counter()
    for r in decisions:
        c = courses[(r.profile, r.course)]
        k = classify(r, difficulty)
        c["decisions"] += 1
        c["accuracy_none"] += r.accuracy is None
        c["overridden"] += r.overridden
        c["guard_changed"] += r.greedy_valid is not None and r.greedy_valid is not r.proposed
        c["harder_moves"] += k.executed > 0
        c["easier_moves"] += k.executed < 0
        if k.needed == 0:
            c["medium_decisions"] += 1
            c["changes_at_medium"] += k.executed != 0
        else:
            side = "harder" if k.needed > 0 else "easier"
            late = "t4" if r.decision >= 4 else "t123"
            c["needed"] += 1
            c[f"needed_{side}"] += 1
            c[f"needed_{late}"] += 1
            c["needed_feasible"] += k.feasible
            c["infeasible"] += not k.feasible
            c[f"infeasible_{side}"] += not k.feasible
            c["appropriate"] += k.appropriate
            c[f"appropriate_{side}"] += k.appropriate
            c[f"appropriate_{late}"] += k.appropriate
            c["wrong"] += k.wrong
            c[f"wrong_{late}"] += k.wrong
            c["keep_needed"] += k.executed == 0
            c["appropriate_harder_next_completed"] += k.appropriate and k.needed > 0 and r.next_completed
        if detail:
            level = r.level.name if r.level is not None else "NONE"
            breakdown[(r.profile, r.state.as_tuple(), level, r.decision, k.needed, k.feasible, k.executed, r.overridden)] += 1
            if r.state_index is not None:
                visits[(r.profile, r.state_index, r.decision, k.needed, r.executed.name)] += 1
    return EvalResult({key: dict(v) for key, v in courses.items()}, breakdown, visits)


def profile_totals(result: EvalResult | Iterable[EvalResult]) -> dict[str, dict[str, float]]:
    """Counts summed over courses (and over several results), per profile."""
    results = [result] if isinstance(result, EvalResult) else list(result)
    totals: dict[str, dict[str, float]] = {}
    for res in results:
        for (profile, _), counts in res.courses.items():
            t = totals.setdefault(profile, {name: 0 for name in COUNT_FIELDS})
            for name in COUNT_FIELDS:
                if name != "room_start":
                    t[name] += counts[name]
    return totals


def ratio(counts: dict[str, float], metric: str) -> float | None:
    """A ratio of sums; None when its denominator is 0."""
    num, den = RATIOS[metric]
    return counts[num] / counts[den] if counts[den] else None


def original_metric(totals: dict[str, dict[str, float]], profiles: Sequence[str] | None = None) -> dict[str, dict[str, float | None]]:
    """S0: per-profile ratios of `evaluate_web_agent._evaluate` and the unweighted 'all' mean (l.182-186)."""
    profiles = list(profiles) if profiles is not None else [p for p in PROFILE_NAMES if p in totals] or list(totals)
    out: dict[str, dict[str, float | None]] = {p: {m: ratio(totals[p], m) for m in METRICS} for p in profiles}
    out["all"] = {m: _mean_defined(out[p][m] for p in profiles) for m in METRICS}
    return out


def _mean_defined(values: Iterable[float | None]) -> float | None:
    """Mean of the values that are not None (None if there is none)."""
    clean = [v for v in values if v is not None]
    return statistics.fmean(clean) if clean else None


def sensitivity_s1(totals: dict[str, float]) -> float | None:
    """SENSITIVITY S1 (feasible-only; not the spec metric)."""
    return ratio(totals, "SENSITIVITY_S1_feasible_only")


def sensitivity_s2(totals: dict[str, dict[str, float]], metric: str = "appropriate") -> float | None:
    """SENSITIVITY S2: micro-average over the pooled decisions of all profiles (not the spec metric)."""
    num, den = RATIOS[metric]
    d = sum(t[den] for t in totals.values())
    return sum(t[num] for t in totals.values()) / d if d else None


def sensitivity_s3(totals: dict[str, float]) -> tuple[float | None, float | None]:
    """SENSITIVITY S3: the original metric on decisions t = 1..3 and on t = 4 (not the spec metric)."""
    return ratio(totals, "SENSITIVITY_S3_t1to3"), ratio(totals, "SENSITIVITY_S3_t4")


def course_room_bound(counts: dict[str, float]) -> float | None:
    """Proposition M5 bound for one course: (room_start + easier moves + appropriate easier) / needed, capped at 1."""
    if not counts["needed"]:
        return None
    return min(1.0, (counts["room_start"] + counts["easier_moves"] + counts["appropriate_easier"]) / counts["needed"])


# ----------------------------------------------------------------------------------------------
# Replicated training loop (PLAN §4.4)
# ----------------------------------------------------------------------------------------------


@dataclass
class TrainedRun:
    """Checkpointed Q-tables of one training run (copies), visits per profile (optional), stats."""

    seed: int
    planning_steps: int
    guard_in_training: bool
    checkpoints: dict[int, tuple[np.ndarray, np.ndarray]]  # total sessions -> (Q, update counts)
    visits: np.ndarray | None  # (profiles, states, actions) real updates, or None
    stats: dict[str, float]


def train_model_b(
    seed: int,
    *,
    planning_steps: int,
    guard_in_training: bool,
    sessions_per_profile: int,
    checkpoints: Sequence[int] = (),
    record_visits: bool = False,
    pw: ModuleType | None = None,
) -> TrainedRun:
    """Step for step `pretrain_web_agent.pretrain("B", guard)` (l.147-200) with `planning_steps` and checkpoints."""
    pw = pw or pretrain_module()
    config = pw.training_config()
    n_states = ModelBStateSpace(config.difficulty).size
    gate = pw.make_gate(config.difficulty, guard_in_training)
    streams = make_streams(seed)
    agent = DynaQAgent(n_states, NUMBER_OF_ACTIONS, spec_example_config(),
                       DynaQConfig(planning_steps=planning_steps, model_kind=ModelKind.LAST_OBSERVATION),
                       streams.exploration, streams.planning)
    performance = simulation_example_performance_config()
    visits = np.zeros((len(PROFILE_NAMES), n_states, NUMBER_OF_ACTIONS), dtype=np.int64) if record_visits else None
    wanted = set(checkpoints)
    saved: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    completed = episode = 0
    for _ in range(sessions_per_profile // pw.COURSE_SESSIONS):
        patients = [SyntheticPatient(get_profile(name), streams.patient) for name in PROFILE_NAMES]
        states = [config.initial_state] * len(patients)
        for _ in range(pw.COURSE_SESSIONS):
            for i, patient in enumerate(patients):
                session = replace(config, initial_state=states[i])
                log, _ = run_episode_model_b(agent, patient, gate, session, performance, episode,
                                             continue_across_sessions=pw.CONTINUE_ACROSS_SESSIONS)
                states[i] = pw.final_state(log, states[i])
                completed += pw._completed(log)
                if visits is not None:
                    for step in log.steps:
                        visits[i, step.state_index, action_index(step.executed_action)] += 1
                episode += 1
                if episode in wanted:
                    saved[episode] = (agent.q_table, agent.update_counts)  # both properties return copies
    stats = {"sessions": episode, "completed": completed, "real_steps": agent.real_steps, "planning_updates": agent.planning_updates}
    return TrainedRun(seed, planning_steps, guard_in_training, saved, visits, stats)


def needed_shares(courses: int | None = None) -> dict[str, object]:
    """PA-4: per profile, the share of decisions that are needed (harder / easier) under fixed_start and the rule, seed 77."""
    pw = pretrain_module()
    config = pw.training_config()
    plain = make_gate_variant(pw, config.difficulty, "none")
    out: dict[str, object] = {}
    for name, policy in (("fixed_start", FixedPolicy()), ("rule_baseline", RuleBasedPolicy(simulation_example_rule_config()))):
        decisions, sessions = evaluate_policy(Player(name, policy=policy), gate=plain, evaluation_seed=PRIMARY_EVAL_SEED, courses=courses, pw=pw)
        totals = profile_totals(aggregate(decisions, sessions, config.difficulty, config.initial_state))
        out[name] = {p: {"decisions": t["decisions"], "harder_needed_share": t["needed_harder"] / t["decisions"] if t["decisions"] else None,
                         "easier_needed_share": t["needed_easier"] / t["decisions"] if t["decisions"] else None} for p, t in totals.items()}
    return out


# ----------------------------------------------------------------------------------------------
# Jobs (run in worker processes)
# ----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class EvalSpec:
    """One frozen evaluation job (E1, E2, E4, E6)."""

    tag: str
    kind: str  # prior | table | rule | fixed | rstar
    gate: str
    eval_seed: int
    courses: int | None = None
    prior_path: str = str(PRIOR_PATH)
    detail: bool = False
    swaps: tuple[str, ...] | None = None
    q: np.ndarray | None = None
    ceiling_kind: str = "evaluation"


@dataclass(frozen=True)
class EvalOut:
    """Result of an `EvalSpec`."""

    tag: str
    result: EvalResult
    seconds: float


@dataclass(frozen=True)
class TrainSpec:
    """One training job (E5)."""

    tag: str
    seed: int
    planning: int
    guard: bool
    budget: int
    checkpoints: tuple[int, ...]
    record_visits: bool
    courses: int | None
    ceiling_kind: str


@dataclass(frozen=True)
class TrainOut:
    """Result of a `TrainSpec`: the run and the frozen evaluations {(checkpoint, gate): result}."""

    tag: str
    run: TrainedRun
    evaluations: dict[tuple[int, str], EvalResult]
    train_seconds: float
    seconds: float


@dataclass(frozen=True)
class E3Spec:
    """One E3 job (one profile, all cells)."""

    tag: str
    profile: str
    cells: tuple[tuple[int, int], ...]
    draws: int
    nodes: int
    ceiling_kind: str = "e3"


@dataclass(frozen=True)
class E3Out:
    """Rows of an `E3Spec`."""

    tag: str
    rows: list[dict[str, object]]
    seconds: float


def _player(spec: EvalSpec) -> Player:
    kind = spec.kind
    if kind == "prior":
        return Player("prior", agent=load_committed_prior(Path(spec.prior_path)))
    if kind == "table":
        if spec.q is None:
            raise ValueError("a 'table' job needs q")
        return Player("table", agent=frozen_agent(spec.q))
    if kind == "rule":
        return Player("rule", policy=RuleBasedPolicy(simulation_example_rule_config()))
    if kind == "fixed":
        return Player("fixed", policy=FixedPolicy())
    if kind == "rstar":
        return Player("rstar", policy=ReferencePolicy())
    raise ValueError(f"unknown player kind {kind!r}")


def job_evaluate(spec: EvalSpec) -> EvalOut:
    """Evaluate one player under one gate and evaluation seed (E1, E2, E4, E6)."""
    started = time.perf_counter()
    pw = pretrain_module()
    config = pw.training_config()
    profiles: list[ProfileSpec] | None = None
    if spec.swaps is not None:
        profiles = [(PROFILE_NAMES.index("advanced"), "advanced", counterfactual_advanced(spec.swaps))]
    decisions, sessions = evaluate_policy(_player(spec), gate=make_gate_variant(pw, config.difficulty, spec.gate),
                                          evaluation_seed=spec.eval_seed, profiles=profiles, courses=spec.courses, pw=pw)
    result = aggregate(decisions, sessions, config.difficulty, config.initial_state, detail=spec.detail)
    return EvalOut(spec.tag, result, time.perf_counter() - started)


def job_train(spec: TrainSpec) -> TrainOut:
    """Train one arm/seed (E5), then evaluate every checkpoint frozen on seed 77, guarded and unguarded."""
    started = time.perf_counter()
    pw = pretrain_module()
    config = pw.training_config()
    run = train_model_b(spec.seed, planning_steps=spec.planning, guard_in_training=spec.guard, sessions_per_profile=spec.budget,
                        checkpoints=spec.checkpoints, record_visits=spec.record_visits, pw=pw)
    trained = time.perf_counter() - started
    evaluations: dict[tuple[int, str], EvalResult] = {}
    for checkpoint, (q, _) in run.checkpoints.items():
        agent = frozen_agent(q)
        for gate in ("both", "none"):
            decisions, sessions = evaluate_policy(Player("table", agent=agent), gate=make_gate_variant(pw, config.difficulty, gate),
                                                  evaluation_seed=PRIMARY_EVAL_SEED, courses=spec.courses, pw=pw)
            evaluations[(checkpoint, gate)] = aggregate(decisions, sessions, config.difficulty, config.initial_state)
    return TrainOut(spec.tag, run, evaluations, trained, time.perf_counter() - started)


def job_e3(spec: E3Spec) -> E3Out:
    """E3 for one profile: one-step expected reward per guard-permitted action at the given cells."""
    from experiments.profile_audit import expected_step_rewards

    started = time.perf_counter()
    pw = pretrain_module()
    config = pw.training_config()
    space = ModelBStateSpace(config.difficulty)
    profile = get_profile(spec.profile)
    configs = {"training_spec_D050": pw.reward_config(), "default_D034": simulation_example_reward_config()}
    rows: list[dict[str, object]] = []
    for cell_index, (state_index, decision) in enumerate(spec.cells):
        state, level = space.state_at(state_index)
        actions = [Action(int(i)) for i in np.flatnonzero(guard_mask(state, level, config.difficulty))]
        rng = np.random.default_rng([family_seed(FAMILY_MC), PROFILE_NAMES.index(profile.name), cell_index])
        out = expected_step_rewards(profile, state, level, decision, actions, configs, rng=rng, draws=spec.draws,
                                    nodes=spec.nodes, session_index=GI_SESSION_INDEX if profile.improvement_per_session_deg else 0)
        head: dict[str, object] = {"profile": profile.name, "state_index": state_index, "difficulty": state.as_tuple(), "level": level.name,
                                   "decision": decision}
        for (name, action), values in out.cells.items():
            rows.append({**head, "reward": name, "action": action, "reach": out.reach, **values})
        if not out.cells:
            rows.append({**head, "reward": "-", "action": "-", "reach": out.reach})
    return E3Out(spec.tag, rows, time.perf_counter() - started)


def crosscheck_cell(profile_name: str, state_index: int, decision: int, action: Action, *, accepted: int, seed: int) -> dict[str, float]:
    """E3 cross-check with the real simulator + `reward_for_step` (KEEP history, rejection on the condition)."""
    from backend.core.transitions import apply_action
    from backend.reward import RewardOutcome, reward_for_step

    pw = pretrain_module()
    config = pw.training_config()
    reward = pw.reward_config()
    performance = simulation_example_performance_config()
    state, level = ModelBStateSpace(config.difficulty).state_at(state_index)
    settings = config.difficulty.settings_for(state)
    nxt = config.difficulty.settings_for(apply_action(state, action, config.difficulty))
    values: list[float] = []
    attempts = 0
    rng = np.random.default_rng(seed)
    while len(values) < accepted and attempts < accepted * 50:
        attempts += 1
        patient = SyntheticPatient(get_profile(profile_name), rng)
        patient.start_session()
        last_accuracy: float | None = None
        ok = True
        for _ in range(decision):
            played = patient.perform_set(settings).observation
            if not played.completed:
                ok = False
                break
            last_accuracy = played.target_accuracy
        if not ok or performance_level(last_accuracy, performance) is not level:
            continue
        obs = patient.perform_set(nxt).observation
        if not obs.completed:
            outcome = RewardOutcome.PATIENT_QUIT
        elif decision + 1 == pw.training_config().sets_per_session:
            outcome = RewardOutcome.SESSION_COMPLETED
        else:
            outcome = RewardOutcome.CONTINUE
        values.append(reward_for_step(obs, outcome, reward, difficulty_changed=action is not Action.KEEP).total)
    arr = np.array(values)
    return {"mean": float(arr.mean()), "se": float(arr.std(ddof=1) / math.sqrt(len(arr))), "accepted": len(arr), "attempts": attempts}


# ----------------------------------------------------------------------------------------------
# Scheduling with a per-run watchdog
# ----------------------------------------------------------------------------------------------


class JobSpec(Protocol):
    """What the scheduler reads from a job spec."""

    @property
    def tag(self) -> str: ...

    @property
    def ceiling_kind(self) -> str: ...


class JobOut(Protocol):
    """What the scheduler reads from a job result."""

    @property
    def tag(self) -> str: ...

    @property
    def seconds(self) -> float: ...


SpecT = TypeVar("SpecT", bound=JobSpec)
OutT = TypeVar("OutT", bound=JobOut)


def run_jobs(function: Callable[[SpecT], OutT], specs: Sequence[SpecT], workers: int,
             timing: list[dict[str, object]], ceilings: dict[str, float] | None = None, phase: str = "") -> list[OutT]:
    """Run `function` on every spec (worker processes when workers > 1). Each run's wall time goes to `timing`;
    a run longer than its ceiling (10x the pilot projection) is flagged, and a 'stall' row is logged when no run
    finishes within the largest ceiling."""
    limits = ceilings or {}
    results: list[OutT] = []

    def record(out: OutT, spec: SpecT) -> None:
        ceiling = limits.get(spec.ceiling_kind)
        seconds = out.seconds
        flagged = ceiling is not None and seconds > ceiling
        timing.append({"phase": phase, "run": spec.tag, "seconds": round(seconds, 3),
                       "ceiling_seconds": None if ceiling is None else round(ceiling, 3), "watchdog_flag": "EXCEEDED" if flagged else ""})
        if ceiling is not None and flagged:
            print(f"WATCHDOG: run {spec.tag} took {seconds:.1f} s > ceiling {ceiling:.1f} s", flush=True)
        results.append(out)

    if workers <= 1:
        for spec in specs:
            record(function(spec), spec)
        return results
    largest = max(limits.values()) if limits else None
    with ProcessPoolExecutor(max_workers=workers) as pool:
        pending: dict[Future[OutT], SpecT] = {pool.submit(function, spec): spec for spec in specs}
        while pending:
            done, _ = wait(pending, timeout=largest, return_when=FIRST_COMPLETED)
            if not done:
                timing.append({"phase": phase, "run": "stall", "seconds": largest, "ceiling_seconds": largest, "watchdog_flag": "NO_RUN_FINISHED"})
                print(f"WATCHDOG: no {phase} run finished within {largest} s", flush=True)
                continue
            for future in done:
                record(future.result(), pending.pop(future))
    order = {spec.tag: i for i, spec in enumerate(specs)}
    return sorted(results, key=lambda out: order[out.tag])


# ----------------------------------------------------------------------------------------------
# Settings, pre-registration, pilot
# ----------------------------------------------------------------------------------------------


@dataclass
class Settings:
    """Budgets of one run (full or --quick)."""

    quick: bool
    budget: int  # sessions per profile
    checkpoints: tuple[int, ...]
    deployed_seeds: tuple[int, ...]
    new_seeds: tuple[int, ...]
    gtrain_seeds: tuple[int, ...]
    q0_seeds: tuple[int, ...]
    eval_seeds: tuple[int, ...]
    courses: int | None
    e4_variants: tuple[tuple[str, ...], ...]
    e3_draws: int
    e3_nodes: int
    e3_max_cells: int | None
    crosscheck_sets: int
    random_ensembles: int
    subset_sizes: tuple[int, ...]
    subsets_per_size: int
    resamples: int
    reductions: list[str] = field(default_factory=list)


def all_swaps() -> tuple[tuple[str, ...], ...]:
    """The 2^4 subsets of SWAP_FIELDS, in binary order."""
    return tuple(tuple(f for b, f in enumerate(SWAP_FIELDS) if mask >> b & 1) for mask in range(2 ** len(SWAP_FIELDS)))


def make_settings(quick: bool) -> Settings:
    """The pre-registered budgets (PLAN §4.2, §4.3, §4.5); --quick is a test-only miniature."""
    pw = pretrain_module()
    deployed = tuple(pw.ENSEMBLE_SEEDS)
    if quick:
        return Settings(True, 20, (60, 120), deployed[:2], new_training_seeds(1), deployed[:2], deployed[:2], evaluation_seeds(True), 1,
                        all_swaps()[:3], 60, 4, 2, 50, 2, (1, 2), 1, 200)
    return Settings(False, BUDGET_PER_PROFILE, CHECKPOINTS, deployed, new_training_seeds(5), deployed, deployed, evaluation_seeds(), None,
                    all_swaps(), 4000, 80, None, 4000, 20, (1, 2, 3, 5, 10), 5, RESAMPLES)


HYPOTHESES: tuple[dict[str, str], ...] = (
    {"id": "HE-1", "cause": "metric coupling", "prediction": "rule (plain and guarded gate): appropriate = needed - infeasible and wrong = 0 as integer counts, every profile and evaluation seed", "rule": "holds iff the identity is exact in every cell", "test": "E1"},
    {"id": "HE-2", "cause": "metric + guards", "prediction": "guarded policies: wrong = 0 exactly; the unguarded committed prior has wrong > 0 for at least one profile", "rule": "holds iff both parts hold (pooled over the 5 evaluation seeds)", "test": "E1, E2"},
    {"id": "HE-3", "cause": "grid ceiling (advanced)", "prediction": "rule, advanced: infeasible share >= 0.8; the M5 bound < 0.9 in every course of the rule and of the committed prior", "rule": "holds iff both parts hold (pooled share; every course of every evaluation seed)", "test": "E1"},
    {"id": "HE-4", "cause": "policy (advanced)", "prediction": "committed prior, advanced: >= 95 % of needed decisions are harder-needed, at angle level <= 2, executed as KEEP", "rule": "holds iff the joint share >= 0.95 (pooled)", "test": "E1"},
    {"id": "HR-a", "cause": "reward x simulator", "prediction": "advanced: one-step expected training reward of INCREASE_ANGLE below KEEP at every advanced-visited state", "rule": "holds iff the point estimate of the gain is < 0 in every cell where INCREASE_ANGLE is permitted", "test": "E3"},
    {"id": "HR-b", "cause": "reward", "prediction": "at advanced-visited (d, HIGH) with zone level >= 1, DECREASE_ZONE has a positive one-step gain over KEEP for advanced alone, while the prior's Q(KEEP) > Q(DECREASE_ZONE)", "rule": "holds iff both parts hold in every such cell", "test": "E3"},
    {"id": "HR-c", "cause": "state aliasing", "prediction": "the visitation-weighted (mixture) gain of DECREASE_ZONE at those states is below the advanced-only gain", "rule": "holds iff mixture gain < advanced gain in every such cell", "test": "E3 + E5 visits"},
    {"id": "HS-1", "cause": "simulator", "prediction": "among the four single swaps, sigma (3 -> 5) raises the prior's advanced appropriate the most; |delta| of the A0 swap < |delta| of the sigma swap", "rule": "holds iff both parts hold on the pooled point estimates", "test": "E4"},
    {"id": "HS-2", "cause": "simulator", "prediction": "advanced's set-1 P(MEDIUM) is highest at zone level 0 (for every angle and reps level) and below intermediate's at every difficulty with zone level >= 1", "rule": "holds iff both parts hold exactly", "test": "E4 band map"},
    {"id": "HS-3", "cause": "aliasing", "prediction": "at the Model B states where advanced makes needed decisions, the majority of real training updates come from other profiles", "rule": "holds iff the decision-weighted share of other profiles' updates > 0.5 (B0, all seeds)", "test": "E5 visits"},
    {"id": "HG-1", "cause": "guards at evaluation", "prediction": "removing the guards gives wrong > 0, and guarded appropriate >= unguarded appropriate for every profile", "rule": "holds iff both parts hold on pooled point estimates", "test": "E2"},
    {"id": "HG-2", "cause": "guards at training", "prediction": "two-sided, no direction", "rule": "paired_verdict of G-train - B0 (deployed seeds, guarded evaluation, all-profile appropriate)", "test": "E5, E7"},
    {"id": "HN-1", "cause": "ensemble", "prediction": "all-profile appropriate: ensemble > mean of its members in the majority of E6 ensembles", "rule": "holds iff count > half of the ensembles of size >= 2", "test": "E6"},
    {"id": "HN-2", "cause": "ensemble", "prediction": "advanced appropriate and advanced D: ensemble < mean of its members in the majority of ensembles", "rule": "holds iff both counts > half of the ensembles of size >= 2", "test": "E6"},
    {"id": "HQ-1", "cause": "planning", "prediction": "two-sided, no direction", "rule": "paired_verdict of Q0 - B0 (deployed seeds, guarded evaluation, all-profile appropriate)", "test": "E5"},
    {"id": "HB-1", "cause": "training budget", "prediction": "advanced appropriate at 30,000 <= at 7,500 sessions", "rule": "paired over B0 seeds: CI of (30k - 7.5k) entirely < 0 -> supported; entirely > 0 -> contradicted; else inconclusive", "test": "E5"},
    {"id": "HT-1", "cause": "state representation", "prediction": "no new prediction; ALG-001 Cycle 2 HR-1..HR-7 cited", "rule": "cited", "test": "E8"},
)

CLAIM_RULES: dict[str, str] = {
    "PA-2": "descriptive", "C-lim-1": "behaves iff P(quit) >= and P(ok) <= intermediate's at all 60 difficulties (1e-12)",
    "C-lim-2": "descriptive", "C-int": "descriptive",
    "C-adv-1": "behaves iff first-rep hit >= intermediate's at all 60 difficulties x F in {0, .25, .5} and max integrated P(quit) < 1e-6",
    "C-adv-2": "descriptive", "C-fs-1": "behaves iff F_end >= intermediate's in all 60 x 5 cells at C = 110, strictly where intermediate's F_end < 1",
    "C-fs-2": "behaves iff (set5 - set1 completion) <= intermediate's at every eligible difficulty and strictly at >= 1",
    "C-gi-1": "behaves iff E[C_n] strictly increasing and set-1 P(ok) at (2,1,1) non-decreasing, n = 0..19",
    "C-gi-2": "descriptive", "C-gi-3": "behaves iff the 95 % CI of the mean C difference (rule - fixed) contains 0",
    "C-var-1": "behaves iff the CI of (variable - intermediate) between-session share is > 0",
    "C-var-2": "behaves iff the CI of the sd difference of set-1 quality is > 0", "PA-4": "descriptive", "PA-5": "holds iff nu and lambda are identical in all profiles",
}


def preregistration(settings: Settings) -> dict[str, object]:
    """Everything fixed before the pilot (PLAN §4.2, §4.5, §4.6, §4.7, §5.3)."""
    pw = pretrain_module()
    return {
        "banner": BANNER, "task": "ALG-003E", "decisions": ["D-090", "D-091", "D-092"],
        "seeds": {"training_deployed": list(settings.deployed_seeds), "training_new_family30": list(settings.new_seeds),
                  "evaluation": list(settings.eval_seeds), "evaluation_key": "default_rng([seed, profile_index, course])",
                  "family_mc": FAMILY_MC, "family_bootstrap": FAMILY_BOOTSTRAP,
                  "family_check": "families 30-33 unused by experiments/state_representation.py (10-13), q_learning_* (tag 2002) and the ALG-003 plan (family 1)"},
        "budgets": {"sessions_per_profile": settings.budget, "checkpoints_total_sessions": list(settings.checkpoints),
                    "planning_steps": pw.PLANNING_STEPS, "arms": {"B0": "deployed + new seeds", "G-train": "deployed seeds, guards in training", "Q0": "deployed seeds, planning_steps 0"},
                    "compute_cap_seconds": COMPUTE_CAP_SECONDS, "workers": 2, "watchdog": f"{WATCHDOG_FACTOR}x the pilot projection per run"},
        "stop_rule": ["(1) drop the 5 new B0 seeds", "(2) drop the 7,500 checkpoint", "(3) E4 single swaps only", "(4) G-train with 3 seeds", "then stop and report (DR-4)"],
        "metric": {"primary": "S0 original (evaluate_web_agent l.95-140, l.182-186)", "thresholds": list(default_thresholds()),
                   "sensitivity": {"S1": "feasible-only denominator", "S2": "micro-average", "S3": "t = 1..3 and t = 4", "S4": "not run (DR-3)"}},
        "e3": {"draws": settings.e3_draws, "nodes": settings.e3_nodes, "history": "KEEP at d for sets 1..t; conditioned on sets 1..t completed and level p at set t",
               "gradually_improving_session_index": GI_SESSION_INDEX, "rewards": ["training_spec_D050 (primary)", "default_D034 (secondary)"]},
        "e4": {"swaps": [list(s) for s in settings.e4_variants], "label": "counterfactual patient, not a simulator profile (DR-2)"},
        "e6": {"random_5_of_10": settings.random_ensembles, "subset_sizes": list(settings.subset_sizes), "subsets_per_size": settings.subsets_per_size},
        "hypotheses": list(HYPOTHESES), "claims": CLAIM_RULES,
        "attribution_rule": "structural (identity) / contributes (CI of delta excludes 0) / no measurable contribution (CI includes 0; width stated) / pending",
        "bootstrap": {"resamples": settings.resamples, "fixed_policies": "cluster bootstrap over courses (patients), paired by (eval seed, course)",
                      "training_arms": "percentile bootstrap over training seeds (experiments.analysis.bootstrap_ci, paired_verdict)"},
    }


def run_pilot(settings: Settings) -> dict[str, float]:
    """Timing pilot (PLAN §4.5): one 600-session B0 training with n = 100 and n = 0, one frozen evaluation,
    one E3 cell, one E4 variant."""
    from experiments.profile_audit import expected_step_rewards

    pw = pretrain_module()
    config = pw.training_config()
    per_profile = 20 if settings.quick else 100
    out: dict[str, float] = {}
    for planning in (100, 0):
        t0 = time.perf_counter()
        train_model_b(pw.ENSEMBLE_SEEDS[0], planning_steps=planning, guard_in_training=False, sessions_per_profile=per_profile, pw=pw)
        out[f"train_{planning}_per_session"] = (time.perf_counter() - t0) / (per_profile * len(PROFILE_NAMES))
    t0 = time.perf_counter()
    evaluate_policy(Player("prior", agent=load_committed_prior()), gate=make_gate_variant(pw, config.difficulty, "both"),
                    evaluation_seed=PRIMARY_EVAL_SEED, courses=settings.courses, pw=pw)
    out["evaluation"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    expected_step_rewards(get_profile("advanced"), DifficultyState(2, 1, 1), PerformanceLevel.HIGH, 1,
                          [Action.KEEP, Action.INCREASE_ANGLE, Action.DECREASE_ZONE, Action.INCREASE_REPS],
                          {"a": pw.reward_config(), "b": simulation_example_reward_config()}, rng=np.random.default_rng(0),
                          draws=settings.e3_draws, nodes=settings.e3_nodes)
    out["e3_cell"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    job_evaluate(EvalSpec("pilot_e4", "prior", "both", PRIMARY_EVAL_SEED, settings.courses, swaps=("precision_sd_deg",), ceiling_kind="e4"))
    out["e4_variant"] = time.perf_counter() - t0
    return out


def project(settings: Settings, pilot: dict[str, float], workers: int) -> dict[str, float]:
    """Projected wall time (s) per part and in total for the current settings."""
    sessions = settings.budget * len(PROFILE_NAMES)
    n100 = len(settings.deployed_seeds) + len(settings.new_seeds) + len(settings.gtrain_seeds)
    trained_runs = n100 + len(settings.q0_seeds)
    parts = {
        "training_n100": n100 * pilot["train_100_per_session"] * sessions,
        "training_n0": len(settings.q0_seeds) * pilot["train_0_per_session"] * sessions,
        "checkpoint_evaluations": trained_runs * len(settings.checkpoints) * 2 * pilot["evaluation"],
        "e1_e2": (6 + 2) * len(settings.eval_seeds) * pilot["evaluation"],
        "e4": len(settings.e4_variants) * 2 * len(settings.eval_seeds) * pilot["e4_variant"],
        "e6": (2 + settings.random_ensembles + settings.subsets_per_size * len(settings.subset_sizes) + 1) * pilot["evaluation"],
        "e3": 40 * len(PROFILE_NAMES) * pilot["e3_cell"],
        "crosscheck_and_analysis": 120.0,
    }
    parts["total_wall"] = sum(parts.values()) / max(1, workers)
    return parts


def apply_stop_rule(settings: Settings, pilot: dict[str, float], workers: int) -> tuple[Settings, dict[str, float]]:
    """Reduce in the pre-registered order until the projection fits the cap (PLAN §4.5)."""
    projection = project(settings, pilot, workers)
    steps: list[tuple[str, Callable[[Settings], None]]] = [
        ("(1) drop the new B0 seeds", lambda s: setattr(s, "new_seeds", ())),
        ("(2) drop the 7,500 checkpoint", lambda s: setattr(s, "checkpoints", tuple(c for c in s.checkpoints if c != 7_500))),
        ("(3) E4 single swaps only", lambda s: setattr(s, "e4_variants", tuple(v for v in s.e4_variants if len(v) <= 1))),
        ("(4) G-train with 3 seeds", lambda s: setattr(s, "gtrain_seeds", s.gtrain_seeds[:3])),
    ]
    for name, change in steps:
        if settings.quick or projection["total_wall"] <= COMPUTE_CAP_SECONDS:
            break
        change(settings)
        settings.reductions.append(name)
        projection = project(settings, pilot, workers)
    return settings, projection


# ----------------------------------------------------------------------------------------------
# Statistics
# ----------------------------------------------------------------------------------------------


def _rng(key: str) -> np.random.Generator:
    return np.random.default_rng([family_seed(FAMILY_BOOTSTRAP), zlib.crc32(key.encode("utf-8"))])


def course_arrays(results: Sequence[EvalResult], profile: str, metric: str) -> tuple[np.ndarray, np.ndarray]:
    """Numerator and denominator per course (ordered by result, then course) for one profile."""
    num_name, den_name = RATIOS[metric]
    num, den = [], []
    for res in results:
        for (p, _), counts in sorted(res.courses.items(), key=lambda kv: kv[0][1]):
            if p == profile:
                num.append(counts[num_name])
                den.append(counts[den_name])
    return np.array(num, dtype=np.float64), np.array(den, dtype=np.float64)


def cluster_ci(a: Sequence[EvalResult], metric: str, scope: str, key: str, resamples: int,
               b: Sequence[EvalResult] | None = None, profiles: Sequence[str] = PROFILE_NAMES) -> tuple[float | None, float, float]:
    """Point value and percentile CI by a cluster bootstrap over courses (paired with `b` when given: a - b).

    scope = a profile name or 'all' (unweighted mean over profiles, as the original 'all' row)."""
    names = list(profiles) if scope == "all" else [scope]
    rng = _rng(key)
    point_parts, boot_parts = [], []
    for name in names:
        num_a, den_a = course_arrays(a, name, metric)
        if len(num_a) == 0:
            continue
        idx = rng.integers(0, len(num_a), size=(resamples, len(num_a)))
        with np.errstate(invalid="ignore", divide="ignore"):
            point = num_a.sum() / den_a.sum() if den_a.sum() else np.nan
            boot = num_a[idx].sum(axis=1) / den_a[idx].sum(axis=1)
            if b is not None:
                num_b, den_b = course_arrays(b, name, metric)
                point = point - (num_b.sum() / den_b.sum() if den_b.sum() else np.nan)
                boot = boot - num_b[idx].sum(axis=1) / den_b[idx].sum(axis=1)
        point_parts.append(point)
        boot_parts.append(boot)
    if not point_parts:
        return None, math.nan, math.nan
    with np.errstate(invalid="ignore"):
        point = float(np.nanmean(point_parts)) if not all(np.isnan(point_parts)) else math.nan
        boot = np.nanmean(np.vstack(boot_parts), axis=0)
    boot = boot[np.isfinite(boot)]
    if math.isnan(point) or len(boot) == 0:
        return None, math.nan, math.nan
    low, high = np.quantile(boot, [0.025, 0.975])
    return point, float(low), float(high)


def seed_value(result: EvalResult, metric: str, scope: str) -> float | None:
    """The original-metric value of one evaluation (profile or 'all' macro mean)."""
    totals = profile_totals(result)
    if scope == "all":
        values = [v for p in PROFILE_NAMES if p in totals and (v := ratio(totals[p], metric)) is not None]
        return statistics.fmean(values) if values else None
    return ratio(totals[scope], metric) if scope in totals else None


def seeds_ci(values: Sequence[float | None], key: str, resamples: int) -> tuple[float | None, float, float]:
    """Mean over training seeds with a percentile bootstrap CI."""
    clean = [v for v in values if v is not None]
    if not clean:
        return None, math.nan, math.nan
    low, high = bootstrap_ci(clean, _rng(key), resamples)
    return statistics.fmean(clean), low, high


def paired_seeds(a: Sequence[float | None], b: Sequence[float | None], key: str, resamples: int) -> tuple[float | None, float, float, str]:
    """Mean paired difference a - b over training seeds, its CI and the D-042 verdict."""
    diffs = paired_differences(a, b)
    if not diffs:
        return None, math.nan, math.nan, "inconclusive"
    low, high = bootstrap_ci(diffs, _rng(key), resamples)
    return statistics.fmean(diffs), low, high, paired_verdict(low, high)


# ----------------------------------------------------------------------------------------------
# Output helpers
# ----------------------------------------------------------------------------------------------


def _fmt(value: object) -> object:
    if isinstance(value, float):
        return "" if math.isnan(value) else f"{value:.6f}"
    if isinstance(value, (tuple, list)):
        return " ".join(str(v) for v in value)
    return "" if value is None else value


def write_csv(path: Path, rows: Sequence[dict[str, object]]) -> None:
    """Write rows (union of keys, first-seen order) with fixed float formatting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    columns: list[str] = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns or ["empty"], lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: _fmt(v) for k, v in row.items()})


def _opt_num(value: object) -> float | None:
    """A real number read from a row (None for a missing or non-numeric value)."""
    if isinstance(value, bool) or not isinstance(value, (int, float, np.floating, np.integer)):
        return None
    return float(value)


def _num(value: object) -> float:
    """Like `_opt_num`, with NaN for a missing value."""
    number = _opt_num(value)
    return math.nan if number is None else number


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ----------------------------------------------------------------------------------------------
# Main pipeline
# ----------------------------------------------------------------------------------------------


def e0a_check(results: dict[str, EvalResult]) -> dict[str, object]:
    """E0a: seed-77 values of the committed prior (guarded), the rule and fixed_start vs the published columns."""
    rows, ok = [], True
    for name, res in results.items():
        metric = original_metric(profile_totals(res))
        for i, profile in enumerate((*PROFILE_NAMES, "all")):
            for m in METRICS:
                value = metric[profile][m]
                published = PUBLISHED[name][m][i]
                shown = f"{round(value, 3):.2f}" if value is not None else "-"
                match = shown == f"{published:.2f}"
                ok &= match
                rows.append({"policy": name, "profile": profile, "metric": m, "value": value, "shown_2dp": shown,
                             "published": f"{published:.2f}", "match": match})
    return {"passed": ok, "rows": rows}


def e0b_check(tables: Sequence[np.ndarray], prior: np.ndarray) -> dict[str, object]:
    """E0b: mean of the retrained deployed seeds vs the committed prior (|dQ| <= 5e-7, identical greedy guarded actions)."""
    pw = pretrain_module()
    config = pw.training_config()
    space = ModelBStateSpace(config.difficulty)
    mean = np.mean(np.stack(tables), axis=0)
    max_dq = float(np.abs(mean - prior).max())
    differing = []
    for s in range(space.size):
        d, p = space.state_at(s)
        mask = guard_mask(d, p, config.difficulty)
        a = int(np.flatnonzero(mask & (mean[s] == mean[s][mask].max()))[0])
        b = int(np.flatnonzero(mask & (prior[s] == prior[s][mask].max()))[0])
        if a != b:
            differing.append(s)
    return {"max_abs_dq": max_dq, "differing_greedy_states": differing, "passed": max_dq <= 5e-7 and not differing}


def main_pipeline(out_dir: Path, *, quick: bool, workers: int, prior_path: Path = PRIOR_PATH) -> dict[str, object]:
    """Pre-registration, pilot, E0-E8, analysis. Returns a short status dict."""
    out_dir.mkdir(parents=True, exist_ok=True)
    timing: list[dict[str, object]] = []
    status: dict[str, object] = {"quick": quick}
    sha_before = sha256(prior_path)
    settings = make_settings(quick)
    prereg_path = out_dir / "preregistration.json"
    document = preregistration(settings)
    if prereg_path.exists() and not quick:
        existing = json.loads(prereg_path.read_text(encoding="utf-8"))
        if {k: v for k, v in existing.items() if k not in ("written_at", "pilot")} != document:
            raise RuntimeError("preregistration.json exists with different content; refusing to change a pre-registered design")
        document = existing
    else:
        document["written_at"] = _now()
        prereg_path.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    timing.append({"phase": "preregistration", "run": "written", "seconds": 0.0, "at": document["written_at"]})

    t0 = time.perf_counter()
    pilot = run_pilot(settings)
    settings, projection = apply_stop_rule(settings, pilot, workers)
    document["pilot"] = {"at": _now(), "measured_seconds": pilot, "projection_seconds": projection, "reductions": settings.reductions,
                         "fits_cap": projection["total_wall"] <= COMPUTE_CAP_SECONDS}
    prereg_path.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    timing.append({"phase": "pilot", "run": "pilot", "seconds": round(time.perf_counter() - t0, 3), "at": _now()})
    if not quick and projection["total_wall"] > COMPUTE_CAP_SECONDS:
        status["stopped"] = "DR-4: projection above the cap after every reduction"
        write_csv(out_dir / "timing.csv", timing)
        return status
    sessions = settings.budget * len(PROFILE_NAMES)
    ceilings = {
        "train100": WATCHDOG_FACTOR * (pilot["train_100_per_session"] * sessions + len(settings.checkpoints) * 2 * pilot["evaluation"]),
        "train0": WATCHDOG_FACTOR * (pilot["train_0_per_session"] * sessions + len(settings.checkpoints) * 2 * pilot["evaluation"]),
        "evaluation": WATCHDOG_FACTOR * pilot["evaluation"], "e4": WATCHDOG_FACTOR * pilot["e4_variant"],
        "e3": WATCHDOG_FACTOR * pilot["e3_cell"] * 40,
    }
    checkpoints = tuple(settings.checkpoints)
    if quick:
        checkpoints = tuple(c for c in checkpoints if c <= settings.budget * len(PROFILE_NAMES))
    final = checkpoints[-1]
    main_started = time.perf_counter()

    # ---- E0a + E1 (no training) ----
    path_text = str(prior_path)
    e1_players = {"prior_guarded": ("prior", "both"), "prior_unguarded": ("prior", "none"), "rule_plain": ("rule", "none"),
                  "rule_guarded": ("rule", "both"), "fixed_start": ("fixed", "none"),
                  "rstar_constructed_nondeployable": ("rstar", "none")}
    e1_specs = [EvalSpec(f"E1|{name}|{seed}", kind, gate, seed, settings.courses, path_text, detail=True)
                for seed in settings.eval_seeds for name, (kind, gate) in e1_players.items()]
    e1: dict[str, dict[int, EvalResult]] = defaultdict(dict)
    for evaluated in run_jobs(job_evaluate, e1_specs, workers, timing, ceilings, "E1"):
        _, name, seed = evaluated.tag.split("|")
        e1[name][int(seed)] = evaluated.result
    e0a = e0a_check({"dyna_q_model_b_ensemble": e1["prior_guarded"][PRIMARY_EVAL_SEED], "rule_baseline": e1["rule_plain"][PRIMARY_EVAL_SEED],
                     "fixed_start": e1["fixed_start"][PRIMARY_EVAL_SEED]})
    e0: dict[str, object] = {"e0a_passed": e0a["passed"], "e0a": e0a["rows"]}
    if not e0a["passed"] and not quick:
        status["stopped"] = "E0a failed"
        _finish_e0(out_dir, e0, timing, prior_path, sha_before)
        _write_e1(out_dir, settings, e1)
        return {**status, "e0": {k: v for k, v in e0.items() if k != "e0a"}}

    # ---- E5 training (B0 also gives E0b) ----
    train_specs: list[TrainSpec] = []
    for arm, seeds, planning, guard, kind in (("B0", settings.deployed_seeds + settings.new_seeds, 100, False, "train100"),
                                              ("G-train", settings.gtrain_seeds, 100, True, "train100"),
                                              ("Q0", settings.q0_seeds, 0, False, "train0")):
        for seed in seeds:
            train_specs.append(TrainSpec(f"E5|{arm}|{seed}", seed, planning, guard, settings.budget, checkpoints, arm == "B0", settings.courses, kind))
    e5: dict[str, dict[int, TrainOut]] = defaultdict(dict)
    for trained_out in run_jobs(job_train, train_specs, workers, timing, ceilings, "E5"):
        _, arm, seed = trained_out.tag.split("|")
        e5[arm][int(seed)] = trained_out
    prior_q = np.asarray(json.loads(prior_path.read_text(encoding="utf-8"))["q"], dtype=np.float64)
    deployed_tables = [e5["B0"][s].run.checkpoints[final][0] for s in settings.deployed_seeds]
    e0b = e0b_check(deployed_tables, prior_q)
    e0.update({"e0b_passed": e0b["passed"], "e0b_max_abs_dq": e0b["max_abs_dq"], "e0b_differing_greedy_states": e0b["differing_greedy_states"]})
    if not e0b["passed"] and not quick:
        status["stopped"] = "E0b failed"
        _finish_e0(out_dir, e0, timing, prior_path, sha_before)
        _write_e1(out_dir, settings, e1)
        return {**status, "e0": {k: v for k, v in e0.items() if k != "e0a"}}

    # ---- E2, E4, E6 evaluations ----
    e2_specs = [EvalSpec(f"E2|{gate}|{seed}", "prior", gate, seed, settings.courses, path_text)
                for seed in settings.eval_seeds for gate in ("d048", "d055")]
    e4_specs = [EvalSpec(f"E4|{kind}|{'+'.join(sw) or 'none'}|{seed}", kind, gate, seed, settings.courses, path_text, swaps=sw, ceiling_kind="e4")
                for seed in settings.eval_seeds for sw in settings.e4_variants for kind, gate in (("prior", "both"), ("rule", "none"))]
    b0_tables = {s: e5["B0"][s].run.checkpoints[final] for s in e5["B0"]}
    ensembles = _ensemble_list(settings, list(b0_tables))
    e6_specs = [EvalSpec(f"E6|{name}", "table", "both", PRIMARY_EVAL_SEED, settings.courses, path_text,
                         q=np.mean([b0_tables[s][0] for s in members], axis=0)) for name, members in ensembles.items()]
    if e5.get("G-train"):
        e6_specs.append(EvalSpec("E6|gtrain_ensemble", "table", "both", PRIMARY_EVAL_SEED, settings.courses, path_text,
                                 q=np.mean([e5["G-train"][s].run.checkpoints[final][0] for s in e5["G-train"]], axis=0)))
    e2: dict[str, dict[int, EvalResult]] = defaultdict(dict)
    e4: dict[tuple[str, str], dict[int, EvalResult]] = defaultdict(dict)
    e6: dict[str, EvalResult] = {}
    for evaluated in run_jobs(job_evaluate, e2_specs + e4_specs + e6_specs, workers, timing, ceilings, "E2-E4-E6"):
        parts = evaluated.tag.split("|")
        if parts[0] == "E2":
            e2[parts[1]][int(parts[2])] = evaluated.result
        elif parts[0] == "E4":
            e4[(parts[1], parts[2])][int(parts[3])] = evaluated.result
        else:
            e6[parts[1]] = evaluated.result
    e2["both"] = e1["prior_guarded"]
    e2["none"] = e1["prior_unguarded"]

    # ---- E3 (cells = advanced's needed decisions under the prior, seed 77) ----
    adv_cells: Counter[tuple[int, int]] = Counter()
    for (profile, state_index, decision, needed, _), n in e1["prior_guarded"][PRIMARY_EVAL_SEED].visits.items():
        if profile == "advanced" and needed != 0:
            adv_cells[(state_index, decision)] += n
    cells = [c for c, _ in sorted(adv_cells.items(), key=lambda kv: (-kv[1], kv[0]))]
    if settings.e3_max_cells is not None:
        cells = cells[: settings.e3_max_cells]
    e3_specs = [E3Spec(f"E3|{p}", p, tuple(cells), settings.e3_draws, settings.e3_nodes) for p in PROFILE_NAMES]
    e3_rows = [row for e3_out in run_jobs(job_e3, e3_specs, workers, timing, ceilings, "E3") for row in e3_out.rows]
    t0 = time.perf_counter()
    crosscheck = _crosscheck(cells, e3_rows, settings)
    timing.append({"phase": "E3", "run": "crosscheck", "seconds": round(time.perf_counter() - t0, 3)})

    status["main_seconds"] = round(time.perf_counter() - main_started, 1)
    t0 = time.perf_counter()
    analysis = analyse(out_dir, settings, e1, e2, e4, e5, e6, ensembles, e3_rows, adv_cells, crosscheck, prior_q, final, checkpoints)
    timing.append({"phase": "analysis", "run": "analysis", "seconds": round(time.perf_counter() - t0, 3)})
    _finish_e0(out_dir, e0, timing, prior_path, sha_before)
    status.update(analysis)
    return status


def _finish_e0(out_dir: Path, e0: dict[str, object], timing: list[dict[str, object]], prior_path: Path, sha_before: str) -> None:
    sha_after = sha256(prior_path)
    e0["prior_sha256_before"], e0["prior_sha256_after"], e0["prior_unchanged"] = sha_before, sha_after, sha_before == sha_after
    rows = e0.get("e0a", [])
    write_csv(out_dir / "e0a_reproduction.csv", rows if isinstance(rows, list) else [])
    (out_dir / "e0.json").write_text(json.dumps({k: v for k, v in e0.items() if k != "e0a"}, indent=1) + "\n", encoding="utf-8")
    write_csv(out_dir / "timing.csv", timing)


def _ensemble_list(settings: Settings, seeds: list[int]) -> dict[str, tuple[int, ...]]:
    """E6 ensembles: deployed, new, random 5-of-10 and random subsets per size (family 33), de-duplicated."""
    ensembles: dict[str, tuple[int, ...]] = {"deployed": tuple(settings.deployed_seeds)}
    if settings.new_seeds:
        ensembles["new"] = tuple(settings.new_seeds)
        rng = _rng("E6 random ensembles")
        k = min(5, len(seeds))
        for i in range(settings.random_ensembles):
            ensembles[f"random5_{i}"] = tuple(sorted(int(s) for s in rng.choice(seeds, size=k, replace=False)))
        for size in settings.subset_sizes:
            for i in range(settings.subsets_per_size if size < len(seeds) else 1):
                ensembles[f"size{size}_{i}"] = tuple(sorted(int(s) for s in rng.choice(seeds, size=min(size, len(seeds)), replace=False)))
    unique: dict[tuple[int, ...], str] = {}
    for name, members in ensembles.items():
        unique.setdefault(tuple(sorted(members)), name)
    return {name: members for members, name in sorted(unique.items(), key=lambda kv: list(ensembles).index(kv[1]))}


def _crosscheck(cells: list[tuple[int, int]], e3_rows: list[dict[str, object]], settings: Settings) -> list[dict[str, object]]:
    """Up to 3 E3 cells of advanced (KEEP, INCREASE_ANGLE, DECREASE_ZONE at the most visited cell) vs the real simulator."""
    if not cells:
        return []
    state_index, decision = cells[0]
    out = []
    for i, action in enumerate((Action.KEEP, Action.INCREASE_ANGLE, Action.DECREASE_ZONE)):
        kernel = [r for r in e3_rows if r["profile"] == "advanced" and r["state_index"] == state_index and r["decision"] == decision
                  and r["reward"] == "training_spec_D050" and r["action"] == action.name]
        if not kernel:
            continue
        sim = crosscheck_cell("advanced", state_index, decision, action, accepted=settings.crosscheck_sets, seed=family_seed(FAMILY_MC, 99, i))
        k = kernel[0]
        z = (sim["mean"] - _num(k["total"])) / math.sqrt(sim["se"] ** 2 + _num(k["se"]) ** 2)
        out.append({"profile": "advanced", "state_index": state_index, "decision": decision, "action": action.name,
                    "kernel_mean": k["total"], "kernel_se": k["se"], "simulator_mean": sim["mean"], "simulator_se": sim["se"],
                    "accepted_sets": sim["accepted"], "z": z, "within_4se": abs(z) <= 4.0})
    return out


def _summary_rows_fixed(experiment: str, policy: str, results: Sequence[EvalResult], settings: Settings, extra: dict[str, object] | None = None,
                        profiles: Sequence[str] = PROFILE_NAMES) -> list[dict[str, object]]:
    """Summary rows of a fixed policy pooled over evaluation seeds, with cluster-bootstrap CIs."""
    rows = []
    totals = profile_totals(results)
    for scope in (*profiles, "all"):
        row: dict[str, object] = {"label": LABEL, "experiment": experiment, "policy": policy, **(extra or {}), "unit": "courses (cluster bootstrap)",
                                  "eval_seeds": len(results), "profile": scope}
        for m in METRICS:
            point, low, high = cluster_ci(results, m, scope, f"{experiment}|{policy}|{scope}|{m}|{extra}", settings.resamples, profiles=profiles)
            row[m], row[f"{m}_ci_low"], row[f"{m}_ci_high"] = point, low, high
        if scope != "all":
            t = totals[scope]
            row.update({"needed": t["needed"], "harder_needed": t["needed_harder"], "easier_needed": t["needed_easier"], "infeasible": t["infeasible"],
                        "M1_bound": 1 - t["infeasible"] / t["needed"] if t["needed"] else None, "accuracy_none": t["accuracy_none"]})
            for m in ("SENSITIVITY_S1_feasible_only", "SENSITIVITY_S3_t1to3", "SENSITIVITY_S3_t4", "infeasible_share", "consequence_next_completed", "guard_changed_share"):
                row[m] = ratio(t, m)
        else:
            sub = {p: totals[p] for p in profiles if p in totals}
            row["SENSITIVITY_S2_micro"] = sensitivity_s2(sub)
            for m in ("SENSITIVITY_S1_feasible_only", "SENSITIVITY_S3_t1to3", "SENSITIVITY_S3_t4"):
                vals = [v for p in sub if (v := ratio(sub[p], m)) is not None]
                row[m] = statistics.fmean(vals) if vals else None
        rows.append(row)
    return rows


def _write_e1(out_dir: Path, settings: Settings, e1: dict[str, dict[int, EvalResult]]) -> None:
    rows = []
    for policy, by_seed in e1.items():
        rows += _summary_rows_fixed("E1", policy, [by_seed[s] for s in sorted(by_seed)], settings)
    write_csv(out_dir / "e1_summary.csv", rows)


def analyse(
    out_dir: Path,
    settings: Settings,
    e1: dict[str, dict[int, EvalResult]],
    e2: dict[str, dict[int, EvalResult]],
    e4: dict[tuple[str, str], dict[int, EvalResult]],
    e5: dict[str, dict[int, TrainOut]],
    e6: dict[str, EvalResult],
    ensembles: dict[str, tuple[int, ...]],
    e3_rows: list[dict[str, object]],
    adv_cells: Counter[tuple[int, int]],
    crosscheck: list[dict[str, object]],
    prior_q: np.ndarray,
    final: int,
    checkpoints: tuple[int, ...],
) -> dict[str, object]:
    """Every table, contrast, hypothesis verdict and the attribution table (PLAN §4.3-§4.8)."""
    pw = pretrain_module()
    config = pw.training_config()
    space = ModelBStateSpace(config.difficulty)
    seeds_sorted = sorted(settings.eval_seeds)
    summary: list[dict[str, object]] = []
    diffs: list[dict[str, object]] = []
    runs: list[dict[str, object]] = []

    def add_runs(experiment: str, policy: str, res: EvalResult, **keys: object) -> None:
        for (profile, course), counts in sorted(res.courses.items()):
            runs.append({"label": LABEL, "experiment": experiment, "policy": policy, **keys, "profile": profile, "course": course, **counts})

    # E1 / E2 summaries
    for policy, by_seed in e1.items():
        results = [by_seed[s] for s in seeds_sorted]
        summary += _summary_rows_fixed("E1", policy, results, settings)
        for s in seeds_sorted:
            add_runs("E1", policy, by_seed[s], eval_seed=s)
    for gate, by_seed in e2.items():
        if gate in ("d048", "d055"):
            summary += _summary_rows_fixed("E2", f"prior_gate_{gate}", [by_seed[s] for s in seeds_sorted], settings)
            for s in seeds_sorted:
                add_runs("E2", f"prior_gate_{gate}", by_seed[s], eval_seed=s)
    for gate in ("none", "d048", "d055"):
        for scope in ("all", "advanced", *[p for p in PROFILE_NAMES if p != "advanced"]):
            for m in ("appropriate", "wrong_direction", "completion", "difficulty"):
                point, low, high = cluster_ci([e2[gate][s] for s in seeds_sorted], m, scope, f"E2diff|{gate}|{scope}|{m}", settings.resamples,
                                              b=[e2["both"][s] for s in seeds_sorted])
                diffs.append({"label": LABEL, "contrast": f"E2 gate {gate} - both (deployed)", "experiment": "E2", "profile": scope, "metric": m,
                              "diff": point, "ci_low": low, "ci_high": high, "verdict": paired_verdict(low, high), "unit": "courses, paired"})

    # E1 identities and breakdowns
    identity_rows = []
    he1 = True
    for policy in ("rule_plain", "rule_guarded"):
        for s in seeds_sorted:
            for p, t in profile_totals(e1[policy][s]).items():
                ok = t["appropriate"] == t["needed"] - t["infeasible"] and t["wrong"] == 0
                he1 &= ok
                identity_rows.append({"identity": "M1 rule", "policy": policy, "eval_seed": s, "profile": p, "needed": t["needed"],
                                      "infeasible": t["infeasible"], "appropriate": t["appropriate"], "wrong": t["wrong"], "holds": ok})
    guarded_zero = True
    for policy in ("prior_guarded", "rule_guarded"):
        for s in seeds_sorted:
            for p, t in profile_totals(e1[policy][s]).items():
                guarded_zero &= t["wrong"] == 0
                identity_rows.append({"identity": "M2 guarded wrong = 0", "policy": policy, "eval_seed": s, "profile": p, "wrong": t["wrong"], "holds": t["wrong"] == 0})
    for s in seeds_sorted:
        for p, t in profile_totals(e1["fixed_start"][s]).items():
            identity_rows.append({"identity": "M3 fixed", "policy": "fixed_start", "eval_seed": s, "profile": p, "appropriate": t["appropriate"],
                                  "wrong": t["wrong"], "holds": t["appropriate"] == 0 and t["wrong"] == 0})
    unguarded_totals = profile_totals([e1["prior_unguarded"][s] for s in seeds_sorted])
    he2 = guarded_zero and any(t["wrong"] > 0 for t in unguarded_totals.values())
    none_total = sum(t["accuracy_none"] for pol in e1.values() for r in pol.values() for t in profile_totals(r).values())
    write_csv(out_dir / "e1_identities.csv", identity_rows)

    breakdown_rows = []
    for policy, by_seed in e1.items():
        merged: Counter = Counter()
        for s in seeds_sorted:
            merged.update(by_seed[s].breakdown)
        for (profile, d, level, t, needed, feasible, executed, overridden), n in sorted(merged.items(), key=lambda kv: str(kv[0])):
            breakdown_rows.append({"policy": policy, "profile": profile, "difficulty": d, "level": level, "decision": t, "needed": needed,
                                   "feasible": feasible, "executed_direction": executed, "overridden": overridden, "count": n})
    write_csv(out_dir / "e1_breakdown.csv", breakdown_rows)

    # M5 per course
    m5_rows = []
    bound_below = True
    for policy in ("rule_plain", "prior_guarded", "prior_unguarded", "rule_guarded", "rstar_constructed_nondeployable"):
        for s in seeds_sorted:
            for (profile, course), c in sorted(e1[policy][s].courses.items()):
                bound = course_room_bound(c)
                observed = c["appropriate"] / c["needed"] if c["needed"] else None
                if profile == "advanced" and policy in ("rule_plain", "prior_guarded") and bound is not None:
                    bound_below &= bound < 0.9
                m5_rows.append({"policy": policy, "eval_seed": s, "profile": profile, "course": course, "needed": c["needed"],
                                "room_start": c["room_start"], "easier_moves": c["easier_moves"], "harder_moves": c["harder_moves"],
                                "appropriate_easier": c["appropriate_easier"], "M5_bound": bound, "observed_appropriate": observed,
                                "bound_holds": bound is None or observed is None or observed <= bound + 1e-12})
    write_csv(out_dir / "e1_m5_courses.csv", m5_rows)
    rule_adv = profile_totals([e1["rule_plain"][s] for s in seeds_sorted])["advanced"]
    he3_share = rule_adv["infeasible"] / rule_adv["needed"]
    he3 = he3_share >= 0.8 and bound_below
    prior_adv = profile_totals([e1["prior_guarded"][s] for s in seeds_sorted])["advanced"]

    # HE-4 and the advanced state table
    merged_visits: Counter = Counter()
    joint = harder = low_angle = keep = needed_n = 0
    for s in seeds_sorted:
        for (profile, d, level, t, needed, feasible, executed, overridden), n in e1["prior_guarded"][s].breakdown.items():
            if profile != "advanced" or needed == 0:
                continue
            needed_n += n
            harder += n * (needed > 0)
            low_angle += n * (d[0] <= 2)
            keep += n * (executed == 0)
            joint += n * (needed > 0 and d[0] <= 2 and executed == 0)
        merged_visits.update(e1["prior_guarded"][s].visits)
    he4_share = joint / needed_n if needed_n else math.nan
    he4 = he4_share >= 0.95
    adv_state_rows = []
    from experiments.profile_audit import conditional_capacity

    advanced = get_profile("advanced")
    performance = simulation_example_performance_config()
    for (state_index, decision), n in sorted(adv_cells.items(), key=lambda kv: (-kv[1], kv[0])):
        d, p = space.state_at(state_index)
        mask = guard_mask(d, p, config.difficulty)
        q_row = prior_q[state_index]
        greedy = Action(int(np.flatnonzero(mask & (q_row == q_row[mask].max()))[0]))
        caps, w, f, reach = conditional_capacity(advanced, config.difficulty.settings_for(d), decision, p, nodes=settings.e3_nodes)
        p_high = float(sum(wi * exact_set_outcome(advanced, float(c), float(fi), config.difficulty.settings_for(d), performance).high
                           for c, wi, fi in zip(caps, w, f))) if reach > 0 else math.nan
        adv_state_rows.append({"state_index": state_index, "difficulty": d.as_tuple(), "level": p.name, "decision": decision, "needed_decisions_seed77": n,
                               "greedy_guarded_action": greedy.name,
                               "Q_KEEP_minus_Q_DECREASE_ZONE": float(q_row[0] - q_row[Action.DECREASE_ZONE.value]) if mask[Action.DECREASE_ZONE.value] else None,
                               "Q_KEEP_minus_Q_INCREASE_REPS": float(q_row[0] - q_row[Action.INCREASE_REPS.value]) if mask[Action.INCREASE_REPS.value] else None,
                               "exact_P_HIGH_next_set_if_KEEP": p_high})
    write_csv(out_dir / "e1_advanced_states.csv", adv_state_rows)

    # E5 rows (per seed, per checkpoint, per gate) and arm means
    def arm_values(arm: str, seeds: Sequence[int], checkpoint: int, gate: str, metric: str, scope: str) -> list[float | None]:
        return [seed_value(e5[arm][s].evaluations[(checkpoint, gate)], metric, scope) for s in seeds]

    for arm, by_seed in e5.items():
        for s, trained in sorted(by_seed.items()):
            for (checkpoint, gate), res in sorted(trained.evaluations.items()):
                add_runs("E5", arm, res, train_seed=s, checkpoint=checkpoint, eval_gate=gate, eval_seed=PRIMARY_EVAL_SEED)
                metric = original_metric(profile_totals(res))
                for scope in (*PROFILE_NAMES, "all"):
                    summary.append({"label": LABEL, "experiment": "E5", "policy": f"{arm} single seed", "train_seed": s, "checkpoint": checkpoint,
                                    "eval_gate": gate, "unit": "one training seed", "profile": scope, **{m: metric[scope][m] for m in METRICS}})
        for checkpoint in checkpoints:
            for gate in ("both", "none"):
                group = sorted(by_seed) if arm != "B0" else list(settings.deployed_seeds)
                for label_seeds, seeds in (("deployed seeds", group), ("all seeds", sorted(by_seed))):
                    if arm != "B0" and label_seeds == "all seeds":
                        continue
                    for scope in (*PROFILE_NAMES, "all"):
                        row = {"label": LABEL, "experiment": "E5", "policy": f"{arm} mean over {label_seeds}", "checkpoint": checkpoint, "eval_gate": gate,
                               "unit": f"training seeds (n={len(seeds)})", "profile": scope}
                        for m in METRICS:
                            point, low, high = seeds_ci(arm_values(arm, seeds, checkpoint, gate, m, scope), f"E5|{arm}|{label_seeds}|{checkpoint}|{gate}|{scope}|{m}", settings.resamples)
                            row[m], row[f"{m}_ci_low"], row[f"{m}_ci_high"] = point, low, high
                        summary.append(row)
    contrasts = {}
    for arm in ("G-train", "Q0"):
        if not e5.get(arm):
            continue
        seeds = [s for s in settings.deployed_seeds if s in e5[arm]]
        for gate in ("both", "none"):
            for scope in ("all", *PROFILE_NAMES):
                for m in METRICS:
                    mean, low, high, verdict = paired_seeds(arm_values(arm, seeds, final, gate, m, scope), arm_values("B0", seeds, final, gate, m, scope),
                                                            f"E5diff|{arm}|{gate}|{scope}|{m}", settings.resamples)
                    diffs.append({"label": LABEL, "contrast": f"E5 {arm} - B0 (deployed seeds, {final} sessions, eval {gate})", "experiment": "E5/E7",
                                  "profile": scope, "metric": m, "diff": mean, "ci_low": low, "ci_high": high, "verdict": verdict, "unit": f"training seeds (n={len(seeds)})"})
                    contrasts[(arm, gate, scope, m)] = (mean, low, high, verdict)
    b0_seeds = sorted(e5["B0"])
    hb1: tuple[str, float | None, float, float] = ("inconclusive", None, math.nan, math.nan)
    first_checkpoint: int = checkpoints[0]
    if len(checkpoints) > 1:
        for scope in ("advanced", "all"):
            for m in ("appropriate", "difficulty", "completion"):
                mean, low, high, verdict = paired_seeds(arm_values("B0", b0_seeds, final, "both", m, scope), arm_values("B0", b0_seeds, checkpoints[0], "both", m, scope),
                                                        f"HB1|{scope}|{m}", settings.resamples)
                diffs.append({"label": LABEL, "contrast": f"E5 B0 {final} - {checkpoints[0]} sessions (eval both)", "experiment": "E5",
                              "profile": scope, "metric": m, "diff": mean, "ci_low": low, "ci_high": high, "verdict": verdict, "unit": f"training seeds (n={len(b0_seeds)})"})
                if scope == "advanced" and m == "appropriate":
                    hb1 = ({"negative": "supported", "positive": "contradicted"}.get(verdict, "inconclusive"), mean, low, high)

    # E6 ensembles
    members_metric = {s: {(m, scope): seed_value(e5["B0"][s].evaluations[(final, "both")], m, scope) for m in METRICS for scope in (*PROFILE_NAMES, "all")} for s in b0_seeds}
    e6_rows: list[dict[str, object]] = []
    hn1_count = hn2_count = n_ens = 0
    masks = np.stack([guard_mask(*space.state_at(i), config.difficulty) for i in range(space.size)])
    for name, members in ensembles.items():
        res = e6[name]
        add_runs("E6", f"ensemble {name}", res, members=" ".join(map(str, members)), eval_seed=PRIMARY_EVAL_SEED)
        tables = [e5["B0"][s].run.checkpoints[final] for s in members]
        mean_q = np.mean([q for q, _ in tables], axis=0)
        greedy_ens = np.array([int(np.flatnonzero(masks[i] & (mean_q[i] == mean_q[i][masks[i]].max()))[0]) for i in range(space.size)])
        member_greedy = np.array([[int(np.flatnonzero(masks[i] & (q[i] == q[i][masks[i]].max()))[0]) for i in range(space.size)] for q, _ in tables])
        vote = np.array([int(np.bincount(member_greedy[:, i], minlength=NUMBER_OF_ACTIONS).argmax()) for i in range(space.size)])
        counts = np.stack([c for _, c in tables])
        valid_pairs = np.stack([valid_mask(space.state_at(i)[0], config.difficulty) for i in range(space.size)])
        some_not_all = valid_pairs & (counts > 0).any(axis=0) & ~(counts > 0).all(axis=0)
        member_greedy_pairs = np.zeros_like(valid_pairs)
        for g in member_greedy:
            member_greedy_pairs[np.arange(space.size), g] = True
        ens_greedy_pairs = np.zeros_like(valid_pairs)
        ens_greedy_pairs[np.arange(space.size), greedy_ens] = True
        row: dict[str, object] = {"label": LABEL, "ensemble": name, "members": members, "size": len(members), "eval_seed": PRIMARY_EVAL_SEED,
               "note": "subset ensembles share agents (not independent)",
               "share_states_ensemble_greedy_differs_from_member_vote": float((greedy_ens != vote).mean()),
               "C12_pairs_updated_in_some_not_all": int(some_not_all.sum()),
               "C12_of_which_member_greedy_not_ensemble_greedy": int((some_not_all & member_greedy_pairs & ~ens_greedy_pairs).sum())}
        ens_metric = original_metric(profile_totals(res))
        gaps: dict[str, float | None] = {}
        for scope in ("all", "advanced"):
            for m in METRICS:
                members_mean = _mean_defined(members_metric[s][(m, scope)] for s in members)
                ensemble_value = ens_metric[scope][m]
                gap = ensemble_value - members_mean if ensemble_value is not None and members_mean is not None else None
                gaps[f"{scope}_{m}"] = gap
                row[f"{scope}_{m}_ensemble"] = ensemble_value
                row[f"{scope}_{m}_members_mean"] = members_mean
                row[f"{scope}_{m}_ensemble_minus_members"] = gap
        if len(members) >= 2:
            n_ens += 1
            hn1_count += (gaps["all_appropriate"] or 0.0) > 0
            hn2_count += (gaps["advanced_appropriate"] or 0.0) < 0 and (gaps["advanced_difficulty"] or 0.0) < 0
        e6_rows.append(row)
    if "gtrain_ensemble" in e6:
        add_runs("E6", "ensemble G-train", e6["gtrain_ensemble"], eval_seed=PRIMARY_EVAL_SEED)
        g_metric = original_metric(profile_totals(e6["gtrain_ensemble"]))
        e6_rows.append({"label": LABEL, "ensemble": "gtrain_ensemble", "members": tuple(sorted(e5["G-train"])), "size": len(e5["G-train"]),
                        **{f"{scope}_{m}_ensemble": g_metric[scope][m] for scope in ("all", "advanced") for m in METRICS}})
    write_csv(out_dir / "e6_ensembles.csv", e6_rows)
    dep = next(r for r in e6_rows if r["ensemble"] == "deployed")

    # E7 untrained permitted pairs
    e7_rows = []
    for label_, arm in (("B0", "B0"), ("G-train", "G-train")):
        if not e5.get(arm):
            continue
        seeds = [s for s in settings.deployed_seeds if s in e5[arm]]
        summed = np.sum([e5[arm][s].run.checkpoints[final][1] for s in seeds], axis=0)
        for who, counts in [(f"seed {s}", e5[arm][s].run.checkpoints[final][1]) for s in seeds] + [("ensemble (summed counts)", summed)]:
            untrained = masks & (counts == 0)
            no_trained = [i for i in range(space.size) if not (masks[i] & (counts[i] > 0)).any()]
            e7_rows.append({"arm": label_, "who": who, "untrained_permitted_pairs": int(untrained.sum()), "states_without_trained_permitted_action": len(no_trained),
                            "those_states": " ".join(map(str, no_trained))})
    write_csv(out_dir / "e7_untrained.csv", e7_rows)

    # E3 analysis and HR hypotheses; HS-3 from B0 visits
    write_csv(out_dir / "e3_reward.csv", e3_rows)
    write_csv(out_dir / "e3_crosscheck.csv", crosscheck)
    visits = np.sum([v for s in b0_seeds if (v := e5["B0"][s].run.visits) is not None], axis=0)
    adv_index = PROFILE_NAMES.index("advanced")
    other_weighted = total_weight = 0.0
    hs3_rows = []
    for (state_index, decision), n in adv_cells.items():
        per_profile = visits[:, state_index, :].sum(axis=1)
        tot = per_profile.sum()
        if tot:
            other_weighted += n * (1 - per_profile[adv_index] / tot)
            total_weight += n
    state_totals: dict[int, int] = defaultdict(int)
    for (state_index, _), n in adv_cells.items():
        state_totals[state_index] += n
    for state_index, n in sorted(state_totals.items(), key=lambda kv: -kv[1]):
        per_profile = visits[:, state_index, :].sum(axis=1)
        hs3_rows.append({"state_index": state_index, "difficulty": space.state_at(state_index)[0].as_tuple(), "level": space.state_at(state_index)[1].name,
                         "advanced_needed_decisions_seed77": n, **{f"updates_{p}": int(per_profile[i]) for i, p in enumerate(PROFILE_NAMES)},
                         "share_other_profiles": 1 - per_profile[adv_index] / per_profile.sum() if per_profile.sum() else None})
    write_csv(out_dir / "e5_visits_advanced_states.csv", hs3_rows)
    hs3_share = other_weighted / total_weight if total_weight else math.nan

    def e3_gain(profile: str, state_index: int, decision: int, action: str, reward: str = "training_spec_D050") -> float | None:
        for r in e3_rows:
            if r["profile"] == profile and r["state_index"] == state_index and r["decision"] == decision and r["action"] == action and r["reward"] == reward:
                return _opt_num(r.get("gain"))
        return None

    hra_cells = [g for (si, t) in adv_cells if (g := e3_gain("advanced", si, t, "INCREASE_ANGLE")) is not None]
    hra = bool(hra_cells) and all(g < 0 for g in hra_cells)
    hrb_rows: list[dict[str, object]] = []
    hrb = hrc = True
    for (si, t) in sorted(adv_cells):
        d, p = space.state_at(si)
        if p is not PerformanceLevel.HIGH or d.target_zone_level < 1:
            continue
        g_adv = e3_gain("advanced", si, t, "DECREASE_ZONE")
        if g_adv is None:
            continue
        q_gap = prior_q[si][0] - prior_q[si][Action.DECREASE_ZONE.value]
        shares = visits[:, si, Action.DECREASE_ZONE.value].astype(float)
        num = den = 0.0
        for i, prof in enumerate(PROFILE_NAMES):
            g = e3_gain(prof, si, t, "DECREASE_ZONE")
            if g is not None and shares[i] > 0:
                num += shares[i] * g
                den += shares[i]
        mixture = num / den if den else None
        hrb &= g_adv > 0 and q_gap > 0
        hrc &= mixture is not None and mixture < g_adv
        hrb_rows.append({"state_index": si, "difficulty": d.as_tuple(), "decision": t, "advanced_gain_DECREASE_ZONE": g_adv,
                         "mixture_gain_DECREASE_ZONE": mixture, "prior_Q_KEEP_minus_Q_DECREASE_ZONE": q_gap,
                         **{f"update_share_{prof}": (shares[i] / shares.sum() if shares.sum() else None) for i, prof in enumerate(PROFILE_NAMES)}})
    write_csv(out_dir / "e3_zone_mixture.csv", hrb_rows)
    hrb = hrb and bool(hrb_rows)
    hrc = hrc and bool(hrb_rows)

    # E4 summaries, single-swap contrasts, band map
    e4_points: dict[tuple[str, str], float | None] = {}
    for (kind, swap), by_seed in sorted(e4.items()):
        results = [by_seed[s] for s in seeds_sorted]
        rows = _summary_rows_fixed("E4", f"{kind} on counterfactual patient [{swap}]", results, settings, profiles=("advanced",))
        summary += [r for r in rows if r["profile"] == "advanced"]
        e4_points[(kind, swap)] = seed_value(_merge(results), "appropriate", "advanced")
        for s in seeds_sorted:
            add_runs("E4", f"{kind} counterfactual [{swap}]", by_seed[s], eval_seed=s)
        if swap != "none":
            for m in ("appropriate", "completion", "difficulty"):
                point, low, high = cluster_ci(results, m, "advanced", f"E4diff|{kind}|{swap}|{m}", settings.resamples,
                                              b=[e4[(kind, "none")][s] for s in seeds_sorted], profiles=("advanced",))
                diffs.append({"label": LABEL, "contrast": f"E4 counterfactual patient [{swap}] - advanced ({kind})", "experiment": "E4", "profile": "advanced",
                              "metric": m, "diff": point, "ci_low": low, "ci_high": high, "verdict": paired_verdict(low, high), "unit": "courses, paired"})
    base_adv = e4_points.get(("prior", "none"))
    deltas: dict[str, float] = {}
    if base_adv is not None:
        for f in SWAP_FIELDS:
            value = e4_points.get(("prior", f))
            if value is not None:
                deltas[f] = value - base_adv
    hs1 = None
    if len(deltas) == len(SWAP_FIELDS):
        hs1 = max(deltas, key=lambda f: deltas[f]) == "precision_sd_deg" and abs(deltas["reach_capacity_deg"]) < abs(deltas["precision_sd_deg"])
    from experiments.profile_audit import all_difficulties, difficulty_map

    band_rows = []
    band: dict[str, list[np.ndarray]] = {}
    for name in PROFILE_NAMES:
        band[name] = [difficulty_map(get_profile(name), d, sets=1, nodes=settings.e3_nodes)["categories"][0] for d in all_difficulties()]
        for d, cats in zip(all_difficulties(), band[name]):
            band_rows.append({"profile": name, "difficulty": d.as_tuple(), "set1_p_quit": cats[0], "set1_p_low": cats[1], "set1_p_medium": cats[2], "set1_p_high": cats[3]})
    write_csv(out_dir / "e4_band_map.csv", band_rows)
    diffs_list = all_difficulties()
    hs2_a = all(band["advanced"][diffs_list.index(DifficultyState(a, 0, r))][2] >= max(band["advanced"][diffs_list.index(DifficultyState(a, z, r))][2] for z in (1, 2)) - 1e-12
                for a in range(5) for r in range(4))
    hs2_b = all(band["advanced"][i][2] < band["intermediate"][i][2] for i, d in enumerate(diffs_list) if d.target_zone_level >= 1)
    hs2 = hs2_a and hs2_b

    # HG-1
    e2_none = profile_totals([e2["none"][s] for s in seeds_sorted])
    e2_both = profile_totals([e2["both"][s] for s in seeds_sorted])
    hg1 = any(t["wrong"] > 0 for t in e2_none.values()) and all(
        _num(ratio(e2_both[p], "appropriate")) >= _num(ratio(e2_none[p], "appropriate")) for p in PROFILE_NAMES)

    hypotheses = []

    def hyp(hid: str, verdict: str, evidence: str) -> None:
        spec = next(h for h in HYPOTHESES if h["id"] == hid)
        hypotheses.append({"id": hid, "cause": spec["cause"], "prediction": spec["prediction"], "rule": spec["rule"], "verdict": verdict, "evidence": evidence})

    hyp("HE-1", "holds" if he1 else "fails", f"{len([r for r in identity_rows if r['identity'] == 'M1 rule'])} rule cells checked")
    hyp("HE-2", "holds" if he2 else "fails", f"guarded wrong = 0: {guarded_zero}; unguarded prior wrong by profile: " +
        ", ".join(f"{p} {ratio(t, 'wrong_direction'):.3f}" for p, t in unguarded_totals.items()))
    hyp("HE-3", "holds" if he3 else "fails", f"rule advanced infeasible share {he3_share:.4f}; M5 bound < 0.9 in every advanced course of rule and prior: {bound_below}")
    hyp("HE-4", "holds" if he4 else "fails", f"joint share {he4_share:.4f} (harder-needed {harder / needed_n:.4f}, angle <= 2 {low_angle / needed_n:.4f}, KEEP {keep / needed_n:.4f}; n = {needed_n})")
    hyp("HR-a", "holds" if hra else "fails", f"{len(hra_cells)} cells; max gain {max(hra_cells) if hra_cells else float('nan'):.4f}")
    hyp("HR-b", "holds" if hrb else "fails", f"{len(hrb_rows)} cells (see e3_zone_mixture.csv)")
    hyp("HR-c", "holds" if hrc else "fails", f"{len(hrb_rows)} cells (see e3_zone_mixture.csv)")
    hyp("HS-1", "not run" if hs1 is None else ("holds" if hs1 else "fails"), "single-swap deltas: " +
        (", ".join(f"{f} {delta:+.4f}" for f, delta in deltas.items()) or "-"))
    hyp("HS-2", "holds" if hs2 else "fails", f"zone 0 maximal for advanced: {hs2_a}; below intermediate at zone >= 1: {hs2_b}")
    hyp("HS-3", "holds" if hs3_share > 0.5 else "fails", f"decision-weighted share of other profiles' updates {hs3_share:.4f}")
    hyp("HG-1", "holds" if hg1 else "fails", "per profile guarded vs unguarded appropriate: " +
        ", ".join(f"{p} {ratio(e2_both[p], 'appropriate'):.3f}/{ratio(e2_none[p], 'appropriate'):.3f}" for p in PROFILE_NAMES))
    g = contrasts.get(("G-train", "both", "all", "appropriate"))
    hyp("HG-2", g[3] if g else "not run", f"G-train - B0 = {g[0]:+.4f} [{g[1]:.4f}, {g[2]:.4f}]" if g and g[0] is not None else "-")
    hyp("HN-1", "holds" if n_ens and hn1_count > n_ens / 2 else "fails", f"{hn1_count} of {n_ens} ensembles")
    hyp("HN-2", "holds" if n_ens and hn2_count > n_ens / 2 else "fails", f"{hn2_count} of {n_ens} ensembles")
    q = contrasts.get(("Q0", "both", "all", "appropriate"))
    hyp("HQ-1", q[3] if q else "not run", f"Q0 - B0 = {q[0]:+.4f} [{q[1]:.4f}, {q[2]:.4f}]" if q and q[0] is not None else "-")
    hyp("HB-1", hb1[0], f"B0 advanced appropriate {final} - {first_checkpoint} = {hb1[1]} [{hb1[2]}, {hb1[3]}]")
    hyp("HT-1", "cited", "ALG-001 Cycle 2 HR-1..HR-7 (results/alg001/state_representation/hypotheses.csv)")
    write_csv(out_dir / "hypotheses.csv", hypotheses)

    # E8 (consumed, not re-run)
    e8_rows = _e8_rows()
    write_csv(out_dir / "e8_state_representation.csv", e8_rows)

    # Attribution table (PLAN §4.8)
    def classify_delta(low: float, high: float) -> str:
        if math.isnan(low):
            return "pending"
        return "contributes" if (low > 0 or high < 0) else f"no measurable contribution (CI width {high - low:.3f})"

    def e2c(scope: str, m: str) -> tuple[float | None, float, float]:
        point, low, high = cluster_ci([e2["none"][s] for s in seeds_sorted], m, scope, f"attr|E2|{scope}|{m}", settings.resamples, b=[e2["both"][s] for s in seeds_sorted])
        return point, low, high

    attribution = []
    # The ALG-001 arm label is "BO (oracle: not deployable, upper bound)": match the prefix (ALG-003E review R-7).
    e8_all = next((r for r in e8_rows if str(r["arm"]).startswith("BO") and r["profile"] == "all" and r["metric"] == "M3i_appropriate" and r["guards"] == "without"), None)
    e8_adv = next((r for r in e8_rows if str(r["arm"]).startswith("BO") and r["profile"] == "advanced" and r["metric"] == "M3i_appropriate" and r["guards"] == "without"), None)
    attribution.append({"cause": "state representation", "experiment": "E8 (ALG-001 Cycle 2, cited)", "contrast": "BO (oracle profile) - B0, unguarded, 26,400 sessions; Bt/BF/BH in e8 file",
                         "delta_all_appropriate": e8_all["mean_diff"] if e8_all else None, "ci_all": f"[{e8_all['ci_low']}, {e8_all['ci_high']}]" if e8_all else "see e8_state_representation.csv",
                         "delta_advanced_appropriate": e8_adv["mean_diff"] if e8_adv else None, "ci_advanced": f"[{e8_adv['ci_low']}, {e8_adv['ci_high']}]" if e8_adv else "see e8_state_representation.csv",
                         "classification": "see e8_state_representation.csv (cited verdicts)" if e8_rows else "pending ALG-001 Cycle 2"})
    attribution.append({"cause": "Q-Learning updates", "experiment": "ALG-002 Cycle 1 (cited; under review)", "contrast": "update rule correctness",
                        "classification": "no IMPLEMENTATION BUG found by ALG-002 (cited); not assessed here"})
    for cause, arm in (("Dyna-Q planning", "Q0"), ("pre-training vs run-time (guards)", "G-train")):
        a = contrasts.get((arm, "both", "all", "appropriate"))
        b = contrasts.get((arm, "both", "advanced", "appropriate"))
        c = contrasts.get((arm, "both", "all", "completion"))
        attribution.append({"cause": cause, "experiment": "E5" if arm == "Q0" else "E5/E7",
                            "contrast": f"{arm} - B0, deployed seeds, {final} sessions, guarded evaluation (paired over training seeds)",
                            "delta_all_appropriate": a[0] if a else None, "ci_all": f"[{a[1]:.4f}, {a[2]:.4f}]" if a else "",
                            "delta_advanced_appropriate": b[0] if b else None, "ci_advanced": f"[{b[1]:.4f}, {b[2]:.4f}]" if b else "",
                            "delta_completion": c[0] if c else None, "ci_completion": f"[{c[1]:.4f}, {c[2]:.4f}]" if c else "",
                            "classification": "; ".join(f"{k} {classify_delta(v[1], v[2])}" for k, v in (("all", a), ("advanced", b)) if v) or "pending"})
    attribution.append({"cause": "reward design", "experiment": "E3 (+ ALG-002 E-R12a cited)", "contrast": "one-step expected training reward per action at advanced's visited states",
                        "classification": f"mechanism evidence, no ablation (reward redesign is Phase 4): HR-a {hypotheses[4]['verdict']}, HR-b {hypotheses[5]['verdict']}, HR-c {hypotheses[6]['verdict']}"})
    if deltas:
        best = max(deltas, key=lambda f: abs(deltas[f]))
        point, low, high = cluster_ci([e4[("prior", best)][s] for s in seeds_sorted], "appropriate", "advanced", f"attr|E4|{best}", settings.resamples,
                                      b=[e4[("prior", "none")][s] for s in seeds_sorted], profiles=("advanced",))
        attribution.append({"cause": "simulator assumptions", "experiment": "E4 (counterfactual patients)", "contrast": f"largest single swap: {best} -> intermediate's value (committed prior)",
                            "delta_advanced_appropriate": point, "ci_advanced": f"[{low:.4f}, {high:.4f}]", "classification": classify_delta(low, high)})
    a, b, c = e2c("all", "appropriate"), e2c("advanced", "appropriate"), e2c("all", "completion")
    attribution.append({"cause": "safety constraints", "experiment": "E2 (+ M2 identity)", "contrast": "committed prior: no guards - both guards at evaluation",
                        "delta_all_appropriate": a[0], "ci_all": f"[{a[1]:.4f}, {a[2]:.4f}]", "delta_advanced_appropriate": b[0], "ci_advanced": f"[{b[1]:.4f}, {b[2]:.4f}]",
                        "delta_completion": c[0], "ci_completion": f"[{c[1]:.4f}, {c[2]:.4f}]",
                        "classification": f"structural for wrong_direction (M2, HE-2 {hypotheses[1]['verdict']}); appropriate: all {classify_delta(a[1], a[2])}, advanced {classify_delta(b[1], b[2])}"})
    rule_tot = profile_totals([e1["rule_plain"][s] for s in seeds_sorted])
    attribution.append({"cause": "metric definition", "experiment": "E1 (M1, M5 identities; S1 sensitivity)",
                        "contrast": "rule = 1 - infeasible/needed exactly; advanced infeasible share",
                        "delta_rule_appropriate": f"advanced infeasible share {rule_tot['advanced']['infeasible'] / rule_tot['advanced']['needed']:.4f}",
                        "classification": f"structural (HE-1 {hypotheses[0]['verdict']}, HE-3 {hypotheses[2]['verdict']})"})
    attribution.append({"cause": "ensemble averaging", "experiment": "E6", "contrast": "deployed ensemble - mean of its 5 members (descriptive, one evaluation)",
                        "delta_all_appropriate": dep.get("all_appropriate_ensemble_minus_members"), "delta_advanced_appropriate": dep.get("advanced_appropriate_ensemble_minus_members"),
                        "delta_completion": dep.get("all_completion_ensemble_minus_members"),
                        "classification": f"descriptive (no CI: one ensemble); HN-1 {hypotheses[12]['verdict']}, HN-2 {hypotheses[13]['verdict']}"})
    write_csv(out_dir / "attribution.csv", attribution)

    write_csv(out_dir / "summary.csv", summary)
    write_csv(out_dir / "differences.csv", diffs)
    write_csv(out_dir / "runs.csv", runs)
    _plots(out_dir, e1, e5, checkpoints, seeds_sorted)
    return {"hypotheses": {h["id"]: h["verdict"] for h in hypotheses}, "accuracy_none_total": none_total, "advanced_prior_needed": prior_adv["needed"]}


def _merge(results: Sequence[EvalResult]) -> EvalResult:
    merged: dict[tuple[str, int], dict[str, float]] = {}
    for i, res in enumerate(results):
        for (profile, course), counts in res.courses.items():
            merged[(profile, i * 10_000 + course)] = counts
    return EvalResult(merged)


def _e8_rows() -> list[dict[str, object]]:
    """ALG-001 Cycle 2 differences at the largest budget (consumed, not re-run; DR-6)."""
    path = ROOT / "results" / "alg001" / "state_representation" / "differences.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    budget = max(int(r["budget"]) for r in rows)
    keep = {"M3i_appropriate", "M3ii_appropriate_feasible", "M1_completion", "M4_in_band", "M5_difficulty"}
    return [{"source": "results/alg001/state_representation/differences.csv", **r} for r in rows
            if int(r["budget"]) == budget and r["metric"] in keep and r["profile"] in ("all", "advanced")]


def _plots(out_dir: Path, e1: dict[str, dict[int, EvalResult]], e5: dict[str, dict[int, TrainOut]], checkpoints: tuple[int, ...],
           seeds_sorted: list[int]) -> None:
    policies = list(e1)
    groups: list[BarGroup] = []
    for policy in policies:
        metric = original_metric(profile_totals([e1[policy][s] for s in seeds_sorted]))
        groups.append(BarGroup(policy, [metric[p]["appropriate"] for p in (*PROFILE_NAMES, "all")]))
    write_svg(out_dir / "e1_appropriate.svg", bar_chart("Original metric IV (interpreted) per profile, E1 policies [SIM]", "appropriate", [*PROFILE_NAMES, "all"], groups))
    comp = [BarGroup(m, [original_metric(profile_totals([e1[p][s] for s in seeds_sorted]))["all"][m] for p in policies]) for m in ("completion", "difficulty")]
    write_svg(out_dir / "e1_completion_vs_difficulty.svg", bar_chart("Completion and mean difficulty D per policy (all profiles) [SIM]", "value", policies, comp))
    series: list[Series] = []
    for arm in e5:
        for scope in ("all", "advanced"):
            points: list[tuple[float, float]] = []
            for c in checkpoints:
                mean = _mean_defined(seed_value(e5[arm][s].evaluations[(c, "both")], "appropriate", scope) for s in e5[arm])
                if mean is not None:
                    points.append((float(c), mean))
            series.append(Series(f"{arm} {scope}", points, dashed=scope == "advanced"))
    write_svg(out_dir / "e5_budget.svg", line_chart("Original metric IV vs training sessions (guarded evaluation, mean over seeds) [SIM]", "training sessions", "appropriate", series))


# ----------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Options; `--help` prints this text and writes nothing."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="output folder (default results/alg003e/root_causes)")
    parser.add_argument("--quick", action="store_true", help="miniature run for tests (results are not meaningful)")
    parser.add_argument("--workers", type=int, default=2, help="worker processes (default 2; 1 = in process)")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the pipeline."""
    use_utf8_output()
    args = parse_args(argv)
    print(BANNER, flush=True)
    status = main_pipeline(args.out_dir, quick=args.quick, workers=args.workers)
    print(json.dumps(status, indent=1, default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
