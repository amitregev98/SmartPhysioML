"""The seven difficulty actions of Model A.

Each action changes one difficulty dimension by one level, or keeps the current
difficulty (specification sections 4.4.2 and 4.4.4).

Naming hazard (D-024): action names refer to the physical quantity, not to the
difficulty. `INCREASE_ZONE` makes the target zone LARGER, which makes the exercise
EASIER. Use `difficulty_direction` to ask whether an action is harder or easier.
"""

from collections.abc import Mapping
from enum import Enum
from types import MappingProxyType

from backend.core.difficulty import HARDER_DIRECTION, Dimension


class Action(Enum):
    """A difficulty action. The value is the stable action index (0..6).

    This is a plain Enum (not IntEnum) on purpose: a bare int such as 1 must not
    be accepted as an action.
    """

    KEEP = 0
    INCREASE_ANGLE = 1
    DECREASE_ANGLE = 2
    INCREASE_ZONE = 3
    DECREASE_ZONE = 4
    INCREASE_REPS = 5
    DECREASE_REPS = 6


# Action -> (dimension, level change). KEEP changes nothing.
_ACTION_EFFECTS: Mapping[Action, tuple[Dimension, int] | None] = MappingProxyType(
    {
        Action.KEEP: None,
        Action.INCREASE_ANGLE: (Dimension.TARGET_ANGLE, +1),
        Action.DECREASE_ANGLE: (Dimension.TARGET_ANGLE, -1),
        Action.INCREASE_ZONE: (Dimension.TARGET_ZONE, +1),
        Action.DECREASE_ZONE: (Dimension.TARGET_ZONE, -1),
        Action.INCREASE_REPS: (Dimension.REPETITIONS, +1),
        Action.DECREASE_REPS: (Dimension.REPETITIONS, -1),
    }
)


def ensure_action(value: object) -> Action:
    """Return the value if it is an Action member, otherwise raise TypeError."""
    if not isinstance(value, Action):
        raise TypeError(f"expected an Action, got {value!r}")
    return value


def action_effect(action: Action) -> tuple[Dimension, int] | None:
    """Return (dimension, +1 or -1) for the action, or None for KEEP."""
    return _ACTION_EFFECTS[ensure_action(action)]


def difficulty_direction(action: Action) -> int:
    """Return +1 if the action makes the exercise harder, -1 if easier, 0 for KEEP.

    The level change is multiplied by the dimension's harder direction. For
    example `INCREASE_ZONE` is +1 level on the zone, and a larger zone is easier
    (direction -1), so the result is -1.
    """
    effect = action_effect(action)
    if effect is None:
        return 0
    dimension, level_change = effect
    return level_change * HARDER_DIRECTION[dimension]
