"""Independent reviewer tests for DEV-002 (state/action space, Model A)."""

from __future__ import annotations

import itertools
import random

import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config
from backend.rl.spaces import StateSpace, action_at, action_index


def _config(n_angle: int, n_zone: int, n_reps: int) -> DifficultyConfig:
    return DifficultyConfig(
        target_angles_deg=tuple(range(1, n_angle + 1)),
        target_zone_tolerances_deg=tuple(range(1, n_zone + 1)),
        repetition_counts=tuple(range(1, n_reps + 1)),
    )


def test_index_is_bijection_for_random_shapes_and_matches_row_major() -> None:
    rng = random.Random(20261204)
    shapes = [(rng.randint(1, 6), rng.randint(1, 6), rng.randint(1, 6)) for _ in range(12)]
    shapes += [(1, 1, 1), (5, 3, 4)]
    for shape in shapes:
        space = StateSpace(_config(*shape))
        n_a, n_z, n_r = shape
        seen = set()
        for a, z, r in itertools.product(range(n_a), range(n_z), range(n_r)):
            state = DifficultyState(a, z, r)
            i = space.index_of(state)
            assert i == (a * n_z + z) * n_r + r  # formula written independently
            assert i == a * n_z * n_r + z * n_r + r  # expanded form
            assert space.state_at(i) == state
            seen.add(i)
        assert seen == set(range(n_a * n_z * n_r))
        assert space.size == n_a * n_z * n_r


def test_enum_is_not_an_int_and_indices_round_trip() -> None:
    assert Action.KEEP != 0
    assert [action_index(a) for a in Action] == list(range(7))
    for a in Action:
        assert action_at(action_index(a)) is a
    with pytest.raises(TypeError):
        action_index(1)  # pyright: ignore[reportArgumentType]  # invalid-input: a plain int is not an Action and must raise TypeError
    with pytest.raises(TypeError):
        action_at(True)
    for bad in (-1, 7):
        with pytest.raises(IndexError):
            action_at(bad)


def test_difficulty_direction_table() -> None:
    expected = {
        Action.KEEP: 0,
        Action.INCREASE_ANGLE: 1,
        Action.DECREASE_ANGLE: -1,
        Action.INCREASE_ZONE: -1,
        Action.DECREASE_ZONE: 1,
        Action.INCREASE_REPS: 1,
        Action.DECREASE_REPS: -1,
    }
    assert {a: difficulty_direction(a) for a in Action} == expected


@pytest.mark.parametrize(
    "angles,zones,reps",
    [
        ((), (1,), (1,)),
        ((1, 1), (1,), (1,)),
        ((2, 1), (1,), (1,)),
        ((1,), (0,), (1,)),
        ((1,), (float("nan"),), (1,)),
        ((1,), (float("inf"),), (1,)),
        ((1,), (1,), (0,)),
        ((1,), (1,), (1.0,)),
        ((1,), (1,), (True,)),
        ((True,), (1,), (1,)),
    ],
)
def test_config_rejects_bad_values(angles: tuple, zones: tuple, reps: tuple) -> None:
    with pytest.raises((ValueError, TypeError)):
        DifficultyConfig(angles, zones, reps)


def test_state_boundaries_against_sim_config() -> None:
    config = simulation_example_config()
    assert config.level_counts == (5, 3, 4)
    assert config.is_valid_state(DifficultyState(4, 2, 3))
    for bad in (DifficultyState(5, 0, 0), DifficultyState(0, 3, 0), DifficultyState(0, 0, 4)):
        assert not config.is_valid_state(bad)
    for bad_level in (1.0, True, "1", None):
        with pytest.raises(TypeError):
            DifficultyState(bad_level, 0, 0)  # pyright: ignore[reportArgumentType]  # invalid-input: float, bool, str and None levels must raise TypeError
    with pytest.raises(ValueError):
        DifficultyState(-1, 0, 0)
