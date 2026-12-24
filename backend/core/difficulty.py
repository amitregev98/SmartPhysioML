"""Difficulty types for Model A of the adaptive Clock Exercise.

A Model A state is made of three *levels* (integer indices), one per difficulty
dimension: target angle, target zone size and number of repetitions. The physical
value behind each level (degrees, repetitions) lives only in a `DifficultyConfig`.

Important notes:

- The target angle is an abstract demanded angle. It is NOT a clock position and
  NOT an anatomical shoulder angle (open question Q-11 in docs/MDP_DESIGN.md).
- `simulation_example_config()` is a SIMULATION-ONLY example. Clinical values are
  TBD, requires validation.
- Model B (Model A plus a fatigue/performance proxy) is experimental (D-008) and lives
  outside this module: the performance proxy in `backend/core/performance.py`, the state
  space in `backend/rl/model_b.py` and its runner in `backend/training/model_b_runner.py`
  (Proposed, see docs/DECISIONS.md). This module defines only the Model A difficulty part.
"""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from enum import Enum
from types import MappingProxyType
from typing import TypeVar

_T = TypeVar("_T")


class Dimension(Enum):
    """The three difficulty dimensions. The value is the state field name."""

    TARGET_ANGLE = "target_angle_level"
    TARGET_ZONE = "target_zone_level"
    REPETITIONS = "repetitions_level"


# Order of the dimensions inside a state tuple and inside the state index.
DIMENSIONS: tuple[Dimension, ...] = (
    Dimension.TARGET_ANGLE,
    Dimension.TARGET_ZONE,
    Dimension.REPETITIONS,
)

# +1 means "a higher level is harder", -1 means "a higher level is easier".
# A larger angle is harder, a larger zone is easier, more repetitions are harder
# (specification section 4.4.4). The monotonicity still needs clinical approval.
HARDER_DIRECTION: Mapping[Dimension, int] = MappingProxyType(
    {
        Dimension.TARGET_ANGLE: +1,
        Dimension.TARGET_ZONE: -1,
        Dimension.REPETITIONS: +1,
    }
)


def _is_plain_int(value: object) -> bool:
    """True for an int that is not a bool (bool is a subclass of int)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_positive_real(value: object) -> bool:
    """True for a real number (not bool) that is finite and greater than zero."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and value > 0


@dataclass(frozen=True, order=True)
class DifficultyState:
    """A Model A state: one level per dimension. Immutable and hashable.

    Ordering (`order=True`) is lexicographic on (angle, zone, repetitions).
    The upper bound of each level depends on the configuration, so it is checked
    by `DifficultyConfig.validate_state`.
    """

    target_angle_level: int
    target_zone_level: int
    repetitions_level: int

    def __post_init__(self) -> None:
        for dimension in DIMENSIONS:
            level = getattr(self, dimension.value)
            if not _is_plain_int(level):
                raise TypeError(f"{dimension.value} must be an int, got {level!r}")
            if level < 0:
                raise ValueError(f"{dimension.value} must be >= 0, got {level}")

    def level(self, dimension: Dimension) -> int:
        """Return the level of one dimension."""
        return getattr(self, dimension.value)

    def with_level(self, dimension: Dimension, level: int) -> "DifficultyState":
        """Return a new state where one dimension has the given level."""
        return replace(self, **{dimension.value: level})

    def as_tuple(self) -> tuple[int, int, int]:
        """Return (angle level, zone level, repetitions level)."""
        return (self.target_angle_level, self.target_zone_level, self.repetitions_level)


