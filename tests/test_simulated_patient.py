"""Tests of SyntheticPatient (SIMULATION-ONLY): formulas, invariants, common-random-number
properties P-1..P-4, session dynamics and reproducibility.

"Common random numbers": two fresh patients with the same profile and the same seed see
exactly the same random numbers, so two settings can be compared pointwise.
"""

import itertools
import math
from dataclasses import fields, replace

import numpy as np
import pytest

from backend.core.difficulty import ExerciseSettings, simulation_example_config
from backend.simulation.patient import (
    LatentSnapshot,
    SetObservation,
    SetResult,
    SyntheticPatient,
)
from backend.simulation.profiles import PROFILE_NAMES, get_profile

CONFIG = simulation_example_config()
ALL_SETTINGS = [
    ExerciseSettings(angle, tolerance, reps)
    for angle, tolerance, reps in itertools.product(
        CONFIG.target_angles_deg, CONFIG.target_zone_tolerances_deg, CONFIG.repetition_counts
    )
]
EASY = ExerciseSettings(30, 15, 3)
SEEDS = range(20)


def first_set(profile_name: str, seed: int, settings: ExerciseSettings) -> SetResult:
    """First set of a fresh patient (session 0) built from a fresh generator."""
    patient = SyntheticPatient(get_profile(profile_name), np.random.default_rng(seed))
    patient.start_session()
    return patient.perform_set(settings)


def check_invariants(result: SetResult) -> None:
    o, latent = result.observation, result.latent
    assert 0 <= o.completed_repetitions <= o.required_repetitions
    assert o.required_repetitions == result.settings.required_repetitions
    assert o.completed == (o.completed_repetitions == o.required_repetitions)
    assert o.early_termination == (o.completed_repetitions < o.required_repetitions)
    none_expected = o.completed_repetitions == 0
    assert (o.target_accuracy is None) == none_expected
    assert (o.movement_quality is None) == none_expected
    assert (o.mean_target_error_deg is None) == none_expected
    if not none_expected:
        assert o.target_accuracy is not None and 0.0 <= o.target_accuracy <= 1.0
        assert o.movement_quality is not None and 0.0 <= o.movement_quality <= 1.0
        assert o.mean_target_error_deg is not None and o.mean_target_error_deg >= 0.0
    assert o.completion_time_s >= 0.0
    assert (o.completion_time_s == 0.0) == none_expected
    assert 0.0 <= latent.fatigue_start <= latent.fatigue_end <= 1.0
    assert latent.session_capacity_deg > 0.0


# ---------------------------------------------------------------- AC-1 formulas


def test_one_set_matches_the_formulas_computed_by_hand() -> None:
    """With no day-to-day, time and quality noise and no quitting, check every output."""
    profile = replace(
        get_profile("intermediate"),
        session_variability_sd=0.0, time_noise_sd=0.0, quality_noise_sd=0.0, quit_rate=0.0,
    )
    settings = ExerciseSettings(90, 10, 5)
    result_rng = np.random.default_rng(11)
    patient = SyntheticPatient(profile, result_rng)
    patient.start_session()
    result = patient.perform_set(settings)

    rng = np.random.default_rng(11)  # same draw order as documented in the module
    rng.standard_normal()  # delta_n (multiplied by sigma_day = 0)
    capacity_session = profile.reach_capacity_deg  # C_n = A0
    fatigue = 0.0
    hits, errors, qualities, times = 0, [], [], []
    for _ in range(5):
        rng.random()  # u_k (unused: quit rate is 0)
        z_e, z_q, z_t = rng.standard_normal(3)
        capacity = capacity_session * (1 - profile.reach_loss_at_full_fatigue * fatigue)
        demand = 90 / capacity
        strain = max(0.0, demand - 1) + fatigue
        reached = min(90, capacity) + profile.precision_sd_deg * (
            1 + profile.noise_increase_at_full_fatigue * fatigue
        ) * z_e
        error = abs(reached - 90)
        hits += error <= 10
        errors.append(error)
        qualities.append(math.exp(-strain))
        times.append(profile.seconds_per_rep * max(1.0, demand) * (1 + fatigue))
        fatigue = min(1.0, fatigue + profile.fatigue_per_rep * demand)

    o = result.observation
    assert o.completed and o.completed_repetitions == 5
    assert o.target_accuracy == pytest.approx(hits / 5)
    assert o.mean_target_error_deg == pytest.approx(sum(errors) / 5)
    assert o.movement_quality == pytest.approx(sum(qualities) / 5)
    assert o.completion_time_s == pytest.approx(sum(times))
    assert result.latent.session_capacity_deg == pytest.approx(capacity_session)
    assert result.latent.fatigue_start == 0.0
    assert result.latent.fatigue_end == pytest.approx(fatigue)
    assert result.latent.session_index == 0 and result.latent.set_index == 1


