"""DEV-008 experiment driver: fixed difficulty, rule baseline, Q-Learning and Dyna-Q on synthetic patients.

SYNTHETIC, SIMULATION-ONLY, NON-CLINICAL. High reward is not evidence of rehabilitation benefit.

Run from the repository root (full default experiment, about 4-5 minutes, measured 252.9 s; see docs/EXPERIMENTS.md):

    .venv\\Scripts\\python.exe -m experiments.run_experiments --seed 2026 --out-dir results/dev008

Quick smoke mode (seconds, used by the tests):

    .venv\\Scripts\\python.exe -m experiments.run_experiments --quick --out-dir <dir>

The protocol, methods, metrics and hypotheses are PRE-REGISTERED in workflow/tasks/DEV-008/PLAN.md
and reproduced in docs/EXPERIMENTS.md. The presets below are the pre-registered grid sizes.

What one run does (per method, profile, reward condition, replicate):

1. A learner is trained in chunks of `checkpoint_interval` sessions (`run_training`, one patient
   object, the same streams for every method of a replicate). After each chunk its GREEDY policy is
   frozen and evaluated on `checkpoint_sessions` fresh patient sessions; at the end it is evaluated
   on `final_sessions` sessions. Baselines are not trained; they are only evaluated.
2. Evaluation never learns, never explores and never changes the agent (`backend.training.evaluation`).
3. Rows go to CSV files (schema: `experiments/analysis.py`, `docs/EXPERIMENTS.md`), plus `summary.md`,
   `hypotheses.csv`, `config.json` and SVG charts (standard library only).
"""

import argparse
import json
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import STRATEGY_NAMES, RewardConfig, make_strategy
from backend.rl.dyna_q import ModelKind
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training import (
    FixedPolicy,
    GreedyAgentPolicy,
    MaskMode,
    RuleBasedPolicy,
    TrainingConfig,
    TrainingStreams,
    evaluate_policy,
    greedy_path,
    make_streams,
    mask_table,
    run_training,
    seed_sequence,
    simulation_example_rule_config,
    training_seed,
)
from backend.training.evaluation import FAMILY_BOOTSTRAP, FAMILY_CHECKPOINT, FAMILY_EVAL, EvaluationPolicy
from experiments import svg_plot
from experiments.console import use_utf8_output
from experiments.analysis import (
    BASELINE_METHODS,
    CHECKPOINT_COLUMNS,
    DISCOUNT,
    EVAL_RUNS_COLUMNS,
    HYPOTHESES_COLUMNS,
    METHOD_ORDER,
    REWARD_NAMES,
    RUN_METRIC_COLUMNS,
    SUMMARY_COLUMNS,
    SUMMARY_METRICS,
    SYNTHETIC_LABEL,
    TIMING_COLUMNS,
    TRAINING_BLOCK_COLUMNS,
    RunMetrics,
    aggregate,
    bootstrap_ci,
    episodes_to_level,
    hypothesis_rows,
    session_metrics,
    summary_rows,
    write_csv,
)
from experiments.train_agent import (
    INITIAL_LEVELS,
    build_dyna_q,
    build_gate,
    build_q_learning,
    build_reward,
)

DEFAULT_SEED = 2026
SETS_PER_SESSION = 5  # N [SIM]
EASIEST_LEVELS = (0, 2, 0)  # 30 deg, 15 deg, 3 repetitions: the easiest state (reference)
HARDEST_LEVELS = (4, 0, 3)  # 150 deg, 5 deg, 10 repetitions: the hardest state (reference)
CURVE_BASELINES = ("fixed_start", "rule_based")  # baselines that also get checkpoint curves
DEFAULT_OUT_DIR = "results/dev008"

_CAVEATS_FIXED: tuple[str, ...] = (
    "SYNTHETIC, simulation-only, non-clinical; conclusions hold for this simulator only (Spec 4.8 II).",
    "High reward is not evidence of rehabilitation benefit; the default reward favours easy settings on "
    "this simulator (RESEARCH_NOTES 8.4); the difficulty index D is reported next to every reward number.",
    "The challenge term encodes an unapproved target accuracy band; the rule baseline uses the same band.",
    "Pairing is exact only for the first set of each evaluation session; it is not pathwise afterwards.",
    "Q values are not compared across methods (Dyna-Q fixed point about 39 versus real about 13.3, "
    "RESEARCH_NOTES 10.3-10.4).",
    "Epsilon stays near 0.9 during training; training-phase metrics show exploratory behaviour.",
    "Model A greedy policies are open-loop within a session; the set index is missing "
    "(non-Markov termination, MDP_DESIGN 6 R-1).",
    "gradually_improving is evaluated at its session index; its capacity grows without bound.",
)


DEFAULT_REWARD_STRATEGY = "default"


def strategy_caveat(name: str) -> str:
    """Caveat line for a non-default reward strategy (DEV-009): exploratory, not pre-registered."""
    return (
        f"Reward strategy {name} is EXPERIMENTAL and non-default: this run is exploratory and NOT the "
        "pre-registered analysis; its coefficients are simulation placeholders (TBD - requires validation)."
    )


def caveats(replicates: int) -> tuple[str, ...]:
    """The nine mandatory caveats; the last one states the replicate count of this run."""
    return _CAVEATS_FIXED + (
        f"{replicates} replicates; percentile bootstrap CIs are approximate; "
        "no multiple-comparison correction.",
    )


