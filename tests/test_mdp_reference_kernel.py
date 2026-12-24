"""ALG-001 Phase 1: the exact set kernel of `experiments/mdp_validation.py` (PLAN sections 7.2 and 8.3).

Exact checks (normalisation, deterministic consequences) and Monte Carlo agreement with
`SyntheticPatient`. Profile variants with `session_variability_sd = 0` are [SIM] test settings, so the
session capacity is exactly A0 and the kernel has no integral over delta_n.

Statistical rule (PLAN 4.2 M-2), fixed before any run: n samples, for every category with exact
probability p a 4-sigma bound |p_hat - p| <= 4 sqrt(p (1 - p) / n) + 1e-9, and Pearson's chi-square
over the categories with expected count >= 5 (the others are excluded and their observed count must be
0 when p < 1e-12) below the critical value at alpha = 1e-4 for df = (kept categories - 1). The critical
value is computed without scipy by bisection on the closed-form survival function and is checked here
against the standard table values 3.841 (df 1), 5.991 (df 2), 7.815 (df 3) at alpha = 0.05 and against
-2 ln(alpha) for df = 2.
"""

import math
from dataclasses import replace

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import simulation_example_performance_config
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, PatientProfile, get_profile, profile_at_session
from experiments.mdp_validation import (
    CATEGORIES,
    category_of,
    chi_square_critical,
    chi_square_survival,
    exact_session_outcomes,
    exact_set_outcome,
    no_variability,
    normal_cdf,
    poisson_binomial_pmf,
    repetition_terms,
    session_outcomes_over_capacity,
)

CONFIG = simulation_example_config()
PERFORMANCE = simulation_example_performance_config()
ALPHA = 1e-4
SAMPLES = 4000


def _settings(levels: tuple[int, int, int]) -> ExerciseSettings:
    return CONFIG.settings_for(DifficultyState(*levels))


def _variant(name: str) -> PatientProfile:
    return no_variability(get_profile(name))


def _check_against_exact(counts: np.ndarray, exact: np.ndarray, label: str) -> None:
    """The 4-sigma and chi-square rule of the module docstring."""
    n = int(counts.sum())
    assert n > 0, label
    observed = counts / n
    for category, (p_hat, p) in enumerate(zip(observed, exact)):
        bound = 4.0 * math.sqrt(p * (1.0 - p) / n) + 1e-9
        assert abs(p_hat - p) <= bound, f"{label} {CATEGORIES[category]}: p_hat {p_hat:.4f} vs exact {p:.4f} (bound {bound:.4f}, n {n})"
    expected = exact * n
    keep = expected >= 5.0
    for category in np.flatnonzero(~keep):
        if exact[category] < 1e-12:
            assert counts[category] == 0, f"{label}: an event of probability < 1e-12 was observed"
    if keep.sum() >= 2:
        statistic = float((((counts[keep] - expected[keep]) ** 2) / expected[keep]).sum())
        critical = chi_square_critical(ALPHA, int(keep.sum()) - 1)
        assert statistic < critical, f"{label}: chi-square {statistic:.2f} >= {critical:.2f}"


def test_chi_square_helpers_match_standard_table_values() -> None:
    assert chi_square_critical(0.05, 1) == pytest.approx(3.841, abs=5e-4)
    assert chi_square_critical(0.05, 2) == pytest.approx(5.991, abs=5e-4)
    assert chi_square_critical(0.05, 3) == pytest.approx(7.815, abs=5e-4)
    assert chi_square_critical(ALPHA, 2) == pytest.approx(-2.0 * math.log(ALPHA), rel=1e-9)
    assert chi_square_critical(ALPHA, 3) == pytest.approx(21.108, abs=5e-3)
    assert chi_square_survival(chi_square_critical(ALPHA, 3), 3) == pytest.approx(ALPHA, rel=1e-6)


