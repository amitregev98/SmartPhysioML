"""ALG-001 Cycle 2: pre-registered state-representation experiment (PLAN.md "Revision 2"). SIMULATION-ONLY.

Opt-in: nothing in `backend` imports this module and no default run calls it. It changes no default,
no deployed file (`docs/js/model/*`, `docs/tests/golden/*`) and no production runner. Every number it
produces is [SIM] and descriptive; it cannot approve a state representation (DR-8, D-075 Proposed).

Question: with the same learner (Dyna-Q, n = 100, LAST_OBSERVATION, alpha 0.1, gamma 0.9, the training
epsilon schedule), the web "spec" reward, the same safety configuration, training budget, patients and
seeds, does adding information to the Model B state change the quality of the learned policy, measured
by metrics that do not depend on the agent's reward?

Arms (PLAN R2.3). Every arm uses D-051 courses of 20 sessions per simulated patient and the six profiles
in round robin, exactly as `scripts/pretrain_web_agent.py`:

    B0        (d, p_t)                       180 states   D-052 bootstrap from (d_end, p_N)   (control)
    Bt        (d, p_t, t), t = 1..4          720          D-052
    BF        (d, p_t, f_t), fatigue bin     540          D-052
    BH        (d, p_{t-1}, p_t), p_0 = NONE  720          D-052
    BO        (d, p_t, profile)             1080          D-052   ORACLE: NOT DEPLOYABLE, UPPER BOUND ONLY
    B0-term   as B0                          180          a completed session is terminal (D-023)
    B0-true   as B0                          180          bootstrap from the TRUE next-session first state

Encoders: Bt index = 4 index_B + (t - 1); BF index = 3 index_B + f with f the bin of
z_t = (T_t / m_t) / (T_1 / m_1) at the cut points c1 < c2 (tertiles of z_t, t >= 2, from a calibration run
of the non-learning fixed-start and rule policies); BH index = 4 index_B + h, h = p_{t-1} or 3 (NONE) at
t = 1; BO index = 6 index_B + profile index (`PROFILE_NAMES` order).

Implementation choice at the D-052 boundary (not fixed by the plan; recorded in config.json): the
bootstrap state after the last set keeps the observation-based components of the last set (p_N, z_N,
p_{N-1}), exactly as D-052 does for p, and uses the decision index t = 1, because the next decision is
decision 1 of the next session (the encoder has no t = N). The same convention gives the logged
`next_state_index` of terminal steps; a quit set with no performed repetition has no z and gets bin 2
(logging only: terminal steps never bootstrap).

The mirrored runner `run_episode_encoded` reproduces `run_episode_model_b` bit for bit with the B0
encoder (equivalence gate, `tests/test_state_representation.py`).

Run:  python -m experiments.state_representation            (pilot, then the full run; about 20 min)
      python -m experiments.state_representation --quick    (tiny smoke run, for tests)
Out:  results/alg001/state_representation/  (git-ignored)
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from enum import Enum
import json
import math
from pathlib import Path
import statistics
import time
from typing import Protocol, runtime_checkable

import numpy as np

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyConfig, DifficultyState, difficulty_index, simulation_example_config
from backend.core.performance import (
    NUMBER_OF_PERFORMANCE_LEVELS,
    PerformanceLevel,
    PerformanceProxyConfig,
    performance_level,
    simulation_example_performance_config,
)
from backend.core.transitions import apply_action
from backend.reward import (
    ChallengeShapingConfig,
    ObservedSetPerformance,
    RewardConfig,
    RewardOutcome,
    reward_for_step,
    simulation_example_reward_config,
)
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.episode import make_transition
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_at, action_index
from backend.safety.constraints import (
    NoEasierAfterHighAccuracyConstraint,
    NoHarderAfterLowAccuracyConstraint,
    SafetyContext,
)
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetResult, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.core.difficulty import ExerciseSettings
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config
from backend.training.evaluation import EvaluationPolicy, FixedPolicy, run_policy_episode
from backend.training.runner import (
    EpisodeLog,
    EpsilonDecayTrigger,
    LearningAgent,
    SessionPatient,
    StepRecord,
    TrainingConfig,
    make_streams,
    reward_outcome_of,
    selection_mask,
)
from experiments.analysis import bootstrap_ci, paired_differences, paired_verdict, write_csv
from experiments.console import use_utf8_output
from experiments.svg_plot import BarGroup, Series, bar_chart, line_chart, write_svg
from experiments.train_agent import DEFAULT_SETS_PER_SESSION, INITIAL_LEVELS

# ----- settings shared with scripts/pretrain_web_agent.py (equality is tested) ---------------------------

MASTER_SEED = 2026
FAMILY_TRAINING, FAMILY_CALIBRATION, FAMILY_EVALUATION, FAMILY_BOOTSTRAP = 10, 11, 12, 13
COURSE_SESSIONS = 20  # D-051
PLANNING_STEPS = 100  # D-047, spec Fig. 4
CHALLENGE_WEIGHT = 1.0
BUDGET_STEP = 1200  # B_max is a multiple of this (PLAN R2.5)
BUDGET_CAP = 30000  # the deployed per-agent budget (D-047, D-056)
BUDGET_MIN = 6000  # below this the comparison is not run (PLAN R2.5, TASK.md gate)
TIME_LIMIT_S = 18 * 60  # projected wall time limit of the full run
WORKERS = 2
PILOT_SESSIONS = 600
EVALUATION_COURSES = 15  # 15 new patients x 20 sessions = 300 sessions per profile (evaluate_web_agent.py)
CALIBRATION_COURSES = 2
RESAMPLES = 10_000
REPLICATES = 5
REPLICATES_IF_FAST = 8
DECISIONS = DEFAULT_SETS_PER_SESSION - 1  # t = 1 .. N-1
NEEDS_EASIER_BELOW, NEEDS_HARDER_FROM = 0.6, 0.9  # [SIM] D-047 thresholds, as evaluate_web_agent.py
BAND_LOW, BAND_HIGH = 0.6, 0.9  # [SIM] challenge band of D-050
ORACLE_LABEL = "BO (oracle: not deployable, upper bound)"
SYNTHETIC = "SYNTHETIC [SIM] - simulation only - not clinical"


def spec_reward_config() -> RewardConfig:
    """The "spec" reward of `pretrain_web_agent.reward_config()` (D-050). All values [SIM]."""
    return replace(
        simulation_example_reward_config(),
        accuracy_weight=0.0,
        challenge=ChallengeShapingConfig(
            weight=CHALLENGE_WEIGHT, band_low=0.6, band_high=0.9, ramp=0.3, floor=-1.0, ramp_high=0.1
        ),
        change_cost=0.25,
    )


def experiment_training_config() -> TrainingConfig:
    """`pretrain_web_agent.training_config()`: start (2, 1, 1), N = 5, the spec reward."""
    return TrainingConfig(
        difficulty=simulation_example_config(),
        reward=spec_reward_config(),
        initial_state=DifficultyState(*INITIAL_LEVELS),
        sets_per_session=DEFAULT_SETS_PER_SESSION,
        episodes=1,
    )


def make_gate(difficulty: DifficultyConfig, guard: bool) -> SafetyGate:
    """`pretrain_web_agent.make_gate`: level bounds, plus the D-048/D-055 guards when `guard`."""
    performance = simulation_example_performance_config()
    constraints = (
        [NoHarderAfterLowAccuracyConstraint(performance.medium_from), NoEasierAfterHighAccuracyConstraint(performance.high_from)]
        if guard
        else []
    )
    return SafetyGate(difficulty, constraints)


def family_seed(family: int, *keys: int) -> int:
    """`int(SeedSequence(2026, spawn_key=(family, *keys)).generate_state(1)[0])`."""
    return int(np.random.SeedSequence(MASTER_SEED, spawn_key=(family, *keys)).generate_state(1)[0])


# ----- encoders --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DecisionContext:
    """What an encoder may read at a decision. `profile_index` is filled only for the oracle arm."""

    difficulty: DifficultyState
    level: PerformanceLevel
    decision: int  # t, 1 .. N-1
    observations: tuple[ObservedSetPerformance, ...]  # sets 1 .. t of this session
    profile_index: int | None = None


class StateEncoder(Protocol):
    """Maps a decision context to a tabular state index in [0, n_states)."""

    @property
    def n_states(self) -> int: ...

    def encode(self, ctx: DecisionContext) -> int: ...


class ModelBEncoder:
    """B0: the Model B index 3 index_A + p (`ModelBStateSpace.index_of`)."""

    def __init__(self, difficulty: DifficultyConfig) -> None:
        self._space = ModelBStateSpace(difficulty)

    @property
    def n_states(self) -> int:
        return self._space.size

    def encode(self, ctx: DecisionContext) -> int:
        return self._space.index_of(ctx.difficulty, ctx.level)


class SetIndexEncoder:
    """Bt: 4 index_B + (t - 1), t = 1 .. 4."""

    def __init__(self, difficulty: DifficultyConfig, decisions: int = DECISIONS) -> None:
        self._base = ModelBEncoder(difficulty)
        self._decisions = decisions

    @property
    def n_states(self) -> int:
        return self._base.n_states * self._decisions

    def encode(self, ctx: DecisionContext) -> int:
        if not 1 <= ctx.decision <= self._decisions:
            raise ValueError(f"decision index must be in 1..{self._decisions}, got {ctx.decision}")
        return self._decisions * self._base.encode(ctx) + ctx.decision - 1


def time_per_repetition(observation: ObservedSetPerformance) -> float | None:
    """T / m, or None when no repetition was performed."""
    m = observation.completed_repetitions
    return observation.completion_time_s / m if m > 0 else None


def fatigue_proxy(observations: Sequence[ObservedSetPerformance]) -> float | None:
    """z_t = (T_t / m_t) / (T_1 / m_1) for the last set t (z_1 = 1); None if undefined."""
    first, last = time_per_repetition(observations[0]), time_per_repetition(observations[-1])
    if first is None or last is None or first <= 0:
        return None
    return last / first


class FatigueProxyEncoder:
    """BF: 3 index_B + f, f = 0 if z < c1, 1 if c1 <= z < c2, else 2 (z undefined: 2, logging only)."""

    def __init__(self, difficulty: DifficultyConfig, c1: float, c2: float) -> None:
        if not (math.isfinite(c1) and math.isfinite(c2) and c1 < c2):
            raise ValueError(f"cut points must be finite with c1 < c2, got {c1}, {c2}")
        self._base = ModelBEncoder(difficulty)
        self.c1, self.c2 = c1, c2

    @property
    def n_states(self) -> int:
        return self._base.n_states * 3

    def fatigue_bin(self, observations: Sequence[ObservedSetPerformance]) -> int:
        z = fatigue_proxy(observations)
        if z is None:
            return 2
        return 0 if z < self.c1 else 1 if z < self.c2 else 2

    def encode(self, ctx: DecisionContext) -> int:
        return 3 * self._base.encode(ctx) + self.fatigue_bin(ctx.observations)


class HistoryEncoder:
    """BH: 4 index_B + h, h = p_{t-1} (LOW, MEDIUM, HIGH) or 3 = NONE at t = 1."""

    NONE = NUMBER_OF_PERFORMANCE_LEVELS

    def __init__(self, difficulty: DifficultyConfig, performance: PerformanceProxyConfig) -> None:
        self._base = ModelBEncoder(difficulty)
        self._performance = performance

    @property
    def n_states(self) -> int:
        return self._base.n_states * (NUMBER_OF_PERFORMANCE_LEVELS + 1)

    def encode(self, ctx: DecisionContext) -> int:
        if len(ctx.observations) < 2:
            h = self.NONE
        else:
            h = performance_level(ctx.observations[-2].target_accuracy, self._performance).value
        return (NUMBER_OF_PERFORMANCE_LEVELS + 1) * self._base.encode(ctx) + h


class OracleProfileEncoder:
    """BO: 6 index_B + profile index. ORACLE: NOT DEPLOYABLE, UPPER BOUND ONLY (simulator ground truth)."""

    def __init__(self, difficulty: DifficultyConfig) -> None:
        self._base = ModelBEncoder(difficulty)

    @property
    def n_states(self) -> int:
        return self._base.n_states * len(PROFILE_NAMES)

    def encode(self, ctx: DecisionContext) -> int:
        if ctx.profile_index is None:
            raise ValueError("the oracle encoder needs the profile index")
        return len(PROFILE_NAMES) * self._base.encode(ctx) + ctx.profile_index


class Boundary(Enum):
    """Session-boundary rule for a COMPLETED session (quitting is always terminal)."""

    D052 = "d052"  # bootstrap from the state after the last set (D-052, deployed)
    TERMINAL = "terminal"  # y = r (D-023)
    TRUE_NEXT = "true_next"  # bootstrap from the next session's first decision state (learned then)


ARMS: tuple[str, ...] = ("B0", "Bt", "BF", "BH", "BO", "B0-term", "B0-true")
ARM_BOUNDARY = {"B0": Boundary.D052, "Bt": Boundary.D052, "BF": Boundary.D052, "BH": Boundary.D052,
                "BO": Boundary.D052, "B0-term": Boundary.TERMINAL, "B0-true": Boundary.TRUE_NEXT}


def arm_label(arm: str) -> str:
    """Display name; the oracle is always labelled not deployable."""
    return ORACLE_LABEL if arm == "BO" else arm


def make_encoder(arm: str, difficulty: DifficultyConfig, cut_points: tuple[float, float]) -> StateEncoder:
    """The encoder of an arm (PLAN R2.3)."""
    if arm in ("B0", "B0-term", "B0-true"):
        return ModelBEncoder(difficulty)
    if arm == "Bt":
        return SetIndexEncoder(difficulty)
    if arm == "BF":
        return FatigueProxyEncoder(difficulty, *cut_points)
    if arm == "BH":
        return HistoryEncoder(difficulty, simulation_example_performance_config())
    if arm == "BO":
        return OracleProfileEncoder(difficulty)
    raise KeyError(f"unknown arm {arm!r}")


# ----- mirrored Model B runner ------------------------------------------------------------------------


@runtime_checkable
class GreedyAgent(Protocol):
    """An agent that can act greedily without exploring (needed for `learn=False`)."""

    def greedy_action(self, state: int, mask: np.ndarray) -> int: ...


@dataclass(frozen=True)
class PendingStep:
    """The last step of a COMPLETED session under TRUE_NEXT, learned at the next session's first decision."""

    state_index: int
    action: int
    reward: float
    logged_next_index: int


