"""Progression rule of the decision layer (D-063, Proposed). SIMULATION-ONLY values.

After `min_streak` consecutive very good sets (accuracy at or above the high threshold) the agent
must choose an action that makes the exercise harder, if the safety gate permits one (spec 4.4.4:
when performance shows the difficulty is too low, move to a more challenging state). It narrows the
agent's choice; it is not a safety constraint: the safety gate still permits KEEP as its fallback
and always has the final say.
"""

from __future__ import annotations

import numpy as np

from backend.core.actions import difficulty_direction
from backend.rl.spaces import action_at

MIN_HIGH_STREAK = 2  # [SIM] consecutive very good sets before the agent must make it harder


def harder_mask() -> np.ndarray:
    """Boolean mask of the actions that make the exercise harder, in action-index order."""
    from backend.rl.spaces import NUMBER_OF_ACTIONS

    return np.array([difficulty_direction(action_at(i)) > 0 for i in range(NUMBER_OF_ACTIONS)], dtype=bool)


def progression_mask(permitted: np.ndarray, high_streak: int, min_streak: int = MIN_HIGH_STREAK) -> np.ndarray:
    """`permitted` restricted to harder actions after the streak, when at least one is permitted."""
    if high_streak < min_streak:
        return permitted
    narrowed = permitted & harder_mask()
    return narrowed if narrowed.any() else permitted