def test_normal_cdf_and_poisson_binomial_basics() -> None:
    assert normal_cdf(0.0) == 0.5
    for x in (-8.0, -1.3, 0.4, 2.0, 7.5):
        assert normal_cdf(x) + normal_cdf(-x) == pytest.approx(1.0, abs=1e-15)
        assert normal_cdf(x) == pytest.approx(0.5 * (1.0 + math.erf(x / math.sqrt(2.0))), abs=1e-15)
    probabilities = [0.1, 0.9, 0.35, 0.5, 0.77, 0.02]
    pmf = poisson_binomial_pmf(probabilities)
    assert len(pmf) == len(probabilities) + 1
    assert float(pmf.sum()) == pytest.approx(1.0, abs=1e-12)
    ks = np.arange(len(pmf))
    assert float((ks * pmf).sum()) == pytest.approx(sum(probabilities), abs=1e-12)
    assert float(((ks - sum(probabilities)) ** 2 * pmf).sum()) == pytest.approx(sum(p * (1 - p) for p in probabilities), abs=1e-12)
    assert poisson_binomial_pmf([0.0] * 4).tolist() == [1.0, 0.0, 0.0, 0.0, 0.0]
    assert poisson_binomial_pmf([1.0] * 4).tolist() == [0.0, 0.0, 0.0, 0.0, 1.0]
    binomial = [math.comb(5, k) * 0.3**k * 0.7 ** (5 - k) for k in range(6)]
    assert poisson_binomial_pmf([0.3] * 5) == pytest.approx(binomial, abs=1e-15)
    with pytest.raises(ValueError):
        poisson_binomial_pmf([0.5, 1.2])


@pytest.mark.parametrize("name", PROFILE_NAMES)
def test_exact_set_outcome_is_normalised(name: str) -> None:
    """quit + LOW + MEDIUM + HIGH = 1 within 1e-12, every entry in [0, 1], the hit pmf sums to 1."""
    variant = _variant(name)
    for levels in ((0, 2, 0), (2, 1, 1), (4, 0, 3)):
        for fatigue in (0.0, 0.3, 0.9):
            outcome = exact_set_outcome(variant, variant.reach_capacity_deg, fatigue, _settings(levels), PERFORMANCE)
            values = outcome.as_array()
            assert float(values.sum()) == pytest.approx(1.0, abs=1e-12), (levels, fatigue)
            assert ((values >= 0.0) & (values <= 1.0)).all()
            assert float(outcome.hit_pmf.sum()) == pytest.approx(1.0, abs=1e-12)


def test_no_quit_when_every_strain_stays_below_the_tolerance() -> None:
    """Derivation: at 30 deg / 15 deg / 3 reps, intermediate (A0 = 110, phi = 0.02): d_k = 30 / A_k < 0.3,
    so s_k = F_k <= 3 * 0.02 * 0.3 < 0.02 < s_star = 0.5, hence q_k = 0 and P(quit) = 0 exactly
    (RESEARCH_NOTES 6.3 P-4 makes the same statement for the easy cell)."""
    variant = _variant("intermediate")
    settings = _settings((0, 2, 0))
    terms = repetition_terms(variant, variant.reach_capacity_deg, 0.0, settings)
    assert all(f <= variant.quit_strain_tolerance for f in terms.fatigue)
    outcome = exact_set_outcome(variant, variant.reach_capacity_deg, 0.0, settings, PERFORMANCE)
    assert outcome.quit == 0.0


@pytest.mark.parametrize("levels", [(4, z, r) for z in range(3) for r in range(4)])
def test_high_level_is_practically_impossible_for_limited_at_150_degrees(levels: tuple[int, int, int]) -> None:
    """Derivation: limited has A0 = 70 and sigma = 8, so aim_k <= 70 and mu_k <= -80 at 150 deg. A hit needs
    z_e >= (80 - tau) / (sigma (1 + nu F)) and with tau <= 15, F <= 1, nu = 1 that is >= 65 / 16 > 4.06, so
    h_k <= Phi(-4.06) < 2.5e-5 per repetition. HIGH needs >= 90 % hits of R >= 3 repetitions: < 1.6e-14."""
    variant = _variant("limited")
    outcome = exact_set_outcome(variant, variant.reach_capacity_deg, 0.0, _settings(levels), PERFORMANCE)
    assert max(outcome.terms.hit_probabilities) < 2.5e-5
    assert outcome.high < 1e-12


def _simulate_first_sets(profile: PatientProfile, settings: ExerciseSettings, seed: int) -> tuple[np.ndarray, list[int]]:
    """Category counts of SAMPLES first sets (fresh patient each) and the hit counts of the completed ones."""
    rng = np.random.default_rng(seed)
    counts = np.zeros(len(CATEGORIES), dtype=np.int64)
    hits = []
    for _ in range(SAMPLES):
        patient = SyntheticPatient(profile, rng)
        patient.start_session()
        observation = patient.perform_set(settings).observation
        counts[category_of(observation, PERFORMANCE)] += 1
        if not observation.early_termination:
            assert observation.target_accuracy is not None
            hits.append(round(observation.target_accuracy * observation.completed_repetitions))
    return counts, hits


