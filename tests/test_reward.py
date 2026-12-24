"""Tests of the experimental reward (backend/reward). All values are [SIM] placeholders."""

import itertools
import math
from dataclasses import dataclass, replace
from typing import TypedDict

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.reward import (
    ChallengeShapingConfig,
    InvalidObservationError,
    RewardConfig,
    RewardOutcome,
    TimeScoreConfig,
    challenge_score,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
    time_score,
)
from backend.rl.episode import StepOutcome, TerminationReason, TransitionResult, make_transition
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import all_profiles
from tests.test_package_boundaries import BACKEND_DIR, imported_modules

CONTINUE = RewardOutcome.CONTINUE
SESSION = RewardOutcome.SESSION_COMPLETED
QUIT = RewardOutcome.PATIENT_QUIT
SAFETY = RewardOutcome.SAFETY_STOP


@dataclass(frozen=True)
class Obs:
    """A hand-made observation with the seven observable fields."""

    required_repetitions: int = 5
    completed_repetitions: int = 5
    completed: bool = True
    early_termination: bool = False
    target_accuracy: float | None = 0.8
    movement_quality: float | None = 0.7
    completion_time_s: float = 25.0


CFG = simulation_example_reward_config()
CHALLENGE_CFG = replace(CFG, challenge=simulation_example_challenge_config())

E1 = Obs()
E3 = Obs(5, 2, False, True, 0.5, 0.6, 14.0)
E4 = Obs(5, 0, False, True, None, None, 0.0)
E6 = Obs(3, 3, True, False, 1.0, 0.95, 9.0)


# --- worked examples of the plan (E1-E8) -----------------------------------------------------

# name, observation, outcome, config, (acc, q, time, comp, bonus, challenge, quit), total
EXAMPLES = [
    ("E1", E1, CONTINUE, CFG, (0.8, 0.7, 0.875, 1.0, 0.0, 0.0, 0.0), 3.375),
    ("E2", E1, SESSION, CFG, (0.8, 0.7, 0.875, 1.0, 1.0, 0.0, 0.0), 4.375),
    ("E3", E3, QUIT, CFG, (0.5, 0.6, 0.625, 0.4, 0.0, 0.0, 5.0), -2.875),
    ("E4", E4, QUIT, CFG, (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 5.0), -5.0),
    ("E5", E3, SAFETY, CFG, (0.5, 0.6, 0.625, 0.4, 0.0, 0.0, 0.0), 2.125),
    ("E6", E6, CONTINUE, CFG, (1.0, 0.95, 1.0, 1.0, 0.0, 0.0, 0.0), 3.95),
    ("E7", E6, CONTINUE, CHALLENGE_CFG, (1.0, 0.95, 1.0, 1.0, 0.0, 2.0 / 3.0, 0.0), 3.95 + 2.0 / 3.0),
    ("E8", E1, CONTINUE, CHALLENGE_CFG, (0.8, 0.7, 0.875, 1.0, 0.0, 1.0, 0.0), 4.375),
]


@pytest.mark.parametrize("name, obs, outcome, config, parts, total", EXAMPLES, ids=[e[0] for e in EXAMPLES])
def test_worked_examples(name, obs, outcome, config, parts, total) -> None:
    result = reward_for_step(obs, outcome, config)
    got = (
        result.accuracy, result.movement_quality, result.time, result.completion,
        result.session_completion_bonus, result.challenge, result.quit_penalty,
    )
    assert got == pytest.approx(parts, abs=1e-12)
    assert result.total == pytest.approx(total, abs=1e-12)
    assert result.outcome is outcome
    assert result.challenge_enabled == (config.challenge is not None)


def test_e4_reports_all_three_missing_measurements() -> None:
    assert reward_for_step(E4, QUIT, CFG).missing == ("accuracy", "movement_quality", "time")


def test_easy_perfect_set_beats_the_in_band_set_even_with_challenge_on() -> None:
    """The easy-bias that the plan predicts and reports (E6 > E1, E7 > E8)."""
    assert reward_for_step(E6, CONTINUE, CFG).total > reward_for_step(E1, CONTINUE, CFG).total
    assert reward_for_step(E6, CONTINUE, CHALLENGE_CFG).total > reward_for_step(E1, CONTINUE, CHALLENGE_CFG).total


# --- configuration ---------------------------------------------------------------------------