def test_certain_quit_stops_before_the_first_repetition() -> None:
    """Quit probability 1 (u < 1 always): zero repetitions, None metrics, time 0."""
    profile = replace(get_profile("intermediate"), quit_rate=1000.0, quit_strain_tolerance=0.0)
    patient = SyntheticPatient(profile, np.random.default_rng(0))
    patient.start_session()
    result = patient.perform_set(ExerciseSettings(150, 5, 10))  # demand > 1, so strain > 0
    o = result.observation
    assert o.completed_repetitions == 0 and o.early_termination and not o.completed
    assert o.target_accuracy is None and o.movement_quality is None and o.mean_target_error_deg is None
    assert o.completion_time_s == 0.0
    assert result.latent.fatigue_end == result.latent.fatigue_start == 0.0


def test_draw_order_one_normal_per_session_and_four_numbers_per_repetition() -> None:
    """Without quitting, a session start and a 3-rep set consume exactly 1 + 3 * 4 draws."""
    profile = replace(get_profile("advanced"), quit_rate=0.0)
    rng = np.random.default_rng(5)
    patient = SyntheticPatient(profile, rng)
    patient.start_session()
    patient.perform_set(EASY)
    reference = np.random.default_rng(5)
    reference.standard_normal()
    for _ in range(3):
        reference.random()
        reference.standard_normal(3)
    assert rng.random() == reference.random()  # the next number is the same


# ---------------------------------------------------------------- AC-2 invariants


@pytest.mark.parametrize("profile_name", PROFILE_NAMES)
def test_invariants_for_every_setting_of_the_first_set(profile_name: str) -> None:
    for settings in ALL_SETTINGS:
        for seed in range(3):
            check_invariants(first_set(profile_name, seed, settings))


@pytest.mark.parametrize("profile_name", PROFILE_NAMES)
def test_invariants_over_multi_set_sessions(profile_name: str) -> None:
    rng = np.random.default_rng(99)
    patient = SyntheticPatient(get_profile(profile_name), rng)
    for settings in ALL_SETTINGS:
        patient.start_session()
        while patient.session_active:
            result = patient.perform_set(settings)
            check_invariants(result)
            if result.latent.set_index >= 4:
                break


# ---------------------------------------------------------------- AC-3 CRN properties


@pytest.mark.parametrize("profile_name", PROFILE_NAMES)
def test_p1_larger_tolerance_changes_only_accuracy_and_never_lowers_it(profile_name: str) -> None:
    for seed, angle, reps in itertools.product(SEEDS, (60, 120, 150), (5, 10)):
        narrow = first_set(profile_name, seed, ExerciseSettings(angle, 5, reps))
        wide = first_set(profile_name, seed, ExerciseSettings(angle, 15, reps))
        assert narrow.latent == wide.latent
        for field in fields(SetObservation):
            if field.name != "target_accuracy":
                assert getattr(narrow.observation, field.name) == getattr(wide.observation, field.name)
        narrow_accuracy = narrow.observation.target_accuracy
        wide_accuracy = wide.observation.target_accuracy
        if narrow_accuracy is not None:
            assert wide_accuracy is not None and wide_accuracy >= narrow_accuracy


@pytest.mark.parametrize("profile_name", PROFILE_NAMES)
def test_p2_larger_angle_never_completes_more_and_fatigues_no_less(profile_name: str) -> None:
    for seed, reps in itertools.product(SEEDS, (5, 10)):
        for low, high in itertools.combinations(CONFIG.target_angles_deg, 2):
            easier = first_set(profile_name, seed, ExerciseSettings(low, 10, reps))
            harder = first_set(profile_name, seed, ExerciseSettings(high, 10, reps))
            assert harder.observation.completed_repetitions <= easier.observation.completed_repetitions
            if harder.observation.completed and easier.observation.completed:
                assert harder.latent.fatigue_end >= easier.latent.fatigue_end


@pytest.mark.parametrize("profile_name", PROFILE_NAMES)
def test_p3_more_repetitions_cost_at_least_as_much_time_and_fatigue(profile_name: str) -> None:
    for seed, angle in itertools.product(SEEDS, (60, 120, 150)):
        for fewer, more in itertools.combinations(CONFIG.repetition_counts, 2):
            short = first_set(profile_name, seed, ExerciseSettings(angle, 10, fewer))
            long = first_set(profile_name, seed, ExerciseSettings(angle, 10, more))
            if short.observation.early_termination:
                # The same random numbers stop the longer set at the same repetition.
                assert long.observation.completed_repetitions == short.observation.completed_repetitions
            assert long.observation.completion_time_s >= short.observation.completion_time_s
            assert long.latent.fatigue_end >= short.latent.fatigue_end


@pytest.mark.parametrize("profile_name", PROFILE_NAMES)
def test_p4_easy_setting_without_strain_never_quits(profile_name: str) -> None:
    for seed in range(50):
        result = first_set(profile_name, seed, EASY)
        assert result.observation.completed


# ---------------------------------------------------------------- AC-4 session dynamics


