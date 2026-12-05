"""State and action indexing for the Model A MDP (used later by the Q-table).

State index (row-major, stable), with level counts (n_angle, n_zone, n_reps):

    index(a, z, r) = (a * n_zone + z) * n_reps + r

Inverse for an index i:

    r = i mod n_reps
    z = (i div n_reps) mod n_zone
    a = i div (n_zone * n_reps)

Enumerating states in index order is the same as lexicographic order on (a, z, r).
"""

from collections.abc import Iterable, Iterator

import numpy as np

from backend.core.actions import Action, ensure_action
from backend.core.difficulty import DifficultyConfig, DifficultyState

NUMBER_OF_ACTIONS: int = len(Action)


def _is_plain_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def action_index(action: Action) -> int:
    """Return the Q-table column of an action (0..6)."""
    return ensure_action(action).value


def action_at(index: int) -> Action:
    """Return the action with the given index.

    Raises TypeError if the index is not an int, IndexError if it is outside 0..6.
    """
    if not _is_plain_int(index):
        raise TypeError(f"action index must be an int, got {index!r}")
    if not 0 <= index < NUMBER_OF_ACTIONS:
        raise IndexError(f"action index {index} is outside 0..{NUMBER_OF_ACTIONS - 1}")
    return Action(index)


def action_mask(actions: Iterable[Action]) -> np.ndarray:
    """Boolean mask of length `NUMBER_OF_ACTIONS`: True at the index of every given action.

    This is adapter code between the domain (`Action`) and the agent, which only knows
    integer indices and boolean masks.
    """
    mask = np.zeros(NUMBER_OF_ACTIONS, dtype=bool)
    for action in actions:
        mask[action_index(action)] = True
    return mask


class StateSpace:
    """All states of a configuration with a stable integer index per state."""

    def __init__(self, config: DifficultyConfig) -> None:
        self._config = config
        n_angle, n_zone, n_reps = config.level_counts
        # Nested loops give index order directly (angle slowest, repetitions fastest).
        self._states = tuple(
            DifficultyState(a, z, r)
            for a in range(n_angle)
            for z in range(n_zone)
            for r in range(n_reps)
        )

    @property
    def config(self) -> DifficultyConfig:
        """The configuration that defines the levels."""
        return self._config

    @property
    def shape(self) -> tuple[int, int, int]:
        """Level counts (n_angle, n_zone, n_reps)."""
        return self._config.level_counts

    @property
    def size(self) -> int:
        """Number of states: n_angle * n_zone * n_reps."""
        return len(self._states)

    def __len__(self) -> int:
        return self.size

    def __iter__(self) -> Iterator[DifficultyState]:
        return iter(self._states)

    def states(self) -> tuple[DifficultyState, ...]:
        """All states in index order."""
        return self._states

    def index_of(self, state: DifficultyState) -> int:
        """Return the index of a state. Raises ValueError if it is outside the config."""
        self._config.validate_state(state)
        _, n_zone, n_reps = self.shape
        return (state.target_angle_level * n_zone + state.target_zone_level) * n_reps + (
            state.repetitions_level
        )

    def state_at(self, index: int) -> DifficultyState:
        """Return the state with the given index (TypeError / IndexError on bad input)."""
        if not _is_plain_int(index):
            raise TypeError(f"state index must be an int, got {index!r}")
        if not 0 <= index < self.size:
            raise IndexError(f"state index {index} is outside 0..{self.size - 1}")
        return self._states[index]