def _require_accuracy_of_completed_set(observation: ObservedSetPerformance, set_number: int) -> None:
    """As `model_b_runner` (D-071): a completed set must report a target accuracy."""
    if not observation.early_termination and observation.target_accuracy is None:
        raise ValueError(
            f"set {set_number} was completed but reports no target accuracy; Model B needs it for the "
            "performance level and the accuracy guards (D-071)"
        )


def learn_pending_terminal(agent: LearningAgent, pending: PendingStep) -> None:
    """Learn a pending TRUE_NEXT step as terminal (next session's set 1 quit, or the course ended)."""
    agent.learn(pending.state_index, pending.action, pending.reward, pending.logged_next_index, None,
                terminal=True, truncated=False)


def run_episode_encoded(
    agent: LearningAgent,
    patient: SessionPatient,
    gate: SafetyGate,
    config: TrainingConfig,
    performance: PerformanceProxyConfig,
    encoder: StateEncoder,
    episode: int,
    *,
    learn: bool = True,
    boundary: Boundary = Boundary.D052,
    profile_index: int | None = None,
    pending: PendingStep | None = None,
) -> tuple[EpisodeLog, tuple[PerformanceLevel, ...], PendingStep | None]:
    """`run_episode_model_b` step for step, with the state index from `encoder` and a boundary rule.

    With `ModelBEncoder` and D052 (TERMINAL) it equals `run_episode_model_b(...,
    continue_across_sessions=True (False))` bit for bit. TRUE_NEXT: `pending` (the previous session's
    last step) is learned at this session's first decision with s' = that decision's state and mask
    (truncated), or as terminal if set 1 is quit; the returned pending step is this session's last step
    if it was COMPLETED. Returns the log, p_1 .. p_k and the new pending step.
    """
    if config.reward_strategy is not None:
        raise ValueError("the encoded runner does not support reward strategies (D-064)")
    if not learn and not isinstance(agent, GreedyAgent):
        raise TypeError("a frozen run (learn=False) needs an agent with greedy_action(state, mask)")
    if agent.n_states != encoder.n_states:
        raise ValueError(f"agent has {agent.n_states} states, the encoder has {encoder.n_states}")
    n_sets = config.sets_per_session
    patient.start_session()
    state: DifficultyState = config.initial_state
    first = patient.perform_set(config.difficulty.settings_for(state))
    observations: list[ObservedSetPerformance] = [first.observation]
    if first.observation.early_termination:
        if learn and pending is not None:
            learn_pending_terminal(agent, pending)
        if learn and config.epsilon_decay_trigger is EpsilonDecayTrigger.EVERY_EPISODE:
            agent.decay_epsilon()
        return EpisodeLog(episode=episode, first_set_quit=True, steps=()), (), None
    _require_accuracy_of_completed_set(first.observation, 1)
    level = performance_level(first.observation.target_accuracy, performance)
    accuracy = first.observation.target_accuracy
    levels = [level]
    steps: list[StepRecord] = []
    new_pending: PendingStep | None = None
    for t in range(1, n_sets):
        context = SafetyContext(completed_sets=t, last_target_accuracy=accuracy)
        mask = selection_mask(state, context, gate, config, config.mask_mode)
        state_index = encoder.encode(DecisionContext(state, level, t, tuple(observations), profile_index))
        if learn and pending is not None:  # t == 1: the previous session's last step, bootstrapped here
            agent.learn(pending.state_index, pending.action, pending.reward, state_index, mask,
                        terminal=False, truncated=True)
            pending = None
        epsilon = agent.epsilon
        if learn:
            chosen = agent.select_action(state_index, mask)
        elif isinstance(agent, GreedyAgent):
            chosen = agent.greedy_action(state_index, mask)
        else:  # unreachable: rejected above
            raise TypeError("a frozen run (learn=False) needs an agent with greedy_action(state, mask)")
        proposed = action_at(chosen)
        decision = gate.review(state, proposed, context)
        executed = decision.executed_action
        next_state = apply_action(state, executed, config.difficulty)
        played = patient.perform_set(config.difficulty.settings_for(next_state))
        observation = played.observation
        _require_accuracy_of_completed_set(observation, t + 1)
        observations.append(observation)
        transition = make_transition(
            state, executed, config.difficulty, next_set_number=t + 1, sets_per_session=n_sets,
            patient_stopped_early=observation.early_termination, safety_stop=False,
        )
        outcome = reward_outcome_of(transition)
        changed = executed is not Action.KEEP
        reward = reward_for_step(observation, outcome, config.reward, difficulty_changed=changed).total
        next_level = performance_level(observation.target_accuracy, performance)
        next_decision = t + 1 if t + 1 < n_sets else 1  # after set N the next decision is decision 1
        next_index = encoder.encode(DecisionContext(next_state, next_level, next_decision, tuple(observations), profile_index))
        completed = outcome is RewardOutcome.SESSION_COMPLETED
        bootstrap_completed = boundary is Boundary.D052 and completed
        deferred = boundary is Boundary.TRUE_NEXT and completed
        if transition.is_terminal and not bootstrap_completed:
            next_mask = None
        else:
            next_context = SafetyContext(completed_sets=t + 1, last_target_accuracy=observation.target_accuracy)
            next_mask = selection_mask(next_state, next_context, gate, config, config.mask_mode)
        if learn and deferred:
            new_pending = PendingStep(state_index, action_index(executed), reward, next_index)
        elif learn:
            agent.learn(
                state_index, action_index(executed), reward, next_index, next_mask,
                terminal=transition.is_terminal and not bootstrap_completed,
                truncated=transition.is_truncated or bootstrap_completed,
            )
        steps.append(
            StepRecord(
                episode=episode, decision=t, state=state, state_index=state_index, epsilon=epsilon,
                proposed_action=proposed, executed_action=executed, overridden=decision.overridden,
                override_reasons=decision.reasons, next_state=next_state, next_state_index=next_index,
                observation=observation, reward_outcome=outcome, reward=reward,
                terminal=transition.is_terminal, truncated=transition.is_truncated,
            )
        )
        levels.append(next_level)
        if transition.ends_episode:
            break
        state, level, accuracy = next_state, next_level, observation.target_accuracy
    if learn and (
        config.epsilon_decay_trigger is EpsilonDecayTrigger.EVERY_EPISODE
        or steps[-1].reward_outcome is RewardOutcome.SESSION_COMPLETED
    ):
        agent.decay_epsilon()
    return EpisodeLog(episode=episode, first_set_quit=False, steps=tuple(steps)), tuple(levels), new_pending


