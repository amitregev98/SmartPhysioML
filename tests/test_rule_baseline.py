"""Tests of the rule-based baseline (DEV-008, AC-2). SIMULATION-ONLY."""

from dataclasses import dataclass

import numpy as np
import pytest

from backend.core.actions import Action, action_effect
from backend.core.difficulty import DifficultyState, Dimension, simulation_example_config
from backend.rl.spaces import action_index, action_mask
from backend.safety.constraints import SafetyContext
from backend.safety.gate import SafetyGate
from backend.training.baselines import (
    EASIER_ORDER,
    HARDER_ORDER,
    RuleBasedPolicy,
    RuleConfig,
    simulation_example_rule_config,
)

CONFIG = simulation_example_config()
GATE = SafetyGate(CONFIG)
CONTEXT = SafetyContext(completed_sets=1)


@dataclass(frozen=True)
class Observation:
    """The observable fields the rule is allowed to read."""

    completed: bool
    target_accuracy: float | None


def permitted_mask(levels: tuple[int, int, int]) -> np.ndarray:
    """Selection mask of a state under the level bounds only."""
    return action_mask(GATE.permitted_actions(DifficultyState(*levels), CONTEXT))


def propose(accuracy: float | None, levels: tuple[int, int, int] = (2, 1, 1), mask: np.ndarray | None = None,
            completed: bool = True) -> Action:  # fmt: skip
    policy = RuleBasedPolicy(simulation_example_rule_config())
    mask = permitted_mask(levels) if mask is None else mask
    return policy.propose(DifficultyState(*levels), mask, Observation(completed, accuracy), CONTEXT)


def test_preregistered_thresholds_and_orders() -> None:
    config = simulation_example_rule_config()
    assert (config.accuracy_up, config.accuracy_down) == (0.9, 0.6)
    assert config.harder_order == (Action.INCREASE_ANGLE, Action.INCREASE_REPS, Action.DECREASE_ZONE)
    assert config.easier_order == (Action.INCREASE_ZONE, Action.DECREASE_REPS, Action.DECREASE_ANGLE)
    # The easier order visits the dimensions in the reverse order of the harder one.

    def dimension_of(action: Action) -> Dimension:
        effect = action_effect(action)
        assert effect is not None
        return effect[0]

    harder_dimensions = [dimension_of(a) for a in config.harder_order]
    easier_dimensions = [dimension_of(a) for a in config.easier_order]
    assert easier_dimensions == list(reversed(harder_dimensions))


def test_high_accuracy_tries_the_harder_order() -> None:
    assert propose(0.95) is Action.INCREASE_ANGLE
    assert propose(0.95, (4, 1, 1)) is Action.INCREASE_REPS  # angle at its maximum
    assert propose(0.95, (4, 1, 3)) is Action.DECREASE_ZONE  # angle and repetitions at their maximum
    assert propose(0.95, (4, 0, 3)) is Action.KEEP  # all three blocked


def test_low_accuracy_tries_the_easier_order() -> None:
    assert propose(0.3) is Action.INCREASE_ZONE
    assert propose(0.3, (2, 2, 1)) is Action.DECREASE_REPS  # zone at its maximum
    assert propose(0.3, (2, 2, 0)) is Action.DECREASE_ANGLE  # repetitions at their minimum too
    assert propose(0.3, (0, 2, 0)) is Action.KEEP  # all three blocked


@pytest.mark.parametrize(
    ("accuracy", "expected"),
    [
        (0.9, Action.INCREASE_ANGLE),  # a_up is inclusive
        (0.8999, Action.KEEP),
        (0.75, Action.KEEP),
        (0.6, Action.KEEP),  # a_down is exclusive
        (0.5999, Action.INCREASE_ZONE),
        (1.0, Action.INCREASE_ANGLE),
        (0.0, Action.INCREASE_ZONE),
    ],
)
def test_threshold_boundaries(accuracy: float, expected: Action) -> None:
    assert propose(accuracy) is expected


def test_mask_that_excludes_the_first_choice_is_respected() -> None:
    mask = permitted_mask((2, 1, 1))
    mask[action_index(Action.INCREASE_ANGLE)] = False
    assert propose(0.95, mask=mask) is Action.INCREASE_REPS
    mask[action_index(Action.INCREASE_REPS)] = False
    mask[action_index(Action.DECREASE_ZONE)] = False
    assert propose(0.95, mask=mask) is Action.KEEP
    easy = permitted_mask((2, 1, 1))
    easy[action_index(Action.INCREASE_ZONE)] = False
    assert propose(0.1, mask=easy) is Action.DECREASE_REPS