@dataclass(frozen=True)
class ExerciseSettings:
    """The physical exercise parameters that a state stands for."""

    target_angle_deg: float
    target_zone_tolerance_deg: float
    required_repetitions: int
    # D-098 (Proposed): the target angle of each repetition, or None for "every repetition at
    # target_angle_deg" (the original behaviour). See `repetition_target_angles`.
    repetition_angles_deg: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        if not _is_finite_positive_real(self.target_angle_deg):
            raise ValueError(f"target_angle_deg must be finite and > 0: {self.target_angle_deg!r}")
        if not _is_finite_positive_real(self.target_zone_tolerance_deg):
            raise ValueError(
                f"target_zone_tolerance_deg must be finite and > 0: {self.target_zone_tolerance_deg!r}"
            )
        if not _is_plain_int(self.required_repetitions):
            raise TypeError(f"required_repetitions must be an int: {self.required_repetitions!r}")
        if self.required_repetitions < 1:
            raise ValueError(f"required_repetitions must be >= 1: {self.required_repetitions}")
        object.__setattr__(self, "target_angle_deg", float(self.target_angle_deg))
        object.__setattr__(self, "target_zone_tolerance_deg", float(self.target_zone_tolerance_deg))
        if self.repetition_angles_deg is not None:
            angles = _as_tuple("repetition_angles_deg", self.repetition_angles_deg)
            if len(angles) != self.required_repetitions:
                raise ValueError(
                    f"repetition_angles_deg needs {self.required_repetitions} angles, got {len(angles)}"
                )
            if not all(_is_finite_positive_real(a) for a in angles):
                raise ValueError(f"repetition_angles_deg must be finite and > 0: {angles!r}")
            object.__setattr__(self, "repetition_angles_deg", tuple(float(a) for a in angles))

    def angle_of_repetition(self, k: int) -> float:
        """Target angle of repetition k (0-based)."""
        if self.repetition_angles_deg is None:
            return self.target_angle_deg
        return self.repetition_angles_deg[k]


def _as_tuple(name: str, values: Iterable[_T]) -> tuple[_T, ...]:
    """Convert a sequence to a tuple; reject strings and non-iterables."""
    if isinstance(values, (str, bytes)):
        raise TypeError(f"{name} must be a sequence of numbers, not text")
    try:
        return tuple(values)
    except TypeError:
        raise TypeError(f"{name} must be a sequence of numbers, got {values!r}") from None


def _check_strictly_increasing(name: str, values: tuple[float, ...]) -> None:
    for earlier, later in zip(values, values[1:]):
        if not later > earlier:
            raise ValueError(f"{name} must be strictly increasing: {values}")


@dataclass(frozen=True)
class DifficultyConfig:
    """Maps each level index to a physical value, per dimension.

    Level `i` of a dimension is the i-th entry of its sequence. Every sequence is
    strictly increasing, so a higher level always means a larger physical value
    (for the zone, a larger value is an easier exercise; see `HARDER_DIRECTION`).
    """

    target_angles_deg: tuple[float, ...]
    target_zone_tolerances_deg: tuple[float, ...]
    repetition_counts: tuple[int, ...]
    # D-098 (Proposed): a set mixes targets — the level's angle is the hardest target of the set and
    # alternates with the lower angles (`repetition_target_angles`). False = every repetition at the
    # level's angle (the original behaviour, unchanged; see D-098 in docs/DECISIONS.md), the default.
    mixed_targets: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.mixed_targets, bool):
            raise TypeError(f"mixed_targets must be a bool, got {self.mixed_targets!r}")
        angles = _as_tuple("target_angles_deg", self.target_angles_deg)
        tolerances = _as_tuple("target_zone_tolerances_deg", self.target_zone_tolerances_deg)
        repetitions = _as_tuple("repetition_counts", self.repetition_counts)

        for name, values in (
            ("target_angles_deg", angles),
            ("target_zone_tolerances_deg", tolerances),
            ("repetition_counts", repetitions),
        ):
            if len(values) == 0:
                raise ValueError(f"{name} must not be empty")
            _check_strictly_increasing(name, values)

        for value in angles:
            if not _is_finite_positive_real(value):
                raise ValueError(f"target_angles_deg must be finite and > 0: {value!r}")
        for value in tolerances:
            if not _is_finite_positive_real(value):
                raise ValueError(f"target_zone_tolerances_deg must be finite and > 0: {value!r}")
        for value in repetitions:
            if not _is_plain_int(value):
                raise TypeError(f"repetition_counts must be ints: {value!r}")
            if value < 1:
                raise ValueError(f"repetition_counts must be >= 1: {value}")

        object.__setattr__(self, "target_angles_deg", tuple(float(v) for v in angles))
        object.__setattr__(self, "target_zone_tolerances_deg", tuple(float(v) for v in tolerances))
        object.__setattr__(self, "repetition_counts", tuple(repetitions))

    @property
    def level_counts(self) -> tuple[int, int, int]:
        """Number of levels per dimension: (n_angle, n_zone, n_repetitions)."""
        return (
            len(self.target_angles_deg),
            len(self.target_zone_tolerances_deg),
            len(self.repetition_counts),
        )

    def level_count(self, dimension: Dimension) -> int:
        """Number of levels of one dimension."""
        return self.level_counts[DIMENSIONS.index(dimension)]

    def physical_value(self, dimension: Dimension, level: int) -> float | int:
        """Physical value (degrees or repetitions) of a level of one dimension."""
        values = (self.target_angles_deg, self.target_zone_tolerances_deg, self.repetition_counts)
        return values[DIMENSIONS.index(dimension)][level]

    def is_valid_state(self, state: DifficultyState) -> bool:
        """True if every level of the state exists in this configuration."""
        try:
            self.validate_state(state)
        except ValueError:
            return False
        return True

    def validate_state(self, state: DifficultyState) -> None:
        """Raise TypeError for a non-state and ValueError for a level out of range."""
        if not isinstance(state, DifficultyState):
            raise TypeError(f"expected a DifficultyState, got {state!r}")
        for dimension in DIMENSIONS:
            level = state.level(dimension)
            count = self.level_count(dimension)
            if level >= count:
                raise ValueError(
                    f"{dimension.value}={level} is outside the allowed range 0..{count - 1}"
                )

    def settings_for(self, state: DifficultyState) -> ExerciseSettings:
        """Return the physical exercise settings of a valid state."""
        self.validate_state(state)
        repetitions = self.repetition_counts[state.repetitions_level]
        return ExerciseSettings(
            target_angle_deg=self.target_angles_deg[state.target_angle_level],
            target_zone_tolerance_deg=self.target_zone_tolerances_deg[state.target_zone_level],
            required_repetitions=repetitions,
            repetition_angles_deg=(
                repetition_target_angles(self.target_angles_deg, state.target_angle_level, repetitions)
                if self.mixed_targets
                else None
            ),
        )