def test_example_config_has_challenge_off_and_documented_values() -> None:
    assert CFG.challenge is None
    assert (CFG.accuracy_weight, CFG.movement_quality_weight, CFG.time_weight, CFG.completion_weight) == (1.0,) * 4
    assert (CFG.session_completion_bonus, CFG.quit_penalty) == (1.0, 5.0)
    assert (CFG.time_score.full_score_seconds_per_rep, CFG.time_score.zero_score_seconds_per_rep) == (4.0, 12.0)
    assert CFG.quit_penalty > CFG.accuracy_weight + CFG.movement_quality_weight + CFG.time_weight + CFG.completion_weight
    assert (CFG.max_total, CFG.min_total) == (5.0, -5.0)
    assert CHALLENGE_CFG.max_total == 6.0


@pytest.mark.parametrize("field", [
    "accuracy_weight", "movement_quality_weight", "time_weight", "completion_weight",
    "session_completion_bonus", "quit_penalty",
])
@pytest.mark.parametrize("bad, error", [
    (-1.0, ValueError), (math.nan, ValueError), (math.inf, ValueError), (-math.inf, ValueError),
    (True, TypeError), ("1", TypeError), (None, TypeError),
])
def test_invalid_reward_numbers_are_rejected(field: str, bad: object, error: type[Exception]) -> None:
    with pytest.raises(error):
        replace(CFG, **{field: bad})


def test_zero_weights_and_integers_are_accepted() -> None:
    config = replace(CFG, accuracy_weight=0, quit_penalty=0)
    assert config.accuracy_weight == 0.0 and isinstance(config.accuracy_weight, float)


@pytest.mark.parametrize("ok, zero", [(0.0, 5.0), (-1.0, 5.0), (4.0, 4.0), (4.0, 3.0), (math.nan, 5.0), (4.0, math.inf)])
def test_invalid_time_score_config(ok: float, zero: float) -> None:
    with pytest.raises(ValueError):
        TimeScoreConfig(ok, zero)


@pytest.mark.parametrize("kwargs", [
    {"weight": -1.0}, {"band_low": -0.1}, {"band_high": 1.1}, {"band_low": 0.9, "band_high": 0.6},
    {"ramp": 0.0}, {"ramp": -1.0}, {"band_low": math.nan}, {"weight": math.inf},
])
def test_invalid_challenge_config(kwargs: dict) -> None:
    base = {"weight": 1.0, "band_low": 0.6, "band_high": 0.9, "ramp": 0.3}
    with pytest.raises(ValueError):
        ChallengeShapingConfig(**{**base, **kwargs})


def test_config_type_errors() -> None:
    with pytest.raises(TypeError):
        replace(CFG, time_score=(4.0, 12.0))
    with pytest.raises(TypeError):
        replace(CFG, challenge=(1.0, 0.6, 0.9, 0.3))
    with pytest.raises(TypeError):
        ChallengeShapingConfig(weight=True, band_low=0.6, band_high=0.9, ramp=0.3)


def test_overflowing_max_total_is_rejected() -> None:
    with pytest.raises(ValueError, match="overflows"):
        replace(CFG, accuracy_weight=1e308, movement_quality_weight=1e308, time_weight=1e308)


# --- components at their boundaries ----------------------------------------------------------


def test_time_score_curve_and_boundaries() -> None:
    cfg = CFG.time_score
    assert [time_score(t, cfg) for t in (0, 2, 4, 6, 8, 10, 12, 16)] == [1.0, 1.0, 1.0, 0.75, 0.5, 0.25, 0.0, 0.0]
    assert time_score(math.nextafter(4.0, 5.0), cfg) < 1.0  # just outside tau_ok
    assert time_score(math.nextafter(12.0, 0.0), cfg) > 0.0  # just inside tau_max
    assert time_score(math.nextafter(4.0, 5.0), cfg) == pytest.approx(1.0)


@pytest.mark.parametrize("bad", [-0.1, math.nan, math.inf])
def test_time_score_rejects_invalid_input(bad: float) -> None:
    with pytest.raises(InvalidObservationError):
        time_score(bad, CFG.time_score)


def test_completion_component_uses_completed_over_required() -> None:
    for done in range(0, 6):
        completed = done == 5
        obs = Obs(5, done, completed, not completed, 0.5 if done else None, 0.5 if done else None, 5.0 * done)
        assert reward_for_step(obs, SAFETY, CFG).completion == pytest.approx(done / 5)