def final_state(log: EpisodeLog, start: DifficultyState) -> DifficultyState:
    """The difficulty the next session of the same patient starts at (`pretrain_web_agent.final_state`)."""
    return log.steps[-1].next_state if log.steps else start


def completed(log: EpisodeLog) -> bool:
    """`pretrain_web_agent._completed`."""
    return not log.first_set_quit and bool(log.steps) and log.steps[-1].reward_outcome is RewardOutcome.SESSION_COMPLETED


# ----- training ---------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Checkpoint:
    """A frozen copy of the agent after `sessions` training sessions."""

    sessions: int
    q_table: np.ndarray
    update_counts: np.ndarray


def train_arm(
    arm: str,
    seed: int,
    budget: int,
    checkpoints: Sequence[int],
    cut_points: tuple[float, float],
    planning_steps: int = PLANNING_STEPS,
) -> tuple[list[Checkpoint], dict[str, int]]:
    """Train one arm like `pretrain_web_agent.pretrain("B", guard=False)` for `budget` sessions.

    Courses of 20 sessions, one new patient per profile per course, all on the shared patient stream,
    round robin. With B0 and a budget that is a multiple of 120 the agent equals the pre-training agent
    with SESSIONS_PER_PROFILE = budget / 6 (tested). TRUE_NEXT: a pending step is learned terminal at the
    end of a course (the patient is replaced, F-9).
    """
    config = experiment_training_config()
    performance = simulation_example_performance_config()
    gate = make_gate(config.difficulty, guard=False)
    encoder = make_encoder(arm, config.difficulty, cut_points)
    boundary = ARM_BOUNDARY[arm]
    streams = make_streams(seed)
    agent = DynaQAgent(
        encoder.n_states, NUMBER_OF_ACTIONS, spec_example_config(),
        DynaQConfig(planning_steps=planning_steps, model_kind=ModelKind.LAST_OBSERVATION),
        streams.exploration, streams.planning,
    )
    wanted = set(checkpoints)
    saved: list[Checkpoint] = []
    episode = 0
    while episode < budget:
        patients = [SyntheticPatient(get_profile(name), streams.patient) for name in PROFILE_NAMES]
        states = [config.initial_state] * len(patients)
        pendings: list[PendingStep | None] = [None] * len(patients)
        for _ in range(COURSE_SESSIONS):
            for i, patient in enumerate(patients):
                if episode >= budget:
                    break
                session = replace(config, initial_state=states[i])
                log, _, pendings[i] = run_episode_encoded(
                    agent, patient, gate, session, performance, encoder, episode, learn=True, boundary=boundary,
                    profile_index=i if arm == "BO" else None, pending=pendings[i],
                )
                states[i] = final_state(log, states[i])
                episode += 1
                if episode in wanted:
                    saved.append(Checkpoint(episode, agent.q_table, agent.update_counts))
        if episode >= budget and len(saved) == len(wanted):
            break
        for pending in pendings:  # end of the course: the patient is replaced
            if pending is not None:
                learn_pending_terminal(agent, pending)
    stats = {"sessions": episode, "real_steps": agent.real_steps, "planning_updates": agent.planning_updates}
    return saved, stats