def test_fatigue_starts_at_zero_and_recovers_between_sets() -> None:
    profile = get_profile("fatigue_sensitive")
    patient = SyntheticPatient(profile, np.random.default_rng(3))
    patient.start_session()
    settings = ExerciseSettings(90, 10, 5)
    results = [patient.perform_set(settings) for _ in range(3)]
    assert all(r.observation.completed for r in results)  # a quit would end the session
    assert results[0].latent.fatigue_start == 0.0
    for previous, current in zip(results, results[1:]):
        expected = (1 - profile.recovery_between_sets) * previous.latent.fatigue_end
        assert current.latent.fatigue_start == pytest.approx(expected)
        assert current.latent.set_index == previous.latent.set_index + 1


def test_new_session_resets_fatigue_and_counts_sessions() -> None:
    patient = SyntheticPatient(get_profile("fatigue_sensitive"), np.random.default_rng(3))
    assert patient.sessions_started == 0 and not patient.session_active
    patient.start_session()
    patient.perform_set(ExerciseSettings(90, 10, 5))
    patient.start_session()  # restarts, even though the first session was still active
    second = patient.perform_set(ExerciseSettings(90, 10, 5))
    assert patient.sessions_started == 2
    assert second.latent.session_index == 1 and second.latent.set_index == 1
    assert second.latent.fatigue_start == 0.0


def test_perform_set_needs_an_active_session() -> None:
    patient = SyntheticPatient(get_profile("intermediate"), np.random.default_rng(0))
    with pytest.raises(RuntimeError):
        patient.perform_set(EASY)


def test_quit_ends_the_session_until_a_new_one_starts() -> None:
    profile = replace(get_profile("intermediate"), quit_rate=1000.0, quit_strain_tolerance=0.0)
    patient = SyntheticPatient(profile, np.random.default_rng(0))
    patient.start_session()
    assert patient.perform_set(ExerciseSettings(150, 5, 10)).observation.early_termination
    assert not patient.session_active
    with pytest.raises(RuntimeError):
        patient.perform_set(EASY)
    patient.start_session()
    assert patient.session_active
    patient.perform_set(EASY)  # works again


def test_improvement_is_exogenous_it_ignores_the_difficulty_played() -> None:
    """With no day-to-day noise, capacity of session n is exactly A0 + g * n, whatever
    (even very hard) settings were played in the earlier sessions."""
    flat = replace(get_profile("gradually_improving"), session_variability_sd=0.0, quit_rate=0.0)
    patient = SyntheticPatient(flat, np.random.default_rng(8))
    for n in range(4):
        patient.start_session()
        result = patient.perform_set(ExerciseSettings(150, 5, 10))
        assert result.latent.session_capacity_deg == pytest.approx(70.0 + 5.0 * n)


# ---------------------------------------------------------------- AC-6 reproducibility


def play(seed: int, profile_name: str = "variable") -> list[SetResult]:
    patient = SyntheticPatient(get_profile(profile_name), np.random.default_rng(seed))
    results = []
    for settings in ALL_SETTINGS:
        patient.start_session()
        for _ in range(3):
            if not patient.session_active:
                break
            results.append(patient.perform_set(settings))
    return results


@pytest.mark.parametrize("profile_name", PROFILE_NAMES)
def test_same_seed_gives_equal_results_and_different_seed_does_not(profile_name: str) -> None:
    assert play(1, profile_name) == play(1, profile_name)
    assert play(1, profile_name) != play(2, profile_name)


@pytest.mark.parametrize("bad_rng", [123, None, np.random.RandomState(1)])
def test_only_a_generator_is_accepted_as_rng(bad_rng: object) -> None:
    with pytest.raises(TypeError):
        SyntheticPatient(get_profile("limited"), bad_rng)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-Generator random source must be rejected


def test_profile_and_settings_types_are_checked() -> None:
    with pytest.raises(TypeError):
        SyntheticPatient("limited", np.random.default_rng(0))  # pyright: ignore[reportArgumentType]  # invalid-input: a profile name is not a PatientProfile
    patient = SyntheticPatient(get_profile("limited"), np.random.default_rng(0))
    patient.start_session()
    with pytest.raises(TypeError):
        patient.perform_set((90, 10, 5))  # pyright: ignore[reportArgumentType]  # invalid-input: a plain tuple is not ExerciseSettings


# ---------------------------------------------------------------- AC-8 observable versus latent


def test_fatigue_is_only_in_the_latent_snapshot() -> None:
    observable = {f.name for f in fields(SetObservation)}
    latent = {f.name for f in fields(LatentSnapshot)}
    assert not any("fatigue" in name for name in observable)
    assert {"fatigue_start", "fatigue_end"} <= latent
    assert {f.name for f in fields(SetResult)} == {"settings", "observation", "latent"}


def test_results_contain_plain_python_numbers() -> None:
    result = first_set("intermediate", 0, ExerciseSettings(90, 10, 5))
    values = [
        result.observation.target_accuracy, result.observation.movement_quality,
        result.observation.completion_time_s, result.latent.fatigue_end,
        result.latent.session_capacity_deg,
    ]
    assert all(type(v) is float for v in values)
