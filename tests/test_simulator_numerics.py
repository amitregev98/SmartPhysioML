"""Regression tests for the simulator numerical guard (DEV-004 review finding R-1, DEV-005).

Extreme but individually valid profile values used to raise a bare `OverflowError` or
`ZeroDivisionError`, or to give infinite numbers. The simulator now raises
`SimulationNumericalError` naming the quantity, and the results for ordinary profiles
are byte-identical to the version before the guard (pinned digest below).

After such an error the patient must be discarded (the random generator has advanced),
so these tests assert nothing about the state after the error.
"""

import hashlib
from dataclasses import replace

import numpy as np
import pytest

from backend.core.difficulty import ExerciseSettings
from backend.simulation.patient import SimulationNumericalError, SyntheticPatient
from backend.simulation.profiles import all_profiles, get_profile

SETTINGS = ExerciseSettings(90, 10, 5)

# SHA-256 of repr() of every SetResult below, computed with the simulator as it was BEFORE
# the guard was added (DEV-005). It must stay identical: the guard only reads values.
PINNED_DIGEST = "695d88a6e06f6576c9089e2ca4abd18fe13fe5658a43e6304c3e47de767bb805"
PINNED_SET_COUNT = 2160


# PR #10 (D-098) added the field `repetition_angles_deg` to ExerciseSettings; it defaults to None and
# then changes no simulated value. It is removed from the repr so the digest pinned before that field
# existed still checks every numeric value; its presence (None) is asserted first.
_NEW_DEFAULT_FIELD = ", repetition_angles_deg=None"


def _pre_d098_repr(result: object) -> str:
    text = repr(result)
    assert _NEW_DEFAULT_FIELD in text, text
    return text.replace(_NEW_DEFAULT_FIELD, "")


def simulator_digest() -> tuple[int, str]:
    """Digest over 6 profiles x seeds 0..19 x 3 settings x 2 sessions x 3 sets."""
    digest = hashlib.sha256()
    count = 0
    for profile in all_profiles():
        for seed in range(20):
            for angle, tolerance, repetitions in ((30, 15, 3), (90, 10, 5), (150, 5, 10)):
                settings = ExerciseSettings(angle, tolerance, repetitions)
                patient = SyntheticPatient(profile, np.random.default_rng(seed))
                for _ in range(2):
                    patient.start_session()
                    for _ in range(3):
                        if not patient.session_active:
                            patient.start_session()
                        digest.update(_pre_d098_repr(patient.perform_set(settings)).encode("utf-8"))
                        count += 1
    return count, digest.hexdigest()


def test_results_for_ordinary_profiles_are_byte_identical_to_before_the_guard() -> None:
    assert simulator_digest() == (PINNED_SET_COUNT, PINNED_DIGEST)


def _first_normal(seed: int) -> float:
    return float(np.random.default_rng(seed).standard_normal())


def _seed_with_first_normal(positive: bool) -> int:
    """Deterministic seed search: first standard normal draw (delta_n) > 1 or < -1.

    With sigma_day = 1000 this gives exp(+1000 or more), an overflow, or exp(-1000 or less),
    which underflows to exactly 0.0.
    """
    for seed in range(1000):
        value = _first_normal(seed)
        if (value > 1.0) if positive else (value < -1.0):
            return seed
    raise AssertionError("no seed found")


def test_error_type_is_an_arithmetic_error() -> None:
    assert issubclass(SimulationNumericalError, ArithmeticError)


@pytest.mark.parametrize("positive", [True, False], ids=["delta_positive_exp_overflows", "delta_negative_exp_underflows"])
def test_huge_session_variability_raises_for_both_signs_of_the_draw(positive: bool) -> None:
    profile = replace(get_profile("intermediate"), session_variability_sd=1000.0)
    patient = SyntheticPatient(profile, np.random.default_rng(_seed_with_first_normal(positive)))
    with pytest.raises(SimulationNumericalError, match="session capacity"):
        patient.start_session()


def test_infinite_capacity_from_a_huge_improvement_raises_in_the_second_session() -> None:
    profile = replace(
        get_profile("intermediate"), reach_capacity_deg=1e308, improvement_per_session_deg=1e308,
        session_variability_sd=0.0,
    )
    patient = SyntheticPatient(profile, np.random.default_rng(0))
    patient.start_session()  # C_0 = 1e308 is finite
    with pytest.raises(SimulationNumericalError, match="session capacity C_n"):
        patient.start_session()  # C_1 = 1e308 + 1e308 overflows to infinity


def test_huge_time_noise_raises_and_names_the_quantity() -> None:
    profile = replace(get_profile("advanced"), time_noise_sd=1000.0)  # advanced never quits at 30/15/3
    easy = ExerciseSettings(30, 15, 3)
    raised = False
    for seed in range(40):  # some draw of z_t is large and positive, so exp(sigma_T * z_t) overflows
        patient = SyntheticPatient(profile, np.random.default_rng(seed))
        patient.start_session()
        try:
            patient.perform_set(easy)
        except SimulationNumericalError as error:
            assert "repetition time factor" in str(error)
            raised = True
            break
    assert raised


def test_a_tiny_but_finite_capacity_is_not_an_error() -> None:
    """reach_capacity_deg = 1e-300 is numerically valid, only outside the meaningful domain."""
    profile = replace(get_profile("intermediate"), reach_capacity_deg=1e-300)
    patient = SyntheticPatient(profile, np.random.default_rng(0))
    patient.start_session()
    patient.perform_set(SETTINGS)  # no exception (the patient simply quits)


def test_moderate_noise_values_still_work() -> None:
    profile = replace(get_profile("variable"), time_noise_sd=0.5, session_variability_sd=0.5)
    patient = SyntheticPatient(profile, np.random.default_rng(3))
    patient.start_session()
    assert patient.perform_set(ExerciseSettings(30, 15, 3)).observation.completion_time_s >= 0.0