def frozen_agent(q_table: np.ndarray) -> QLearningAgent:
    """A greedy-only agent holding a copy of `q_table` (draws nothing in `greedy_action`)."""
    agent = QLearningAgent(q_table.shape[0], q_table.shape[1], spec_example_config(), np.random.default_rng(0))
    agent.load_q_table(q_table)
    return agent


# ----- evaluation and metrics ------------------------------------------------------------------------


class RecordingPatient:
    """Wraps a patient and keeps the observations of the current session (sets 1 .. k)."""

    def __init__(self, patient: SyntheticPatient) -> None:
        self._patient = patient
        self.observations: list[ObservedSetPerformance] = []

    def start_session(self) -> None:
        self.observations = []
        self._patient.start_session()

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = self._patient.perform_set(settings)
        self.observations.append(result.observation)
        return result


COUNT_FIELDS = (
    "sessions", "completed", "needed", "appropriate", "wrong", "needed_feasible", "appropriate_feasible",
    "sets_after_decision", "sets_in_band", "d_sets_sum", "d_sets_n", "d_final_sum", "courses",
    "return_sum", "decisions", "decisions_unvisited",
)


def new_counts() -> dict[str, float]:
    return {name: 0.0 for name in COUNT_FIELDS}


def needed_direction(accuracy: float | None) -> int:
    """-1 easier needed (A < 0.6 or None, as evaluate_web_agent.py), +1 harder needed (A >= 0.9), else 0."""
    if accuracy is None or accuracy < NEEDS_EASIER_BELOW:
        return -1
    if accuracy >= NEEDS_HARDER_FROM:
        return 1
    return 0


def in_band(accuracy: float | None) -> bool:
    """0.6 <= A <= 0.9; None is outside."""
    return accuracy is not None and BAND_LOW <= accuracy <= BAND_HIGH


def default_reward_return(log: EpisodeLog, gamma: float = 0.9) -> float:
    """M6: discounted return rescored with `simulation_example_reward_config()` (not the training reward)."""
    reward_config = simulation_example_reward_config()
    return math.fsum(
        gamma**i * reward_for_step(step.observation, step.reward_outcome, reward_config,
                                   difficulty_changed=step.executed_action is not Action.KEEP).total
        for i, step in enumerate(log.steps)
    )


def add_session_metrics(
    counts: dict[str, float],
    log: EpisodeLog,
    observations: Sequence[ObservedSetPerformance],
    gate: SafetyGate,
    difficulty: DifficultyConfig,
    update_counts: np.ndarray | None,
) -> None:
    """Add one evaluation session to the counts (M1-M7)."""
    counts["sessions"] += 1
    counts["completed"] += completed(log)
    counts["return_sum"] += default_reward_return(log)
    for step in log.steps:
        accuracy = observations[step.decision - 1].target_accuracy  # set t, before decision t
        direction = difficulty_direction(step.executed_action)
        need = needed_direction(accuracy)
        if need != 0:
            counts["needed"] += 1
            counts["appropriate"] += direction == need
            counts["wrong"] += direction == -need
            permitted = gate.permitted_actions(step.state, SafetyContext(step.decision, accuracy))
            if any(difficulty_direction(a) == need for a in permitted):
                counts["needed_feasible"] += 1
                counts["appropriate_feasible"] += direction == need
        counts["sets_after_decision"] += 1
        counts["sets_in_band"] += in_band(step.observation.target_accuracy)
        counts["d_sets_sum"] += difficulty_index(step.next_state, difficulty)
        counts["d_sets_n"] += 1
        if update_counts is not None:
            counts["decisions"] += 1
            counts["decisions_unvisited"] += int(update_counts[step.state_index].sum() == 0)


def metrics_of(counts: dict[str, float]) -> dict[str, float | None]:
    """M1..M7 from counts (None when the denominator is 0)."""
    def ratio(a: str, b: str) -> float | None:
        return counts[a] / counts[b] if counts[b] else None

    return {
        "M1_completion": ratio("completed", "sessions"),
        "M2_wrong_direction": ratio("wrong", "needed"),
        "M3i_appropriate": ratio("appropriate", "needed"),
        "M3ii_appropriate_feasible": ratio("appropriate_feasible", "needed_feasible"),
        "M4_in_band": ratio("sets_in_band", "sets_after_decision"),
        "M5_difficulty": ratio("d_sets_sum", "d_sets_n"),
        "M5_final_difficulty": ratio("d_final_sum", "courses"),
        "M6_default_return": ratio("return_sum", "sessions"),
        "M7_unvisited_share": ratio("decisions_unvisited", "decisions"),
    }


METRICS = ("M1_completion", "M2_wrong_direction", "M3i_appropriate", "M3ii_appropriate_feasible", "M4_in_band",
           "M5_difficulty", "M5_final_difficulty", "M6_default_return", "M7_unvisited_share")


def evaluate(
    play: Callable[[RecordingPatient, SafetyGate, TrainingConfig, int, int], EpisodeLog],
    eval_seed: int,
    guard: bool,
    courses: int,
    course_sessions: int,
    update_counts: np.ndarray | None,
) -> dict[str, dict[str, float]]:
    """Frozen evaluation on new patients: `courses` x `course_sessions` per profile (D-051). Counts per profile."""
    config = experiment_training_config()
    gate = make_gate(config.difficulty, guard)
    out: dict[str, dict[str, float]] = {}
    for profile_index, name in enumerate(PROFILE_NAMES):
        counts = new_counts()
        for j in range(courses):
            patient = RecordingPatient(SyntheticPatient(get_profile(name), np.random.default_rng([eval_seed, profile_index, j])))
            state = config.initial_state
            for k in range(course_sessions):
                log = play(patient, gate, replace(config, initial_state=state), k, profile_index)
                add_session_metrics(counts, log, patient.observations, gate, config.difficulty, update_counts)
                state = final_state(log, state)
            counts["d_final_sum"] += difficulty_index(state, config.difficulty)
            counts["courses"] += 1
        out[name] = counts
    return out


def agent_player(arm: str, q_table: np.ndarray, cut_points: tuple[float, float]) -> Callable[..., EpisodeLog]:
    """A frozen greedy player for an arm's checkpoint."""
    config = experiment_training_config()
    encoder = make_encoder(arm, config.difficulty, cut_points)
    agent = frozen_agent(q_table)
    performance = simulation_example_performance_config()

    def play(patient: RecordingPatient, gate: SafetyGate, session: TrainingConfig, k: int, profile_index: int) -> EpisodeLog:
        log, _, _ = run_episode_encoded(agent, patient, gate, session, performance, encoder, k, learn=False,
                                        profile_index=profile_index if arm == "BO" else None)
        return log

    return play


def policy_player(policy: EvaluationPolicy) -> Callable[..., EpisodeLog]:
    """A reference policy (rule baseline, fixed start) played like `evaluate_web_agent.py`."""
    space = StateSpace(experiment_training_config().difficulty)

    def play(patient: RecordingPatient, gate: SafetyGate, session: TrainingConfig, k: int, profile_index: int) -> EpisodeLog:
        return run_policy_episode(policy, patient, gate, session, k, space=space)

    return play


REFERENCES: dict[str, Callable[[], EvaluationPolicy]] = {
    "rule_baseline": lambda: RuleBasedPolicy(simulation_example_rule_config()),
    "fixed_start": FixedPolicy,
}


# ----- calibration of the fatigue-proxy cut points ----------------------------------------------------


