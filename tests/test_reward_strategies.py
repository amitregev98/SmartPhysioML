"""Tests of the experimental reward strategies C1-C4 (DEV-009, D-064 Proposed; recovered in INT-001).

INT-001 minimum (PLAN §4.8): decomposition (AC-9) on seeded random inputs including the D-050
options (change cost > 0, negative challenge floor), the kappa = 0 identity, the registry and
configuration subset of AC-7, and the INT-001 compatibility items C-1, C-3 and C-4. The remaining
DEV-009 acceptance criteria stay open for the DEV-009 task. All coefficients are [SIM] examples,
not clinical values.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
import math
import struct

import numpy as np
import pytest

from backend.reward import (
    STRATEGY_NAMES,
    ChallengeShapingConfig,
    DefaultStrategyReward,
    DifficultyWeightedReward,
    GatedImprovementReward,
    PotentialShapingReward,
    RewardConfig,
    RewardContext,
    RewardOutcome,
    SafeProgressionReward,
    make_strategy,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.reward.strategies import _largest_base_total

OUTCOMES = tuple(RewardOutcome)
DEFAULT = simulation_example_reward_config()
CHALLENGE = replace(DEFAULT, challenge=simulation_example_challenge_config())
# The D-050 options switched on ([SIM] example values, the same shape as the web agent's "spec" reward).
SPEC_LIKE = replace(
    DEFAULT,
    accuracy_weight=0.0,
    challenge=ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3, floor=-1.0, ramp_high=0.1),
    change_cost=0.25,
)
CONFIGS = {"default": DEFAULT, "challenge": CHALLENGE, "spec_like": SPEC_LIKE}


@dataclass(frozen=True)
class Obs:
    """The seven observable fields and nothing else."""

    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


def random_case(rng: np.random.Generator) -> tuple[Obs, RewardOutcome]:
    """A valid (observation, outcome) pair, missing measurements included."""
    outcome = OUTCOMES[int(rng.integers(len(OUTCOMES)))]
    required = int(rng.integers(1, 13))
    if outcome in (RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED):
        done = required
    elif outcome is RewardOutcome.PATIENT_QUIT:
        done = int(rng.integers(0, required))
    else:
        done = int(rng.integers(0, required + 1))
    completed = done == required
    early = not completed
    accuracy = None if done == 0 or rng.random() < 0.1 else float(rng.random())
    quality = None if done == 0 or rng.random() < 0.1 else float(rng.random())
    seconds = float(rng.uniform(0.0, 20.0)) * max(done, 1)
    return Obs(required, done, completed, early, accuracy, quality, seconds), outcome


def strategies_for(config: RewardConfig, rng: np.random.Generator) -> list:
    return [
        DefaultStrategyReward(config),
        DifficultyWeightedReward(config, kappa=float(rng.uniform(0.0, 3.0))),
        GatedImprovementReward(config, weight=float(rng.uniform(0.0, 2.0)), clip=float(rng.uniform(0.05, 1.0))),
        SafeProgressionReward(config, up_weight=float(rng.uniform(0.0, 2.0)), fail_weight=float(rng.uniform(0.0, 3.0))),
        PotentialShapingReward(config, discount=float(rng.uniform(0.0, 1.0)), potential_weight=float(rng.uniform(0.0, 2.0))),
    ]


def bits(value: float) -> bytes:
    return struct.pack("<d", value)


# --- AC-9 decomposition, C-1 change cost component -------------------------------------------------


@pytest.mark.parametrize("config_name", sorted(CONFIGS))
def test_components_sum_exactly_to_the_total_and_base_is_the_default_breakdown(config_name: str) -> None:
    config = CONFIGS[config_name]
    rng = np.random.default_rng(2026)
    for _ in range(150):
        observation, outcome = random_case(rng)
        changed = bool(rng.random() < 0.5)
        context = RewardContext(
            observation=observation,
            outcome=outcome,
            difficulty_before=float(rng.random()),
            difficulty_after=float(rng.random()),
            reference=float(rng.random()),
            difficulty_changed=changed,
        )
        expected_base = reward_for_step(observation, outcome, config, difficulty_changed=changed)
        for strategy in strategies_for(config, rng):
            breakdown = strategy.reward(context)
            assert math.fsum(value for _, value in breakdown.components) == breakdown.total
            assert breakdown.base == expected_base
            assert ("change_cost", -expected_base.change_cost) in breakdown.components
            assert breakdown.missing == expected_base.missing
            # Every strategy keeps the default total up to its own extra terms (and one rounding step).
            names = [name for name, _ in breakdown.components]
            assert names[:8] == [
                "accuracy", "movement_quality", "time", "completion",
                "session_completion_bonus", "challenge", "quit_penalty", "change_cost",
            ]
            if isinstance(strategy, DefaultStrategyReward):
                assert breakdown.total == pytest.approx(expected_base.total, abs=1e-12)


def test_change_cost_is_charged_only_when_the_executed_action_changed_the_difficulty() -> None:
    observation = Obs(5, 5, True, False, 0.8, 0.7, 25.0)
    for changed, cost in ((False, 0.0), (True, 0.25)):
        context = RewardContext(observation, RewardOutcome.CONTINUE, 0.4, 0.5, difficulty_changed=changed)
        for strategy in (DefaultStrategyReward(SPEC_LIKE), DifficultyWeightedReward(SPEC_LIKE, kappa=0.0)):
            breakdown = strategy.reward(context)
            assert dict(breakdown.components)["change_cost"] == -cost
            plain = reward_for_step(observation, RewardOutcome.CONTINUE, SPEC_LIKE)
            assert breakdown.total == pytest.approx(plain.total - cost, abs=1e-12)


def test_context_rejects_a_non_bool_difficulty_changed() -> None:
    observation = Obs(5, 5, True, False, 0.8, 0.7, 25.0)
    with pytest.raises(TypeError, match="difficulty_changed"):
        RewardContext(observation, RewardOutcome.CONTINUE, 0.4, 0.5, difficulty_changed=1)  # pyright: ignore[reportArgumentType]  # invalid-input: an int flag must be rejected


# --- kappa = 0 identity (AC-8, AC-14 first bullet, unit level) ----------------------------------------


@pytest.mark.parametrize("config_name", ["default", "challenge"])
def test_identity_strategies_are_bit_identical_to_the_default_without_change_cost(config_name: str) -> None:
    config = CONFIGS[config_name]
    rng = np.random.default_rng(7)
    identities = [
        DifficultyWeightedReward(config, kappa=0.0),
        GatedImprovementReward(config, weight=0.0),
        SafeProgressionReward(config, up_weight=0.0, fail_weight=0.0),
        PotentialShapingReward(config, discount=0.9, potential_weight=0.0),
    ]
    for _ in range(200):
        observation, outcome = random_case(rng)
        context = RewardContext(observation, outcome, float(rng.random()), float(rng.random()), float(rng.random()))
        expected = reward_for_step(observation, outcome, config).total
        for strategy in identities:
            assert bits(strategy.reward(context).total) == bits(expected)


# --- C-3 overflow bound with the D-050 options --------------------------------------------------------


def test_largest_base_total_bounds_every_default_total_with_floor_and_change_cost() -> None:
    rng = np.random.default_rng(11)
    for config in CONFIGS.values():
        bound = _largest_base_total(config)
        assert bound == config.max_total - config.min_total >= 0.0
        for _ in range(300):
            observation, outcome = random_case(rng)
            total = reward_for_step(observation, outcome, config, difficulty_changed=bool(rng.random() < 0.5)).total
            assert abs(total) <= bound


def test_spec_like_bound_includes_the_negative_floor_and_the_change_cost() -> None:
    # min_total = -P - change cost + w_ch * floor = -5 - 0.25 - 1 (P = 5 is the example quit penalty).
    assert SPEC_LIKE.min_total == -5.0 - 0.25 - 1.0
    assert _largest_base_total(SPEC_LIKE) == SPEC_LIKE.max_total + 6.25
    # Before INT-001 the bound was max_total + P, which misses the cost and the floor.
    assert _largest_base_total(SPEC_LIKE) > SPEC_LIKE.max_total + SPEC_LIKE.quit_penalty


@pytest.mark.parametrize(
    "build",
    [
        lambda: DifficultyWeightedReward(SPEC_LIKE, kappa=1e308),
        lambda: GatedImprovementReward(SPEC_LIKE, weight=1e308, clip=1e308),
        lambda: PotentialShapingReward(SPEC_LIKE, discount=1.0, potential_weight=1e308),
    ],
)
def test_overflowing_coefficients_are_rejected_with_a_clear_error(build: Callable[[], object]) -> None:
    with pytest.raises(ValueError, match="overflows"):
        build()


# --- C-4 strategies on the "spec"-like reward (accuracy weight 0) -------------------------------------


def test_gated_improvement_accepts_a_zero_accuracy_weight_and_safe_progression_is_unaffected() -> None:
    gated = GatedImprovementReward(SPEC_LIKE)
    first = Obs(5, 5, True, False, 0.8, 0.7, 25.0)
    reference = gated.initial_reference(first)
    assert reference is not None and 0.0 <= reference <= 1.0
    better = Obs(5, 5, True, False, 0.8, 0.9, 25.0)
    credit = dict(gated.reward(RewardContext(better, RewardOutcome.CONTINUE, 0.3, 0.4, reference)).components)
    assert credit["improvement_credit"] > 0.0
    progression = SafeProgressionReward(SPEC_LIKE)
    terms = dict(progression.reward(RewardContext(better, RewardOutcome.CONTINUE, 0.3, 0.4)).components)
    assert terms["progression_credit"] == pytest.approx(0.1)  # accuracy 0.8 >= 0.6 [SIM]: acceptable
    assert terms["progression_penalty"] == 0.0


def test_gated_improvement_still_rejects_all_zero_score_weights() -> None:
    zero = replace(DEFAULT, accuracy_weight=0.0, movement_quality_weight=0.0, completion_weight=0.0)
    with pytest.raises(ValueError, match="must not all be zero"):
        GatedImprovementReward(zero)


# --- registry and configuration subset of AC-7 ---------------------------------------------------------


def test_registry_names_and_default() -> None:
    assert STRATEGY_NAMES == ("default", "difficulty_weighted", "gated_improvement", "safe_progression", "potential_shaping")
    assert make_strategy("default", DEFAULT) is None
    assert isinstance(make_strategy("difficulty_weighted", DEFAULT), DifficultyWeightedReward)
    assert isinstance(make_strategy("gated_improvement", DEFAULT), GatedImprovementReward)
    assert isinstance(make_strategy("safe_progression", DEFAULT), SafeProgressionReward)
    assert isinstance(make_strategy("potential_shaping", DEFAULT, discount=0.9), PotentialShapingReward)


@pytest.mark.parametrize("name", ["", "Default", "challenge", "c1"])
def test_unknown_strategy_names_are_rejected(name: str) -> None:
    with pytest.raises(ValueError, match="unknown reward strategy"):
        make_strategy(name, DEFAULT)


def test_discount_rules_of_the_registry() -> None:
    with pytest.raises(ValueError, match="discount"):
        make_strategy("potential_shaping", DEFAULT)
    for name in ("default", "difficulty_weighted", "gated_improvement", "safe_progression"):
        with pytest.raises(ValueError, match="discount"):
            make_strategy(name, DEFAULT, discount=0.9)
    with pytest.raises(ValueError, match="no parameters"):
        make_strategy("default", DEFAULT, kappa=1.0)


@pytest.mark.parametrize("bad", [-1.0, math.nan, math.inf])
def test_invalid_coefficients_raise_value_error_naming_the_parameter(bad: float) -> None:
    with pytest.raises(ValueError, match="kappa"):
        DifficultyWeightedReward(DEFAULT, kappa=bad)
    with pytest.raises(ValueError, match="potential_weight"):
        PotentialShapingReward(DEFAULT, discount=0.9, potential_weight=bad)


def test_bool_coefficients_are_type_errors() -> None:
    with pytest.raises(TypeError, match="kappa"):
        DifficultyWeightedReward(DEFAULT, kappa=True)


def test_out_of_range_discount_is_rejected() -> None:
    for bad in (-0.1, 1.1):
        with pytest.raises(ValueError, match="discount"):
            PotentialShapingReward(DEFAULT, discount=bad)
