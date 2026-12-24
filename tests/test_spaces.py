"""Tests for backend.rl.spaces (DEV-002)."""

import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_at, action_index


def config_with_counts(n_angle: int, n_zone: int, n_reps: int) -> DifficultyConfig:
    """Build a config with the given level counts (values are arbitrary test data)."""
    return DifficultyConfig(
        target_angles_deg=tuple(10 * (i + 1) for i in range(n_angle)),
        target_zone_tolerances_deg=tuple(i + 1 for i in range(n_zone)),
        repetition_counts=tuple(i + 1 for i in range(n_reps)),
    )


SMALL_COUNTS = [(1, 1, 1), (2, 3, 1), (1, 4, 2), (5, 3, 4)]


@pytest.mark.parametrize("counts", SMALL_COUNTS)
def test_index_is_a_bijection_and_round_trips(counts: tuple[int, int, int]) -> None:
    space = StateSpace(config_with_counts(*counts))
    expected_size = counts[0] * counts[1] * counts[2]
    assert space.shape == counts
    assert space.size == len(space) == expected_size
    indices = [space.index_of(s) for s in space]
    assert sorted(indices) == list(range(expected_size))
    for state in space:
        assert space.state_at(space.index_of(state)) == state


@pytest.mark.parametrize("counts", SMALL_COUNTS)
def test_enumeration_is_in_index_and_lexicographic_order(counts: tuple[int, int, int]) -> None:
    space = StateSpace(config_with_counts(*counts))
    states = space.states()
    assert list(space) == list(states)
    assert [space.index_of(s) for s in states] == list(range(space.size))
    assert list(states) == sorted(states)


def test_example_indices_for_simulation_config() -> None:
    space = StateSpace(simulation_example_config())
    assert space.size == 60
    assert space.index_of(DifficultyState(0, 0, 0)) == 0
    assert space.index_of(DifficultyState(4, 2, 3)) == 59
    assert space.index_of(DifficultyState(1, 0, 0)) == 12
    assert space.index_of(DifficultyState(0, 1, 0)) == 4


def test_index_error_cases() -> None:
    space = StateSpace(simulation_example_config())
    with pytest.raises(IndexError):
        space.state_at(60)
    with pytest.raises(IndexError):
        space.state_at(-1)
    with pytest.raises(TypeError):
        space.state_at(1.0)  # pyright: ignore[reportArgumentType]  # invalid-input: a float index must be rejected
    with pytest.raises(TypeError):
        space.state_at(True)


def test_foreign_state_is_rejected() -> None:
    space = StateSpace(simulation_example_config())
    with pytest.raises(ValueError):
        space.index_of(DifficultyState(5, 0, 0))
    with pytest.raises(TypeError):
        space.index_of((0, 0, 0))  # pyright: ignore[reportArgumentType]  # invalid-input: a plain tuple is not a DifficultyState


def test_equal_configs_enumerate_identically() -> None:
    first = StateSpace(simulation_example_config())
    second = StateSpace(simulation_example_config())
    assert first.states() == second.states()


def test_action_index_round_trip_over_all_actions() -> None:
    assert NUMBER_OF_ACTIONS == len(Action) == 7
    for index in range(NUMBER_OF_ACTIONS):
        assert action_index(action_at(index)) == index
    for action in Action:
        assert action_at(action_index(action)) is action


def test_action_helpers_reject_invalid_input() -> None:
    with pytest.raises(IndexError):
        action_at(7)
    with pytest.raises(IndexError):
        action_at(-1)
    with pytest.raises(TypeError):
        action_at(1.0)  # pyright: ignore[reportArgumentType]  # invalid-input: a float index must be rejected
    with pytest.raises(TypeError):
        action_at(True)
    with pytest.raises(TypeError):
        action_index(1)  # pyright: ignore[reportArgumentType]  # invalid-input: a plain int is not an Action