def calibrate_cut_points(courses: int, course_sessions: int) -> tuple[tuple[float, float], list[float]]:
    """Tertiles of z_t (decisions t >= 2) under the NON-learning fixed-start and rule policies."""
    config = experiment_training_config()
    gate = make_gate(config.difficulty, guard=False)
    space = StateSpace(config.difficulty)
    seed = family_seed(FAMILY_CALIBRATION)
    values: list[float] = []
    for policy_index, make in enumerate(REFERENCES.values()):
        policy = make()
        for profile_index, name in enumerate(PROFILE_NAMES):
            for j in range(courses):
                patient = RecordingPatient(SyntheticPatient(get_profile(name), np.random.default_rng([seed, policy_index, profile_index, j])))
                state = config.initial_state
                for k in range(course_sessions):
                    log = run_policy_episode(policy, patient, gate, replace(config, initial_state=state), k, space=space)
                    for step in log.steps:
                        if step.decision >= 2:
                            z = fatigue_proxy(patient.observations[: step.decision])
                            if z is not None:
                                values.append(z)
                    state = final_state(log, state)
    c1, c2 = (float(v) for v in np.quantile(np.array(values), [1.0 / 3.0, 2.0 / 3.0]))
    return (c1, c2), values


# ----- one (arm, replicate) job -----------------------------------------------------------------------


@dataclass(frozen=True)
class RunSettings:
    """Everything a worker needs (picklable)."""

    budget: int
    checkpoints: tuple[int, ...]
    cut_points: tuple[float, float]
    eval_courses: int
    course_sessions: int
    planning_steps: int


@dataclass(frozen=True)
class CheckpointResult:
    """Evaluation counts of one checkpoint under one gate."""

    budget: int
    guard: bool
    counts: dict[str, dict[str, float]]
    visited_states: int
    n_states: int


@dataclass(frozen=True)
class JobResult:
    """Output of one (arm or reference, replicate) job."""

    arm: str
    replicate: int
    stats: dict[str, int]
    results: tuple[CheckpointResult, ...]
    train_s: float
    eval_s: float


def run_job(job: tuple[str, int, RunSettings]) -> JobResult:
    """Train one (arm, replicate), evaluate each checkpoint with and without guards."""
    arm, replicate, settings = job
    started = time.perf_counter()
    saved, stats = train_arm(arm, family_seed(FAMILY_TRAINING, replicate), settings.budget, settings.checkpoints,
                             settings.cut_points, settings.planning_steps)
    trained = time.perf_counter()
    eval_seed = family_seed(FAMILY_EVALUATION, replicate)
    results = []
    for cp in saved:
        player = agent_player(arm, cp.q_table, settings.cut_points)
        for guard in (False, True):
            counts = evaluate(player, eval_seed, guard, settings.eval_courses, settings.course_sessions, cp.update_counts)
            results.append(CheckpointResult(cp.sessions, guard, counts, int((cp.update_counts.sum(axis=1) > 0).sum()),
                                            int(cp.q_table.shape[0])))
    return JobResult(arm, replicate, stats, tuple(results), trained - started, time.perf_counter() - trained)


def run_reference_job(job: tuple[str, int, RunSettings]) -> JobResult:
    """Evaluate a reference policy on the replicate's evaluation patients, with and without guards."""
    name, replicate, settings = job
    started = time.perf_counter()
    eval_seed = family_seed(FAMILY_EVALUATION, replicate)
    results = []
    for guard in (False, True):
        counts = evaluate(policy_player(REFERENCES[name]()), eval_seed, guard, settings.eval_courses, settings.course_sessions, None)
        results.append(CheckpointResult(0, guard, counts, 0, 0))
    return JobResult(name, replicate, {}, tuple(results), 0.0, time.perf_counter() - started)


# ----- statistics and hypotheses ----------------------------------------------------------------------


def all_profiles(counts: dict[str, dict[str, float]], metric: str) -> float | None:
    """Mean over the six profiles of the per-profile metric (defined values only)."""
    values = [v for name in PROFILE_NAMES if (v := metrics_of(counts[name])[metric]) is not None]
    return statistics.fmean(values) if values else None


def metric_value(counts: dict[str, dict[str, float]], metric: str, profile: str) -> float | None:
    return all_profiles(counts, metric) if profile == "all" else metrics_of(counts[profile])[metric]


@dataclass(frozen=True)
class Comparison:
    """A paired comparison arm - B0 on one metric/profile at one budget and gate."""

    arm: str
    metric: str
    profile: str
    budget: int
    guard: bool
    n: int
    mean: float
    ci_low: float
    ci_high: float
    verdict: str


class Results:
    """Per-replicate metric lookups over the job outputs."""

    def __init__(self, jobs: Sequence[JobResult], replicates: int) -> None:
        self.replicates = replicates
        self._table: dict[tuple[str, int, int, bool], dict[str, dict[str, float]]] = {}
        self.visited: dict[tuple[str, int, int], int] = {}
        for job in jobs:
            for r in job.results:
                self._table[(job.arm, job.replicate, r.budget, r.guard)] = r.counts
                self.visited[(job.arm, job.replicate, r.budget)] = r.visited_states

    def values(self, arm: str, metric: str, profile: str, budget: int, guard: bool) -> list[float | None]:
        return [metric_value(self._table[(arm, r, budget, guard)], metric, profile) for r in range(self.replicates)]

    def counts(self, arm: str, rep: int, budget: int, guard: bool) -> dict[str, dict[str, float]]:
        return self._table[(arm, rep, budget, guard)]


def compare(results: Results, arm: str, metric: str, profile: str, budget: int, guard: bool,
            rng: np.random.Generator, resamples: int, base: str = "B0") -> Comparison:
    """Paired differences arm - base over replicates, percentile bootstrap CI, verdict."""
    diffs = paired_differences(results.values(arm, metric, profile, budget, guard),
                               results.values(base, metric, profile, budget, guard))
    low, high = bootstrap_ci(diffs, rng, resamples)
    mean = statistics.fmean(diffs) if diffs else math.nan
    return Comparison(arm, metric, profile, budget, guard, len(diffs), mean, low, high, paired_verdict(low, high))


HYPOTHESES = (
    # id, arm, primary metric, profile, predicted direction (+1 higher, -1 lower)
    ("HR-1", "Bt", "M1_completion", "fatigue_sensitive", 1),
    ("HR-2", "BF", "M1_completion", "fatigue_sensitive", 1),
    ("HR-3", "BH", "M3i_appropriate", "variable", 1),
    ("HR-4", "BO", "M4_in_band", "all", 1),
    ("HR-6", "B0-term", "M5_difficulty", "all", -1),
)
HR7_PRIMARY = {"Bt": ("M1_completion", "fatigue_sensitive"), "BF": ("M1_completion", "fatigue_sensitive"),
               "BH": ("M3i_appropriate", "variable"), "BO": ("M4_in_band", "all")}


def decide(primary: Comparison, direction: int, guardrail_negative: bool) -> str:
    """The R2.8 decision rule."""
    toward = primary.ci_low > 0 if direction > 0 else primary.ci_high < 0
    against = primary.ci_high < 0 if direction > 0 else primary.ci_low > 0
    if toward:
        return "trade-off" if guardrail_negative else "supported"
    if against:
        return "contradicted"
    return "inconclusive"