def test_accuracy_boundaries_zero_and_one() -> None:
    assert reward_for_step(replace(E1, target_accuracy=0.0), CONTINUE, CFG).accuracy == 0.0
    assert reward_for_step(replace(E1, target_accuracy=1.0), CONTINUE, CFG).accuracy == 1.0


def test_challenge_table_and_edges() -> None:
    cfg = simulation_example_challenge_config()
    grid = (0, 0.3, 0.45, 0.6, 0.75, 0.9, 0.95, 1.0)
    expected = (0.0, 0.0, 0.5, 1.0, 1.0, 1.0, 5 / 6, 2 / 3)
    assert [challenge_score(a, cfg) for a in grid] == pytest.approx(expected, abs=1e-12)
    # ramp ends: exactly at band_low - ramp and band_high + ramp the score is 0
    assert challenge_score(0.3, cfg) == 0.0
    assert challenge_score(math.nextafter(0.9, 1.0), cfg) <= 1.0


def test_challenge_is_continuous_at_the_band_edges_and_bounded() -> None:
    cfg = simulation_example_challenge_config()
    for edge in (cfg.band_low, cfg.band_high):
        left = challenge_score(edge - 1e-12, cfg)
        right = challenge_score(edge + 1e-12, cfg)
        assert abs(left - 1.0) < 1e-9 and abs(right - 1.0) < 1e-9
    values = [challenge_score(a, cfg) for a in np.linspace(0.0, 1.0, 1001)]
    assert all(0.0 <= v <= 1.0 for v in values)
    assert max(abs(x - y) for x, y in itertools.pairwise(values)) < 0.01  # no jumps


def test_challenge_off_adds_nothing_and_on_adds_weight_times_g() -> None:
    off = reward_for_step(E1, CONTINUE, CFG)
    on = reward_for_step(E1, CONTINUE, CHALLENGE_CFG)
    assert off.challenge == 0.0 and not off.challenge_enabled
    assert on.challenge == 1.0 and on.challenge_enabled
    assert on.total == pytest.approx(off.total + 1.0)


def test_challenge_with_missing_accuracy_is_zero_and_adds_no_missing_entry() -> None:
    result = reward_for_step(E4, SAFETY, CHALLENGE_CFG)
    assert result.challenge == 0.0
    assert result.missing == ("accuracy", "movement_quality", "time")


# --- termination table -----------------------------------------------------------------------


def test_quit_penalty_only_on_patient_quit_and_bonus_only_on_session_completed() -> None:
    for outcome in RewardOutcome:
        obs = E3 if outcome in (QUIT, SAFETY) else E1
        result = reward_for_step(obs, outcome, CFG)
        assert (result.quit_penalty > 0) == (outcome is QUIT)
        assert (result.session_completion_bonus > 0) == (outcome is SESSION)


def test_safety_stop_scores_the_same_observation_exactly_p_higher_than_a_quit() -> None:
    for obs in (E3, E4):
        quit_total = reward_for_step(obs, QUIT, CFG).total
        stop_total = reward_for_step(obs, SAFETY, CFG).total
        assert stop_total == pytest.approx(quit_total + CFG.quit_penalty, abs=1e-12)


def test_safety_stop_accepts_a_completed_set_and_an_empty_set() -> None:
    assert reward_for_step(E1, SAFETY, CFG).quit_penalty == 0.0
    assert reward_for_step(E4, SAFETY, CFG).total == 0.0


@pytest.mark.parametrize("obs, outcome", [
    (E3, CONTINUE), (E3, SESSION), (E4, CONTINUE), (E1, QUIT), (E6, QUIT),
])
def test_outcome_must_agree_with_the_observation(obs: Obs, outcome: RewardOutcome) -> None:
    with pytest.raises(InvalidObservationError):
        reward_for_step(obs, outcome, CFG)


def test_every_quit_step_is_negative_for_the_example_config() -> None:
    for done in range(0, 5):  # a quit means fewer repetitions than required
        for acc, q in ((0.0, 0.0), (1.0, 1.0)):
            obs = Obs(5, done, False, True, acc if done else None, q if done else None, 4.0 * done)
            assert reward_for_step(obs, QUIT, CFG).total < 0.0


def _map_transition(result: TransitionResult) -> RewardOutcome:
    """The documented mapping from the episode types to the reward outcome."""
    if result.outcome is StepOutcome.CONTINUE:
        return CONTINUE
    if result.outcome is StepOutcome.SESSION_COMPLETED:
        return SESSION
    if result.termination_reason is TerminationReason.PATIENT_QUIT:
        return QUIT
    return SAFETY


