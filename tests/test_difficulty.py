"""Tests for backend.core.difficulty (DEV-002)."""

import dataclasses
import math

import pytest

from backend.core.difficulty import (
    DIMENSIONS,
    HARDER_DIRECTION,
    DifficultyConfig,
    DifficultyState,
    Dimension,
    ExerciseSettings,
    simulation_example_config,
)

FIELD_NAMES = ["target_angle_level", "target_zone_level", "repetitions_level"]


# ---- DifficultyState ----


def test_state_has_exactly_the_three_level_fields() -> None:
    assert [f.name for f in dataclasses.fields(DifficultyState)] == FIELD_NAMES


def test_state_is_immutable() -> None:
    state = DifficultyState(1, 2, 3)
    with pytest.raises(dataclasses.FrozenInstanceError):
        state.target_angle_level = 0  # pyright: ignore[reportAttributeAccessIssue]  # invalid-input: assigning to a frozen dataclass field must raise


def test_state_is_hashable_and_equal_by_value() -> None:
    assert DifficultyState(1, 2, 3) == DifficultyState(1, 2, 3)
    assert len({DifficultyState(1, 2, 3), DifficultyState(1, 2, 3)}) == 1
    assert DifficultyState(1, 2, 3) != DifficultyState(1, 2, 4)


@pytest.mark.parametrize("field_index", [0, 1, 2])
@pytest.mark.parametrize("bad_value", [True, 1.0, "1", None])
def test_state_rejects_non_int_levels(field_index: int, bad_value: object) -> None:
    levels: list[object] = [0, 0, 0]
    levels[field_index] = bad_value
    with pytest.raises(TypeError):
        DifficultyState(*levels)  # pyright: ignore[reportArgumentType]  # invalid-input: non-int levels must be rejected


@pytest.mark.parametrize("field_index", [0, 1, 2])
def test_state_rejects_negative_levels(field_index: int) -> None:
    levels = [0, 0, 0]
    levels[field_index] = -1
    with pytest.raises(ValueError):
        DifficultyState(*levels)


def test_with_level_returns_new_validated_state() -> None:
    state = DifficultyState(1, 1, 1)
    changed = state.with_level(Dimension.TARGET_ZONE, 2)
    assert changed == DifficultyState(1, 2, 1)
    assert state == DifficultyState(1, 1, 1)  # original untouched
    with pytest.raises(ValueError):
        state.with_level(Dimension.REPETITIONS, -1)
    with pytest.raises(TypeError):
        state.with_level(Dimension.REPETITIONS, 1.5)  # pyright: ignore[reportArgumentType]  # invalid-input: a float level must be rejected


def test_level_and_as_tuple() -> None:
    state = DifficultyState(4, 0, 2)
    assert [state.level(d) for d in DIMENSIONS] == [4, 0, 2]
    assert state.as_tuple() == (4, 0, 2)


def test_states_sort_lexicographically() -> None:
    states = [DifficultyState(1, 0, 0), DifficultyState(0, 2, 1), DifficultyState(0, 1, 5)]
    assert sorted(states) == [DifficultyState(0, 1, 5), DifficultyState(0, 2, 1), DifficultyState(1, 0, 0)]


# ---- Direction table ----


def test_harder_direction_matches_specification_and_is_read_only() -> None:
    assert HARDER_DIRECTION[Dimension.TARGET_ANGLE] == +1
    assert HARDER_DIRECTION[Dimension.TARGET_ZONE] == -1
    assert HARDER_DIRECTION[Dimension.REPETITIONS] == +1
    with pytest.raises(TypeError):
        HARDER_DIRECTION[Dimension.TARGET_ANGLE] = -1  # pyright: ignore[reportIndexIssue]  # invalid-input: the read-only mapping must reject item assignment


# ---- ExerciseSettings ----


def test_settings_store_floats_and_validate() -> None:
    settings = ExerciseSettings(90, 10, 5)
    assert isinstance(settings.target_angle_deg, float)
    assert isinstance(settings.target_zone_tolerance_deg, float)
    with pytest.raises(ValueError):
        ExerciseSettings(0, 10, 5)
    with pytest.raises(ValueError):
        ExerciseSettings(90, math.nan, 5)
    with pytest.raises(ValueError):
        ExerciseSettings(90, 10, 0)
    with pytest.raises(TypeError):
        ExerciseSettings(90, 10, True)


# ---- DifficultyConfig validation ----


def make_config(**overrides: object) -> DifficultyConfig:
    values: dict[str, object] = {
        "target_angles_deg": (10, 20),
        "target_zone_tolerances_deg": (1, 2),
        "repetition_counts": (1, 2),
    }
    values.update(overrides)
    return DifficultyConfig(**values)  # pyright: ignore[reportArgumentType]  # analyzer-limit: keyword unpacking of a dict[str, object] cannot be typed per field; the helper builds invalid configs on purpose


