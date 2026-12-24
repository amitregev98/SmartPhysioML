"""Frozen-policy evaluation protocol (DEV-008, D-040 Proposed).

SIMULATION-ONLY and EXPERIMENTAL. Nothing here is a clinical protocol, and a number
produced by an evaluation is not a clinical result.

Why a separate evaluation: while an agent trains, its behaviour is mostly random
(epsilon stays near 0.9), so the training reward says little about what it has learned.
To judge a learned policy it is frozen and played on fresh synthetic patients:

- no `learn`, no `select_action`, no `decay_epsilon`, no `plan`: the agent is only read
  (`greedy_action`, deterministic, lowest index wins ties, no generator is touched);
- every evaluation session gets its OWN `SyntheticPatient` with its OWN generator, keyed by
  (master seed, family, profile, replicate, session). Two methods evaluated on session k
  therefore see the same session capacity and the same random numbers for set 1.
  Honest limit (DEV-004 review R-2): after the actions of two methods differ, the number of
  repetitions per set differs and the same random numbers are consumed by different
  repetitions, so pairing inside a session is exact for the first set only.

Key scheme (one scheme for the whole experiment; see `docs/EXPERIMENTS.md`):

    family TRAIN = 0, EVAL = 1, CHECKPOINT = 2, BOOTSTRAP = 3
    seed_sequence(master, family, *keys) = SeedSequence(master, spawn_key=(family, *keys))

The evaluation patient of a checkpoint or of the final evaluation is the patient as it would
be in its next session (`profile_at_session`): after c training sessions its session index
is n = c.
"""

from collections.abc import Sequence
from typing import Protocol

import numpy as np

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState
from backend.core.transitions import apply_action
from backend.rl.episode import make_transition
from backend.rl.q_learning import QLearningAgent
from backend.rl.spaces import StateSpace, action_at
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PatientProfile, profile_at_session
from backend.training.reward_dispatch import advance_reference, initial_reference, step_reward
from backend.training.runner import (
    EpisodeLog,
    SessionPatient,
    StepRecord,
    TrainingConfig,
    reward_outcome_of,
    selection_mask,
)

# Families of the seed key scheme.
FAMILY_TRAIN = 0
FAMILY_EVAL = 1
FAMILY_CHECKPOINT = 2
FAMILY_BOOTSTRAP = 3


class EvaluationPolicy(Protocol):
    """A frozen decision rule: proposes an action from what the runner may show it."""

    def propose(
        self,
        state: DifficultyState,
        mask: np.ndarray,
        last_observation: object,
        context: SafetyContext,
    ) -> Action:
        """Propose an action. `last_observation` is the observation of the set just played."""
        ...


class FixedPolicy:
    """Never changes the difficulty (always proposes KEEP)."""

    def propose(
        self,
        state: DifficultyState,
        mask: np.ndarray,
        last_observation: object,
        context: SafetyContext,
    ) -> Action:
        return Action.KEEP


class GreedyAgentPolicy:
    """The greedy policy of a trained agent. Reads the Q-table only; never changes the agent."""

    def __init__(self, agent: QLearningAgent, space: StateSpace) -> None:
        self._agent = agent
        self._space = space

    def propose(
        self,
        state: DifficultyState,
        mask: np.ndarray,
        last_observation: object,
        context: SafetyContext,
    ) -> Action:
        # greedy_action is deterministic and draws nothing from any generator.
        return action_at(self._agent.greedy_action(self._space.index_of(state), mask))