class _Flags(TypedDict):
    """Keyword arguments of `make_transition` varied by the test (typed, so `**flags` is checked)."""

    next_set_number: int
    patient_stopped_early: bool
    safety_stop: bool


def test_transition_result_mapping_for_all_four_kinds() -> None:
    config = simulation_example_config()
    state = DifficultyState(1, 1, 1)
    kinds: dict[RewardOutcome, _Flags] = {
        CONTINUE: {"next_set_number": 2, "patient_stopped_early": False, "safety_stop": False},
        SESSION: {"next_set_number": 3, "patient_stopped_early": False, "safety_stop": False},
        QUIT: {"next_set_number": 2, "patient_stopped_early": True, "safety_stop": False},
        SAFETY: {"next_set_number": 2, "patient_stopped_early": True, "safety_stop": True},
    }
    for expected, flags in kinds.items():
        result = make_transition(state, Action.KEEP, config, sets_per_session=3, **flags)
        assert _map_transition(result) is expected
        assert expected.value == (result.termination_reason or result.outcome).value  # string values agree
        # terminal/truncated agree with the reward outcome
        assert result.is_terminal == (expected in (SESSION, QUIT))
        assert result.is_truncated == (expected is SAFETY)
        obs = E1 if expected in (CONTINUE, SESSION) else E3
        assert reward_for_step(obs, expected, CFG).outcome is expected


# --- missing data and invalid observations ---------------------------------------------------


def test_missing_fields_contribute_zero_in_a_fixed_order() -> None:
    result = reward_for_step(Obs(5, 5, True, False, None, 0.7, 25.0), CONTINUE, CFG)
    assert result.accuracy == 0.0 and result.missing == ("accuracy",)
    result = reward_for_step(Obs(5, 5, True, False, 0.8, None, 25.0), CONTINUE, CFG)
    assert result.movement_quality == 0.0 and result.missing == ("movement_quality",)
    assert reward_for_step(E1, CONTINUE, CFG).missing == ()


def test_zero_repetitions_give_no_time_reward_and_name_time_as_missing() -> None:
    result = reward_for_step(Obs(5, 0, False, True, None, None, 7.0), QUIT, CFG)
    assert result.time == 0.0 and result.completion == 0.0 and "time" in result.missing


@pytest.mark.parametrize("overrides", [
    {"target_accuracy": math.nan}, {"target_accuracy": math.inf}, {"target_accuracy": -0.01},
    {"target_accuracy": 1.01}, {"movement_quality": math.nan}, {"movement_quality": -math.inf},
    {"movement_quality": 1.5}, {"completion_time_s": math.nan}, {"completion_time_s": math.inf},
    {"completion_time_s": -1.0}, {"completed_repetitions": 6}, {"completed_repetitions": -1},
    {"required_repetitions": 0}, {"required_repetitions": -3}, {"completed": False},
    {"early_termination": True},
])
def test_invalid_observation_values_raise(overrides: dict) -> None:
    with pytest.raises(InvalidObservationError):
        reward_for_step(replace(E1, **overrides), CONTINUE, CFG)


def test_accuracy_or_quality_with_zero_repetitions_is_invalid() -> None:
    for overrides in ({"target_accuracy": 0.5}, {"movement_quality": 0.5}):
        with pytest.raises(InvalidObservationError):
            reward_for_step(replace(E4, **overrides), QUIT, CFG)


@pytest.mark.parametrize("overrides", [
    {"required_repetitions": True}, {"required_repetitions": 5.0}, {"completed_repetitions": True},
    {"completed_repetitions": 5.0}, {"completed": 1}, {"early_termination": 0},
    {"target_accuracy": "0.5"}, {"target_accuracy": True}, {"movement_quality": False},
    {"completion_time_s": "25"}, {"completion_time_s": True},
])
def test_wrong_types_raise_type_error_and_nothing_is_coerced(overrides: dict) -> None:
    with pytest.raises(TypeError):
        reward_for_step(replace(E1, **overrides), CONTINUE, CFG)


def test_values_are_never_clamped() -> None:
    """An accuracy a hair above 1 is an error, not 1."""
    with pytest.raises(InvalidObservationError):
        reward_for_step(replace(E1, target_accuracy=math.nextafter(1.0, 2.0)), CONTINUE, CFG)


