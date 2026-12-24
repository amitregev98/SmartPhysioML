"""Tests of the six synthetic patient profiles (SIMULATION-ONLY values)."""

import math
from dataclasses import fields, replace

import numpy as np
import pytest

from backend.core.difficulty import ExerciseSettings
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, PatientProfile, all_profiles, get_profile

SAMPLES = 300
EASY = ExerciseSettings(30, 15, 3)


def test_exactly_the_six_named_profiles_in_order() -> None:
    assert PROFILE_NAMES == (
        "limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable",
    )
    assert tuple(p.name for p in all_profiles()) == PROFILE_NAMES
    assert all(get_profile(name).name == name for name in PROFILE_NAMES)


def test_unknown_profile_name_raises_key_error() -> None:
    with pytest.raises(KeyError):
        get_profile("optimal")


def test_profile_table_values() -> None:
    """Spot checks against the documented table (all values are SIMULATION-ONLY)."""
    limited, advanced = get_profile("limited"), get_profile("advanced")
    assert (limited.reach_capacity_deg, limited.precision_sd_deg, limited.quit_strain_tolerance) == (70, 8, 0.3)
    assert (advanced.reach_capacity_deg, advanced.fatigue_per_rep, advanced.seconds_per_rep) == (160, 0.01, 2.5)
    sensitive = get_profile("fatigue_sensitive")
    assert (sensitive.fatigue_per_rep, sensitive.recovery_between_sets, sensitive.reach_loss_at_full_fatigue) == (
        0.08, 0.3, 0.3)
    assert get_profile("gradually_improving").improvement_per_session_deg == 5.0
    variable = get_profile("variable")
    assert (variable.session_variability_sd, variable.time_noise_sd, variable.quality_noise_sd) == (0.15, 0.2, 0.1)
    assert get_profile("intermediate").improvement_per_session_deg == 0.0


def test_profiles_are_immutable() -> None:
    with pytest.raises(AttributeError):
        get_profile("limited").reach_capacity_deg = 1.0  # pyright: ignore[reportAttributeAccessIssue]  # invalid-input: assigning to a frozen dataclass field must raise


# ---------------------------------------------------------------- validation

BAD_VALUES = {
    "reach_capacity_deg": [0.0, -1.0],
    "precision_sd_deg": [0.0, -1.0],
    "fatigue_per_rep": [-0.1],
    "recovery_between_sets": [-0.1, 1.1],
    "reach_loss_at_full_fatigue": [-0.1, 1.0],  # kappa = 1 would give zero capacity
    "noise_increase_at_full_fatigue": [-0.1],
    "improvement_per_session_deg": [-0.1],
    "session_variability_sd": [-0.1],
    "seconds_per_rep": [0.0, -1.0],
    "time_noise_sd": [-0.1],
    "quality_noise_sd": [-0.1],
    "quit_strain_tolerance": [-0.1],
    "quit_rate": [-0.1],
}


def test_every_numeric_field_has_a_validation_case() -> None:
    assert set(BAD_VALUES) == {f.name for f in fields(PatientProfile)} - {"name"}


@pytest.mark.parametrize(
    "field,value", [(field, value) for field, values in BAD_VALUES.items() for value in values]
)
def test_out_of_range_values_are_rejected(field: str, value: float) -> None:
    with pytest.raises(ValueError):
        replace(get_profile("intermediate"), **{field: value})


@pytest.mark.parametrize("field", sorted(BAD_VALUES))
@pytest.mark.parametrize("value", [math.nan, math.inf])
def test_nan_and_infinity_are_rejected(field: str, value: float) -> None:
    with pytest.raises(ValueError):
        replace(get_profile("intermediate"), **{field: value})


@pytest.mark.parametrize("field", sorted(BAD_VALUES))
@pytest.mark.parametrize("value", [True, "1.0", None])
def test_bool_and_non_numbers_are_rejected(field: str, value: object) -> None:
    with pytest.raises(TypeError):
        replace(get_profile("intermediate"), **{field: value})


@pytest.mark.parametrize("name", ["", None, 3])
def test_name_must_be_a_non_empty_string(name: object) -> None:
    with pytest.raises(ValueError):
        replace(get_profile("intermediate"), name=name)


# ---------------------------------------------------------------- qualitative behaviour
# Seed-fixed comparisons with wide margins. They check that the profiles differ in the
# documented direction; they do not tie any value to a reward or a policy.


def first_sets(profile_name: str, settings: ExerciseSettings, seed: int) -> list:
    rng = np.random.default_rng(seed)
    results = []
    for _ in range(SAMPLES):
        patient = SyntheticPatient(get_profile(profile_name), rng)
        patient.start_session()
        results.append(patient.perform_set(settings))
    return results


def mean_accuracy(results: list) -> float:
    values = [r.observation.target_accuracy for r in results if r.observation.target_accuracy is not None]
    return sum(values) / len(values)


def early_rate(results: list) -> float:
    return sum(r.observation.early_termination for r in results) / len(results)


def test_advanced_beats_limited_at_the_hard_setting() -> None:
    hard = ExerciseSettings(150, 5, 10)
    advanced, limited = first_sets("advanced", hard, 1), first_sets("limited", hard, 1)
    assert mean_accuracy(advanced) > mean_accuracy(limited)
    assert early_rate(advanced) < early_rate(limited)


def test_fatigue_sensitive_ends_more_fatigued_than_intermediate() -> None:
    long_set = ExerciseSettings(120, 10, 10)
    sensitive, intermediate = first_sets("fatigue_sensitive", long_set, 2), first_sets("intermediate", long_set, 2)
    mean_end = lambda rs: sum(r.latent.fatigue_end for r in rs) / len(rs)  # noqa: E731
    assert mean_end(sensitive) > mean_end(intermediate)


def capacities_over_sessions(profile_name: str, sessions: int, seed: int) -> list[float]:
    patient = SyntheticPatient(get_profile(profile_name), np.random.default_rng(seed))
    values = []
    for _ in range(sessions):
        patient.start_session()
        values.append(patient.perform_set(EASY).latent.session_capacity_deg)
    return values


def test_gradually_improving_capacity_grows_over_sessions() -> None:
    early, late = [], []
    for seed in range(SAMPLES):
        capacities = capacities_over_sessions("gradually_improving", 8, seed)
        early.append(sum(capacities[0:3]) / 3)  # sessions 1-3
        late.append(sum(capacities[5:8]) / 3)  # sessions 6-8
    assert sum(late) / SAMPLES > sum(early) / SAMPLES


def test_variable_patient_differs_more_between_sessions() -> None:
    spread = lambda name: np.std(np.log(capacities_over_sessions(name, 50, 4)))  # noqa: E731
    assert spread("variable") > spread("intermediate")
