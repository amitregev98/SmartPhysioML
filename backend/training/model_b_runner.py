"""Model B session runner: `run_episode` with the performance level in the state (D-047, Proposed).

EXPERIMENTAL and SIMULATION-ONLY. Same timing, safety gate, reward (including the optional
change cost of D-050), terminal and epsilon rules as `backend.training.runner.run_episode`
(D-023, D-030, D-034, D-035); both runners give the safety context the accuracy of the set
just played (D-048, D-055). Since INT-001 (AUD-002 B-01, B-02) the Model A runner does the
same, so the differences are the state the agent sees and the options below:

    decision t (after set t):  s_t = (difficulty_t, p_t),  p_t = level of set t's accuracy
    next state:                s_{t+1} = (f(difficulty_t, a_executed), p_{t+1})
                               p_{t+1} = level of set t+1's accuracy (the set that also gives the reward)

Set 1 has no decision (as in Model A) but its observation gives p_1, so the first decision
already reacts to how the patient did. The mask depends on the difficulty and, when the gate
has the accuracy guards, on the last accuracy. With guard thresholds equal to the Model B
thresholds (D-048 = medium_from, D-055 = high_from) AND an accuracy that is not None, the mask
is a function of (difficulty_t, p_t) (tested in `tests/test_mdp_model_b.py`). An accuracy of None
would map to p = LOW while the guards permit every action (ALG-001 F-6), so a COMPLETED set
without an accuracy is rejected with ValueError (D-071, Proposed; `SyntheticPatient` and the web
app never produce one, so no default output changes). A quit set may have no accuracy: it ends
the episode and its mask is never used.
Options that only this runner has: `learn=False` (frozen greedy play) and
`continue_across_sessions` (D-052). Reward strategies (D-064) are not supported here: a
`TrainingConfig` with `reward_strategy` set is rejected (ValueError).
"""

from typing import Protocol, runtime_checkable

import numpy as np

from backend.core.actions import Action
from backend.rl.progression import progression_mask
from backend.core.difficulty import DifficultyState
from backend.core.performance import PerformanceLevel, PerformanceProxyConfig, performance_level
from backend.core.transitions import apply_action
from backend.reward import ObservedSetPerformance, RewardOutcome, reward_for_step
from backend.rl.episode import make_transition
from backend.rl.model_b import ModelBStateSpace
from backend.rl.spaces import action_at, action_index
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.training.runner import (
    EpisodeLog,
    EpsilonDecayTrigger,
    LearningAgent,
    SessionPatient,
    StepRecord,
    TrainingConfig,
    reward_outcome_of,
    selection_mask,
)


@runtime_checkable
class GreedyAgent(Protocol):
    """An agent that can act greedily without exploring (needed for `learn=False`)."""

    def greedy_action(self, state: int, mask: np.ndarray) -> int: ...


def _require_accuracy_of_completed_set(observation: ObservedSetPerformance, set_number: int) -> None:
    """ValueError if a completed set (no early termination) reports no target accuracy (D-071, ALG-001 F-6).

    Without it p would be LOW while the accuracy guards permit everything, so the mask would not be
    a function of the Model B state.
    """
    if not observation.early_termination and observation.target_accuracy is None:
        raise ValueError(
            f"set {set_number} was completed but reports no target accuracy; Model B needs it for the "
            "performance level and the accuracy guards (D-071)"
        )


