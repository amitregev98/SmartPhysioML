"""Tests for mixed targets within a set (D-098, Proposed). [SIM] values, not clinical."""

from dataclasses import replace

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, ExerciseSettings, repetition_target_angles, simulation_example_config
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile

CONFIG = simulation_example_config()
ANGLES = CONFIG.target_angles_deg
MIXED = replace(CONFIG, mixed_targets=True)


def test_example_from_the_decision() -> None:
    assert repetition_target_angles(ANGLES, 3, 5) == (120.0, 90.0, 120.0, 60.0, 120.0)


@pytest.mark.parametrize("level", range(len(ANGLES)))
@pytest.mark.parametrize("reps", CONFIG.repetition_counts)
def test_level_angle_is_the_hardest_and_used_in_at_least_half(level: int, reps: int) -> None:
    angles = repetition_target_angles(ANGLES, level, reps)
    assert len(angles) == reps
    assert max(angles) == ANGLES[level]
    assert angles.count(ANGLES[level]) == (reps + 1) // 2 or level == 0
    if level > 0 and reps > 1:
        assert len(set(angles)) > 1


def test_lowest_level_has_no_lower_angles() -> None:
    assert repetition_target_angles(ANGLES, 0, 5) == (30.0,) * 5


@pytest.mark.parametrize(("level", "reps"), [(-1, 3), (5, 3), (2, 0)])
def test_invalid_arguments(level: int, reps: int) -> None:
    with pytest.raises(ValueError):
        repetition_target_angles(ANGLES, level, reps)


def test_default_config_keeps_one_angle_per_set() -> None:
    settings = CONFIG.settings_for(DifficultyState(3, 1, 1))
    assert settings.repetition_angles_deg is None
    assert all(settings.angle_of_repetition(k) == 120.0 for k in range(5))


def test_mixed_config_gives_each_repetition_its_angle() -> None:
    settings = MIXED.settings_for(DifficultyState(3, 1, 1))
    assert settings.repetition_angles_deg == (120.0, 90.0, 120.0, 60.0, 120.0)
    assert settings.target_angle_deg == 120.0


def test_settings_reject_a_wrong_number_of_angles() -> None:
    with pytest.raises(ValueError):
        ExerciseSettings(120.0, 10.0, 5, repetition_angles_deg=(120.0, 90.0))


def test_mixed_flag_must_be_bool() -> None:
    with pytest.raises(TypeError):
        replace(CONFIG, mixed_targets="yes")  # pyright: ignore[reportArgumentType]  # invalid-input: a str flag must raise TypeError


def _hit_rate(config, seed: int) -> float:
    patient = SyntheticPatient(get_profile("limited"), np.random.default_rng(seed))
    patient.start_session()
    result = patient.perform_set(config.settings_for(DifficultyState(4, 1, 1)))  # up to 150°
    return result.observation.target_accuracy or 0.0


def test_simulator_lower_targets_are_easier_for_a_limited_patient() -> None:
    """With mixed targets some repetitions are below 150°, so a limited patient hits more often."""
    single = np.mean([_hit_rate(CONFIG, s) for s in range(200)])
    mixed = np.mean([_hit_rate(MIXED, s) for s in range(200)])
    assert mixed > single


def test_simulator_draws_the_same_random_numbers() -> None:
    """Mixing targets changes only the angles, not the random stream: equal angles → equal result."""
    a = SyntheticPatient(get_profile("intermediate"), np.random.default_rng(5))
    b = SyntheticPatient(get_profile("intermediate"), np.random.default_rng(5))
    a.start_session()
    b.start_session()
    s = DifficultyState(0, 1, 1)  # lowest level: mixed and single are the same angles
    assert a.perform_set(CONFIG.settings_for(s)).observation == b.perform_set(MIXED.settings_for(s)).observation
