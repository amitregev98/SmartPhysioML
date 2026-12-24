"""Reward dispatch of the training and evaluation loops (DEV-009, D-064 Proposed).

SIMULATION-ONLY and EXPERIMENTAL. This module is the only place where the difficulty types of
`backend.core` meet the reward strategies of `backend.reward`. It has three functions that the
two loops (`run_episode`, `run_policy_episode`) call:

- `initial_reference`: the history score of a session, taken from the first set;
- `step_reward`: the scalar reward of one decision step;
- `advance_reference`: the history score after a step (applied AFTER the step reward).

If `TrainingConfig.reward_strategy` is None (the default) `step_reward` evaluates the default
reward, `reward_for_step(observation, outcome, reward, difficulty_changed=...).total`, and both
reference functions return None. Otherwise it builds a `RewardContext` from D(s), D(s') of the
EXECUTED action and the observation, and returns the strategy total.

`difficulty_changed` (True when the EXECUTED action was not KEEP) is forwarded in both paths so
that the optional change cost of D-050 (`RewardConfig.change_cost`) is charged in the Model A
loops exactly as in the Model B runner (INT-001, AUD-002 B-01). With the default change cost 0
the total is bit-identical to the expression used before (`reward_for_step` only adds the cost
when it is nonzero).

Nothing here reads hidden simulator data, and nothing here can permit or forbid an action: the
reward is computed after the safety gate has decided.
"""

from typing import TYPE_CHECKING

from backend.core.difficulty import DifficultyState, difficulty_index
from backend.reward import ObservedSetPerformance, RewardContext, RewardOutcome, reward_for_step

if TYPE_CHECKING:
    from backend.training.runner import TrainingConfig


def initial_reference(config: "TrainingConfig", first_observation: ObservedSetPerformance) -> float | None:
    """History score at the start of a session (None unless the strategy uses history)."""
    strategy = config.reward_strategy
    if strategy is None:
        return None
    return strategy.initial_reference(first_observation)


def step_reward(
    config: "TrainingConfig",
    *,
    observation: ObservedSetPerformance,
    outcome: RewardOutcome,
    state: DifficultyState,
    next_state: DifficultyState,
    reference: float | None,
    difficulty_changed: bool,
) -> float:
    """Scalar reward of one decision step. `next_state` is the state of the EXECUTED action and
    `difficulty_changed` is True when the EXECUTED action was not KEEP (D-050 change cost)."""
    strategy = config.reward_strategy
    if strategy is None:
        return reward_for_step(observation, outcome, config.reward, difficulty_changed=difficulty_changed).total
    context = RewardContext(
        observation=observation,
        outcome=outcome,
        difficulty_before=difficulty_index(state, config.difficulty),
        difficulty_after=difficulty_index(next_state, config.difficulty),
        reference=reference,
        difficulty_changed=difficulty_changed,
    )
    return strategy.reward(context).total


def advance_reference(
    config: "TrainingConfig", reference: float | None, observation: ObservedSetPerformance
) -> float | None:
    """History score after a step; call it after `step_reward` of the same step."""
    strategy = config.reward_strategy
    if strategy is None:
        return None
    return strategy.next_reference(reference, observation)
