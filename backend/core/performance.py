"""Model B performance proxy: the last set's target accuracy in discrete levels (D-047, Proposed).

EXPERIMENTAL. Model B (docs/MDP_DESIGN.md section 4) adds a discretised proxy p to the
Model A state. This module defines p as the recent performance: the target accuracy of
the set just played, split into three levels. Tsiakas et al. (2015, section 4.2, Table 1)
keep exercise correctness in the state with three levels (Good, Medium, Bad); this is the
same idea measured as the hit fraction of the set.

The two thresholds are [SIM] values, equal to the rule baseline's accuracy thresholds
(D-041), so that the same accuracy band separates the levels everywhere. They are not
clinical values and require validation (Q-3).
"""

import math
from dataclasses import dataclass
from enum import Enum


class PerformanceLevel(Enum):
    """Discrete recent performance. The value is the index used in the state."""

    LOW = 0  # accuracy below `medium_from`, or no repetition performed
    MEDIUM = 1  # medium_from <= accuracy < high_from
    HIGH = 2  # accuracy >= high_from


NUMBER_OF_PERFORMANCE_LEVELS = len(PerformanceLevel)


@dataclass(frozen=True)
class PerformanceProxyConfig:
    """Accuracy thresholds of the performance levels ([SIM], unapproved)."""

    medium_from: float  # 0 < medium_from <= high_from <= 1
    high_from: float

    def __post_init__(self) -> None:
        for name in ("medium_from", "high_from"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError(f"{name} must be a real number, got {value!r}")
            if not math.isfinite(float(value)):
                raise ValueError(f"{name} must be finite, got {value!r}")
            object.__setattr__(self, name, float(value))
        if not 0.0 < self.medium_from <= self.high_from <= 1.0:
            raise ValueError("thresholds must satisfy 0 < medium_from <= high_from <= 1")


def simulation_example_performance_config() -> PerformanceProxyConfig:
    """[SIM] thresholds 0.6 and 0.9: the rule baseline's accuracy_down and accuracy_up (D-041)."""
    return PerformanceProxyConfig(medium_from=0.6, high_from=0.9)


def performance_level(target_accuracy: float | None, config: PerformanceProxyConfig) -> PerformanceLevel:
    """Discretise the last set's target accuracy. No repetition performed (None) counts as LOW.

    TypeError for a non-number or a bool; ValueError for a value outside [0, 1] or not finite.
    """
    if target_accuracy is None:
        return PerformanceLevel.LOW
    if isinstance(target_accuracy, bool) or not isinstance(target_accuracy, (int, float)):
        raise TypeError(f"target_accuracy must be a real number or None, got {target_accuracy!r}")
    value = float(target_accuracy)
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"target_accuracy must be in [0, 1], got {target_accuracy!r}")
    if value >= config.high_from:
        return PerformanceLevel.HIGH
    if value >= config.medium_from:
        return PerformanceLevel.MEDIUM
    return PerformanceLevel.LOW