def hypothesis_rows(results: Results, b_max: int, checkpoints: Sequence[int], resamples: int) -> tuple[list[dict[str, object]], list[Comparison]]:
    """Apply the pre-registered rule mechanically (primary: B_max, no guards)."""
    rows: list[dict[str, object]] = []
    comparisons: list[Comparison] = []
    counter = iter(range(10_000))

    def rng() -> np.random.Generator:
        return np.random.default_rng([family_seed(FAMILY_BOOTSTRAP), 1, next(counter)])

    def guardrails(arm: str) -> tuple[bool, list[Comparison]]:
        m1 = compare(results, arm, "M1_completion", "all", b_max, False, rng(), resamples)
        m2 = compare(results, arm, "M2_wrong_direction", "all", b_max, False, rng(), resamples)
        return (m1.ci_high < 0) or (m2.ci_low > 0), [m1, m2]

    for hid, arm, metric, profile, direction in HYPOTHESES:
        primary = compare(results, arm, metric, profile, b_max, False, rng(), resamples)
        negative, rails = guardrails(arm)
        comparisons += [primary, *rails]
        verdict = decide(primary, direction, negative)
        rows.append({"hypothesis": hid, "arm": arm_label(arm), "metric": metric, "profile": profile,
                     "predicted": "higher" if direction > 0 else "lower", "n": primary.n, "mean_diff": primary.mean,
                     "ci_low": primary.ci_low, "ci_high": primary.ci_high, "guardrail_negative": negative,
                     "verdict": verdict, "note": ""})
        if hid == "HR-4":
            secondary = compare(results, arm, "M5_difficulty", "advanced", b_max, False, rng(), resamples)
            comparisons.append(secondary)
            rows.append({"hypothesis": "HR-4 (secondary)", "arm": arm_label(arm), "metric": "M5_difficulty",
                         "profile": "advanced", "predicted": "higher", "n": secondary.n, "mean_diff": secondary.mean,
                         "ci_low": secondary.ci_low, "ci_high": secondary.ci_high, "guardrail_negative": negative,
                         "verdict": decide(secondary, 1, negative), "note": "secondary metric"})
    for metric in ("M1_completion", "M5_difficulty"):  # HR-5
        inter = compare(results, "B0-true", metric, "intermediate", b_max, False, rng(), resamples)
        ref = compare(results, "B0-term", metric, "intermediate", b_max, False, rng(), resamples)
        fat = compare(results, "B0-true", metric, "fatigue_sensitive", b_max, False, rng(), resamples)
        comparisons += [inter, ref, fat]
        width, ref_width = inter.ci_high - inter.ci_low, ref.ci_high - ref.ci_low
        consistent = inter.ci_low <= 0 <= inter.ci_high and width < ref_width
        rows.append({"hypothesis": f"HR-5 intermediate ({metric})", "arm": "B0-true", "metric": metric,
                     "profile": "intermediate", "predicted": "no difference", "n": inter.n, "mean_diff": inter.mean,
                     "ci_low": inter.ci_low, "ci_high": inter.ci_high, "guardrail_negative": "",
                     "verdict": "consistent" if consistent else "inconclusive",
                     "note": f"CI width {width:.4f} vs B0-term contrast width {ref_width:.4f}"})
        rows.append({"hypothesis": f"HR-5 fatigue_sensitive ({metric})", "arm": "B0-true", "metric": metric,
                     "profile": "fatigue_sensitive", "predicted": "a difference (either direction)", "n": fat.n,
                     "mean_diff": fat.mean, "ci_low": fat.ci_low, "ci_high": fat.ci_high, "guardrail_negative": "",
                     "verdict": "supported" if (fat.ci_low > 0 or fat.ci_high < 0) else "inconclusive", "note": ""})
    low_budget = min(checkpoints)
    for arm, (metric, profile) in HR7_PRIMARY.items():  # HR-7, descriptive
        early = compare(results, arm, metric, profile, low_budget, False, rng(), resamples)
        late = compare(results, arm, metric, profile, b_max, False, rng(), resamples)
        comparisons += [early, late]
        visited = [statistics.fmean(results.visited[(arm, r, b)] for r in range(results.replicates)) for b in checkpoints]
        growing = all(a < b for a, b in zip(visited, visited[1:]))
        supported = early.mean < late.mean and growing
        rows.append({"hypothesis": f"HR-7 ({arm_label(arm)})", "arm": arm_label(arm), "metric": metric, "profile": profile,
                     "predicted": "difference at B/4 below that at B_max; coverage grows", "n": late.n,
                     "mean_diff": late.mean - early.mean, "ci_low": "", "ci_high": "", "guardrail_negative": "",
                     "verdict": "supported" if supported else "not supported",
                     "note": f"diff at {low_budget}: {early.mean:.4f}; at {b_max}: {late.mean:.4f}; visited states "
                             + ", ".join(f"{v:.1f}" for v in visited) + " (descriptive)"})
    return rows, comparisons


# ----- budget rule ------------------------------------------------------------------------------------


def choose_budget(train_s_per_session: float, eval_s_per_checkpoint: float, ref_eval_s: float, calibration_s: float,
                  bootstrap_s: float, replicates: int) -> tuple[int | None, float]:
    """Largest multiple of 1200 (<= 30000) whose projected wall time is <= 18 min; None below 6000.

    Projection = (training of 7 arms x replicates x B + evaluation of 7 x replicates x 3 checkpoints +
    references 2 x replicates) / 2 workers + calibration + bootstrap.
    """
    best: int | None = None
    best_time = math.inf
    for budget in range(BUDGET_STEP, BUDGET_CAP + 1, BUDGET_STEP):
        projected = projection(budget, train_s_per_session, eval_s_per_checkpoint, ref_eval_s, calibration_s, bootstrap_s, replicates)
        if projected <= TIME_LIMIT_S:
            best, best_time = budget, projected
    if best is None or best < BUDGET_MIN:
        return None, best_time
    return best, best_time


def projection(budget: int, train_s: float, eval_s: float, ref_s: float, calibration_s: float, bootstrap_s: float,
               replicates: int) -> float:
    work = len(ARMS) * replicates * (budget * train_s + 3 * eval_s) + len(REFERENCES) * replicates * ref_s
    return work / WORKERS + calibration_s + bootstrap_s


# ----- outputs ----------------------------------------------------------------------------------------


def _csv_rows(path: Path, columns: Sequence[str], rows: Sequence[dict[str, object]]) -> None:
    """`experiments.analysis.write_csv` with its mandatory synthetic `label` column first."""
    write_csv(path, ["label", *columns], rows)


def _fmt(value: object) -> object:
    if isinstance(value, float):
        return "" if math.isnan(value) else f"{value:.6f}"
    return value