@pytest.mark.parametrize("field", ["target_angles_deg", "target_zone_tolerances_deg", "repetition_counts"])
@pytest.mark.parametrize("bad_sequence", [(), (2, 1), (1, 1)])
def test_config_rejects_empty_unsorted_or_duplicate(field: str, bad_sequence: tuple[int, ...]) -> None:
    with pytest.raises(ValueError):
        make_config(**{field: bad_sequence})


@pytest.mark.parametrize("field", ["target_angles_deg", "target_zone_tolerances_deg"])
@pytest.mark.parametrize("bad_value", [0, -5, math.nan, math.inf])
def test_config_rejects_non_positive_or_non_finite_degrees(field: str, bad_value: float) -> None:
    with pytest.raises(ValueError):
        make_config(**{field: (bad_value, 100)})
    with pytest.raises(ValueError):
        make_config(**{field: (1, bad_value)})


@pytest.mark.parametrize("bad_sequence", [(True, 2), (1.0, 2.0), (1.5, 2)])
def test_config_rejects_bool_and_float_repetitions(bad_sequence: tuple[object, ...]) -> None:
    with pytest.raises(TypeError):
        make_config(repetition_counts=bad_sequence)


def test_config_rejects_zero_repetitions() -> None:
    with pytest.raises(ValueError):
        make_config(repetition_counts=(0, 1))


@pytest.mark.parametrize("field", ["target_angles_deg", "target_zone_tolerances_deg", "repetition_counts"])
@pytest.mark.parametrize("bad_value", ["123", 5])
def test_config_rejects_text_and_bare_numbers(field: str, bad_value: object) -> None:
    with pytest.raises(TypeError):
        make_config(**{field: bad_value})


def test_config_converts_lists_to_tuples() -> None:
    config = make_config(target_angles_deg=[10, 20], repetition_counts=[1, 2])
    assert config.target_angles_deg == (10.0, 20.0)
    assert config.repetition_counts == (1, 2)


def test_config_is_immutable() -> None:
    config = make_config()
    with pytest.raises(dataclasses.FrozenInstanceError):
        config.repetition_counts = (1,)  # pyright: ignore[reportAttributeAccessIssue]  # invalid-input: assigning to a frozen dataclass field must raise


# ---- State validation against a config ----


@pytest.mark.parametrize("dimension", list(DIMENSIONS))
def test_validate_state_accepts_last_level_and_rejects_one_beyond(dimension: Dimension) -> None:
    config = simulation_example_config()
    last = config.level_count(dimension) - 1
    base = DifficultyState(0, 0, 0)
    config.validate_state(base.with_level(dimension, last))
    assert config.is_valid_state(base.with_level(dimension, last))
    too_high = base.with_level(dimension, last + 1)
    with pytest.raises(ValueError, match=dimension.value):
        config.validate_state(too_high)
    assert not config.is_valid_state(too_high)


def test_validate_state_rejects_non_state() -> None:
    with pytest.raises(TypeError):
        simulation_example_config().validate_state((0, 0, 0))  # pyright: ignore[reportArgumentType]  # invalid-input: a plain tuple is not a DifficultyState


def test_settings_for_corners_and_middle_state() -> None:
    config = simulation_example_config()
    assert config.settings_for(DifficultyState(0, 0, 0)) == ExerciseSettings(30, 5, 3)
    assert config.settings_for(DifficultyState(4, 2, 3)) == ExerciseSettings(150, 15, 10)
    assert config.settings_for(DifficultyState(2, 1, 2)) == ExerciseSettings(90, 10, 7)
    with pytest.raises(ValueError):
        config.settings_for(DifficultyState(5, 0, 0))


def test_physical_value_per_dimension() -> None:
    config = simulation_example_config()
    assert config.physical_value(Dimension.TARGET_ANGLE, 1) == 60
    assert config.physical_value(Dimension.TARGET_ZONE, 2) == 15
    assert config.physical_value(Dimension.REPETITIONS, 3) == 10


# ---- Simulation example ----


def test_example_config_values_and_label() -> None:
    config = simulation_example_config()
    assert config.target_angles_deg == (30, 60, 90, 120, 150)
    assert config.target_zone_tolerances_deg == (5, 10, 15)
    assert config.repetition_counts == (3, 5, 7, 10)
    assert config.level_counts == (5, 3, 4)
    doc = simulation_example_config.__doc__ or ""
    assert "SIMULATION-ONLY" in doc
    assert "not clinically validated" in doc.lower()
