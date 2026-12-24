"""Rule-based adaptation baseline (DEV-008, D-041 Proposed). SIMULATION-ONLY.

A simple, closed-loop comparison method for the experiments. It reads only the observable
result of the last set and uses no randomness and no memory. EVERY THRESHOLD AND ORDER HERE
IS A SIMULATION SETTING OR A PROPOSAL: not clinical, not approved, fixed before any run.

At a decision after set t the runner has just observed set t. A decision only exists after a
COMPLETED set (a quit ends the session), so the rule works on the accuracy of that set:

    A = target_accuracy of the last played set
    if A >= a_up:    try the HARDER order:  INCREASE_ANGLE, INCREASE_REPS, DECREASE_ZONE
    elif A < a_down: try the EASIER order:  INCREASE_ZONE, DECREASE_REPS, DECREASE_ANGLE
    else:            KEEP

"Try" returns the first action of the order that the selection mask allows, or KEEP if none.
The proposal still goes through the safety gate, which has the final say.

The band [0.6, 0.9] is the existing [SIM] placeholder band of the experimental challenge
reward term (`simulation_example_challenge_config`); no new number is introduced. It is not
a clinical success target.
"""

import math
from dataclasses import dataclass

import numpy as np

from backend.core.actions import Action, action_effect, difficulty_direction
from backend.core.difficulty import DifficultyState
from backend.rl.spaces import action_index
from backend.safety.constraints import SafetyContext

# Harder order [PROP]: arbitrary but fixed, not tuned. The easier order is its reverse
# (undo the most recent kind of increase first).
HARDER_ORDER: tuple[Action, ...] = (Action.INCREASE_ANGLE, Action.INCREASE_REPS, Action.DECREASE_ZONE)
EASIER_ORDER: tuple[Action, ...] = (Action.INCREASE_ZONE, Action.DECREASE_REPS, Action.DECREASE_ANGLE)


def _check_threshold(name: str, value: object) -> float:
    """A finite real number (not bool) in [0, 1], as float."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be in [0, 1], got {value!r}")
    return float(value)


def _check_order(name: str, order: object, direction: int) -> tuple[Action, ...]:
    """Three distinct actions, one per difficulty dimension, all moving in `direction`."""
    if not isinstance(order, tuple) or len(order) != 3 or not all(isinstance(a, Action) for a in order):
        raise TypeError(f"{name} must be a tuple of three Action values, got {order!r}")
    if any(difficulty_direction(a) != direction for a in order):
        raise ValueError(f"every action of {name} must change the difficulty in direction {direction:+d}")
    dimensions = []
    for action in order:
        effect = action_effect(action)
        if effect is None:  # unreachable: KEEP has direction 0 and was rejected above
            raise TypeError(f"{name} contains an action without a difficulty effect: {action!r}")
        dimensions.append(effect[0])
    if len(set(dimensions)) != 3:
        raise ValueError(f"{name} must contain one action per difficulty dimension")
    return order


@dataclass(frozen=True)
class RuleConfig:
    """Thresholds and action orders of the rule. [SIM] / [PROP], not clinical."""

    accuracy_up: float  # a_up: harder when the last accuracy is at least this
    accuracy_down: float  # a_down: easier when the last accuracy is below this
    harder_order: tuple[Action, ...] = HARDER_ORDER
    easier_order: tuple[Action, ...] = EASIER_ORDER

    def __post_init__(self) -> None:
        up = _check_threshold("accuracy_up", self.accuracy_up)
        down = _check_threshold("accuracy_down", self.accuracy_down)
        if down > up:
            raise ValueError(f"accuracy_down ({down}) must not exceed accuracy_up ({up})")
        object.__setattr__(self, "accuracy_up", up)
        object.__setattr__(self, "accuracy_down", down)
        _check_order("harder_order", self.harder_order, +1)
        _check_order("easier_order", self.easier_order, -1)


def simulation_example_rule_config() -> RuleConfig:
    """The pre-registered DEV-008 rule: a_up = 0.9, a_down = 0.6 (the [SIM] challenge band)."""
    return RuleConfig(accuracy_up=0.9, accuracy_down=0.6)


class RuleBasedPolicy:
    """Closed-loop rule baseline. Deterministic, no randomness, no state between calls."""

    def __init__(self, config: RuleConfig) -> None:
        if not isinstance(config, RuleConfig):
            raise TypeError(f"config must be a RuleConfig, got {config!r}")
        self._config = config

    @property
    def config(self) -> RuleConfig:
        """The thresholds and orders."""
        return self._config

    def propose(
        self,
        state: DifficultyState,
        mask: np.ndarray,
        last_observation: object,
        context: SafetyContext,
    ) -> Action:
        """Propose an action from the accuracy of the last set (only observable fields are read)."""
        if not getattr(last_observation, "completed", False):
            raise ValueError("the rule needs the observation of a completed set")
        accuracy = getattr(last_observation, "target_accuracy", None)
        if accuracy is None:
            raise ValueError("the rule needs a target accuracy, got None")

        if accuracy >= self._config.accuracy_up:
            order = self._config.harder_order
        elif accuracy < self._config.accuracy_down:
            order = self._config.easier_order
        else:
            return Action.KEEP
        for action in order:
            if mask[action_index(action)]:
                return action
        return Action.KEEP
