"""Tests for backend.core.transitions (DEV-003). Exhaustive over small configs."""

import pytest

from backend.core.actions import Action, action_effect
from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config
from backend.core.transitions import InvalidActionError, apply_action, is_valid_action, valid_actions
from backend.rl.spaces import StateSpace


def config_with_counts(n_angle: int, n_zone: int, n_reps: int) -> DifficultyConfig:
    """Config with given level counts (values are arbitrary test data)."""
    return DifficultyConfig(
        target_angles_deg=tuple(10 * (i + 1) for i in range(n_angle)),
        target_zone_tolerances_deg=tuple(i + 1 for i in range(n_zone)),
        repetition_counts=tuple(i + 1 for i in range(n_reps)),
    )


CONFIG_COUNTS = [(5, 3, 4), (1, 3, 2), (2, 2, 2)]


def expected_valid_count(state: DifficultyState, counts: tuple[int, int, int]) -> int:
    """1 (KEEP) + one action per possible move up and per possible move down."""
    total = 1
    for level, count in zip(state.as_tuple(), counts):
        total += int(level < count - 1) + int(level > 0)
    return total


@pytest.mark.parametrize("counts", CONFIG_COUNTS)
def test_valid_action_transitions_satisfy_invariants(counts: tuple[int, int, int]) -> None:
    config = config_with_counts(*counts)
    for state in StateSpace(config):
        assert apply_action(state, Action.KEEP, config) == state
        for action in valid_actions(state, config):
            new_state = apply_action(state, action, config)
            assert apply_action(state, action, config) == new_state  # deterministic
            config.validate_state(new_state)  # closure
            if action is Action.KEEP:
                continue
            differences = [new - old for new, old in zip(new_state.as_tuple(), state.as_tuple())]
            assert sorted(abs(d) for d in differences) == [0, 0, 1]  # one coordinate, one level
            effect = action_effect(action)
            assert effect is not None  # KEEP was skipped above
            dimension, level_change = effect
            assert new_state.level(dimension) - state.level(dimension) == level_change


@pytest.mark.parametrize("counts", CONFIG_COUNTS)
def test_increase_then_decrease_returns_to_start(counts: tuple[int, int, int]) -> None:
    config = config_with_counts(*counts)
    pairs = [
        (Action.INCREASE_ANGLE, Action.DECREASE_ANGLE),
        (Action.INCREASE_ZONE, Action.DECREASE_ZONE),
        (Action.INCREASE_REPS, Action.DECREASE_REPS),
    ]
    for state in StateSpace(config):
        for up, down in pairs:
            if is_valid_action(state, up, config):
                assert apply_action(apply_action(state, up, config), down, config) == state


@pytest.mark.parametrize("counts", CONFIG_COUNTS)
def test_invalid_actions_raise_and_agree_with_valid_actions(counts: tuple[int, int, int]) -> None:
    config = config_with_counts(*counts)
    for state in StateSpace(config):
        valid = valid_actions(state, config)
        for action in Action:
            assert is_valid_action(state, action, config) == (action in valid)
            if action not in valid:
                with pytest.raises(InvalidActionError) as error:
                    apply_action(state, action, config)
                assert error.value.state == state
                assert error.value.action is action


@pytest.mark.parametrize("counts", CONFIG_COUNTS)
def test_valid_action_count_follows_formula(counts: tuple[int, int, int]) -> None:
    config = config_with_counts(*counts)
    for state in StateSpace(config):
        valid = valid_actions(state, config)
        assert len(valid) == expected_valid_count(state, counts)
        assert valid[0] is Action.KEEP
        assert list(valid) == sorted(valid, key=lambda a: a.value)  # Action order


def test_simulation_config_totals_corners_and_interior() -> None:
    config = simulation_example_config()
    counts = config.level_counts
    sizes = [len(valid_actions(s, config)) for s in StateSpace(config)]
    assert sum(sizes) == 326
    assert len(valid_actions(DifficultyState(0, 0, 0), config)) == 4
    assert len(valid_actions(DifficultyState(2, 1, 1), config)) == 7
    assert min(sizes) == 4 and max(sizes) == 7
    assert counts == (5, 3, 4)


def test_corner_states_have_the_expected_actions() -> None:
    config = simulation_example_config()
    assert valid_actions(DifficultyState(0, 0, 0), config) == (
        Action.KEEP,
        Action.INCREASE_ANGLE,
        Action.INCREASE_ZONE,
        Action.INCREASE_REPS,
    )
    assert valid_actions(DifficultyState(4, 2, 3), config) == (
        Action.KEEP,
        Action.DECREASE_ANGLE,
        Action.DECREASE_ZONE,
        Action.DECREASE_REPS,
    )


def test_dimension_with_one_level_never_moves() -> None:
    config = config_with_counts(1, 3, 2)
    for state in StateSpace(config):
        valid = valid_actions(state, config)
        assert Action.INCREASE_ANGLE not in valid
        assert Action.DECREASE_ANGLE not in valid


def test_invalid_action_is_never_turned_into_keep() -> None:
    config = simulation_example_config()
    state = DifficultyState(0, 0, 0)
    with pytest.raises(InvalidActionError):
        apply_action(state, Action.DECREASE_ANGLE, config)
    assert isinstance(InvalidActionError(state, Action.DECREASE_ANGLE), ValueError)


@pytest.mark.parametrize("bad_action", [1, "KEEP", None])
def test_non_actions_raise_type_error(bad_action: object) -> None:
    config = simulation_example_config()
    state = DifficultyState(1, 1, 1)
    for function in (is_valid_action, apply_action):
        with pytest.raises(TypeError):
            function(state, bad_action, config)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-Action must be rejected


def test_bad_state_is_a_caller_error_not_an_invalid_action() -> None:
    config = simulation_example_config()
    outside = DifficultyState(5, 0, 0)
    for call in (
        lambda: is_valid_action(outside, Action.KEEP, config),
        lambda: apply_action(outside, Action.KEEP, config),
        lambda: valid_actions(outside, config),
    ):
        with pytest.raises(ValueError) as error:
            call()
        assert not isinstance(error.value, InvalidActionError)
    with pytest.raises(TypeError):
        apply_action((0, 0, 0), Action.KEEP, config)  # pyright: ignore[reportArgumentType]  # invalid-input: a plain tuple is not a DifficultyState
