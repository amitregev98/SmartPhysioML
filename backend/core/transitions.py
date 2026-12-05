"""Deterministic difficulty transition of Model A: s' = f(s, a).

An action changes one level of one dimension by one step, or keeps the state.
An action that would leave the configured level range is INVALID. It is never
silently turned into KEEP: `apply_action` raises `InvalidActionError` (D-025).

This module is the pure, deterministic part of the transition. What happens to the
patient during the next set is stochastic and belongs to the simulator, not here.
"""

from backend.core.actions import Action, action_effect, ensure_action
from backend.core.difficulty import DifficultyConfig, DifficultyState


class InvalidActionError(ValueError):
    """Raised when an action would move a level outside the configured bounds."""

    def __init__(self, state: DifficultyState, action: Action) -> None:
        super().__init__(f"action {action.name} is invalid in state {state.as_tuple()}: level out of bounds")
        self.state = state
        self.action = action


def is_valid_action(state: DifficultyState, action: Action, config: DifficultyConfig) -> bool:
    """True if the action keeps every level inside 0..n-1. KEEP is always valid.

    Raises TypeError for a non-action, and TypeError/ValueError for a state that
    does not belong to the configuration (a caller error, not an invalid action).
    """
    ensure_action(action)
    config.validate_state(state)
    effect = action_effect(action)
    if effect is None:
        return True
    dimension, level_change = effect
    new_level = state.level(dimension) + level_change
    return 0 <= new_level <= config.level_count(dimension) - 1


def valid_actions(state: DifficultyState, config: DifficultyConfig) -> tuple[Action, ...]:
    """All valid actions in `Action` order (KEEP first)."""
    config.validate_state(state)
    return tuple(action for action in Action if is_valid_action(state, action, config))


def apply_action(state: DifficultyState, action: Action, config: DifficultyConfig) -> DifficultyState:
    """Return the next difficulty state f(state, action).

    KEEP returns the same state. A valid action changes exactly one level by one.
    Raises InvalidActionError if the action would leave the level range.
    """
    if not is_valid_action(state, action, config):
        raise InvalidActionError(state, action)
    effect = action_effect(action)
    if effect is None:
        return state
    dimension, level_change = effect
    return state.with_level(dimension, state.level(dimension) + level_change)