def write_outputs(out_dir: Path, jobs: list[JobResult], results: Results, settings: RunSettings,
                  hyp_rows: list[dict[str, object]], resamples: int) -> None:
    """runs.csv, learning_curves.csv, summary.csv, differences.csv, hypotheses.csv, raw/, SVGs, summary.md."""
    groups = [*ARMS, *REFERENCES]
    budgets = {name: (settings.checkpoints if name in ARMS else (0,)) for name in groups}
    run_rows: list[dict[str, object]] = []
    for job in jobs:
        for r in job.results:
            for profile in (*PROFILE_NAMES, "all"):
                counts = r.counts
                row: dict[str, object] = {"arm": arm_label(job.arm), "replicate": job.replicate, "budget": r.budget,
                                          "guards": "with" if r.guard else "without", "profile": profile}
                for metric in METRICS:
                    row[metric] = _fmt(metric_value(counts, metric, profile))
                for name in COUNT_FIELDS:
                    row[name] = _fmt(float(sum(counts[p][name] for p in PROFILE_NAMES)) if profile == "all" else counts[profile][name])
                row["visited_states"] = r.visited_states
                row["n_states"] = r.n_states
                run_rows.append(row)
    _csv_rows(out_dir / "runs.csv", list(run_rows[0].keys()), run_rows)

    summary_rows: list[dict[str, object]] = []
    counter = iter(range(100_000))
    for name in groups:
        for budget in budgets[name]:
            for guard in (False, True):
                for profile in (*PROFILE_NAMES, "all"):
                    for metric in METRICS:
                        values = [v for v in results.values(name, metric, profile, budget, guard) if v is not None]
                        rng = np.random.default_rng([family_seed(FAMILY_BOOTSTRAP), 2, next(counter)])
                        low, high = bootstrap_ci(values, rng, resamples)
                        summary_rows.append({"arm": arm_label(name), "budget": budget, "guards": "with" if guard else "without",
                                             "profile": profile, "metric": metric, "n": len(values),
                                             "mean": _fmt(statistics.fmean(values)) if values else "",
                                             "ci_low": _fmt(low), "ci_high": _fmt(high)})
    _csv_rows(out_dir / "summary.csv", list(summary_rows[0].keys()), summary_rows)
    curve_rows = [r for r in summary_rows if r["profile"] == "all" and r["guards"] == "without" and r["budget"] != 0]
    _csv_rows(out_dir / "learning_curves.csv", list(summary_rows[0].keys()), curve_rows)

    diff_rows: list[dict[str, object]] = []
    for arm in ARMS[1:]:
        for budget in settings.checkpoints:
            for guard in (False, True):
                for profile in (*PROFILE_NAMES, "all"):
                    for metric in METRICS:
                        rng = np.random.default_rng([family_seed(FAMILY_BOOTSTRAP), 3, next(counter)])
                        c = compare(results, arm, metric, profile, budget, guard, rng, resamples)
                        diff_rows.append({"arm": arm_label(arm), "versus": "B0", "budget": budget,
                                          "guards": "with" if guard else "without", "profile": profile, "metric": metric,
                                          "n": c.n, "mean_diff": _fmt(c.mean), "ci_low": _fmt(c.ci_low),
                                          "ci_high": _fmt(c.ci_high), "verdict": c.verdict})
    _csv_rows(out_dir / "differences.csv", list(diff_rows[0].keys()), diff_rows)
    _csv_rows(out_dir / "hypotheses.csv", list(hyp_rows[0].keys()), [{k: _fmt(v) for k, v in r.items()} for r in hyp_rows])

    raw = out_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for job in jobs:
        coverage = [{"budget": r.budget, "guards": "with" if r.guard else "without",
                     "visited_states": r.visited_states, "n_states": r.n_states} for r in job.results]
        payload = {"arm": arm_label(job.arm), "replicate": job.replicate, "training": job.stats,
                   "coverage": coverage, "label": SYNTHETIC}
        (raw / f"{job.arm}_r{job.replicate}.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                                                             encoding="utf-8")

    _write_plots(out_dir, results, settings, resamples)
    _write_summary_md(out_dir, results, settings, hyp_rows)


def _mean_ci(values: Sequence[float | None], key: int, resamples: int) -> tuple[float, float, float]:
    v = [x for x in values if x is not None]
    if not v:
        return (math.nan, math.nan, math.nan)
    low, high = bootstrap_ci(v, np.random.default_rng([family_seed(FAMILY_BOOTSTRAP), 4, key]), resamples)
    return statistics.fmean(v), low, high


def _write_plots(out_dir: Path, results: Results, settings: RunSettings, resamples: int) -> None:
    key = iter(range(100_000))
    for metric in ("M1_completion", "M3i_appropriate", "M4_in_band", "M5_difficulty"):
        series = []
        for arm in ARMS:
            points, band = [], []
            for budget in settings.checkpoints:
                mean, low, high = _mean_ci(results.values(arm, metric, "all", budget, False), next(key), resamples)
                points.append((float(budget), mean))
                band.append((float(budget), low, high))
            series.append(Series(arm_label(arm), points, band, dashed=arm == "BO"))
        write_svg(out_dir / f"curve_{metric}.svg", line_chart(
            f"Learning curve, {metric} (all profiles, without guards)", "training sessions", metric, series,
            note=SYNTHETIC + "; 95% bootstrap CI over replicates; BO is an oracle (not deployable)"))
    b_max = max(settings.checkpoints)
    for metric in ("M1_completion", "M3i_appropriate", "M4_in_band", "M5_difficulty"):
        groups = []
        for arm in (*ARMS, *REFERENCES):
            budget = b_max if arm in ARMS else 0
            values, intervals = [], []
            for profile in PROFILE_NAMES:
                mean, low, high = _mean_ci(results.values(arm, metric, profile, budget, False), next(key), resamples)
                values.append(mean)
                intervals.append((low, high))
            groups.append(BarGroup(arm_label(arm), values, intervals))
        write_svg(out_dir / f"bars_{metric}.svg", bar_chart(
            f"{metric} per profile at B_max = {b_max} (without guards)", metric, list(PROFILE_NAMES), groups,
            note=SYNTHETIC + "; BO is an oracle (not deployable)"))
    series = []
    for arm in ARMS:
        points = [(float(b), statistics.fmean(results.visited[(arm, r, b)] for r in range(results.replicates)))
                  for b in settings.checkpoints]
        series.append(Series(arm_label(arm), points, dashed=arm == "BO"))
    write_svg(out_dir / "coverage.svg", line_chart("Coverage: states with >= 1 real update", "training sessions",
                                                   "states", series, note=SYNTHETIC))


def _write_summary_md(out_dir: Path, results: Results, settings: RunSettings, hyp_rows: list[dict[str, object]]) -> None:
    b_max = max(settings.checkpoints)
    lines = [f"# State-representation experiment (ALG-001 Cycle 2) - {SYNTHETIC}", "",
             f"B_max = {b_max}, checkpoints {list(settings.checkpoints)}, replicates {results.replicates}, "
             "evaluation without guards (primary). Means over replicates; CIs in summary.csv.", "",
             "| arm | " + " | ".join(m for m in METRICS) + " |", "|---|" + "---|" * len(METRICS)]
    for arm in (*ARMS, *REFERENCES):
        budget = b_max if arm in ARMS else 0
        cells = []
        for metric in METRICS:
            v = [x for x in results.values(arm, metric, "all", budget, False) if x is not None]
            cells.append(f"{statistics.fmean(v):.3f}" if v else "-")
        lines.append(f"| {arm_label(arm)} | " + " | ".join(cells) + " |")
    lines += ["", "| hypothesis | arm | metric | profile | mean diff | CI | verdict |", "|---|---|---|---|---|---|---|"]
    for r in hyp_rows:
        ci = f"[{_fmt(r['ci_low'])}, {_fmt(r['ci_high'])}]" if r["ci_low"] != "" else "-"
        lines.append(f"| {r['hypothesis']} | {r['arm']} | {r['metric']} | {r['profile']} | {_fmt(r['mean_diff'])} | {ci} | {r['verdict']} |")
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ----- CLI --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class RunOutcome:
    """What `run` returns: stopped by the budget rule, or B_max, replicates and the hypothesis rows."""

    stopped: bool
    b_max: int = 0
    replicates: int = 0
    hypotheses: tuple[dict[str, object], ...] = ()
    message: str = ""


def _map(function: Callable[[tuple[str, int, RunSettings]], JobResult],
         jobs: list[tuple[str, int, RunSettings]], workers: int) -> list[JobResult]:
    if workers <= 1:
        return [function(job) for job in jobs]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(function, jobs))


