"""Safety constraints (SIMULATION-ONLY examples, no clinical values).

A constraint looks at the current state and context and returns the set of actions
it permits. Several constraints are combined by `SafetyGate` (intersection).
Rule of this milestone: every constraint must permit KEEP, so a safe fallback
always exists.
"""

from dataclasses import dataclass
from typing import Protocol

from backend.core.actions import Action, action_effect
from backend.core.difficulty import DifficultyConfig, DifficultyState
from backend.core.transitions import is_valid_action


@dataclass(frozen=True)
class SafetyContext:
    """Information available to safety rules at a decision point (simulation-only).

    Pain or fatigue inputs are not included: they need clinical approval.
    """

    completed_sets: int  # sets completed in the current session, at least 1 at a decision

    def __post_init__(self) -> None:
        if not isinstance(self.completed_sets, int) or isinstance(self.completed_sets, bool):
            raise TypeError(f"completed_sets must be an int, got {self.completed_sets!r}")
        if self.completed_sets < 1:
            raise ValueError(f"completed_sets must be >= 1, got {self.completed_sets}")


class SafetyConstraint(Protocol):
    """Anything with a unique `name` and a `permitted_actions` method."""

    name: str

    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]:
        """Return the actions this constraint permits in the given situation."""
        ...


class LevelRangeConstraint:
    """SIMULATION-ONLY example: keep each level inside [lowest, highest].

    This is not a clinical limit. Inside the range, no action may leave it. Outside
    the range (for example when the initial difficulty was set there), only actions
    that move a level closer to the range are permitted, so the patient can come back.
    KEEP is always permitted.
    """

    def __init__(self, lowest: DifficultyState, highest: DifficultyState, name: str = "level_range") -> None:
        for lowest_level, highest_level in zip(lowest.as_tuple(), highest.as_tuple()):
            if lowest_level > highest_level:
                raise ValueError(f"lowest {lowest.as_tuple()} must not exceed highest {highest.as_tuple()}")
        self.lowest = lowest
        self.highest = highest
        self.name = name

    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]:
        """Permit KEEP and every valid action that stays in, or moves toward, the range."""
        config.validate_state(self.lowest)
        config.validate_state(self.highest)
        permitted = {Action.KEEP}
        for action in Action:
            effect = action_effect(action)
            if effect is None or not is_valid_action(state, action, config):
                continue
            dimension, level_change = effect
            low, high = self.lowest.level(dimension), self.highest.level(dimension)
            distance_before = _distance_to_range(state.level(dimension), low, high)
            distance_after = _distance_to_range(state.level(dimension) + level_change, low, high)
            # Allowed: the new level is inside the range, or at least closer to it.
            if distance_after == 0 or distance_after < distance_before:
                permitted.add(action)
        return frozenset(permitted)


def _distance_to_range(level: int, low: int, high: int) -> int:
    """How many levels `level` is away from the range [low, high] (0 if inside)."""
    return max(low - level, 0, level - high)
