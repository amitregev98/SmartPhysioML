"""Model B state space: Model A difficulty plus the recent-performance level (D-047, Proposed).

EXPERIMENTAL. s = (i_angle, i_zone, i_reps, p), with p from `backend.core.performance`.
The Model A index is reused unchanged and the performance level is the fastest index:

    index_B(s) = index_A(i_angle, i_zone, i_reps) * N_p + p

so the 60 Model A states become 60 * 3 = 180 Model B states. Actions are the same seven
Model A actions and still change only the difficulty: p is observed, never chosen, so the
action mask depends on the difficulty part alone.

This module adds Model B next to Model A; it does not change `StateSpace`.
"""

from backend.core.difficulty import DifficultyConfig, DifficultyState
from backend.core.performance import NUMBER_OF_PERFORMANCE_LEVELS, PerformanceLevel
from backend.rl.spaces import StateSpace


class ModelBStateSpace:
    """All Model B states with a stable integer index."""

    def __init__(self, config: DifficultyConfig) -> None:
        self._difficulty = StateSpace(config)

    @property
    def difficulty_space(self) -> StateSpace:
        """The underlying Model A state space."""
        return self._difficulty

    @property
    def size(self) -> int:
        """Number of Model B states: Model A states times performance levels."""
        return self._difficulty.size * NUMBER_OF_PERFORMANCE_LEVELS

    def __len__(self) -> int:
        return self.size

    def index_of(self, state: DifficultyState, performance: PerformanceLevel) -> int:
        """Index of (difficulty, performance). ValueError for a state outside the config."""
        if not isinstance(performance, PerformanceLevel):
            raise TypeError(f"performance must be a PerformanceLevel, got {performance!r}")
        return self._difficulty.index_of(state) * NUMBER_OF_PERFORMANCE_LEVELS + performance.value

    def state_at(self, index: int) -> tuple[DifficultyState, PerformanceLevel]:
        """Inverse of `index_of` (TypeError / IndexError on bad input)."""
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError(f"state index must be an int, got {index!r}")
        if not 0 <= index < self.size:
            raise IndexError(f"state index {index} is outside 0..{self.size - 1}")
        difficulty_index, performance = divmod(index, NUMBER_OF_PERFORMANCE_LEVELS)
        return self._difficulty.state_at(difficulty_index), PerformanceLevel(performance)