def run(out_dir: Path, quick: bool, budget_override: int | None = None) -> RunOutcome:
    """Calibration -> pilot and budget rule -> config.json -> full run -> outputs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    timing: list[dict[str, object]] = []
    t0 = time.perf_counter()

    def mark(stage: str, seconds: float) -> None:
        timing.append({"stage": stage, "seconds": f"{seconds:.3f}", "elapsed": f"{time.perf_counter() - t0:.3f}",
                       "wall_clock": time.strftime("%Y-%m-%dT%H:%M:%S")})

    course_sessions = 5 if quick else COURSE_SESSIONS
    eval_courses = 1 if quick else EVALUATION_COURSES
    calibration_courses = 1 if quick else CALIBRATION_COURSES
    started = time.perf_counter()
    cut_points, z_values = calibrate_cut_points(calibration_courses, course_sessions)
    calibration_s = time.perf_counter() - started
    mark("calibration", calibration_s)
    _csv_rows(out_dir / "calibration.csv", ["index", "z"], [{"index": i, "z": f"{z:.6f}"} for i, z in enumerate(z_values)])

    pilot: dict[str, object] = {}
    replicates = 1 if quick else REPLICATES
    if quick:
        b_max = budget_override or 24
        projected = math.nan
    else:
        per_session, eval_times = [], []
        for arm in ("B0", "BO"):
            s = time.perf_counter()
            saved, _ = train_arm(arm, family_seed(FAMILY_TRAINING, 0), PILOT_SESSIONS, (PILOT_SESSIONS,), cut_points)
            per_session.append((time.perf_counter() - s) / PILOT_SESSIONS)
            s = time.perf_counter()
            player = agent_player(arm, saved[0].q_table, cut_points)
            for guard in (False, True):
                evaluate(player, family_seed(FAMILY_EVALUATION, 0), guard, eval_courses, course_sessions, saved[0].update_counts)
            eval_times.append(time.perf_counter() - s)
        train_s, eval_s = max(per_session), max(eval_times)
        ref_s = eval_s  # references cost about one checkpoint evaluation (no update counts)
        bootstrap_s = 30.0  # allowance for the CSV/bootstrap stage (measured in timing.csv)
        b_max_or_none, projected = choose_budget(train_s, eval_s, ref_s, calibration_s, bootstrap_s, REPLICATES)
        if budget_override is not None:
            b_max_or_none = budget_override
        pilot = {"pilot_sessions": PILOT_SESSIONS, "train_s_per_session": {"B0": per_session[0], "BO": per_session[1]},
                 "eval_s_per_checkpoint_both_gates": {"B0": eval_times[0], "BO": eval_times[1]},
                 "projection_inputs": {"train_s": train_s, "eval_s": eval_s, "ref_s": ref_s,
                                       "calibration_s": calibration_s, "bootstrap_s": bootstrap_s, "workers": WORKERS}}
        mark("pilot", sum(per_session) * PILOT_SESSIONS + sum(eval_times))
        if b_max_or_none is None:
            pilot["stop"] = f"B_max below {BUDGET_MIN} under the {TIME_LIMIT_S / 60:.0f}-minute projection: not run (PLAN R2.5)"
            (out_dir / "config.json").write_text(json.dumps({"pilot": pilot, "label": SYNTHETIC}, indent=2) + "\n", encoding="utf-8")
            _csv_rows(out_dir / "timing.csv", list(timing[0].keys()), timing)
            return RunOutcome(stopped=True, message=str(pilot["stop"]))
        b_max = b_max_or_none
        if b_max == BUDGET_CAP and projection(BUDGET_CAP, train_s, eval_s, ref_s, calibration_s, bootstrap_s, REPLICATES_IF_FAST) <= TIME_LIMIT_S:
            replicates = REPLICATES_IF_FAST
        projected = projection(b_max, train_s, eval_s, ref_s, calibration_s, bootstrap_s, replicates)
    checkpoints = (b_max // 4, b_max // 2, b_max)
    settings = RunSettings(b_max, checkpoints, cut_points, eval_courses, course_sessions, PLANNING_STEPS)
    resamples = 200 if quick else RESAMPLES
    config_payload = {
        "label": SYNTHETIC, "plan": "workflow/tasks/ALG-001/PLAN.md Revision 2 (R2.3-R2.9)", "decision": "D-075 (Proposed)",
        "arms": {arm: {"label": arm_label(arm), "boundary": ARM_BOUNDARY[arm].value,
                       "n_states": make_encoder(arm, experiment_training_config().difficulty, cut_points).n_states}
                 for arm in ARMS},
        "oracle": "BO reads the simulator profile: NOT DEPLOYABLE, upper bound on the value of patient-type information",
        "boundary_convention": "D-052 bootstrap state keeps the last set's p, z and p_{t-1}; decision index t = 1",
        "cut_points": {"c1": cut_points[0], "c2": cut_points[1], "n_values": len(z_values),
                       "source": "tertiles of z_t (t >= 2) under fixed_start and rule_baseline, calibration family 11"},
        "budget": {"B_max": b_max, "checkpoints": list(checkpoints), "rule": "largest multiple of 1200 <= 30000 "
                   "with projected wall time <= 18 min (2 workers); stop if < 6000", "projected_s": projected,
                   "pilot": pilot, "quick": quick},
        "seeds": {"master": MASTER_SEED, "training": {r: family_seed(FAMILY_TRAINING, r) for r in range(replicates)},
                  "evaluation": {r: family_seed(FAMILY_EVALUATION, r) for r in range(replicates)},
                  "calibration": family_seed(FAMILY_CALIBRATION), "bootstrap": family_seed(FAMILY_BOOTSTRAP),
                  "derivation": "int(SeedSequence(2026, spawn_key=(family, *keys)).generate_state(1)[0]); "
                                "training streams = make_streams(seed)"},
        "replicates": replicates,
        "evaluation": {"courses_per_profile": eval_courses, "sessions_per_course": course_sessions,
                       "primary": "frozen greedy, gate WITHOUT guards", "secondary": "gate WITH the D-048/D-055 guards",
                       "references": list(REFERENCES)},
        "learner": {"agent": "Dyna-Q", "planning_steps": PLANNING_STEPS, "model": "LAST_OBSERVATION", "alpha": 0.1,
                    "gamma": 0.9, "epsilon": "spec_example_config", "reward": "spec (D-050)", "training_guard": False},
        "metrics": list(METRICS), "resamples": resamples,
        "hypotheses": [list(h) for h in HYPOTHESES] + ["HR-5 (B0-true vs B0; M1 and M5; intermediate/fatigue_sensitive)",
                                                         "HR-7 (B/4 vs B_max, coverage)"],
        "decision_rule": "PLAN R2.8, applied by hypothesis_rows()",
    }
    (out_dir / "config.json").write_text(json.dumps(config_payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    mark("config.json written", 0.0)

    workers = 1 if quick else WORKERS
    started = time.perf_counter()
    jobs = _map(run_job, [(arm, r, settings) for r in range(replicates) for arm in ARMS], workers)
    jobs += _map(run_reference_job, [(name, r, settings) for r in range(replicates) for name in REFERENCES], workers)
    mark("training and evaluation", time.perf_counter() - started)
    for job in jobs:
        mark(f"job {job.arm} r{job.replicate} train", job.train_s)
        mark(f"job {job.arm} r{job.replicate} eval", job.eval_s)
    started = time.perf_counter()
    results = Results(jobs, replicates)
    hyp_rows, _ = hypothesis_rows(results, b_max, checkpoints, resamples)
    write_outputs(out_dir, jobs, results, settings, hyp_rows, resamples)
    mark("statistics and outputs", time.perf_counter() - started)
    mark("total", time.perf_counter() - t0)
    _csv_rows(out_dir / "timing.csv", list(timing[0].keys()), timing)
    return RunOutcome(stopped=False, b_max=b_max, replicates=replicates, hypotheses=tuple(hyp_rows))


def main(argv: Sequence[str] | None = None) -> int:
    use_utf8_output()
    parser = argparse.ArgumentParser(description="ALG-001 Cycle 2 state-representation experiment [SIM] (opt-in).")
    parser.add_argument("--quick", action="store_true", help="tiny smoke run (1 replicate, tiny budget), for tests")
    parser.add_argument("--out-dir", type=Path, default=Path("results/alg001/state_representation"))
    parser.add_argument("--budget", type=int, default=None, help="override B_max (quick mode or diagnostics only)")
    args = parser.parse_args(argv)
    outcome = run(args.out_dir, args.quick, args.budget)
    if outcome.stopped:
        print(outcome.message)
        return 2
    print(f"B_max = {outcome.b_max}, replicates = {outcome.replicates} ({SYNTHETIC})")
    for row in outcome.hypotheses:
        print(f"{row['hypothesis']}: {row['verdict']} (mean diff {_fmt(row['mean_diff'])}, CI [{_fmt(row['ci_low'])}, {_fmt(row['ci_high'])}])")
    print(f"outputs: {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
