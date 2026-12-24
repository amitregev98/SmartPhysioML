"""Independent reviewer tests for DEV-005 (experimental reward + simulator numerical guard).

Written by the Reviewer from workflow/tasks/DEV-005/PLAN.md (sections 4.3-4.6, 4.8), not
from the implementation. All reward values are [SIM] placeholders.

Contents:
- an oracle re-implementation of PLAN 4.3-4.5, compared with `reward_for_step` on seeded
  random configurations and observations;
- the worked examples E1-E8 derived by hand (exact fractions);
- observable-only reads (a spy object), termination rules, missing versus invalid data,
  adversarial inputs;
- the simulator guard: an own SHA-256 digest computed by the Reviewer with the PRE-guard
  simulator (git HEAD 0c7b9c8) over other seeds and all 60 Model A settings, plus
  regression checks of the guard's behaviour.
"""

import ast
import hashlib
import math
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from backend.core.difficulty import ExerciseSettings, simulation_example_config
from backend.reward import (
    ChallengeShapingConfig,
    InvalidObservationError,
    RewardConfig,
    RewardOutcome,
    TimeScoreConfig,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.rl.episode import StepOutcome, TerminationReason
from backend.rl.spaces import StateSpace
from backend.simulation.patient import SimulationNumericalError, SyntheticPatient
from backend.simulation.profiles import all_profiles, get_profile

REPO = Path(__file__).resolve().parents[2]
SEVEN_FIELDS = frozenset({
    "required_repetitions", "completed_repetitions", "completed", "early_termination",
    "target_accuracy", "movement_quality", "completion_time_s",
})


@dataclass(frozen=True)
class Obs:
    required_repetitions: int = 5
    completed_repetitions: int = 5
    completed: bool = True
    early_termination: bool = False
    target_accuracy: float | None = 0.8
    movement_quality: float | None = 0.7
    completion_time_s: float = 25.0


# --- oracle written from PLAN 4.3-4.5 --------------------------------------------------------


def oracle(obs: Obs, outcome: RewardOutcome, cfg: RewardConfig) -> tuple[dict[str, float], tuple[str, ...]]:
    R, m = obs.required_repetitions, obs.completed_repetitions
    A, Q, T = obs.target_accuracy, obs.movement_quality, obs.completion_time_s
    s_acc = 0.0 if A is None else A
    s_q = 0.0 if Q is None else Q
    if m == 0:
        s_time = 0.0
    else:
        tau = T / m
        ok, mx = cfg.time_score.full_score_seconds_per_rep, cfg.time_score.zero_score_seconds_per_rep
        s_time = 1.0 if tau <= ok else 0.0 if tau >= mx else (mx - tau) / (mx - ok)
    chal = 0.0
    if cfg.challenge is not None and A is not None:
        c = cfg.challenge
        if A < c.band_low:
            g = max(0.0, 1 - (c.band_low - A) / c.ramp)
        elif A > c.band_high:
            g = max(0.0, 1 - (A - c.band_high) / c.ramp)
        else:
            g = 1.0
        chal = c.weight * g
    parts = {
        "accuracy": cfg.accuracy_weight * s_acc,
        "movement_quality": cfg.movement_quality_weight * s_q,
        "time": cfg.time_weight * s_time,
        "completion": cfg.completion_weight * (m / R),
        "session_completion_bonus": cfg.session_completion_bonus if outcome is RewardOutcome.SESSION_COMPLETED else 0.0,
        "challenge": chal,
        "quit_penalty": cfg.quit_penalty if outcome is RewardOutcome.PATIENT_QUIT else 0.0,
    }
    parts["total"] = math.fsum([v for k, v in parts.items() if k != "quit_penalty"] + [-parts["quit_penalty"]])
    missing = []
    if A is None:
        missing.append("accuracy")
    if Q is None:
        missing.append("movement_quality")
    if m == 0:
        missing.append("time")
    return parts, tuple(missing)


def random_config(rng: np.random.Generator) -> RewardConfig:
    ok = float(rng.uniform(0.5, 6.0))
    challenge = None
    if rng.random() < 0.5:
        low = float(rng.uniform(0.0, 0.9))
        challenge = ChallengeShapingConfig(float(rng.uniform(0, 2)), low, float(rng.uniform(low, 1.0)),
                                           float(rng.uniform(0.01, 0.6)))
    w_acc, w_qual, w_time, w_comp = (float(rng.uniform(0, 3)) for _ in range(4))
    bonus = float(rng.uniform(0, 2))
    penalty = float(rng.uniform(0, 10))
    time_score = TimeScoreConfig(ok, ok + float(rng.uniform(0.01, 12)))
    return RewardConfig(w_acc, w_qual, w_time, w_comp, bonus, penalty, time_score, challenge)


def random_valid(rng: np.random.Generator) -> tuple[Obs, RewardOutcome]:
    R = int(rng.integers(1, 13))
    m = int(rng.integers(0, R + 1)) if rng.random() < 0.7 else R
    completed = m == R
    early = (not completed) and rng.random() < 0.9  # (False, False) is consistent for SAFETY_STOP
    def frac() -> float | None:
        if m == 0 or rng.random() < 0.1:
            return None
        return float(rng.choice([0.0, 1.0, rng.random()]))
    T = float(rng.choice([0.0, rng.uniform(0, 30 * R)]))
    if completed:
        choices = (RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED, RewardOutcome.SAFETY_STOP)
        outcome = choices[int(rng.integers(0, 3))]
    elif early:
        outcome = [RewardOutcome.PATIENT_QUIT, RewardOutcome.SAFETY_STOP][int(rng.integers(0, 2))]
    else:
        outcome = RewardOutcome.SAFETY_STOP
    return Obs(R, m, completed, early, frac(), frac(), T), outcome


def test_oracle_agrees_on_random_configs_and_observations() -> None:
    rng = np.random.default_rng(20261205)
    for _ in range(3000):
        cfg = random_config(rng)
        obs, outcome = random_valid(rng)
        got = reward_for_step(obs, outcome, cfg)
        exp, exp_missing = oracle(obs, outcome, cfg)
        for key in ("accuracy", "movement_quality", "time", "completion", "session_completion_bonus",
                    "challenge", "quit_penalty", "total"):
            assert math.isclose(getattr(got, key), exp[key], rel_tol=1e-12, abs_tol=1e-12), (key, obs, outcome)
        assert got.missing == exp_missing
        assert got.challenge_enabled == (cfg.challenge is not None)
        # bounds and exact fsum invariant
        assert cfg.min_total <= got.total <= cfg.max_total
        assert got.total == math.fsum((got.accuracy, got.movement_quality, got.time, got.completion,
                                       got.session_completion_bonus, got.challenge, -got.quit_penalty))
        # every component inside its own range
        assert 0.0 <= got.accuracy <= cfg.accuracy_weight
        assert 0.0 <= got.movement_quality <= cfg.movement_quality_weight
        assert 0.0 <= got.time <= cfg.time_weight
        assert 0.0 <= got.completion <= cfg.completion_weight
        if cfg.challenge is not None:
            assert 0.0 <= got.challenge <= cfg.challenge.weight


def test_max_and_min_total_match_the_plan() -> None:
    rng = np.random.default_rng(5)
    for _ in range(200):
        cfg = random_config(rng)
        cw = cfg.challenge.weight if cfg.challenge else 0.0
        assert cfg.max_total == pytest.approx(cfg.accuracy_weight + cfg.movement_quality_weight + cfg.time_weight
                                              + cfg.completion_weight + cfg.session_completion_bonus + cw)
        assert cfg.min_total == -cfg.quit_penalty
    default = simulation_example_reward_config()
    assert (default.max_total, default.min_total) == (5.0, -5.0)


# --- worked examples derived by hand (exact fractions) ----------------------------------------

F = Fraction
CFG = simulation_example_reward_config()
SHAPED = replace(CFG, challenge=simulation_example_challenge_config())
HAND = [
    # E1: tau = 25/5 = 5 -> (12-5)/8 = 7/8
    (Obs(), RewardOutcome.CONTINUE, CFG, F(8, 10) + F(7, 10) + F(7, 8) + 1),
    (Obs(), RewardOutcome.SESSION_COMPLETED, CFG, F(8, 10) + F(7, 10) + F(7, 8) + 1 + 1),
    # E3: tau = 14/2 = 7 -> 5/8; comp 2/5
    (Obs(5, 2, False, True, 0.5, 0.6, 14.0), RewardOutcome.PATIENT_QUIT, CFG, F(1, 2) + F(6, 10) + F(5, 8) + F(2, 5) - 5),
    (Obs(5, 0, False, True, None, None, 0.0), RewardOutcome.PATIENT_QUIT, CFG, F(-5)),
    (Obs(5, 2, False, True, 0.5, 0.6, 14.0), RewardOutcome.SAFETY_STOP, CFG, F(1, 2) + F(6, 10) + F(5, 8) + F(2, 5)),
    # E6: tau = 3 <= 4 -> 1
    (Obs(3, 3, True, False, 1.0, 0.95, 9.0), RewardOutcome.CONTINUE, CFG, 1 + F(95, 100) + 1 + 1),
    # E7: g(1.0) = 1 - 0.1/0.3 = 2/3
    (Obs(3, 3, True, False, 1.0, 0.95, 9.0), RewardOutcome.CONTINUE, SHAPED, 1 + F(95, 100) + 1 + 1 + F(2, 3)),
    # E8: g(0.8) = 1 (inside the band)
    (Obs(), RewardOutcome.CONTINUE, SHAPED, F(8, 10) + F(7, 10) + F(7, 8) + 1 + 1),
]


@pytest.mark.parametrize("obs, outcome, cfg, expected", HAND, ids=[f"E{i}" for i in range(1, 9)])
def test_worked_examples_by_hand(obs, outcome, cfg, expected) -> None:
    assert reward_for_step(obs, outcome, cfg).total == pytest.approx(float(expected), abs=1e-12)


def test_hand_values_match_the_documented_rounded_totals() -> None:
    documented = [3.375, 4.375, -2.875, -5.0, 2.125, 3.95, 4.6167, 4.375]
    assert [round(float(e[3]), 4) for e in HAND] == documented


# --- observable-only ---------------------------------------------------------------------------


class Spy:
    """Has the seven fields plus hidden-state attributes that explode when read."""

    def __init__(self) -> None:
        object.__setattr__(self, "reads", [])
        object.__setattr__(self, "_values", dict(required_repetitions=5, completed_repetitions=5, completed=True,
                                                 early_termination=False, target_accuracy=0.8,
                                                 movement_quality=0.7, completion_time_s=25.0))

    def __getattribute__(self, name: str):
        if name in ("reads", "_values", "__class__", "__dict__"):
            return object.__getattribute__(self, name)
        object.__getattribute__(self, "reads").append(name)
        values = object.__getattribute__(self, "_values")
        if name in values:
            return values[name]
        raise AssertionError(f"reward read a non-observable attribute: {name}")


def test_reward_reads_only_the_seven_observable_fields() -> None:
    spy = Spy()
    for outcome in (RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED, RewardOutcome.SAFETY_STOP):
        reward_for_step(spy, outcome, SHAPED)  # pyright: ignore[reportArgumentType]  # test-double: Spy stands in for the observation to record attribute reads
    assert set(spy.reads) <= SEVEN_FIELDS
    assert set(spy.reads) == SEVEN_FIELDS


def test_reward_source_imports_only_the_standard_library() -> None:
    allowed = {"math", "dataclasses", "enum", "typing"}
    for path in sorted((REPO / "backend" / "reward").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert name.split(".")[0] in allowed or name.startswith("backend.reward"), (path.name, name)


def test_identical_observations_give_identical_rewards_regardless_of_hidden_state() -> None:
    """Two simulator observations that are equal give equal rewards; the latent part of
    SetResult cannot influence the result because only `.observation` is accepted."""
    profile = get_profile("intermediate")
    a = SyntheticPatient(profile, np.random.default_rng(1))
    a.start_session()
    result = a.perform_set(ExerciseSettings(90, 10, 5))
    outcome = RewardOutcome.PATIENT_QUIT if result.observation.early_termination else RewardOutcome.CONTINUE
    with pytest.raises(TypeError):
        reward_for_step(result, outcome, CFG)  # pyright: ignore[reportArgumentType]  # invalid-input: a whole SetResult is not an observation and must raise TypeError
    with pytest.raises(TypeError):
        reward_for_step(result.latent, outcome, CFG)  # pyright: ignore[reportArgumentType]  # invalid-input: latent state is not an observation and must raise TypeError
    fields = {k: getattr(result.observation, k) for k in SEVEN_FIELDS}
    assert reward_for_step(result.observation, outcome, CFG) == reward_for_step(Obs(**fields), outcome, CFG)


# --- termination rules --------------------------------------------------------------------------


def test_safety_stop_never_gets_the_quit_penalty_and_differs_from_quit_by_exactly_p() -> None:
    rng = np.random.default_rng(11)
    for _ in range(1000):
        cfg = random_config(rng)
        obs, _ = random_valid(rng)
        safety = reward_for_step(obs, RewardOutcome.SAFETY_STOP, cfg)
        assert safety.quit_penalty == 0.0 and safety.session_completion_bonus == 0.0
        if obs.early_termination:
            quit_ = reward_for_step(obs, RewardOutcome.PATIENT_QUIT, cfg)
            assert quit_.quit_penalty == cfg.quit_penalty
            assert safety.total - quit_.total == pytest.approx(cfg.quit_penalty, abs=1e-9)


def test_outcome_strings_match_the_episode_module() -> None:
    assert RewardOutcome.CONTINUE.value == StepOutcome.CONTINUE.value
    assert RewardOutcome.SESSION_COMPLETED.value == StepOutcome.SESSION_COMPLETED.value
    assert RewardOutcome.PATIENT_QUIT.value == TerminationReason.PATIENT_QUIT.value
    assert RewardOutcome.SAFETY_STOP.value == TerminationReason.SAFETY_STOP.value


@pytest.mark.parametrize("obs, outcome", [
    (Obs(), RewardOutcome.PATIENT_QUIT),  # quit needs early termination
    (Obs(5, 3, False, True, 0.5, 0.5, 9.0), RewardOutcome.CONTINUE),
    (Obs(5, 3, False, True, 0.5, 0.5, 9.0), RewardOutcome.SESSION_COMPLETED),
    (Obs(5, 3, False, False, 0.5, 0.5, 9.0), RewardOutcome.PATIENT_QUIT),
    (Obs(5, 5, True, True), RewardOutcome.SAFETY_STOP),  # completed and early termination
    (Obs(5, 4, True, False), RewardOutcome.CONTINUE),  # completed but m < R
    (Obs(5, 5, False, True), RewardOutcome.SAFETY_STOP),  # m == R but not completed
])
def test_inconsistent_outcome_or_observation_raises(obs: Obs, outcome: RewardOutcome) -> None:
    with pytest.raises(InvalidObservationError):
        reward_for_step(obs, outcome, CFG)


def test_every_quit_is_negative_with_the_example_config() -> None:
    rng = np.random.default_rng(3)
    for _ in range(2000):
        obs, _ = random_valid(rng)
        if obs.early_termination:
            assert reward_for_step(obs, RewardOutcome.PATIENT_QUIT, CFG).total < 0.0


# --- missing versus invalid --------------------------------------------------------------------


def test_missing_scores_zero_and_is_named_but_invalid_raises() -> None:
    r = reward_for_step(Obs(target_accuracy=None, movement_quality=None), RewardOutcome.CONTINUE, SHAPED)
    assert (r.accuracy, r.movement_quality, r.challenge) == (0.0, 0.0, 0.0)
    assert r.missing == ("accuracy", "movement_quality")
    for bad in (math.nan, -1e-12, 1.0 + 1e-12, math.inf, -math.inf):
        with pytest.raises(InvalidObservationError):
            reward_for_step(Obs(target_accuracy=bad), RewardOutcome.CONTINUE, CFG)
        with pytest.raises(InvalidObservationError):
            reward_for_step(Obs(movement_quality=bad), RewardOutcome.CONTINUE, CFG)
    for bad in (math.nan, -0.5, math.inf):
        with pytest.raises(InvalidObservationError):
            reward_for_step(Obs(completion_time_s=bad), RewardOutcome.CONTINUE, CFG)


@pytest.mark.parametrize("overrides", [
    dict(required_repetitions=True, completed_repetitions=True),
    dict(required_repetitions=5.0),
    dict(required_repetitions=np.int64(5)),
    dict(completed="yes"),
    dict(early_termination=0),
    dict(target_accuracy=True),
    dict(target_accuracy="0.8"),
    dict(completion_time_s=None),
])
def test_wrong_types_raise_type_error(overrides: dict) -> None:
    with pytest.raises(TypeError):
        reward_for_step(Obs(**overrides), RewardOutcome.CONTINUE, CFG)


def test_huge_integers_fail_loudly() -> None:
    """Python ints beyond float range are not silently accepted (see REVIEW R-3: the error
    type is OverflowError rather than InvalidObservationError/ValueError)."""
    with pytest.raises((OverflowError, InvalidObservationError)):
        reward_for_step(Obs(completion_time_s=10**400), RewardOutcome.CONTINUE, CFG)
    with pytest.raises((OverflowError, ValueError)):
        RewardConfig(10**400, 1, 1, 1, 1, 1, TimeScoreConfig(4, 12))


# --- challenge shaping and monotonicity ---------------------------------------------------------


def test_challenge_shaping_is_off_by_default() -> None:
    assert CFG.challenge is None
    r = reward_for_step(Obs(target_accuracy=1.0), RewardOutcome.CONTINUE, CFG)
    assert r.challenge == 0.0 and r.challenge_enabled is False
    assert RewardConfig(1, 1, 1, 1, 1, 5, TimeScoreConfig(4, 12)).challenge is None


def test_challenge_off_total_is_monotone_on_random_pairs() -> None:
    rng = np.random.default_rng(8)
    for _ in range(1000):
        cfg = replace(random_config(rng), challenge=None)
        R = int(rng.integers(1, 10))
        accuracy, quality, seconds = float(rng.random()), float(rng.random()), float(rng.uniform(0, 20 * R))
        base = Obs(R, R, True, False, accuracy, quality, seconds)
        out = RewardOutcome.CONTINUE
        t0 = reward_for_step(base, out, cfg).total
        a2, q2 = float(rng.uniform(accuracy, 1)), float(rng.uniform(quality, 1))
        assert reward_for_step(replace(base, target_accuracy=a2), out, cfg).total >= t0
        assert reward_for_step(replace(base, movement_quality=q2), out, cfg).total >= t0
        t2 = base.completion_time_s + float(rng.uniform(0, 50))
        assert reward_for_step(replace(base, completion_time_s=t2), out, cfg).total <= t0
        # more completed repetitions (same per-repetition time) never lowers the total on a safety stop
        if R > 1:
            m = int(rng.integers(1, R))
            tau = float(rng.uniform(0, 15))
            low = Obs(R, m, False, True, 0.5, 0.5, tau * m)
            high = Obs(R, m + 1, m + 1 == R, m + 1 != R, 0.5, 0.5, tau * (m + 1))
            assert (reward_for_step(high, RewardOutcome.SAFETY_STOP, cfg).total
                    >= reward_for_step(low, RewardOutcome.SAFETY_STOP, cfg).total - 1e-12)


# --- simulator guard ------------------------------------------------------------------------------

# Computed by the Reviewer with the PRE-guard simulator (`git show HEAD:backend/simulation/patient.py`,
# HEAD 0c7b9c8, executed as a separate module) using exactly `reviewer_digest` below. The same
# digest was obtained with the guarded simulator, so the guard does not change these results.
REVIEWER_DIGEST = "224196674985e5b1a2ce2d11cc291eb76c81f57752496943c913169c787217a5"


def reviewer_digest() -> tuple[int, str]:
    cfg = simulation_example_config()
    settings = [cfg.settings_for(s) for s in StateSpace(cfg).states()]
    h, n = hashlib.sha256(), 0
    for profile in all_profiles():
        for seed in range(1000, 1006):
            patient = SyntheticPatient(profile, np.random.default_rng([seed, 7]))
            for k in range(len(settings)):
                if not patient.session_active:
                    patient.start_session()
                # PR #10 (D-098) added `repetition_angles_deg` (default None, no effect on any value)
                # to ExerciseSettings; it is removed from the repr so this pre-D-098 digest still checks
                # every numeric value. Its presence (None) is asserted first.
                text = repr(patient.perform_set(settings[(k * 7 + seed) % len(settings)]))
                assert ", repetition_angles_deg=None" in text, text
                h.update(text.replace(", repetition_angles_deg=None", "").encode())
                n += 1
    return n, h.hexdigest()


def test_guarded_simulator_matches_the_reviewer_digest_of_the_pre_guard_simulator() -> None:
    assert reviewer_digest() == (2160, REVIEWER_DIGEST)


def test_guard_raises_instead_of_clamping_for_huge_precision_noise() -> None:
    profile = replace(get_profile("advanced"), precision_sd_deg=1e308)
    raised = 0
    for seed in range(10):
        patient = SyntheticPatient(profile, np.random.default_rng(seed))
        patient.start_session()
        try:
            patient.perform_set(ExerciseSettings(30, 15, 3))
        except SimulationNumericalError as error:
            # either one reached angle overflows or the per-set sum of errors does
            assert "reached angle" in str(error) or "sum of errors" in str(error)
            raised += 1
    assert raised > 0


def test_tiny_capacity_that_overflows_the_demand_now_raises() -> None:
    """Documents a behaviour change (REVIEW R-2): before the guard, A0 = 1e-307 gave a
    finite observation (an immediate quit); now the demand theta / A_k overflows and the
    simulator raises. Only absurd profiles are affected."""
    profile = replace(get_profile("intermediate"), reach_capacity_deg=1e-307)
    patient = SyntheticPatient(profile, np.random.default_rng(0))
    patient.start_session()
    with pytest.raises(SimulationNumericalError, match="relative demand"):
        patient.perform_set(ExerciseSettings(150, 5, 10))


def test_huge_quality_noise_is_not_an_error_and_stays_in_range() -> None:
    """The guard does not over-reach: quality is clipped to [0, 1] by the model itself."""
    profile = replace(get_profile("advanced"), quality_noise_sd=1e300)
    patient = SyntheticPatient(profile, np.random.default_rng(2))
    patient.start_session()
    obs = patient.perform_set(ExerciseSettings(30, 15, 3)).observation
    assert obs.movement_quality is None or 0.0 <= obs.movement_quality <= 1.0


def test_guarded_simulator_observations_always_feed_the_reward() -> None:
    """Every observation of the six profiles over all 60 settings is a valid reward input."""
    cfg = simulation_example_config()
    settings = [cfg.settings_for(s) for s in StateSpace(cfg).states()]
    for index, profile in enumerate(all_profiles()):
        patient = SyntheticPatient(profile, np.random.default_rng([index, 99]))
        for s in settings:
            if not patient.session_active:
                patient.start_session()
            obs = patient.perform_set(s).observation
            outcome = RewardOutcome.PATIENT_QUIT if obs.early_termination else RewardOutcome.CONTINUE
            r = reward_for_step(obs, outcome, SHAPED)
            assert SHAPED.min_total <= r.total <= SHAPED.max_total