def difficulty_index(state: DifficultyState, config: DifficultyConfig) -> float:
    """Equal-weight difficulty of a state in [0, 1] (descriptive; no clinical meaning).

    Per dimension h = level/(n-1) if a higher level is harder, (n-1-level)/(n-1) if a higher
    level is easier (0 if the dimension has one level). D = (h_angle + h_zone + h_reps) / 3.

    Moved unchanged from `experiments.analysis` in DEV-009 (D-064) so that the reward
    strategies in `backend` can read D without importing `experiments` (D-043).
    """
    total = 0.0
    for dimension in DIMENSIONS:
        count = config.level_count(dimension)
        level = state.level(dimension)
        if count == 1:
            part = 0.0
        elif HARDER_DIRECTION[dimension] == +1:
            part = level / (count - 1)
        else:
            part = (count - 1 - level) / (count - 1)
        total += part
    return total / len(DIMENSIONS)


def repetition_target_angles(
    angles_deg: tuple[float, ...], angle_level: int, repetitions: int
) -> tuple[float, ...]:
    """The target angle of every repetition of a set with mixed targets (D-098).

    Odd repetitions (1st, 3rd, ...) go to the level's angle, the hardest target of the set. Even
    repetitions cycle through the lower angles from the highest down: at 120° with five repetitions
    120°, 90°, 120°, 60°, 120°. At the lowest level every repetition uses that angle. The level's
    angle is used in ceil(repetitions / 2) repetitions, and no repetition is harder than the level.
    """
    if not 0 <= angle_level < len(angles_deg):
        raise ValueError(f"angle_level must be in 0..{len(angles_deg) - 1}, got {angle_level}")
    if repetitions < 1:
        raise ValueError(f"repetitions must be >= 1, got {repetitions}")
    top = angles_deg[angle_level]
    lower = list(reversed(angles_deg[:angle_level]))  # highest lower angle first
    out, j = [], 0
    for k in range(repetitions):
        if k % 2 == 0 or not lower:
            out.append(top)
        else:
            out.append(lower[j % len(lower)])
            j += 1
    return tuple(out)


def simulation_example_config() -> DifficultyConfig:
    """Return an example configuration.

    SIMULATION-ONLY example (D-027). Not clinically validated; clinical values are
    TBD, requires validation.
    """
    return DifficultyConfig(
        target_angles_deg=(30, 60, 90, 120, 150),
        target_zone_tolerances_deg=(5, 10, 15),
        repetition_counts=(3, 5, 7, 10),
    )