def test_time_zero_with_zero_repetitions_and_positive_time_is_allowed() -> None:
    reward_for_step(Obs(5, 0, False, True, None, None, 0.0), QUIT, CFG)
    reward_for_step(Obs(5, 0, False, True, None, None, 12.5), QUIT, CFG)


def test_objects_without_the_observable_fields_raise_type_error() -> None:
    from backend.simulation.patient import LatentSnapshot, SetResult

    latent = LatentSnapshot(0, 1, 100.0, 0.0, 0.1)
    result = SetResult(ExerciseSettings(30, 5, 3), E1, latent)  # pyright: ignore[reportArgumentType]  # test-double: E1 is a minimal fake observation, not a SetObservation
    for bad in (latent, result, {"required_repetitions": 5}, "observation", None, 3):
        with pytest.raises(TypeError):
            reward_for_step(bad, CONTINUE, CFG)  # pyright: ignore[reportArgumentType]  # invalid-input: objects without the observable fields must raise TypeError


def test_outcome_and_config_types_are_checked() -> None:
    with pytest.raises(TypeError):
        reward_for_step(E1, "continue", CFG)  # pyright: ignore[reportArgumentType]  # invalid-input: a string is not a RewardOutcome
    with pytest.raises(TypeError):
        reward_for_step(E1, CONTINUE, {"accuracy_weight": 1.0})  # pyright: ignore[reportArgumentType]  # invalid-input: a dict is not a RewardConfig


# --- invariants and properties ---------------------------------------------------------------


def _random_observation(rng: np.random.Generator) -> tuple[Obs, RewardOutcome]:
    required = int(rng.integers(1, 11))
    done = int(rng.integers(0, required + 1))
    completed = done == required
    accuracy = None if done == 0 or rng.random() < 0.1 else float(rng.random())
    quality = None if done == 0 or rng.random() < 0.1 else float(rng.random())
    seconds = float(rng.uniform(0.0, 20.0 * required)) if rng.random() < 0.9 else 0.0
    if completed:
        outcome = [CONTINUE, SESSION, SAFETY][int(rng.integers(0, 3))]
        early = False
    else:
        outcome = [QUIT, SAFETY][int(rng.integers(0, 2))]
        early = True
    return Obs(required, done, completed, early, accuracy, quality, seconds), outcome


def test_bounds_components_and_exact_fsum_over_random_observations() -> None:
    rng = np.random.default_rng(0)
    for config in (CFG, CHALLENGE_CFG):
        for _ in range(2000):
            obs, outcome = _random_observation(rng)
            r = reward_for_step(obs, outcome, config)
            assert config.min_total <= r.total <= config.max_total
            assert 0.0 <= r.accuracy <= config.accuracy_weight
            assert 0.0 <= r.movement_quality <= config.movement_quality_weight
            assert 0.0 <= r.time <= config.time_weight
            assert 0.0 <= r.completion <= config.completion_weight
            assert all(math.isfinite(x) for x in (r.accuracy, r.movement_quality, r.time, r.completion, r.total))
            expected = math.fsum((r.accuracy, r.movement_quality, r.time, r.completion,
                                  r.session_completion_bonus, r.challenge, -r.quit_penalty))
            assert r.total == expected  # exactly, not approximately


def test_reward_is_pure_and_deterministic() -> None:
    assert reward_for_step(E3, QUIT, CFG) == reward_for_step(E3, QUIT, CFG)


GRID = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)


def test_total_is_non_decreasing_in_accuracy_and_quality_and_non_increasing_in_time() -> None:
    for outcome in (CONTINUE, SESSION, SAFETY):
        for q in GRID:
            totals = [reward_for_step(replace(E1, target_accuracy=a, movement_quality=q), outcome, CFG).total
                      for a in GRID]
            assert totals == sorted(totals)
        for a in GRID:
            totals = [reward_for_step(replace(E1, target_accuracy=a, movement_quality=q), outcome, CFG).total
                      for q in GRID]
            assert totals == sorted(totals)
    times = [0.0, 5.0, 20.0, 25.0, 30.0, 40.0, 59.0, 60.0, 100.0]
    totals = [reward_for_step(replace(E1, completion_time_s=t), CONTINUE, CFG).total for t in times]
    assert totals == sorted(totals, reverse=True)


def test_a_fully_accurate_set_never_earns_less_accuracy_reward() -> None:
    for a in GRID:
        assert reward_for_step(replace(E1, target_accuracy=1.0), CONTINUE, CFG).accuracy >= \
            reward_for_step(replace(E1, target_accuracy=a), CONTINUE, CFG).accuracy