def test_the_proposal_is_always_allowed_by_the_mask() -> None:
    for levels in ((a, z, r) for a in range(5) for z in range(3) for r in range(4)):
        mask = permitted_mask(levels)
        for accuracy in (0.0, 0.3, 0.6, 0.75, 0.9, 1.0):
            assert mask[action_index(propose(accuracy, levels, mask))]


def test_misuse_fails_loudly() -> None:
    with pytest.raises(ValueError):
        propose(None)
    with pytest.raises(ValueError):
        propose(0.95, completed=False)


def test_only_observable_fields_are_read_and_no_randomness_is_used() -> None:
    read: list[str] = []

    class Spy:
        def __getattribute__(self, name: str) -> object:
            read.append(name)
            return {"completed": True, "target_accuracy": 0.95}[name]

    policy = RuleBasedPolicy(simulation_example_rule_config())
    state_before = np.random.get_state(legacy=True)
    assert isinstance(state_before, tuple)  # legacy=True (the runtime default) returns the tuple form
    before = state_before[1].copy()
    first = policy.propose(DifficultyState(2, 1, 1), permitted_mask((2, 1, 1)), Spy(), CONTEXT)
    second = policy.propose(DifficultyState(2, 1, 1), permitted_mask((2, 1, 1)), Spy(), CONTEXT)
    assert first is second is Action.INCREASE_ANGLE
    assert set(read) <= {"completed", "target_accuracy"}
    state_after = np.random.get_state(legacy=True)
    assert isinstance(state_after, tuple)
    assert (state_after[1] == before).all()
    assert not hasattr(policy, "_rng")


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"accuracy_up": True, "accuracy_down": 0.6}, TypeError),
        ({"accuracy_up": 0.9, "accuracy_down": "0.6"}, TypeError),
        ({"accuracy_up": float("nan"), "accuracy_down": 0.6}, ValueError),
        ({"accuracy_up": 0.9, "accuracy_down": float("inf")}, ValueError),
        ({"accuracy_up": 0.5, "accuracy_down": 0.6}, ValueError),  # a_down > a_up
        ({"accuracy_up": 1.1, "accuracy_down": 0.6}, ValueError),
        ({"accuracy_up": 0.9, "accuracy_down": -0.1}, ValueError),
        # an easier action in the harder order
        ({"accuracy_up": 0.9, "accuracy_down": 0.6,
          "harder_order": (Action.INCREASE_ANGLE, Action.INCREASE_REPS, Action.INCREASE_ZONE)}, ValueError),
        # two actions of the same dimension
        ({"accuracy_up": 0.9, "accuracy_down": 0.6,
          "harder_order": (Action.INCREASE_ANGLE, Action.INCREASE_REPS, Action.INCREASE_ANGLE)}, ValueError),
        # wrong number of actions, wrong type, KEEP
        ({"accuracy_up": 0.9, "accuracy_down": 0.6, "easier_order": (Action.INCREASE_ZONE,)}, TypeError),
        ({"accuracy_up": 0.9, "accuracy_down": 0.6, "easier_order": (1, 2, 3)}, TypeError),
        ({"accuracy_up": 0.9, "accuracy_down": 0.6,
          "easier_order": (Action.KEEP, Action.DECREASE_REPS, Action.DECREASE_ANGLE)}, ValueError),
    ],
)
def test_rule_config_validation(kwargs: dict[str, object], error: type[Exception]) -> None:
    with pytest.raises(error):
        RuleConfig(**kwargs)  # pyright: ignore[reportArgumentType]  # invalid-input: parametrized invalid thresholds and orders must be rejected


def test_equal_thresholds_are_allowed_and_orders_are_exported() -> None:
    config = RuleConfig(accuracy_up=0.7, accuracy_down=0.7)
    assert config.harder_order == HARDER_ORDER and config.easier_order == EASIER_ORDER


def test_policy_needs_a_rule_config() -> None:
    with pytest.raises(TypeError):
        RuleBasedPolicy(None)  # pyright: ignore[reportArgumentType]  # invalid-input: a missing RuleConfig must be rejected