def run_policy_episode(
    policy: EvaluationPolicy,
    patient: SessionPatient,
    gate: SafetyGate,
    config: TrainingConfig,
    episode: int,
    *,
    space: StateSpace | None = None,
) -> EpisodeLog:
    """Play one session with a frozen policy: the same loop as `run_episode`, without learning.

    Timing, masks, gate review, transition, reward and `StepRecord` fields are the same as in
    `run_episode` (an equivalence test checks this field by field). Differences: nothing is
    learned, epsilon is not decayed, and `StepRecord.epsilon` is 0.0.
    """
    space = space if space is not None else StateSpace(config.difficulty)
    n_sets = config.sets_per_session

    patient.start_session()
    state = config.initial_state
    first = patient.perform_set(config.difficulty.settings_for(state))
    if first.observation.early_termination:
        return EpisodeLog(episode=episode, first_set_quit=True, steps=())

    last_observation: object = first.observation
    last_accuracy = first.observation.target_accuracy
    reference = initial_reference(config, first.observation)
    steps: list[StepRecord] = []
    for t in range(1, n_sets):
        # The accuracy of the set just played reaches the gate (D-048, D-055; AUD-002 B-02).
        context = SafetyContext(completed_sets=t, last_target_accuracy=last_accuracy)
        mask = selection_mask(state, context, gate, config, config.mask_mode)
        state_index = space.index_of(state)

        proposed = policy.propose(state, mask, last_observation, context)
        decision = gate.review(state, proposed, context)
        executed = decision.executed_action
        next_state = apply_action(state, executed, config.difficulty)

        played = patient.perform_set(config.difficulty.settings_for(next_state))
        observation = played.observation
        transition = make_transition(
            state,
            executed,
            config.difficulty,
            next_set_number=t + 1,
            sets_per_session=n_sets,
            patient_stopped_early=observation.early_termination,
            safety_stop=False,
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
        steps.append(
            StepRecord(
                episode=episode,
                decision=t,
                state=state,
                state_index=state_index,
                epsilon=0.0,
                proposed_action=proposed,
                executed_action=executed,
                overridden=decision.overridden,
                override_reasons=decision.reasons,
                next_state=next_state,
                next_state_index=space.index_of(next_state),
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
        last_observation = observation
        last_accuracy = observation.target_accuracy
    return EpisodeLog(episode=episode, first_set_quit=False, steps=tuple(steps))


def seed_sequence(master_seed: int, family: int, *keys: int) -> np.random.SeedSequence:
    """`SeedSequence(master_seed, spawn_key=(family, *keys))`: the one key scheme of DEV-008."""
    return np.random.SeedSequence(master_seed, spawn_key=(family, *keys))


def training_seed(master_seed: int, profile_index: int, replicate: int) -> int:
    """Seed of the training streams of one (profile, replicate); shared by all methods and rewards."""
    return int(seed_sequence(master_seed, FAMILY_TRAIN, profile_index, replicate).generate_state(1)[0])


def session_generator(
    master_seed: int, family: int, profile_index: int, replicate: int, session: int
) -> np.random.Generator:
    """Generator of evaluation session `session`. Independent of method, reward and loop order."""
    return np.random.default_rng(seed_sequence(master_seed, family, profile_index, replicate, session))


def evaluate_policy(
    policy: EvaluationPolicy,
    profile: PatientProfile,
    gate: SafetyGate,
    config: TrainingConfig,
    *,
    master_seed: int,
    family: int,
    profile_index: int,
    replicate: int,
    sessions: int,
    session_index: int,
) -> tuple[EpisodeLog, ...]:
    """Play `sessions` independent sessions with a frozen policy.

    Session k uses a fresh patient of `profile_at_session(profile, session_index)` with the
    generator `session_generator(master_seed, family, profile_index, replicate, k)`.
    """
    space = StateSpace(config.difficulty)
    evaluated = profile_at_session(profile, session_index)
    logs = []
    for k in range(sessions):
        generator = session_generator(master_seed, family, profile_index, replicate, k)
        patient = SyntheticPatient(evaluated, generator)
        logs.append(run_policy_episode(policy, patient, gate, config, k, space=space))
    return tuple(logs)


def greedy_path(
    agent: QLearningAgent,
    config: TrainingConfig,
    gate: SafetyGate,
    space: StateSpace,
    *,
    last_target_accuracies: Sequence[float | None] | None = None,
) -> tuple[DifficultyState, ...]:
    """The N states of the greedy difficulty path from the initial state (difficulty only, no patient).

    Under Model A the greedy policy depends on the state only and transitions are
    deterministic, so with a gate whose permitted actions do not depend on the accuracy (the
    default: level bounds only) a frozen policy plays this same difficulty sequence in every
    session that is not cut short by a quit. With the accuracy guards (D-048, D-055) the mask,
    and therefore the greedy action, depends on the accuracy of the set just played, so the
    sequence can differ between sessions (ALG-001 F-18).

    No patient is played, so no set accuracy exists. `last_target_accuracies[t - 1]` is the
    accuracy given to the safety context at decision t (the accuracy of set t); it must hold
    at least N - 1 values. With None (the default) every context carries no accuracy, so
    accuracy-based constraints (D-048, D-055) permit everything: the path then describes the
    gate WITHOUT those guards (INT-001, AUD-002 B-02; state it when reporting such a path).
    """
    n_decisions = config.sets_per_session - 1
    if last_target_accuracies is not None and len(last_target_accuracies) < n_decisions:
        raise ValueError(
            f"last_target_accuracies needs at least {n_decisions} values, got {len(last_target_accuracies)}"
        )
    state = config.initial_state
    path = [state]
    for t in range(1, config.sets_per_session):
        accuracy = None if last_target_accuracies is None else last_target_accuracies[t - 1]
        context = SafetyContext(completed_sets=t, last_target_accuracy=accuracy)
        mask = selection_mask(state, context, gate, config, config.mask_mode)
        action = action_at(agent.greedy_action(space.index_of(state), mask))
        state = apply_action(state, action, config.difficulty)
        path.append(state)
    return tuple(path)