# --- extreme but valid configurations and observations --------------------------------------


@pytest.mark.parametrize("scale", [1e-300, 1e300])
def test_extreme_weights_give_finite_totals(scale: float) -> None:
    config = RewardConfig(scale, scale, scale, scale, scale, scale,
                          TimeScoreConfig(4.0, 12.0), simulation_example_challenge_config())
    for obs, outcome in ((E1, CONTINUE), (E3, QUIT), (E4, SAFETY), (E6, SESSION)):
        assert math.isfinite(reward_for_step(obs, outcome, config).total)


@pytest.mark.parametrize("seconds", [0.0, 1e-300, 1e300])
def test_extreme_time_thresholds_and_times_give_finite_scores(seconds: float) -> None:
    config = replace(CFG, time_score=TimeScoreConfig(1e-300, 1e300))
    result = reward_for_step(replace(E1, completion_time_s=seconds), CONTINUE, config)
    assert 0.0 <= result.time <= 1.0 and math.isfinite(result.total)


# --- integration with the real simulator observations ----------------------------------------


@pytest.mark.parametrize("profile", all_profiles(), ids=lambda p: p.name)
def test_real_set_observations_from_every_profile_are_accepted_unchanged(profile) -> None:
    for seed in range(20):
        patient = SyntheticPatient(profile, np.random.default_rng(seed))
        patient.start_session()
        for settings in (ExerciseSettings(30, 15, 3), ExerciseSettings(150, 5, 10)):
            if not patient.session_active:
                patient.start_session()
            observation = patient.perform_set(settings).observation
            outcome = QUIT if observation.early_termination else CONTINUE
            result = reward_for_step(observation, outcome, CFG)
            assert CFG.min_total <= result.total <= CFG.max_total
            assert (result.total < 0) or not observation.early_termination


# --- regression: Python ints beyond float range (DEV-005 review R-1, DEV-006 fix c) -------------

HUGE = 10**400  # an int that does not fit in a float


@pytest.mark.parametrize(
    "obs",
    [Obs(completion_time_s=HUGE), Obs(target_accuracy=HUGE), Obs(movement_quality=HUGE)],
    ids=["completion_time_s", "target_accuracy", "movement_quality"],
)
def test_huge_int_observation_field_raises_invalid_observation(obs: Obs) -> None:
    with pytest.raises(InvalidObservationError):
        reward_for_step(obs, CONTINUE, CFG)


def test_huge_int_time_score_raises_invalid_observation() -> None:
    with pytest.raises(InvalidObservationError):
        time_score(HUGE, CFG.time_score)


def test_huge_int_challenge_accuracy_raises_invalid_observation() -> None:
    with pytest.raises(InvalidObservationError):
        challenge_score(HUGE, simulation_example_challenge_config())


def test_huge_int_configuration_raises_value_error() -> None:
    with pytest.raises(ValueError):
        RewardConfig(HUGE, 1, 1, 1, 1, 1, TimeScoreConfig(4, 12))
    with pytest.raises(ValueError):
        TimeScoreConfig(HUGE, 5)
    with pytest.raises(ValueError):
        TimeScoreConfig(1, HUGE)


def test_ordinary_ints_are_still_accepted() -> None:
    """The fix must not change ordinary behaviour: whole numbers are valid numbers."""
    assert reward_for_step(Obs(completion_time_s=25), CONTINUE, CFG).total == 3.375
    assert time_score(4, CFG.time_score) == 1.0


# --- package boundary --------------------------------------------------------------------------


def test_reward_package_imports_nothing_from_backend() -> None:
    for path in sorted((BACKEND_DIR / "reward").rglob("*.py")):
        own = {m for m in imported_modules(path) if m == "backend" or m.startswith("backend.")}
        # the package __init__ re-exports its own module; nothing outside backend.reward is allowed
        assert all(m == "backend.reward" or m.startswith("backend.reward.") for m in own), (path.name, own)
        if path.name == "strategies.py":
            # DEV-009 (D-064): the strategies build on the default reward of the same package and
            # import nothing else from backend (INT-001: the only allowed sibling import).
            sibling = "backend.reward.set_reward"
            assert all(m == sibling or m.startswith(sibling + ".") for m in own), (path.name, own)
        elif path.name != "__init__.py":
            assert not own, (path.name, own)  # the implementation module imports nothing from backend
