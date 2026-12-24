"""Safety constraints (SIMULATION-ONLY examples, no clinical values).

A constraint looks at the current state and context and returns the set of actions
it permits. Several constraints are combined by `SafetyGate` (intersection).
Rule of this milestone: every constraint must permit KEEP, so a safe fallback
always exists.
"""

from dataclasses import dataclass
import math
from typing import Protocol

from backend.core.actions import Action, action_effect, difficulty_direction
from backend.core.difficulty import DifficultyConfig, DifficultyState
from backend.core.transitions import is_valid_action


def _is_finite(value: int | float) -> bool:
    """True if an int or float is finite as a float.

    `math.isfinite(10**400)` raises a bare OverflowError (the int does not fit a float); such a
    value counts as "not finite", so the callers raise their documented ValueError instead
    (INT-001, AUD-002 B-04; the same rule as `set_reward._is_finite_number`).
    """
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


@dataclass(frozen=True)
class SafetyContext:
    """Information available to safety rules at a decision point (simulation-only).

    Pain or fatigue inputs are not included: they need clinical approval.
    `last_target_accuracy` is the observable hit rate of the set just completed (D-048);
    None means "not provided", and constraints that need it then permit everything.
    """

    completed_sets: int  # sets completed in the current session, at least 1 at a decision
    last_target_accuracy: float | None = None
    # D-099: consecutive sets of this session, ending with the last one, at or above the high
    # accuracy threshold (0 = the last set was not a very good one).
    high_streak: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.completed_sets, int) or isinstance(self.completed_sets, bool):
            raise TypeError(f"completed_sets must be an int, got {self.completed_sets!r}")
        if self.completed_sets < 1:
            raise ValueError(f"completed_sets must be >= 1, got {self.completed_sets}")
        if not isinstance(self.high_streak, int) or isinstance(self.high_streak, bool) or self.high_streak < 0:
            raise ValueError(f"high_streak must be an int >= 0, got {self.high_streak!r}")
        accuracy = self.last_target_accuracy
        if accuracy is not None:
            if not isinstance(accuracy, (int, float)) or isinstance(accuracy, bool):
                raise TypeError(f"last_target_accuracy must be a real number or None, got {accuracy!r}")
            if not _is_finite(accuracy) or not 0.0 <= accuracy <= 1.0:
                raise ValueError(f"last_target_accuracy must be in [0, 1], got {accuracy!r}")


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


class NoHarderAfterLowAccuracyConstraint:
    """SIMULATION-ONLY example (D-048, Proposed): after a set whose target accuracy is below
    `threshold`, no action may make the exercise harder.

    KEEP and every easier action stay permitted, so a safe fallback always exists. When the
    context carries no accuracy, the constraint permits every action (it has nothing to judge).
    The threshold is a [SIM] value, not a clinical limit.
    """

    def __init__(self, threshold: float, name: str = "no_harder_after_low_accuracy") -> None:
        if not isinstance(threshold, (int, float)) or isinstance(threshold, bool):
            raise TypeError(f"threshold must be a real number, got {threshold!r}")
        if not _is_finite(threshold) or not 0.0 < threshold <= 1.0:
            raise ValueError(f"threshold must be in (0, 1], got {threshold!r}")
        self.threshold = float(threshold)
        self.name = name

    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]:
        """All actions, minus the harder ones when the last set's accuracy was low."""
        accuracy = context.last_target_accuracy
        if accuracy is None or accuracy >= self.threshold:
            return frozenset(Action)
        return frozenset(action for action in Action if difficulty_direction(action) <= 0)


class NoEasierAfterHighAccuracyConstraint:
    """SIMULATION-ONLY example (D-055, Proposed): after a set whose target accuracy is at or above
    `threshold`, no action may make the exercise easier (spec 4.4.4: when performance shows the
    difficulty is too low, move to a more challenging state or keep it).

    KEEP and every harder action stay permitted. When the context carries no accuracy, the
    constraint permits every action. The threshold is a [SIM] value, not a clinical limit.
    """

    def __init__(self, threshold: float, name: str = "no_easier_after_high_accuracy") -> None:
        if not isinstance(threshold, (int, float)) or isinstance(threshold, bool):
            raise TypeError(f"threshold must be a real number, got {threshold!r}")
        if not _is_finite(threshold) or not 0.0 < threshold <= 1.0:
            raise ValueError(f"threshold must be in (0, 1], got {threshold!r}")
        self.threshold = float(threshold)
        self.name = name

    def permitted_actions(
        self, state: DifficultyState, config: DifficultyConfig, context: SafetyContext
    ) -> frozenset[Action]:
        """All actions, minus the easier ones when the last set's accuracy was high."""
        accuracy = context.last_target_accuracy
        if accuracy is None or accuracy < self.threshold:
            return frozenset(Action)
        return frozenset(action for action in Action if difficulty_direction(action) >= 0)


def _distance_to_range(level: int, low: int, high: int) -> int:
    """How many levels `level` is away from the range [low, high] (0 if inside)."""
    return max(low - level, 0, level - high)
