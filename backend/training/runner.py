"""Training runner: one episode = one session of N sets (DEV-006, D-036, D-037, D-038).

SIMULATION-ONLY and EXPERIMENTAL. Nothing here is a clinical protocol.

Timing of one episode (decision per set, MDP_DESIGN section 8):

    set 1 is played at the initial difficulty s_1 (no decision, nothing is learned);
    for t = 1 .. N-1:
        the agent PROPOSES an action a_p in state s_t (among the allowed actions),
        the safety gate returns the EXECUTED action a_x (it has the final say),
        s_{t+1} = f(s_t, a_x) is played as set t+1,
        the reward r_t is computed from the observation of set t+1,
        the agent learns from (s_t, a_x, r_t, s_{t+1}).

The update uses the EXECUTED action and the reward of the set it produced (D-037; the
open question Q-6 is whether to learn from the proposed action instead). The proposed
action and the override reasons are only logged.

Which actions the agent may choose and bootstrap over (the "selection mask"):

- `MaskMode.PERMITTED` (default): the actions permitted by the safety gate in that state.
- `MaskMode.VALID` (experimental): every action valid in the level range; the gate may
  then override a proposal, and the replaced action (KEEP) is the one that is learned.

What the agent receives: integers, one float, two booleans and boolean arrays. The runner
reads only the `observation` of a played set, never any hidden simulator data.

Since INT-001 (AUD-002 B-01, B-02) the loop gives the safety context the observable target
accuracy of the set just played (`SafetyContext.last_target_accuracy`), so accuracy-based
constraints (D-048, D-055) are enforced here too, and the reward receives
`difficulty_changed = (executed action is not KEEP)`, so an optional change cost (D-050) is
charged. With the default gate (no accuracy-based constraint) and the default change cost 0
both are no-ops and every result is unchanged.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

import numpy as np

from backend.core.actions import Action
from backend.core.difficulty import DifficultyConfig, DifficultyState, ExerciseSettings
from backend.core.transitions import apply_action, valid_actions
from backend.reward import ObservedSetPerformance, RewardConfig, RewardOutcome, RewardStrategy
from backend.rl.episode import StepOutcome, TerminationReason, TransitionResult, make_transition
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_at, action_index, action_mask
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.training.reward_dispatch import advance_reference, initial_reference, step_reward


class MaskMode(Enum):
    """Which actions the agent may select and bootstrap over."""

    PERMITTED = "permitted"  # default: gate.permitted_actions(state, context)
    VALID = "valid"  # experimental (Q-6 study): valid_actions(state); the gate may override


class EpsilonDecayTrigger(Enum):
    """When the exploration rate is decayed."""

    SUCCESSFUL_EPISODE = "successful_episode"  # default (Tsiakas 2015, section 6): after SESSION_COMPLETED
    EVERY_EPISODE = "every_episode"


@dataclass(frozen=True)
class TrainingConfig:
    """Everything the runner needs besides the agent, the patient and the gate."""

    difficulty: DifficultyConfig
    reward: RewardConfig
    initial_state: DifficultyState  # same start every session (Tsiakas 2015) [SIM value]
    sets_per_session: int  # N >= 2 [SIM]
    episodes: int  # >= 1
    mask_mode: MaskMode = MaskMode.PERMITTED
    epsilon_decay_trigger: EpsilonDecayTrigger = EpsilonDecayTrigger.SUCCESSFUL_EPISODE
    # Experimental, non-default reward strategy (DEV-009, D-064). None = the default reward.
    reward_strategy: RewardStrategy | None = None

    def __post_init__(self) -> None:
        if self.reward_strategy is not None:
            if not isinstance(self.reward_strategy, RewardStrategy):
                raise TypeError(f"reward_strategy must be a RewardStrategy or None, got {self.reward_strategy!r}")
            if self.reward_strategy.base != self.reward:
                raise ValueError("reward_strategy.base must equal TrainingConfig.reward (one source of base weights)")
        for name, value in (("sets_per_session", self.sets_per_session), ("episodes", self.episodes)):
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"{name} must be an int, got {value!r}")
        if self.sets_per_session < 2:
            raise ValueError(f"sets_per_session must be >= 2, got {self.sets_per_session}")
        if self.episodes < 1:
            raise ValueError(f"episodes must be >= 1, got {self.episodes}")
        if not isinstance(self.mask_mode, MaskMode):
            raise TypeError(f"mask_mode must be a MaskMode, got {self.mask_mode!r}")
        if not isinstance(self.epsilon_decay_trigger, EpsilonDecayTrigger):
            raise TypeError(f"epsilon_decay_trigger must be an EpsilonDecayTrigger, got {self.epsilon_decay_trigger!r}")
        self.difficulty.validate_state(self.initial_state)


class LearningAgent(Protocol):
    """What the runner needs from an agent (QLearningAgent now, Dyna-Q in DEV-007)."""

    @property
    def n_states(self) -> int: ...

    @property
    def n_actions(self) -> int: ...

    @property
    def epsilon(self) -> float: ...

    def select_action(self, state: int, mask: np.ndarray) -> int: ...

    def learn(
        self,
        state: int,
        action: int,
        reward: float,
        next_state: int,
        next_mask: np.ndarray | None,
        *,
        terminal: bool,
        truncated: bool,
    ) -> None: ...

    def decay_epsilon(self) -> None: ...


class HasObservation(Protocol):
    """A played set; the runner reads only its `observation`."""

    @property
    def observation(self) -> ObservedSetPerformance: ...


class SessionPatient(Protocol):
    """A patient that plays sets (`SyntheticPatient` satisfies it)."""

    def start_session(self) -> None: ...

    def perform_set(self, settings: ExerciseSettings) -> HasObservation: ...


@dataclass(frozen=True)
class StepRecord:
    """One decision step. Scalars, enums and tuples only, so records compare with ==."""

    episode: int
    decision: int  # t = 1 .. N-1: the decision taken after set t
    state: DifficultyState
    state_index: int
    epsilon: float  # exploration rate used for this decision
    proposed_action: Action
    executed_action: Action
    overridden: bool
    override_reasons: tuple[str, ...]
    next_state: DifficultyState
    next_state_index: int
    observation: ObservedSetPerformance  # observable result of set t+1 (kept for later analysis)
    reward_outcome: RewardOutcome
    reward: float
    terminal: bool
    truncated: bool


@dataclass(frozen=True)
class EpisodeLog:
    """One session. `steps` is empty if the patient quit during set 1 (nothing to learn)."""

    episode: int
    first_set_quit: bool
    steps: tuple[StepRecord, ...]

    @property
    def total_reward(self) -> float:
        """Sum of the step rewards (exact summation)."""
        return math.fsum(step.reward for step in self.steps)

    @property
    def outcome(self) -> RewardOutcome | None:
        """Outcome of the last step, or None for a first-set quit."""
        return self.steps[-1].reward_outcome if self.steps else None


@dataclass(frozen=True)
class TrainingLog:
    """All episodes of a run and a few counters.

    `real_steps` and `planning_updates` are PER-RUN counts (the change of the agent's
    counters during this `run_training` call), not the agent's lifetime totals.
    """

    episodes: tuple[EpisodeLog, ...]
    real_steps: int
    planning_updates: int
    override_count: int
    safety_stop_count: int


@dataclass(frozen=True)
class TrainingStreams:
    """Independent random generators, one per purpose (D-038)."""

    patient: np.random.Generator
    exploration: np.random.Generator
    planning: np.random.Generator


def make_streams(seed: int) -> TrainingStreams:
    """Three independent generators from one seed: `SeedSequence(seed).spawn(3)`.

    Index 0 drives the patient, 1 the exploration of the agent, 2 the planning of
    Dyna-Q (unused by plain Q-Learning). Separate streams mean that adding a planning
    draw never changes the patient's random numbers.
    """
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise TypeError(f"seed must be an int, got {seed!r}")
    if seed < 0:
        raise ValueError(f"seed must be >= 0, got {seed}")
    patient_seed, exploration_seed, planning_seed = np.random.SeedSequence(seed).spawn(3)
    return TrainingStreams(
        patient=np.random.default_rng(patient_seed),
        exploration=np.random.default_rng(exploration_seed),
        planning=np.random.default_rng(planning_seed),
    )


def reward_outcome_of(step: TransitionResult) -> RewardOutcome:
    """Map the episode outcome of a step to the outcome the reward understands (MDP_DESIGN section 10)."""
    if step.outcome is StepOutcome.CONTINUE:
        return RewardOutcome.CONTINUE
    if step.outcome is StepOutcome.SESSION_COMPLETED:
        return RewardOutcome.SESSION_COMPLETED
    if step.termination_reason is TerminationReason.PATIENT_QUIT:
        return RewardOutcome.PATIENT_QUIT
    return RewardOutcome.SAFETY_STOP


def selection_mask(
    state: DifficultyState,
    context: SafetyContext,
    gate: SafetyGate,
    config: TrainingConfig,
    mode: MaskMode,
) -> np.ndarray:
    """Boolean mask of the actions the agent may select and bootstrap over in `state`."""
    return _state_mask(state, context, gate, config.difficulty, mode)


def _state_mask(
    state: DifficultyState,
    context: SafetyContext,
    gate: SafetyGate,
    difficulty: DifficultyConfig,
    mode: MaskMode,
) -> np.ndarray:
    """Mask of one state for the given mode (shared by `selection_mask` and `mask_table`)."""
    if mode is MaskMode.PERMITTED:
        actions = gate.permitted_actions(state, context)
    elif mode is MaskMode.VALID:
        actions = valid_actions(state, difficulty)
    else:
        raise TypeError(f"mode must be a MaskMode, got {mode!r}")
    mask = action_mask(actions)
    if not mask[action_index(Action.KEEP)]:
        # KEEP is valid everywhere and every constraint must permit it; this guards the invariant.
        raise RuntimeError("KEEP is not allowed in the selection mask")
    return mask


def mask_table(space: StateSpace, gate: SafetyGate, context: SafetyContext, mode: MaskMode) -> np.ndarray:
    """Selection masks of all states, shape (n_states, n_actions). Used for reporting."""
    table = np.zeros((space.size, NUMBER_OF_ACTIONS), dtype=bool)
    for index, state in enumerate(space):
        table[index] = _state_mask(state, context, gate, space.config, mode)
    return table


def run_episode(
    agent: LearningAgent,
    patient: SessionPatient,
    gate: SafetyGate,
    config: TrainingConfig,
    episode: int,
    *,
    safety_stop_rule: Callable[[int, DifficultyState], bool] | None = None,
) -> EpisodeLog:
    """Play and learn from one session.

    `safety_stop_rule(next_set_number, next_state)` is a test and simulation hook for the
    truncation path only. No stopping rule exists or is approved; the default None never stops.
    """
    space = StateSpace(config.difficulty)
    n_sets = config.sets_per_session

    patient.start_session()
    state = config.initial_state
    # Set 1: played at the initial difficulty. There is no decision before it, so nothing is learned.
    first = patient.perform_set(config.difficulty.settings_for(state))
    if first.observation.early_termination:
        if config.epsilon_decay_trigger is EpsilonDecayTrigger.EVERY_EPISODE:
            agent.decay_epsilon()
        return EpisodeLog(episode=episode, first_set_quit=True, steps=())

    reference = initial_reference(config, first.observation)  # history score; None unless a strategy uses it
    # The observable accuracy of the set just played goes to the safety context, so constraints
    # that need it (D-048, D-055) are applied here as in the Model B runner (INT-001, AUD-002 B-02).
    last_accuracy = first.observation.target_accuracy
    steps: list[StepRecord] = []
    for t in range(1, n_sets):  # decision t is taken after set t
        context = SafetyContext(completed_sets=t, last_target_accuracy=last_accuracy)
        mask = selection_mask(state, context, gate, config, config.mask_mode)
        state_index = space.index_of(state)
        epsilon = agent.epsilon

        # The agent proposes; the gate has the final say.
        proposed = action_at(agent.select_action(state_index, mask))
        decision = gate.review(state, proposed, context)
        executed = decision.executed_action
        next_state = apply_action(state, executed, config.difficulty)  # s' = f(s, a_executed)

        # Play set t+1 at the new difficulty.
        played = patient.perform_set(config.difficulty.settings_for(next_state))
        observation = played.observation
        stop = safety_stop_rule(t + 1, next_state) if safety_stop_rule is not None else False
        transition = make_transition(
            state,
            executed,
            config.difficulty,
            next_set_number=t + 1,
            sets_per_session=n_sets,
            patient_stopped_early=observation.early_termination,
            safety_stop=stop,
        )
        outcome = reward_outcome_of(transition)
        reward = step_reward(
            config,
            observation=observation,
            outcome=outcome,
            state=state,
            next_state=next_state,
            reference=reference,
            difficulty_changed=executed is not Action.KEEP,  # D-050 change cost (AUD-002 B-01)
        )

        # Mask of the next state, exactly as the agent will see it at the next decision.
        # A terminal step has no next decision and no bootstrap, so it gets None.
        if transition.is_terminal:
            next_mask = None
        else:
            next_context = SafetyContext(completed_sets=t + 1, last_target_accuracy=observation.target_accuracy)
            next_mask = selection_mask(next_state, next_context, gate, config, config.mask_mode)
        next_index = space.index_of(next_state)
        agent.learn(
            state_index,
            action_index(executed),
            reward,
            next_index,
            next_mask,
            terminal=transition.is_terminal,
            truncated=transition.is_truncated,
        )
        steps.append(
            StepRecord(
                episode=episode,
                decision=t,
                state=state,
                state_index=state_index,
                epsilon=epsilon,
                proposed_action=proposed,
                executed_action=executed,
                overridden=decision.overridden,
                override_reasons=decision.reasons,
                next_state=next_state,
                next_state_index=next_index,
                observation=observation,
                reward_outcome=outcome,
                reward=reward,
                terminal=transition.is_terminal,
                truncated=transition.is_truncated,
            )
        )
        if transition.ends_episode:
            break
        reference = advance_reference(config, reference, observation)
        state = next_state
        last_accuracy = observation.target_accuracy

    last_outcome = steps[-1].reward_outcome
    if config.epsilon_decay_trigger is EpsilonDecayTrigger.EVERY_EPISODE or (
        last_outcome is RewardOutcome.SESSION_COMPLETED
    ):
        agent.decay_epsilon()
    return EpisodeLog(episode=episode, first_set_quit=False, steps=tuple(steps))


def _check_strategy_discount(agent: LearningAgent, config: TrainingConfig) -> None:
    """A strategy with a `discount` (C4) must use the learner's discount (D-064).

    The check runs only where the agent exposes `config.discount` (both agents do); an agent
    that exposes none is not checked.
    """
    strategy_discount = getattr(config.reward_strategy, "discount", None)
    agent_discount = getattr(getattr(agent, "config", None), "discount", None)
    if strategy_discount is None or agent_discount is None:
        return
    if strategy_discount != agent_discount:
        raise ValueError(
            f"reward strategy discount {strategy_discount!r} differs from the agent's discount {agent_discount!r}"
        )


def run_training(
    agent: LearningAgent,
    patient: SessionPatient,
    gate: SafetyGate,
    config: TrainingConfig,
    *,
    safety_stop_rule: Callable[[int, DifficultyState], bool] | None = None,
) -> TrainingLog:
    """Run `config.episodes` sessions with the SAME patient object (it improves with sessions)."""
    space = StateSpace(config.difficulty)
    if agent.n_states != space.size:
        raise ValueError(f"agent has {agent.n_states} states, the configuration has {space.size}")
    if agent.n_actions != NUMBER_OF_ACTIONS:
        raise ValueError(f"agent has {agent.n_actions} actions, expected {NUMBER_OF_ACTIONS}")

    _check_strategy_discount(agent, config)

    # The agent's counters are running totals over its whole life. A reused agent (DEV-008)
    # must not leak earlier runs into this log, so the log reports the DIFFERENCE of this run.
    real_before = int(getattr(agent, "real_steps", 0))
    planning_before = int(getattr(agent, "planning_updates", 0))
    logs = tuple(
        run_episode(agent, patient, gate, config, episode, safety_stop_rule=safety_stop_rule)
        for episode in range(config.episodes)
    )
    steps = [step for log in logs for step in log.steps]
    return TrainingLog(
        episodes=logs,
        # An agent without counters (a test double) falls back to the number of logged steps.
        real_steps=int(getattr(agent, "real_steps", real_before + len(steps))) - real_before,
        planning_updates=int(getattr(agent, "planning_updates", 0)) - planning_before,
        override_count=sum(step.overridden for step in steps),
        safety_stop_count=sum(step.reward_outcome is RewardOutcome.SAFETY_STOP for step in steps),
    )