@dataclass(frozen=True)
class ExperimentConfig:
    """Grid sizes and options of one experiment. Presets: `default_preset()`, `quick_preset()`."""

    preset: str
    profiles: tuple[str, ...]
    replicates: int  # K_rep: training seeds per cell
    episodes: int  # E: training sessions per run
    checkpoint_interval: int  # c_int
    checkpoint_sessions: int  # K_c
    final_sessions: int  # K_e
    bootstrap_resamples: int  # B
    master_seed: int = DEFAULT_SEED
    include_all_model: bool = False
    safety: str = "none"  # "none" (level bounds only) or "level-range" (sensitivity option)
    svg: bool = True
    # EXPERIMENTAL non-default training reward (DEV-009, D-064); scoring conditions are untouched.
    reward_strategy: str = "default"

    def __post_init__(self) -> None:
        if self.reward_strategy not in STRATEGY_NAMES:
            raise ValueError(f"reward_strategy must be one of {STRATEGY_NAMES}, got {self.reward_strategy!r}")
        unknown = [name for name in self.profiles if name not in PROFILE_NAMES]
        if unknown or not self.profiles:
            raise ValueError(f"profiles must be a non-empty subset of {PROFILE_NAMES}, got {self.profiles}")
        for name in ("replicates", "episodes", "checkpoint_interval", "checkpoint_sessions", "final_sessions", "bootstrap_resamples"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{name} must be an int >= 1, got {value!r}")
        if self.episodes % self.checkpoint_interval != 0:
            raise ValueError("episodes must be a multiple of checkpoint_interval")
        if self.safety not in ("none", "level-range"):
            raise ValueError(f"safety must be 'none' or 'level-range', got {self.safety!r}")

    @property
    def checkpoints(self) -> tuple[int, ...]:
        """Checkpoint episode counts 0, c_int, 2 c_int, ..., E."""
        return tuple(range(0, self.episodes + 1, self.checkpoint_interval))


def default_preset() -> ExperimentConfig:
    """The pre-registered grid: 6 profiles, 10 replicates, 300 episodes, checkpoints every 25."""
    return ExperimentConfig("default", PROFILE_NAMES, 10, 300, 25, 20, 100, 2000)


def quick_preset() -> ExperimentConfig:
    """Smoke-test grid: 2 profiles, 2 replicates, 20 episodes."""
    return ExperimentConfig("quick", ("intermediate", "limited"), 2, 20, 10, 3, 5, 200)


@dataclass(frozen=True)
class MethodSpec:
    """One compared method. `kind` is fixed, rule, q_learning or dyna_q."""

    name: str
    kind: str
    initial_levels: tuple[int, int, int] = INITIAL_LEVELS
    planning_steps: int | None = None
    model_kind: ModelKind | None = None

    @property
    def is_learner(self) -> bool:
        return self.kind in ("q_learning", "dyna_q")

    @property
    def method_kind(self) -> str:
        return "rl" if self.is_learner else self.kind


ALL_METHODS: dict[str, MethodSpec] = {
    "fixed_start": MethodSpec("fixed_start", "fixed"),
    "fixed_easiest": MethodSpec("fixed_easiest", "fixed", EASIEST_LEVELS),
    "fixed_hardest": MethodSpec("fixed_hardest", "fixed", HARDEST_LEVELS),
    "rule_based": MethodSpec("rule_based", "rule"),
    "q_learning": MethodSpec("q_learning", "q_learning"),
    "dyna_q_n0": MethodSpec("dyna_q_n0", "dyna_q", planning_steps=0, model_kind=ModelKind.LAST_OBSERVATION),
    "dyna_q_n5": MethodSpec("dyna_q_n5", "dyna_q", planning_steps=5, model_kind=ModelKind.LAST_OBSERVATION),
    "dyna_q_n20": MethodSpec("dyna_q_n20", "dyna_q", planning_steps=20, model_kind=ModelKind.LAST_OBSERVATION),
    "dyna_q_n100": MethodSpec("dyna_q_n100", "dyna_q", planning_steps=100, model_kind=ModelKind.LAST_OBSERVATION),
    "dyna_q_all_n100": MethodSpec("dyna_q_all_n100", "dyna_q", planning_steps=100, model_kind=ModelKind.ALL_OUTCOMES),
}
assert tuple(ALL_METHODS) == METHOD_ORDER


def methods_of(config: ExperimentConfig) -> list[MethodSpec]:
    """The methods of an experiment in the documented order (the ALL_OUTCOMES model is opt-in)."""
    return [spec for spec in ALL_METHODS.values() if spec.name != "dyna_q_all_n100" or config.include_all_model]


# ----------------------------------------------------------------------------------------
# One run
# ----------------------------------------------------------------------------------------


@dataclass
class CheckpointResult:
    """Evaluation at one checkpoint (and, for learners, the policy at that moment)."""

    episode: int
    metrics: RunMetrics
    policy_change: float | None = None
    path: str | None = None
    path_changed: bool | None = None
    real_steps_cum: int | None = None
    planning_updates_cum: int | None = None
    epsilon: float | None = None


@dataclass
class RunResult:
    """Everything one (method, profile, reward, replicate) run produces."""

    final: RunMetrics  # evaluation after training (or of the baseline)
    checkpoints: list[CheckpointResult] = field(default_factory=list)
    blocks: list[dict[str, object]] = field(default_factory=list)
    counters: dict[str, object] = field(default_factory=dict)
    final_path: str | None = None
    train_seconds: float = 0.0
    checkpoint_seconds: float = 0.0
    eval_seconds: float = 0.0


@dataclass(frozen=True)
class Setup:
    """Objects shared by all runs of an experiment (built once)."""

    config: ExperimentConfig
    space: StateSpace
    gate: SafetyGate
    rewards: dict[str, RewardConfig]
    policy_masks: np.ndarray  # selection masks of all states at completed_sets = 1 (policy-change metric)

    def training_config(self, spec: MethodSpec, reward: str) -> TrainingConfig:
        """Runner configuration of one method (its start state) and reward condition."""
        reward_config = self.rewards[reward]
        # None for the default reward (the legacy path); gamma of potential shaping = the learner's DISCOUNT.
        strategy = make_strategy(
            self.config.reward_strategy,
            reward_config,
            discount=DISCOUNT if self.config.reward_strategy == "potential_shaping" else None,
        )
        return TrainingConfig(
            difficulty=self.space.config,
            reward=reward_config,
            initial_state=DifficultyState(*spec.initial_levels),
            sets_per_session=SETS_PER_SESSION,
            episodes=self.config.checkpoint_interval,
            reward_strategy=strategy,
        )


def make_setup(config: ExperimentConfig) -> Setup:
    """Build the difficulty space, the safety gate, the two reward configurations and the mask table."""
    difficulty = simulation_example_config()
    space = StateSpace(difficulty)
    gate = build_gate(config.safety, difficulty)
    return Setup(
        config=config,
        space=space,
        gate=gate,
        rewards={name: build_reward(name) for name in REWARD_NAMES},
        policy_masks=mask_table(space, gate, SafetyContext(completed_sets=1), MaskMode.PERMITTED),
    )


def evaluate(
    setup: Setup,
    policy: EvaluationPolicy,
    train_config: TrainingConfig,
    profile_name: str,
    replicate: int,
    *,
    family: int,
    sessions: int,
    session_index: int,
) -> RunMetrics:
    """Frozen evaluation of a policy on fresh patient sessions, aggregated to run metrics."""
    logs = evaluate_policy(
        policy,
        get_profile(profile_name),
        setup.gate,
        train_config,
        master_seed=setup.config.master_seed,
        family=family,
        profile_index=PROFILE_NAMES.index(profile_name),
        replicate=replicate,
        sessions=sessions,
        session_index=session_index,
    )
    return aggregate([session_metrics(log, train_config, setup.rewards, DISCOUNT) for log in logs])


def path_text(path: Sequence[DifficultyState]) -> str:
    """Greedy path as text, e.g. `2.1.1>2.1.2>2.1.2>2.1.2>2.1.2`."""
    return ">".join(".".join(str(level) for level in state.as_tuple()) for state in path)


def build_agent(spec: MethodSpec, setup: Setup, streams: TrainingStreams) -> QLearningAgent:
    """Q-Learning or Dyna-Q agent that draws from the exploration and planning streams of one seed."""
    n_states = setup.space.size
    if spec.kind == "q_learning":
        return build_q_learning(n_states, NUMBER_OF_ACTIONS, streams)
    if spec.planning_steps is None or spec.model_kind is None:
        # Unreachable for ALL_METHODS; same exception class as the DynaQConfig rejection of None.
        raise TypeError(f"method {spec.name!r} needs planning_steps and model_kind")
    return build_dyna_q(
        n_states, NUMBER_OF_ACTIONS, streams, planning_steps=spec.planning_steps, model_kind=spec.model_kind
    )


def run_learner(setup: Setup, spec: MethodSpec, profile_name: str, reward: str, replicate: int) -> RunResult:
    """Train in chunks, evaluating the frozen greedy policy at every checkpoint, then the final evaluation."""
    config = setup.config
    # Every method and both reward conditions of a replicate start from the same streams.
    streams = make_streams(training_seed(config.master_seed, PROFILE_NAMES.index(profile_name), replicate))
    agent = build_agent(spec, setup, streams)
    patient = SyntheticPatient(get_profile(profile_name), streams.patient)  # one patient for all training sessions
    train_config = setup.training_config(spec, reward)
    policy = GreedyAgentPolicy(agent, setup.space)
    checkpoints: list[CheckpointResult] = []
    blocks: list[dict[str, object]] = []
    seconds = {"train": 0.0, "checkpoint": 0.0, "eval": 0.0}
    real_sets_played = 0
    previous_policy: np.ndarray | None = None
    previous_path: str | None = None

    def checkpoint(episode: int) -> None:
        nonlocal previous_policy, previous_path
        started = time.perf_counter()
        metrics = evaluate(
            setup, policy, train_config, profile_name, replicate,
            family=FAMILY_CHECKPOINT, sessions=config.checkpoint_sessions, session_index=episode,
        )  # fmt: skip
        greedy = agent.greedy_policy(setup.policy_masks)
        path = path_text(greedy_path(agent, train_config, setup.gate, setup.space))
        checkpoints.append(
            CheckpointResult(
                episode=episode,
                metrics=metrics,
                policy_change=None if previous_policy is None else float(np.mean(greedy != previous_policy)),
                path=path,
                path_changed=None if previous_path is None else path != previous_path,
                real_steps_cum=agent.real_steps,
                planning_updates_cum=agent.planning_updates,
                epsilon=agent.epsilon,
            )
        )
        previous_policy, previous_path = greedy, path
        seconds["checkpoint"] += time.perf_counter() - started

    checkpoint(0)  # the untrained policy
    for block in range(1, config.episodes // config.checkpoint_interval + 1):
        started = time.perf_counter()
        log = run_training(agent, patient, setup.gate, train_config)
        seconds["train"] += time.perf_counter() - started
        real_sets_played += sum(1 + len(episode.steps) for episode in log.episodes)
        sessions = [session_metrics(episode, train_config, setup.rewards, DISCOUNT) for episode in log.episodes]
        stats = aggregate(sessions)
        blocks.append(
            {
                "block": block,
                "block_start": (block - 1) * config.checkpoint_interval,
                "block_end": block * config.checkpoint_interval,
                "mean_training_reward": math.fsum(e.total_reward for e in log.episodes) / len(log.episodes),
                "completion_rate": stats.completion_rate,
                "quit_rate": stats.quit_rate,
                "first_set_quit_rate": stats.first_set_quit_rate,
                "mean_difficulty_index": stats.mean_difficulty_index,
                "adjustments_per_session": stats.adjustments_per_session,
                "overrides": stats.overrides_total,
                "epsilon_end": agent.epsilon,
                "real_steps": log.real_steps,
                "planning_updates": log.planning_updates,
            }
        )
        checkpoint(block * config.checkpoint_interval)

    started = time.perf_counter()
    final = evaluate(
        setup, policy, train_config, profile_name, replicate,
        family=FAMILY_EVAL, sessions=config.final_sessions, session_index=config.episodes,
    )  # fmt: skip
    seconds["eval"] = time.perf_counter() - started
    return RunResult(
        final=final,
        checkpoints=checkpoints,
        blocks=blocks,
        counters={
            "real_steps": agent.real_steps,
            "real_sets_played": real_sets_played,
            "planning_updates": agent.planning_updates,
            "pairs_updated": int((agent.update_counts > 0).sum()),
            "final_epsilon": agent.epsilon,
        },
        final_path=checkpoints[-1].path,
        train_seconds=seconds["train"],
        checkpoint_seconds=seconds["checkpoint"],
        eval_seconds=seconds["eval"],
    )


def run_baseline(setup: Setup, spec: MethodSpec, profile_name: str, replicate: int) -> RunResult:
    """Evaluate a baseline (no training). Reward-independent: computed once for both reward conditions."""
    config = setup.config
    train_config = setup.training_config(spec, "default")
    policy: EvaluationPolicy = RuleBasedPolicy(simulation_example_rule_config()) if spec.kind == "rule" else FixedPolicy()
    checkpoints: list[CheckpointResult] = []
    started = time.perf_counter()
    if spec.name in CURVE_BASELINES:
        for episode in config.checkpoints:
            metrics = evaluate(
                setup, policy, train_config, profile_name, replicate,
                family=FAMILY_CHECKPOINT, sessions=config.checkpoint_sessions, session_index=episode,
            )  # fmt: skip
            checkpoints.append(CheckpointResult(episode=episode, metrics=metrics))
    checkpoint_seconds = time.perf_counter() - started
    started = time.perf_counter()
    final = evaluate(
        setup, policy, train_config, profile_name, replicate,
        family=FAMILY_EVAL, sessions=config.final_sessions, session_index=config.episodes,
    )  # fmt: skip
    return RunResult(
        final=final,
        checkpoints=checkpoints,
        checkpoint_seconds=checkpoint_seconds,
        eval_seconds=time.perf_counter() - started,
    )


# ----------------------------------------------------------------------------------------
# Rows and tables
# ----------------------------------------------------------------------------------------

RunKey = tuple[str, str, str, int]  # (method, profile, reward, replicate)


def training_reward_curve(result: RunResult, reward: str) -> dict[int, float]:
    """Checkpoint curve M_c: mean discounted return under the training reward (checkpoint 0 excluded)."""
    return {
        point.episode: getattr(point.metrics, f"disc_return_{reward}_mean")
        for point in result.checkpoints
        if point.episode > 0
    }


def build_eval_rows(config: ExperimentConfig, results: dict[RunKey, RunResult], methods: Sequence[MethodSpec]) -> list[dict[str, object]]:
    """eval_runs.csv rows (sorted by method order, profile order, reward order, replicate)."""
    # Level L(p, w) for episodes-to-level: mean over replicates of Q-Learning's final curve value M_E.
    level: dict[tuple[str, str], float] = {}
    for profile in config.profiles:
        for reward in REWARD_NAMES:
            finals = [training_reward_curve(results[("q_learning", profile, reward, i)], reward)[config.episodes] for i in range(config.replicates)]
            level[(profile, reward)] = math.fsum(finals) / len(finals)

    rows = []
    for spec in methods:
        for profile in config.profiles:
            for reward in REWARD_NAMES:
                for replicate in range(config.replicates):
                    result = results[(spec.name, profile, reward, replicate)]
                    row: dict[str, object] = {
                        "method": spec.name,
                        "method_kind": spec.method_kind,
                        "planning_steps": spec.planning_steps,
                        "model_kind": spec.model_kind.value if spec.model_kind else None,
                        "profile": profile,
                        "reward_condition": reward,
                        "replicate": replicate,
                        "training_seed": training_seed(config.master_seed, PROFILE_NAMES.index(profile), replicate),
                        "episodes_trained": config.episodes if spec.is_learner else 0,
                        "eval_session_index": config.episodes,
                        "sessions": config.final_sessions,
                    }
                    row.update({name: getattr(result.final, name) for name in RUN_METRIC_COLUMNS})
                    if len(result.checkpoints) > 1:  # learners and the two curve baselines
                        curve = training_reward_curve(result, reward)
                        row["auc_disc_return"] = math.fsum(curve.values()) / len(curve)
                    if spec.is_learner:
                        changes: list[float] = []
                        for checkpoint in result.checkpoints:
                            if checkpoint.episode > config.episodes / 2:
                                if checkpoint.policy_change is None:
                                    # Only checkpoint 0 has no previous policy; it is excluded by the filter.
                                    raise TypeError("a checkpoint after the first half must have a policy_change")
                                changes.append(checkpoint.policy_change)
                        row["stability_policy_change"] = math.fsum(changes) / len(changes) if changes else None
                        reached = episodes_to_level(training_reward_curve(result, reward), level[(profile, reward)])
                        row["episodes_to_level"] = reached
                        row["level_censored"] = reached is None
                        row["greedy_path"] = result.final_path
                        row.update(result.counters)
                    rows.append(row)
    return rows


def build_checkpoint_rows(config: ExperimentConfig, results: dict[RunKey, RunResult], methods: Sequence[MethodSpec]) -> list[dict[str, object]]:
    """checkpoints.csv rows."""
    rows = []
    for spec in methods:
        if not (spec.is_learner or spec.name in CURVE_BASELINES):
            continue
        for profile in config.profiles:
            for reward in REWARD_NAMES:
                for replicate in range(config.replicates):
                    for point in results[(spec.name, profile, reward, replicate)].checkpoints:
                        rows.append(
                            {
                                "method": spec.name, "profile": profile, "reward_condition": reward,
                                "replicate": replicate, "checkpoint_episode": point.episode,
                                "patient_session_index": point.episode, "sessions": config.checkpoint_sessions,
                                "completion_rate": point.metrics.completion_rate,
                                "quit_rate": point.metrics.quit_rate,
                                "accuracy": point.metrics.accuracy,
                                "quality": point.metrics.quality,
                                "mean_difficulty_index": point.metrics.mean_difficulty_index,
                                "return_default_mean": point.metrics.return_default_mean,
                                "return_challenge_mean": point.metrics.return_challenge_mean,
                                "disc_return_default_mean": point.metrics.disc_return_default_mean,
                                "disc_return_challenge_mean": point.metrics.disc_return_challenge_mean,
                                "policy_change_fraction": point.policy_change,
                                "greedy_path": point.path, "greedy_path_changed": point.path_changed,
                                "real_steps_cum": point.real_steps_cum,
                                "planning_updates_cum": point.planning_updates_cum, "epsilon": point.epsilon,
                            }
                        )  # fmt: skip
    return rows


def build_block_rows(config: ExperimentConfig, results: dict[RunKey, RunResult], methods: Sequence[MethodSpec]) -> list[dict[str, object]]:
    """training_blocks.csv rows."""
    rows = []
    for spec in (m for m in methods if m.is_learner):
        for profile in config.profiles:
            for reward in REWARD_NAMES:
                for replicate in range(config.replicates):
                    for block in results[(spec.name, profile, reward, replicate)].blocks:
                        rows.append(
                            {"method": spec.name, "profile": profile, "reward_condition": reward, "replicate": replicate, **block}
                        )
    return rows


_NUMERIC_CELL_TYPES = (int, float, np.integer, np.floating, np.bool_)


def _as_float(value: object) -> float:
    """Result-row cell as a float: exactly `float(value)` for the numeric types a row can hold.

    The rows are `dict[str, object]`. Raises TypeError for anything that is not a number
    (None, str, tuple, ...), instead of a type-checker suppression at every call site.
    """
    if not isinstance(value, _NUMERIC_CELL_TYPES):
        raise TypeError(f"expected a numeric result cell, got {value!r}")
    return float(value)


def _as_int(value: object) -> int:
    """Result-row cell as an int: exactly `int(value)` for the numeric types a row can hold."""
    if not isinstance(value, _NUMERIC_CELL_TYPES):
        raise TypeError(f"expected a numeric result cell, got {value!r}")
    return int(value)


def replicate_values(rows: Sequence[dict[str, object]]) -> dict[tuple[str, str, str, str], list[float | None]]:
    """Per-replicate values of every summary metric, keyed (method, profile, reward, metric)."""
    values: dict[tuple[str, str, str, str], list[float | None]] = {}
    for row in rows:
        for metric in SUMMARY_METRICS:
            cell = row.get(metric)
            if cell is None:
                value = None
            elif isinstance(cell, bool):
                value = float(cell)
            elif isinstance(cell, (int, float)):
                value = cell
            else:
                raise TypeError(f"summary metric {metric!r} must be numeric or None, got {cell!r}")
            values.setdefault((str(row["method"]), str(row["profile"]), str(row["reward_condition"]), metric), []).append(value)
    return values


# ----------------------------------------------------------------------------------------
# Sanity checks (not hypotheses)
# ----------------------------------------------------------------------------------------


def sanity_checks(
    eval_rows: Sequence[dict[str, object]],
    checkpoint_rows: Sequence[dict[str, object]],
    block_rows: Sequence[dict[str, object]],
) -> list[tuple[str, bool, str]]:
    """Invariants of the protocol (PLAN section 4.8): (name, passed, detail)."""
    checks: list[tuple[str, bool, str]] = []
    by_key = {(r["method"], r["profile"], r["reward_condition"], r["replicate"]): r for r in eval_rows}

    def same_rows(method_a: str, method_b: str, rows: Sequence[dict[str, object]], skip: set[str], key_names: tuple[str, ...]) -> tuple[bool, int]:
        index = {tuple(r[k] for k in key_names): r for r in rows if r["method"] == method_b}
        compared = 0
        for row in rows:
            if row["method"] != method_a:
                continue
            other = index[tuple(row[k] for k in key_names)]
            for name in row:
                if name not in skip and row[name] != other[name]:
                    return False, compared
            compared += 1
        return True, compared

    if any(r["method"] == "dyna_q_n0" for r in eval_rows):
        identity = {"method", "method_kind", "planning_steps", "model_kind"}
        for label, rows, keys in (
            ("eval_runs", eval_rows, ("profile", "reward_condition", "replicate")),
            ("checkpoints", checkpoint_rows, ("profile", "reward_condition", "replicate", "checkpoint_episode")),
            ("training_blocks", block_rows, ("profile", "reward_condition", "replicate", "block")),
        ):
            ok, count = same_rows("q_learning", "dyna_q_n0", rows, identity, keys)
            checks.append((f"dyna_q_n0 equals q_learning in every column of {label}.csv", ok, f"{count} rows compared"))

    # Checkpoint 0 of every learner equals fixed_start at checkpoint 0 (the untrained greedy policy is KEEP).
    start = {
        (r["profile"], r["reward_condition"], r["replicate"]): r
        for r in checkpoint_rows
        if r["method"] == "fixed_start" and r["checkpoint_episode"] == 0
    }
    metric_names = ("completion_rate", "quit_rate", "accuracy", "quality", "mean_difficulty_index", "return_default_mean",
                    "return_challenge_mean", "disc_return_default_mean", "disc_return_challenge_mean")  # fmt: skip
    ok, count = True, 0
    for r in checkpoint_rows:
        if r["checkpoint_episode"] == 0 and r["method"] not in CURVE_BASELINES:
            reference = start[(r["profile"], r["reward_condition"], r["replicate"])]
            ok = ok and all(r[name] == reference[name] for name in metric_names)
            count += 1
    checks.append(("checkpoint 0 of every learner equals fixed_start at checkpoint 0", ok, f"{count} learner rows compared"))

    overrides = sum(_as_int(r["overrides_total"]) for r in eval_rows)
    checks.append(("overrides are 0 in every final evaluation (MaskMode.PERMITTED)", overrides == 0, f"total {overrides}"))
    block_overrides = sum(_as_int(r["overrides"]) for r in block_rows)
    checks.append(("overrides are 0 in every training block", block_overrides == 0, f"total {block_overrides}"))

    dyna = [r for r in eval_rows if str(r["method"]).startswith("dyna_q")]
    ok = all(r["planning_updates"] == _as_int(r["planning_steps"]) * _as_int(r["real_steps"]) for r in dyna)
    checks.append(("planning_updates = n * real_steps for every Dyna-Q run", ok, f"{len(dyna)} runs"))
    learners = [r for r in eval_rows if r["method_kind"] == "rl"]
    block_steps: dict[tuple[object, ...], int] = {}
    for r in block_rows:
        key = (r["method"], r["profile"], r["reward_condition"], r["replicate"])
        block_steps[key] = block_steps.get(key, 0) + _as_int(r["real_steps"])
    ok = all(block_steps[(r["method"], r["profile"], r["reward_condition"], r["replicate"])] == r["real_steps"] for r in learners)
    checks.append(("real_steps equals the sum of the training-block real steps", ok, f"{len(learners)} runs"))

    same_start = ("fixed_start", "rule_based", "q_learning", "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100", "dyna_q_all_n100")
    ok, count = True, 0
    for (method, profile, reward, replicate), row in by_key.items():
        if method in same_start:
            ok = ok and row["first_set_quit_rate"] == by_key[("fixed_start", profile, reward, replicate)]["first_set_quit_rate"]
            count += 1
    checks.append(("first_set_quit_rate is equal for all methods starting at (2,1,1)", ok, f"{count} runs compared"))

    fixed = [r for r in eval_rows if r["method"] == "fixed_start" and r["mean_difficulty_index"] is not None]
    ok = all(abs(_as_float(r["mean_difficulty_index"]) - 4 / 9) < 1e-12 for r in fixed)
    checks.append(("fixed_start has D = 4/9 on every adapted set", ok, f"{len(fixed)} runs"))
    return checks


# ----------------------------------------------------------------------------------------
# summary.md
# ----------------------------------------------------------------------------------------


def _stat_text(row: dict[str, object] | None) -> str:
    """`mean ± std [low, high]` of a summary row ("n/a" if undefined)."""
    if row is None or row["n"] == 0:
        return "n/a"
    std = "n/a" if _is_nan(row["std"]) else f"{row['std']:.3f}"
    return f"{row['mean']:.3f} ± {std} [{row['ci_low']:.3f}, {row['ci_high']:.3f}]"


def _is_nan(value: object) -> bool:
    return isinstance(value, float) and math.isnan(value)


def _pooled_mean(rows: Sequence[dict[str, object]], method: str, reward: str, metric: str) -> str:
    """Mean over all (profile, replicate) runs of a metric ("n/a" if undefined everywhere)."""
    cells = [r[metric] for r in rows if r["method"] == method and r["reward_condition"] == reward and r[metric] is not None]
    return f"{math.fsum(_as_float(c) for c in cells) / len(cells):.3f}" if cells else "n/a"


def write_summary_md(
    path: Path,
    config: ExperimentConfig,
    methods: Sequence[MethodSpec],
    eval_rows: Sequence[dict[str, object]],
    block_rows: Sequence[dict[str, object]],
    summary: Sequence[dict[str, object]],
    hypotheses: Sequence[dict[str, object]],
    checks: Sequence[tuple[str, bool, str]],
) -> None:
    """Human-readable summary: configuration, tables per reward and profile, verdicts, sanity checks, caveats."""
    cell = {(r["method"], r["profile"], r["reward_condition"], r["metric"]): r for r in summary}
    names = [m.name for m in methods]
    out = ["# DEV-008 experiment summary", "", f"**{SYNTHETIC_LABEL}: SYNTHETIC, simulation-only, non-clinical. "
           "High reward is not evidence of rehabilitation benefit.**", ""]
    out += ["## Configuration", "", f"- preset: {config.preset}, master seed {config.master_seed}",
            f"- profiles: {', '.join(config.profiles)}",
            f"- replicates {config.replicates}, training episodes {config.episodes}, checkpoint every "
            f"{config.checkpoint_interval} episodes with {config.checkpoint_sessions} evaluation sessions, "
            f"final evaluation {config.final_sessions} sessions, bootstrap resamples {config.bootstrap_resamples}",
            f"- safety gate: {config.safety}; sets per session {SETS_PER_SESSION}; methods: {', '.join(names)}", ""]

    columns = (("completion", "completion_rate"), ("quit", "quit_rate"), ("accuracy", "accuracy"), ("quality", "quality"),
               ("D", "mean_difficulty_index"))  # fmt: skip
    for reward in REWARD_NAMES:
        disc = f"disc_return_{reward}_mean"
        out += [f"## Reward condition: {reward}", "",
                "### Pooled over profiles and replicates (mean; D = difficulty index, 0 easiest, 1 hardest)", "",
                "| method | completion | quit | accuracy | quality | D | disc. return (training reward) |",
                "|---|---|---|---|---|---|---|"]
        for name in names:
            parts = [_pooled_mean(eval_rows, name, reward, metric) for _, metric in columns]
            out.append(f"| {name} | " + " | ".join(parts) + f" | {_pooled_mean(eval_rows, name, reward, disc)} |")
        out.append("")
        for profile in config.profiles:
            out += [f"### {reward} reward, profile {profile} (final evaluation, mean ± std [95% bootstrap CI])", "",
                    "| method | completion | quit | accuracy | quality | D | disc. return (training reward) |",
                    "|---|---|---|---|---|---|---|"]
            for name in names:
                parts = [_stat_text(cell.get((name, profile, reward, metric))) for _, metric in columns]
                parts.append(_stat_text(cell.get((name, profile, reward, disc))))
                out.append(f"| {name} | " + " | ".join(parts) + " |")
            out.append("")

        out += [f"### Training phase ({reward} reward): quit rate over all blocks (behaviour while exploring, epsilon near 0.9)", "",
                "| method | " + " | ".join(config.profiles) + " |", "|---|" + "---|" * len(config.profiles)]
        for spec in (m for m in methods if m.is_learner):
            parts = []
            for profile in config.profiles:
                rates = [_as_float(r["quit_rate"]) for r in block_rows
                         if r["method"] == spec.name and r["profile"] == profile and r["reward_condition"] == reward]
                parts.append(f"{math.fsum(rates) / len(rates):.3f}")
            out.append(f"| {spec.name} | " + " | ".join(parts) + " |")
        out += ["", f"### Final greedy path agreement ({reward} reward): share of replicates with the modal path", "",
                "| method | " + " | ".join(config.profiles) + " |", "|---|" + "---|" * len(config.profiles)]
        for spec in (m for m in methods if m.is_learner):
            parts = []
            for profile in config.profiles:
                paths = [r["greedy_path"] for r in eval_rows
                         if r["method"] == spec.name and r["profile"] == profile and r["reward_condition"] == reward]
                modal = max(paths.count(p) for p in set(paths))
                parts.append(f"{modal / len(paths):.2f}")
            out.append(f"| {spec.name} | " + " | ".join(parts) + " |")
        out += ["", f"### Episodes to reach Q-Learning's final level ({reward} reward; H1 secondary, descriptive)", "",
                "| method | median (reached runs) | censored (never reached) |", "|---|---|---|"]
        for spec in (m for m in methods if m.is_learner):
            runs = [r for r in eval_rows if r["method"] == spec.name and r["reward_condition"] == reward]
            reached = sorted(_as_float(r["episodes_to_level"]) for r in runs if r["episodes_to_level"] is not None)
            median = f"{float(np.median(reached)):.1f}" if reached else f"> {config.episodes}"
            out.append(f"| {spec.name} | {median} | {len(runs) - len(reached)} of {len(runs)} |")
        out.append("")

    out += ["## Hypothesis verdicts (pre-registered rules; descriptive, no multiple-comparison correction)", ""]
    combined = "completion_rate+mean_difficulty_index"
    for hypothesis, metric, title in (
        ("H1", "auc_disc_return", "H1 sample efficiency: AUC(Dyna-Q n) - AUC(Q-Learning), training reward"),
        ("H2", "mean_difficulty_index", "H2 easy drift: D(method) - D(fixed_start), default reward, final evaluation"),
        ("H2b", "mean_difficulty_index", "H2b: D(challenge-trained) - D(default-trained), same method"),
        ("H3", combined, "H3 RL versus rule_based on completion and D"),
        ("H3-fixed", combined, "H3-fixed RL versus fixed_start on completion and D"),
    ):
        out += [f"### {title}", "", "| reward | method | " + " | ".join(config.profiles) + " | overall |", "|---|---|" + "---|" * (len(config.profiles) + 1)]
        selected = [h for h in hypotheses if h["hypothesis"] == hypothesis and h["metric"] == metric]
        keys = sorted({(h["reward_condition"], h["method"]) for h in selected}, key=lambda k: (REWARD_NAMES.index(k[0]) if k[0] in REWARD_NAMES else 9, METHOD_ORDER.index(str(k[1]))))
        for reward, method in keys:
            verdicts = {h["profile"]: h["verdict"] for h in selected if h["reward_condition"] == reward and h["method"] == method}
            parts = [str(verdicts.get(profile, "")) for profile in config.profiles]
            out.append(f"| {reward} | {method} | " + " | ".join(parts) + f" | {verdicts.get('OVERALL', '(cells only)')} |")
        out.append("")

    out += ["## Sanity checks", "", "| check | result | detail |", "|---|---|---|"]
    out += [f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |" for name, ok, detail in checks]
    out += ["", "## Mandatory caveats", ""]
    out += [f"{i}. {text}" for i, text in enumerate(caveats(config.replicates), start=1)]
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


# ----------------------------------------------------------------------------------------
# Charts
# ----------------------------------------------------------------------------------------


def write_charts(
    out_dir: Path,
    config: ExperimentConfig,
    methods: Sequence[MethodSpec],
    results: dict[RunKey, RunResult],
    summary: Sequence[dict[str, object]],
) -> int:
    """Write the SVG charts; returns how many were written."""
    svg_dir = out_dir / "svg"
    svg_dir.mkdir(parents=True, exist_ok=True)
    names = [m.name for m in methods]
    written = 0

    def curve_chart(kind: str, reward: str, profile: str, metric: Callable[[CheckpointResult], float | None], label: str) -> None:
        series = []
        for spec in methods:
            if not (spec.is_learner or spec.name in CURVE_BASELINES):
                continue
            points, band = [], []
            for position, episode in enumerate(config.checkpoints):
                values = []
                for replicate in range(config.replicates):
                    value = metric(results[(spec.name, profile, reward, replicate)].checkpoints[position])
                    if value is not None:
                        values.append(value)
                if not values:
                    continue
                points.append((float(episode), float(np.mean(values))))
                if spec.is_learner:  # chart-only bootstrap, generator keyed by chart kind and checkpoint position
                    offset = 1000 if kind == "return" else 2000
                    rng = np.random.default_rng(seed_sequence(config.master_seed, FAMILY_BOOTSTRAP, METHOD_ORDER.index(spec.name), 0, PROFILE_NAMES.index(profile), REWARD_NAMES.index(reward), offset + position))
                    low, high = bootstrap_ci(values, rng, config.bootstrap_resamples)
                    band.append((float(episode), low, high))
            series.append(svg_plot.Series(spec.name, points, band, dashed=not spec.is_learner))
        title = f"{label}: {profile}, {reward} reward"
        text = svg_plot.line_chart(title, "training episodes", label, series)
        svg_plot.write_svg(svg_dir / f"curve_{kind}_{reward}_{profile}.svg", text)

    for reward in REWARD_NAMES:
        for profile in config.profiles:
            curve_chart("return", reward, profile, lambda p, r=reward: getattr(p.metrics, f"disc_return_{r}_mean"), "mean discounted return (training reward)")
            curve_chart("difficulty", reward, profile, lambda p: p.metrics.mean_difficulty_index, "mean difficulty index D")
            written += 2

    cell = {(r["method"], r["profile"], r["reward_condition"], r["metric"]): r for r in summary}
    for reward in REWARD_NAMES:
        for file_part, metric, label in (
            ("completion_rate", "completion_rate", "completion rate"),
            ("mean_difficulty_index", "mean_difficulty_index", "mean difficulty index D"),
            ("accuracy", "accuracy", "accuracy"),
            ("disc_return", f"disc_return_{reward}_mean", "discounted return (training reward)"),
        ):
            groups = []
            for name in names:
                values, intervals = [], []
                for profile in config.profiles:
                    row = cell[(name, profile, reward, metric)]
                    defined = row["n"] != 0
                    values.append(_as_float(row["mean"]) if defined else None)
                    intervals.append((_as_float(row["ci_low"]), _as_float(row["ci_high"])) if defined else None)
                groups.append(svg_plot.BarGroup(name, values, intervals))
            text = svg_plot.bar_chart(f"Final evaluation: {label}, {reward} reward", label, list(config.profiles), groups)
            svg_plot.write_svg(svg_dir / f"final_{file_part}_{reward}.svg", text)
            written += 1
    return written


# ----------------------------------------------------------------------------------------
# Experiment
# ----------------------------------------------------------------------------------------


def config_dict(config: ExperimentConfig, methods: Sequence[MethodSpec]) -> dict[str, object]:
    """Every parameter of the experiment (written to config.json)."""
    q = spec_example_config()
    rule = simulation_example_rule_config()
    manifest: dict[str, object] = {
        "label": SYNTHETIC_LABEL,
        "preset": config.preset,
        "master_seed": config.master_seed,
        "profiles": list(config.profiles),
        "profile_index_basis": list(PROFILE_NAMES),
        "replicates": config.replicates,
        "training_episodes": config.episodes,
        "checkpoint_interval": config.checkpoint_interval,
        "checkpoint_sessions": config.checkpoint_sessions,
        "final_sessions": config.final_sessions,
        "bootstrap_resamples": config.bootstrap_resamples,
        "bootstrap_level": 0.95,
        "safety": config.safety,
        "include_all_model": config.include_all_model,
        "svg": config.svg,
        "sets_per_session": SETS_PER_SESSION,
        "initial_levels": list(INITIAL_LEVELS),
        "discount_for_returns": DISCOUNT,
        "reward_conditions": list(REWARD_NAMES),
        "agent": {
            "learning_rate": q.learning_rate, "discount": q.discount, "epsilon_initial": q.epsilon.initial,
            "epsilon_decay_factor": q.epsilon.decay_factor, "initial_q": q.initial_q,
            "epsilon_decay_trigger": "successful_episode", "mask_mode": "permitted",
        },
        "rule_baseline": {
            "accuracy_up": rule.accuracy_up, "accuracy_down": rule.accuracy_down,
            "harder_order": [a.name for a in rule.harder_order], "easier_order": [a.name for a in rule.easier_order],
        },
        "methods": [
            {"name": m.name, "kind": m.kind, "initial_levels": list(m.initial_levels), "planning_steps": m.planning_steps,
             "model_kind": m.model_kind.value if m.model_kind else None}
            for m in methods
        ],
        "key_scheme": {
            "seed_sequence": "SeedSequence(master, spawn_key=(family, *keys))",
            "families": {"TRAIN": 0, "EVAL": 1, "CHECKPOINT": 2, "BOOTSTRAP": 3},
            "training_seed": "generate_state(1)[0] of key (0, profile_index, replicate)",
            "evaluation_session": "(1, profile_index, replicate, session)",
            "checkpoint_session": "(2, profile_index, replicate, session)",
            "bootstrap": "(3, method_idx, comparator_idx + 1 or 0, profile_idx, reward_idx, metric_idx)",
        },
        "caveats": list(caveats(config.replicates)),
    }  # fmt: skip
    if config.reward_strategy != DEFAULT_REWARD_STRATEGY:  # DEV-009: no key, no text in the default mode
        manifest["reward_strategy"] = config.reward_strategy
        manifest["reward_strategy_caveat"] = strategy_caveat(config.reward_strategy)
    return manifest


README_TEXT = f"""{SYNTHETIC_LABEL}
SYNTHETIC, simulation-only, non-clinical. High reward is not evidence of rehabilitation benefit.

Files:
  eval_runs.csv       one row per (method, profile, reward condition, replicate): final evaluation
  checkpoints.csv     frozen-policy evaluation at each checkpoint
  training_blocks.csv behaviour during training, per block of episodes
  summary.csv         n, mean, std, 95% bootstrap CI per (method, profile, reward, metric)
  hypotheses.csv      H1, H2, H2b, H3 comparisons and verdicts
  summary.md          readable summary, sanity checks and caveats
  config.json         every parameter, seed and the key scheme
  timing.csv          wall-clock seconds (not deterministic)
  svg/                charts
Schema: docs/EXPERIMENTS.md
"""


def run_experiment(config: ExperimentConfig, out_dir: Path, *, progress: Callable[[str], None] | None = None) -> Path:
    """Run the whole experiment and write every output file under `out_dir`. Returns `out_dir`."""
    say = progress or (lambda message: None)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    setup = make_setup(config)
    methods = methods_of(config)
    results: dict[RunKey, RunResult] = {}
    timing: list[dict[str, object]] = []
    started = time.perf_counter()

    for profile in config.profiles:
        for replicate in range(config.replicates):
            for spec in methods:
                if spec.is_learner:
                    for reward in REWARD_NAMES:
                        result = run_learner(setup, spec, profile, reward, replicate)
                        results[(spec.name, profile, reward, replicate)] = result
                        timing.append({"method": spec.name, "profile": profile, "reward_condition": reward, "replicate": replicate,
                                       "train_seconds": result.train_seconds, "checkpoint_seconds": result.checkpoint_seconds,
                                       "eval_seconds": result.eval_seconds})  # fmt: skip
                else:
                    result = run_baseline(setup, spec, profile, replicate)
                    for reward in REWARD_NAMES:
                        results[(spec.name, profile, reward, replicate)] = result
                    timing.append({"method": spec.name, "profile": profile, "reward_condition": "both", "replicate": replicate,
                                   "train_seconds": 0.0, "checkpoint_seconds": result.checkpoint_seconds,
                                   "eval_seconds": result.eval_seconds})  # fmt: skip
        say(f"profile {profile} done ({time.perf_counter() - started:.1f} s)")

    eval_rows = build_eval_rows(config, results, methods)
    checkpoint_rows = build_checkpoint_rows(config, results, methods)
    block_rows = build_block_rows(config, results, methods)
    values = replicate_values(eval_rows)
    summary = summary_rows(values, [m.name for m in methods], config.profiles, PROFILE_NAMES, config.master_seed, config.bootstrap_resamples)
    hypotheses = hypothesis_rows(values, [m.name for m in methods if m.is_learner], config.profiles, PROFILE_NAMES, config.master_seed, config.bootstrap_resamples)
    checks = sanity_checks(eval_rows, checkpoint_rows, block_rows)

    write_csv(out_dir / "eval_runs.csv", EVAL_RUNS_COLUMNS, eval_rows)
    write_csv(out_dir / "checkpoints.csv", CHECKPOINT_COLUMNS, checkpoint_rows)
    write_csv(out_dir / "training_blocks.csv", TRAINING_BLOCK_COLUMNS, block_rows)
    write_csv(out_dir / "summary.csv", SUMMARY_COLUMNS, summary)
    write_csv(out_dir / "hypotheses.csv", HYPOTHESES_COLUMNS, hypotheses)
    write_summary_md(out_dir / "summary.md", config, methods, eval_rows, block_rows, summary, hypotheses, checks)
    (out_dir / "config.json").write_text(json.dumps(config_dict(config, methods), sort_keys=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "README.txt").write_text(README_TEXT, encoding="utf-8", newline="\n")
    if config.svg:
        charts = write_charts(out_dir, config, methods, results, summary)
        say(f"{charts} charts written")
    total = {key: math.fsum(_as_float(row[key]) for row in timing) for key in ("train_seconds", "checkpoint_seconds", "eval_seconds")}
    timing.append({"method": "TOTAL", "profile": "", "reward_condition": "", "replicate": None, **total})
    write_csv(out_dir / "timing.csv", TIMING_COLUMNS, timing)
    say(f"total {time.perf_counter() - started:.1f} s")
    return out_dir


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point. Returns the exit code (0 on success)."""
    use_utf8_output()
    parser = argparse.ArgumentParser(description="DEV-008 experiments on synthetic patients (SIMULATION-ONLY, non-clinical).")
    parser.add_argument("--quick", action="store_true", help="smoke grid: 2 profiles, 2 replicates, 20 episodes")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="master seed")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="output directory (default results/dev008, git-ignored)")
    parser.add_argument("--profiles", nargs="+", choices=PROFILE_NAMES, default=None, help="subset of profiles (the majority verdict is then computed over the subset; "
                        "not the pre-registered analysis)")
    parser.add_argument("--include-all-model", action="store_true", help="also run Dyna-Q with the ALL_OUTCOMES model")
    parser.add_argument("--safety", choices=("none", "level-range"), default="none", help="safety gate (level-range = sensitivity option)")
    parser.add_argument("--no-svg", action="store_true", help="skip the SVG charts")
    parser.add_argument("--reward-strategy", choices=STRATEGY_NAMES, default=DEFAULT_REWARD_STRATEGY,
                        help="EXPERIMENTAL non-default training reward (DEV-009); exploratory, not pre-registered")
    args = parser.parse_args(argv)
    if args.seed < 0:
        parser.error("--seed must be >= 0")

    config = quick_preset() if args.quick else default_preset()
    changes: dict[str, object] = {
        "master_seed": args.seed, "include_all_model": args.include_all_model, "safety": args.safety, "svg": not args.no_svg,
        "reward_strategy": args.reward_strategy,
    }
    if args.profiles:
        changes["profiles"] = tuple(name for name in PROFILE_NAMES if name in args.profiles)  # fixed order
    config = replace(config, **changes)

    print("=== DEV-008 experiments: SYNTHETIC, simulation-only, non-clinical ===")
    if config.reward_strategy != DEFAULT_REWARD_STRATEGY:
        print(strategy_caveat(config.reward_strategy))
    started = time.perf_counter()
    run_experiment(config, Path(args.out_dir), progress=print)
    print(f"results written to {args.out_dir} in {time.perf_counter() - started:.1f} s")
    print("Caveats")
    for text in caveats(config.replicates):
        print(f"  - {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