@pytest.mark.parametrize(
    ("name", "levels", "capacity", "seed"),
    [
        ("limited", (2, 1, 1), None, 101),  # quit, LOW and MEDIUM all present
        ("fatigue_sensitive", (2, 0, 0), None, 102),  # LOW, MEDIUM, HIGH
        ("fatigue_sensitive", (3, 1, 3), None, 103),  # quit about 0.45
        ("variable", (3, 2, 0), None, 104),
        ("intermediate", (2, 1, 2), 95.0, 105),  # a capacity other than the profile's own A0
    ],
)
def test_first_set_frequencies_agree_with_the_exact_kernel(
    name: str, levels: tuple[int, int, int], capacity: float | None, seed: int
) -> None:
    variant = _variant(name)
    if capacity is not None:
        variant = replace(variant, reach_capacity_deg=capacity)
    settings = _settings(levels)
    exact = exact_set_outcome(variant, variant.reach_capacity_deg, 0.0, settings, PERFORMANCE)
    counts, hits = _simulate_first_sets(variant, settings, seed)
    _check_against_exact(counts, exact.as_array(), f"{name} {levels}")
    # Mean hit count given completion: E = sum h_k, sd of the mean = sqrt(sum h (1 - h) / n).
    if hits:
        mean = sum(exact.terms.hit_probabilities)
        spread = math.sqrt(sum(h * (1 - h) for h in exact.terms.hit_probabilities) / len(hits))
        assert abs(float(np.mean(hits)) - mean) <= 4.0 * spread + 1e-9


def test_five_keep_sets_agree_with_the_chained_exact_kernel() -> None:
    """Set j given sets 1..j-1 completed, KEEP at (2, 1, 1), fatigue_sensitive variant (F carried, decayed by rho)."""
    variant = _variant("fatigue_sensitive")
    settings = _settings((2, 1, 1))
    exact = exact_session_outcomes(variant, variant.reach_capacity_deg, [settings] * 5, PERFORMANCE)
    rng = np.random.default_rng(106)
    counts = np.zeros((5, len(CATEGORIES)), dtype=np.int64)
    for _ in range(SAMPLES):
        patient = SyntheticPatient(variant, rng)
        patient.start_session()
        for j in range(5):
            result = patient.perform_set(settings)
            assert result.latent.fatigue_start == pytest.approx(exact[j].terms.fatigue[0], abs=1e-12)
            counts[j, category_of(result.observation, PERFORMANCE)] += 1
            if result.observation.early_termination:
                break
            assert result.latent.fatigue_end == pytest.approx(exact[j].fatigue_end, abs=1e-12)
    for j in range(5):
        _check_against_exact(counts[j], exact[j].as_array(), f"set {j + 1}")


def test_quadrature_over_capacity_reduces_to_the_point_kernel_and_is_normalised() -> None:
    settings = [_settings((2, 1, 1))] * 3
    variant = _variant("intermediate")
    point = exact_session_outcomes(variant, variant.reach_capacity_deg, settings, PERFORMANCE)
    mixed = session_outcomes_over_capacity(variant, settings, PERFORMANCE)
    for j in range(3):
        assert mixed[j] == pytest.approx(point[j].as_array(), abs=1e-15)
    for name in PROFILE_NAMES:
        distribution = session_outcomes_over_capacity(get_profile(name), settings, PERFORMANCE)
        assert distribution.sum(axis=1) == pytest.approx(np.ones(3), abs=1e-12)


def test_gradually_improving_capacity_at_a_later_session_matches_profile_at_session() -> None:
    """The kernel of session n uses C = A0 + g n: the same as a fresh `profile_at_session` patient."""
    variant = _variant("gradually_improving")
    settings = [_settings((2, 1, 1))]
    later = session_outcomes_over_capacity(variant, settings, PERFORMANCE, session_index=19)[0]
    fresh = profile_at_session(variant, 19)
    direct = exact_set_outcome(fresh, fresh.reach_capacity_deg, 0.0, settings[0], PERFORMANCE).as_array()
    assert later == pytest.approx(direct, abs=1e-15)
