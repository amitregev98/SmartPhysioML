"""Tests for backend.core.actions (DEV-002)."""

import pytest

from backend.core.actions import Action, action_effect, difficulty_direction, ensure_action
from backend.core.difficulty import Dimension


def test_action_members_order_and_values() -> None:
    assert [(a.name, a.value) for a in Action] == [
        ("KEEP", 0),
        ("INCREASE_ANGLE", 1),
        ("DECREASE_ANGLE", 2),
        ("INCREASE_ZONE", 3),
        ("DECREASE_ZONE", 4),
        ("INCREASE_REPS", 5),
        ("DECREASE_REPS", 6),
    ]


def test_action_is_not_an_int() -> None:
    assert Action.KEEP != 0
    assert Action.INCREASE_ANGLE != 1


@pytest.mark.parametrize("bad_value", [0, 1, True, "KEEP", None, 1.0])
def test_ensure_action_rejects_non_actions(bad_value: object) -> None:
    with pytest.raises(TypeError):
        ensure_action(bad_value)


@pytest.mark.parametrize("action", list(Action))
def test_ensure_action_accepts_members(action: Action) -> None:
    assert ensure_action(action) is action


def test_keep_has_no_effect() -> None:
    assert action_effect(Action.KEEP) is None


def test_non_keep_actions_cover_each_dimension_and_direction_once() -> None:
    effects = [action_effect(a) for a in Action if a is not Action.KEEP]
    expected = {(d, delta) for d in Dimension for delta in (+1, -1)}
    assert all(e is not None for e in effects)
    assert len(effects) == 6
    assert set(effects) == expected


def test_action_effect_rejects_non_actions() -> None:
    with pytest.raises(TypeError):
        action_effect(3)  # pyright: ignore[reportArgumentType]  # invalid-input: a plain int is not an Action


@pytest.mark.parametrize(
    ("action", "direction"),
    [
        (Action.KEEP, 0),
        (Action.INCREASE_ANGLE, +1),
        (Action.DECREASE_ANGLE, -1),
        (Action.INCREASE_ZONE, -1),  # larger zone is easier
        (Action.DECREASE_ZONE, +1),
        (Action.INCREASE_REPS, +1),
        (Action.DECREASE_REPS, -1),
    ],
)
def test_difficulty_direction_table(action: Action, direction: int) -> None:
    assert difficulty_direction(action) == direction