def run_episode_model_b(
    agent: LearningAgent,
    patient: SessionPatient,
    gate: SafetyGate,
    config: TrainingConfig,
    performance: PerformanceProxyConfig,
    episode: int,
    *,
    learn: bool = True,
    continue_across_sessions: bool = False,
    progression: bool = False,
) -> tuple[EpisodeLog, tuple[PerformanceLevel, ...]]:
    """Play one session with Model B states. With `learn` False the agent acts greedily and
    nothing is learned or decayed (frozen evaluation). Returns the log and p_1 .. p_k.

    `continue_across_sessions` (D-052, Proposed): when the next session of the same patient
    starts at the level this one ended at (as in the web app), the last learning step of a
    COMPLETED session bootstraps from the state after the last set (difficulty and performance
    level), with that state's mask, instead of being terminal. The agent can then value leaving
    the patient at a good level for the next session. Quitting stays terminal. The default (False)
    keeps the D-023 semantics. The logged step is marked as before (terminal=True, truncated=False):
    `StepRecord.terminal` records the episode outcome, not the learning target (ALG-001 F-10; no
    consumer reconstructs targets from it).

    Raises ValueError for a config with a reward strategy (D-064; not supported here) and for a
    completed set without a target accuracy (D-071, Proposed), and TypeError when `learn` is False
    and the agent has no `greedy_action`.

    `progression` (D-099, Proposed): after two consecutive very good sets the agent chooses (and
    bootstraps) only among the permitted harder actions (`backend.rl.progression`).
    """
    if config.reward_strategy is not None:
        raise ValueError("the Model B runner does not support reward strategies (D-064); use reward_strategy=None")
    if not learn and not isinstance(agent, GreedyAgent):
        raise TypeError("a frozen run (learn=False) needs an agent with greedy_action(state, mask)")
    space = ModelBStateSpace(config.difficulty)
    if agent.n_states != space.size:
        raise ValueError(f"agent has {agent.n_states} states, Model B has {space.size}")
    n_sets = config.sets_per_session
    patient.start_session()
    state: DifficultyState = config.initial_state
    first = patient.perform_set(config.difficulty.settings_for(state))
    if first.observation.early_termination:
        if learn and config.epsilon_decay_trigger is EpsilonDecayTrigger.EVERY_EPISODE:
            agent.decay_epsilon()
        return EpisodeLog(episode=episode, first_set_quit=True, steps=()), ()
    _require_accuracy_of_completed_set(first.observation, 1)
    level = performance_level(first.observation.target_accuracy, performance)
    accuracy = first.observation.target_accuracy  # given to the safety gate (D-048)
    high = performance.high_from
    streak = 1 if accuracy is not None and accuracy >= high else 0  # D-099: consecutive very good sets
    levels = [level]
    steps: list[StepRecord] = []
    for t in range(1, n_sets):
        context = SafetyContext(completed_sets=t, last_target_accuracy=accuracy, high_streak=streak)
        mask = selection_mask(state, context, gate, config, config.mask_mode)
        if progression:
            mask = progression_mask(mask, streak)
        state_index = space.index_of(state, level)
        epsilon = agent.epsilon
        if learn:
            chosen = agent.select_action(state_index, mask)
        elif isinstance(agent, GreedyAgent):  # checked above; repeated so the type is narrowed here
            chosen = agent.greedy_action(state_index, mask)
        else:  # unreachable: rejected before the session started
            raise TypeError("a frozen run (learn=False) needs an agent with greedy_action(state, mask)")
        proposed = action_at(chosen)
        decision = gate.review(state, proposed, context)
        executed = decision.executed_action
        next_state = apply_action(state, executed, config.difficulty)
        played = patient.perform_set(config.difficulty.settings_for(next_state))
        observation = played.observation
        _require_accuracy_of_completed_set(observation, t + 1)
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
        changed = executed is not Action.KEEP  # for the optional change cost (D-050)
        reward = reward_for_step(observation, outcome, config.reward, difficulty_changed=changed).total
        next_level = performance_level(observation.target_accuracy, performance)
        next_index = space.index_of(next_state, next_level)
        bootstrap_completed = continue_across_sessions and outcome is RewardOutcome.SESSION_COMPLETED
        if transition.is_terminal and not bootstrap_completed:
            next_mask = None
        else:
            next_streak = streak + 1 if observation.target_accuracy is not None and observation.target_accuracy >= high else 0
            next_context = SafetyContext(
                completed_sets=t + 1, last_target_accuracy=observation.target_accuracy, high_streak=next_streak
            )
            next_mask = selection_mask(next_state, next_context, gate, config, config.mask_mode)
            if progression:
                next_mask = progression_mask(next_mask, next_streak)
        if learn:
            agent.learn(
                state_index,
                action_index(executed),
                reward,
                next_index,
                next_mask,
                terminal=transition.is_terminal and not bootstrap_completed,
                truncated=transition.is_truncated or bootstrap_completed,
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
        levels.append(next_level)
        if transition.ends_episode:
            break
        state, level, accuracy = next_state, next_level, observation.target_accuracy
        streak = streak + 1 if accuracy is not None and accuracy >= high else 0
    if learn and (
        config.epsilon_decay_trigger is EpsilonDecayTrigger.EVERY_EPISODE
        or steps[-1].reward_outcome is RewardOutcome.SESSION_COMPLETED
    ):
        agent.decay_epsilon()
    return EpisodeLog(episode=episode, first_set_quit=False, steps=tuple(steps)), tuple(levels)
