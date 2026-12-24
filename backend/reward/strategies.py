"""Experimental reward strategies C1 to C4 (DEV-009, D-064 Proposed). SIMULATION-ONLY.

These strategies sit NEXT TO the default reward of `set_reward.py` (D-034); they never replace
it, and the training loop uses the default unless a strategy is passed explicitly. Every
coefficient below is a simulation placeholder: not clinical, not approved, TBD - requires
validation ([SIM]). Nothing here may inform a clinical decision. The analysis behind the
candidates is `docs/REWARD_RESEARCH.md` sections 6 to 8.

Why they exist: the default reward is a sum of performance scores, so on the simulator the
easiest exercise earns the most. Each strategy adds ONE extra term (or scales the performance
terms) so that the effect of a difficulty-aware reward can be studied in simulation.

Notation. s and s' are the difficulty states before and after the EXECUTED action (the safety
gate has the final say, so s' is never the merely proposed one); o' is the observation of the
set played at s'. D(s) in [0, 1] is the equal-weight difficulty index (`difficulty_index`).
`base` is the unchanged default breakdown of the same step: the performance terms
(accuracy, movement quality, time, completion; each already weight times score), the
session bonus `b`, the optional challenge term `ch`, the quit penalty `P` (>= 0, subtracted)
and the optional change cost `C` (D-050, >= 0, subtracted; charged only when the executed
action changed the difficulty, `RewardContext.difficulty_changed`). These are the eight
default terms. r_perf is the sum of the four performance terms. Every strategy total is
`math.fsum` of its named components, so the decomposition is exact.

| Name                  | Class                      | Formula (extra to the default)                        | Markov under Model A |
|-----------------------|----------------------------|-------------------------------------------------------|----------------------|
| `difficulty_weighted` | `DifficultyWeightedReward` | M = 1 + kappa D(s'); M scales each performance term   | yes (reads s', o')   |
| `gated_improvement`   | `GatedImprovementReward`   | + w clip(S(o') - ref, -c, c) if D(s') >= D(s)         | NO (history)         |
| `safe_progression`    | `SafeProgressionReward`    | + up max(0, dD) if acceptable, - fail max(0, dD) else | yes (reads s, s', o')|
| `potential_shaping`   | `PotentialShapingReward`   | + F, F = gamma Phi(s') - Phi(s), Phi = lambda D       | yes (control)        |

Contract (input): a `RewardContext` holds the observation of the set just played, the outcome
of the step, D(s), D(s') and, for the one history-dependent strategy, a reference score. A
strategy reads only the seven observable fields of the observation (through the default
reward, which validates them) and never hidden simulator state. Invalid or contradictory
data raises; nothing is clamped or coerced. Missing accuracy or quality count as 0, exactly
as in the default reward, and are reported in `StrategyBreakdown.missing`.

Safety and episode semantics: a strategy returns a number. It cannot permit, forbid or choose
an action, and `RewardContext` carries nothing from the safety layer.

History and the Markov property (C2): the reference score is a function of earlier
observations of the session. It is not part of the Model A state, so the Q-table averages
over it and the learned values depend on the behaviour policy. C2 is therefore labelled
history-dependent and DESCRIPTIVE ONLY (gate HD-2). The reference is held by the training
loop, not by the strategy, so strategy objects are frozen and hold no mutable state. No state
augmentation is made.

Invariance claim (C4): potential-based shaping with a state-only potential, the learner's own
discount and potential 0 at the end of an episode leaves the optimal policy unchanged IN AN
IDEALISED STATIONARY MDP (Ng et al., 1999, general background, not from the repository). It
is NOT claimed for Model A (not exactly Markov), for the truncated safety-stop step, for
finite-sample learning or for the finite session horizon. C4 is a validation control.

Determinism: no randomness anywhere; the same inputs give bit-identical outputs.

The module imports only the standard library and `backend.reward.set_reward`.
"""

import math
from dataclasses import dataclass, replace
from enum import Enum
from typing import Protocol, runtime_checkable

from backend.reward.set_reward import (
    ObservedSetPerformance,
    RewardBreakdown,
    RewardConfig,
    RewardOutcome,
    _config_real,
    reward_for_step,
)

STRATEGY_NAMES: tuple[str, ...] = (
    "default",
    "difficulty_weighted",
    "gated_improvement",
    "safe_progression",
    "potential_shaping",
)

_TERMINAL_OUTCOMES = (RewardOutcome.SESSION_COMPLETED, RewardOutcome.PATIENT_QUIT)


def _unit_interval(name: str, value: object, *, positive: bool = False) -> float:
    """Validate a configuration number in [0, 1] (or (0, 1] when `positive`) and return it as float."""
    number = _config_real(name, value, positive=positive)
    if number > 1.0:
        raise ValueError(f"{name} must be <= 1, got {value!r}")
    return number


def _check_bounded(name: str, bound: float) -> None:
    """Reject a configuration whose largest possible total would overflow to infinity."""
    if not math.isfinite(bound):
        raise ValueError(f"{name}: the largest possible total overflows; use smaller coefficients")


def _largest_base_total(config: RewardConfig) -> float:
    """Upper bound of |default total|: the width of its range, `max_total - min_total` (>= 0).

    `min_total` includes the quit penalty, the change cost (D-050) and the lowest challenge
    score (a negative floor, D-050), so the bound stays valid for every RewardConfig option.
    """
    return config.max_total - config.min_total


# ----------------------------------------------------------------------------------------
# Input contract and output
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class RewardContext:
    """Everything a strategy may read for one decision step (D-064, input contract).

    `observation` is the observation o' of the set played at s' (observable fields only);
    `outcome` is the step outcome; `difficulty_before` is D(s) and `difficulty_after` is D(s'),
    both in [0, 1], where s' is the state of the EXECUTED action; `reference` is the history
    score of the one history-dependent strategy (None for all others); `difficulty_changed`
    is True when the EXECUTED action was not KEEP (it charges the optional change cost of
    D-050 through the default reward, exactly as `reward_for_step(..., difficulty_changed=)`).
    """

    observation: ObservedSetPerformance
    outcome: RewardOutcome
    difficulty_before: float
    difficulty_after: float
    reference: float | None = None
    difficulty_changed: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.outcome, RewardOutcome):
            raise TypeError(f"outcome must be a RewardOutcome, got {self.outcome!r}")
        if not isinstance(self.difficulty_changed, bool):
            raise TypeError(f"difficulty_changed must be a bool, got {self.difficulty_changed!r}")
        object.__setattr__(self, "difficulty_before", _unit_interval("difficulty_before", self.difficulty_before))
        object.__setattr__(self, "difficulty_after", _unit_interval("difficulty_after", self.difficulty_after))
        if self.reference is not None:
            object.__setattr__(self, "reference", _unit_interval("reference", self.reference))


@dataclass(frozen=True)
class StrategyBreakdown:
    """The reward of one step under a strategy.

    `components` are the named additive terms in a fixed order; `total` is their exact
    `math.fsum`. `base` is the unchanged default breakdown of the same step (so the
    difference to the default is always visible).
    """

    strategy: str
    base: RewardBreakdown
    components: tuple[tuple[str, float], ...]
    total: float
    uses_history: bool
    missing: tuple[str, ...]


def _base_components(base: RewardBreakdown, scale: float = 1.0) -> tuple[tuple[str, float], ...]:
    """The eight default terms in the default order. Only the four performance terms are scaled.

    With scale == 1.0 the products are exact, so the operands equal those of the default
    total. With no change cost charged (`base.change_cost == 0`) the eighth operand is 0.0,
    which does not change an exactly rounded fsum, so kappa = 0 gives a bit-identical total.
    With a change cost the default applies it in a second fsum (D-050), so the two totals may
    differ by one rounding step; the decomposition `fsum(components) == total` stays exact.
    """
    return (
        ("accuracy", scale * base.accuracy),
        ("movement_quality", scale * base.movement_quality),
        ("time", scale * base.time),
        ("completion", scale * base.completion),
        ("session_completion_bonus", base.session_completion_bonus),
        ("challenge", base.challenge),
        ("quit_penalty", -base.quit_penalty),
        ("change_cost", -base.change_cost),
    )


def _default_breakdown(context: RewardContext, config: RewardConfig) -> RewardBreakdown:
    """The default breakdown of the step (validates the observation; charges the optional
    change cost of D-050 when the executed action changed the difficulty)."""
    return reward_for_step(
        context.observation, context.outcome, config, difficulty_changed=context.difficulty_changed
    )


def _finish(
    strategy: str, base: RewardBreakdown, components: tuple[tuple[str, float], ...], uses_history: bool
) -> StrategyBreakdown:
    return StrategyBreakdown(
        strategy=strategy,
        base=base,
        components=components,
        total=math.fsum(value for _, value in components),
        uses_history=uses_history,
        missing=base.missing,
    )


@runtime_checkable
class RewardStrategy(Protocol):
    """What the training loop needs from a reward strategy.

    History-free strategies return None from both reference methods. The strategy holds no
    mutable state: the training loop stores the reference and passes it back.
    """

    @property
    def name(self) -> str: ...

    @property
    def uses_history(self) -> bool: ...

    @property
    def base(self) -> RewardConfig: ...

    def reward(self, context: RewardContext) -> StrategyBreakdown: ...

    def initial_reference(self, first_observation: ObservedSetPerformance) -> float | None: ...

    def next_reference(self, reference: float | None, observation: ObservedSetPerformance) -> float | None: ...


# ----------------------------------------------------------------------------------------
# The identity strategy (interface tests and a uniform breakdown)
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DefaultStrategyReward:
    """The default reward behind the strategy interface: `total == reward_for_step(...).total`.

    Only for interface tests and for a uniform breakdown. The training loop never uses it for
    the default path, which calls `reward_for_step` directly.
    """

    base: RewardConfig

    def __post_init__(self) -> None:
        if not isinstance(self.base, RewardConfig):
            raise TypeError(f"base must be a RewardConfig, got {self.base!r}")

    @property
    def name(self) -> str:
        return "default"

    @property
    def uses_history(self) -> bool:
        return False

    def reward(self, context: RewardContext) -> StrategyBreakdown:
        base = _default_breakdown(context, self.base)
        return _finish(self.name, base, _base_components(base), False)

    def initial_reference(self, first_observation: ObservedSetPerformance) -> float | None:
        return None

    def next_reference(self, reference: float | None, observation: ObservedSetPerformance) -> float | None:
        return None


# ----------------------------------------------------------------------------------------
# C1: difficulty-weighted success
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class DifficultyWeightedReward:
    """C1: the performance terms are multiplied by M = 1 + kappa D(s'). Markov under Model A.

    total = M accuracy + M movement_quality + M time + M completion + b + ch - P - C

    The four performance terms are scaled one by one (not their sum), so that kappa = 0
    (M = 1 exactly) gives a total that is bit-identical to the default (when no change cost
    is charged; see `_base_components`). The session bonus, the challenge term, the quit
    penalty and the change cost are NOT scaled (E-7). It reads s' (through D) and
    o' only. kappa = 1.0 is a [SIM] placeholder, TBD - requires validation. Weakness: a
    harder state pays more even when the patient fails there, up to the quit penalty.
    """

    base: RewardConfig
    kappa: float = 1.0  # >= 0 [SIM], TBD - requires validation

    def __post_init__(self) -> None:
        if not isinstance(self.base, RewardConfig):
            raise TypeError(f"base must be a RewardConfig, got {self.base!r}")
        kappa = _config_real("kappa", self.kappa)
        object.__setattr__(self, "kappa", kappa)
        performance_weights = math.fsum(
            (
                self.base.accuracy_weight,
                self.base.movement_quality_weight,
                self.base.time_weight,
                self.base.completion_weight,
            )
        )
        _check_bounded("difficulty_weighted", (1.0 + kappa) * performance_weights + _largest_base_total(self.base))

    @property
    def name(self) -> str:
        return "difficulty_weighted"

    @property
    def uses_history(self) -> bool:
        return False

    def reward(self, context: RewardContext) -> StrategyBreakdown:
        base = _default_breakdown(context, self.base)
        multiplier = 1.0 + self.kappa * context.difficulty_after
        return _finish(self.name, base, _base_components(base, multiplier), False)

    def initial_reference(self, first_observation: ObservedSetPerformance) -> float | None:
        return None

    def next_reference(self, reference: float | None, observation: ObservedSetPerformance) -> float | None:
        return None


# ----------------------------------------------------------------------------------------
# C2: gated improvement (history-dependent, descriptive only)
# ----------------------------------------------------------------------------------------


class ImprovementReference(Enum):
    """How the reference score of C2 is built from earlier sets of the session."""

    PREVIOUS = "previous"  # the score of the set before
    EWMA = "ewma"  # exponentially weighted average of the scores so far


@dataclass(frozen=True)
class GatedImprovementReward:
    """C2: pays the clipped change of a performance score, only if the exercise did not get easier.

    S(o) = (accuracy + movement_quality + completion) / (w_a + w_q + w_c) in [0, 1], from the
    weighted default terms (time is excluded; a missing score counts 0).
    credit = weight * clip(S(o') - reference, -clip, +clip) if D(s') >= D(s), else 0.
    total = the eight default terms + credit.

    The reference is built by the training loop through `initial_reference` (the score of
    the first set of the session) and `next_reference` (applied AFTER the step reward):
    PREVIOUS keeps the last score; EWMA uses (1 - beta) reference + beta S(o); `beta` is
    ignored for PREVIOUS.

    HISTORY-DEPENDENT and NOT Markov under Model A: the reference is extra context that is not
    in the state, so the Q-table averages over it. Results are DESCRIPTIVE ONLY (gate HD-2);
    no state augmentation is made. weight 1.0, clip 0.5 and beta 0.5 are [SIM] placeholders,
    TBD - requires validation.
    """

    base: RewardConfig
    weight: float = 1.0  # >= 0 [SIM]
    clip: float = 0.5  # > 0 [SIM]
    beta: float = 0.5  # in (0, 1] [SIM]
    mode: ImprovementReference = ImprovementReference.PREVIOUS

    def __post_init__(self) -> None:
        if not isinstance(self.base, RewardConfig):
            raise TypeError(f"base must be a RewardConfig, got {self.base!r}")
        weight = _config_real("weight", self.weight)
        clip = _config_real("clip", self.clip, positive=True)
        beta = _unit_interval("beta", self.beta, positive=True)
        if not isinstance(self.mode, ImprovementReference):
            raise TypeError(f"mode must be an ImprovementReference, got {self.mode!r}")
        weight_sum = math.fsum(
            (self.base.accuracy_weight, self.base.movement_quality_weight, self.base.completion_weight)
        )
        if weight_sum <= 0.0:
            raise ValueError("accuracy, movement quality and completion weights must not all be zero")
        object.__setattr__(self, "weight", weight)
        object.__setattr__(self, "clip", clip)
        object.__setattr__(self, "beta", beta)
        _check_bounded("gated_improvement", _largest_base_total(self.base) + weight * clip)

    @property
    def name(self) -> str:
        return "gated_improvement"

    @property
    def uses_history(self) -> bool:
        return True

    def _score(self, base: RewardBreakdown) -> float:
        """Performance score S in [0, 1] of one validated step breakdown."""
        weight_sum = math.fsum(
            (self.base.accuracy_weight, self.base.movement_quality_weight, self.base.completion_weight)
        )
        numerator = math.fsum((base.accuracy, base.movement_quality, base.completion))
        return min(1.0, max(0.0, numerator / weight_sum))  # the clamp only guards against rounding

    def _score_of(self, observation: ObservedSetPerformance) -> float:
        """Score of an observation. SAFETY_STOP accepts every consistent observation and adds
        neither bonus nor penalty, and S does not depend on the outcome, so it validates safely."""
        return self._score(reward_for_step(observation, RewardOutcome.SAFETY_STOP, self.base))

    def reward(self, context: RewardContext) -> StrategyBreakdown:
        if context.reference is None:
            raise ValueError("gated_improvement needs a reference score (context.reference is None)")
        base = _default_breakdown(context, self.base)
        credit = 0.0
        if context.difficulty_after >= context.difficulty_before:
            change = self._score(base) - context.reference
            credit = self.weight * min(self.clip, max(-self.clip, change))
        components = (*_base_components(base), ("improvement_credit", credit))
        return _finish(self.name, base, components, True)

    def initial_reference(self, first_observation: ObservedSetPerformance) -> float | None:
        return self._score_of(first_observation)

    def next_reference(self, reference: float | None, observation: ObservedSetPerformance) -> float | None:
        if reference is None:
            raise ValueError("gated_improvement needs a reference score (reference is None)")
        score = self._score_of(observation)
        if self.mode is ImprovementReference.PREVIOUS:
            return score
        return (1.0 - self.beta) * reference + self.beta * score


# ----------------------------------------------------------------------------------------
# C3: safe progression
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SafeProgressionReward:
    """C3: pays a step towards a harder exercise only if the set was acceptable.

    dD = D(s') - D(s). acceptable = the set was completed, without early termination, with a
    measured accuracy of at least `accuracy_threshold`. total = the eight default terms plus
    `+up_weight * max(0, dD)` if acceptable, or `-fail_weight * max(0, dD)` if not (two named
    components, one of them 0). A decrease or KEEP (dD <= 0) earns and costs nothing. A missing
    accuracy or a patient quit is "not acceptable". Markov under Model A (reads s, s', o').

    up_weight 1.0, fail_weight 2.0 and accuracy_threshold 0.6 are [SIM] placeholders, TBD -
    requires validation; the threshold is a clinical threshold and is open (RQ-4). Known
    weaknesses: ratcheting, oscillation, and an embedded progression rule.
    """

    base: RewardConfig
    up_weight: float = 1.0  # >= 0 [SIM]
    fail_weight: float = 2.0  # >= 0 [SIM]
    accuracy_threshold: float = 0.6  # theta_A in [0, 1] [SIM], clinical value TBD - requires validation

    def __post_init__(self) -> None:
        if not isinstance(self.base, RewardConfig):
            raise TypeError(f"base must be a RewardConfig, got {self.base!r}")
        up = _config_real("up_weight", self.up_weight)
        fail = _config_real("fail_weight", self.fail_weight)
        threshold = _unit_interval("accuracy_threshold", self.accuracy_threshold)
        object.__setattr__(self, "up_weight", up)
        object.__setattr__(self, "fail_weight", fail)
        object.__setattr__(self, "accuracy_threshold", threshold)
        _check_bounded("safe_progression", _largest_base_total(self.base) + max(up, fail))

    @property
    def name(self) -> str:
        return "safe_progression"

    @property
    def uses_history(self) -> bool:
        return False

    def reward(self, context: RewardContext) -> StrategyBreakdown:
        base = _default_breakdown(context, self.base)  # validates the observation
        observation = context.observation
        accuracy = observation.target_accuracy
        acceptable = (
            observation.completed
            and not observation.early_termination
            and accuracy is not None
            and accuracy >= self.accuracy_threshold
        )
        progress = max(0.0, context.difficulty_after - context.difficulty_before)
        credit = self.up_weight * progress if acceptable else 0.0
        penalty = 0.0 if acceptable else -self.fail_weight * progress
        components = (*_base_components(base), ("progression_credit", credit), ("progression_penalty", penalty))
        return _finish(self.name, base, components, False)

    def initial_reference(self, first_observation: ObservedSetPerformance) -> float | None:
        return None

    def next_reference(self, reference: float | None, observation: ObservedSetPerformance) -> float | None:
        return None


# ----------------------------------------------------------------------------------------
# C4: potential-based shaping (control)
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class PotentialShapingReward:
    """C4: potential-based shaping with Phi(s) = potential_weight * D(s). A validation control.

    F = discount * Phi(s') - Phi(s) on a non-terminal step (CONTINUE, and the truncated
    SAFETY_STOP step); F = -Phi(s) on a terminal step (SESSION_COMPLETED, PATIENT_QUIT), where
    the potential at the end is 0. total = the eight default terms + F.

    `discount` has NO default: it must equal the learner's own discount, so the caller states
    it (the runner compares it with the agent's discount when the agent exposes one).
    Telescoping: over an episode that ends in a terminal step, the discounted sum of F is
    -Phi(s_1). The optimal policy is unchanged only in an idealised stationary MDP with a
    state-only potential, the learner's discount and terminal potential 0; this is NOT
    claimed for Model A, the safety-stop step, finite samples or the finite horizon.
    potential_weight 1.0 is a [SIM] placeholder, TBD - requires validation.
    """

    base: RewardConfig
    discount: float  # the learner's gamma, in [0, 1]; no default
    potential_weight: float = 1.0  # >= 0 [SIM]

    def __post_init__(self) -> None:
        if not isinstance(self.base, RewardConfig):
            raise TypeError(f"base must be a RewardConfig, got {self.base!r}")
        discount = _unit_interval("discount", self.discount)
        weight = _config_real("potential_weight", self.potential_weight)
        object.__setattr__(self, "discount", discount)
        object.__setattr__(self, "potential_weight", weight)
        _check_bounded("potential_shaping", _largest_base_total(self.base) + weight * (1.0 + discount))

    @property
    def name(self) -> str:
        return "potential_shaping"

    @property
    def uses_history(self) -> bool:
        return False

    def shaping(self, outcome: RewardOutcome, difficulty_before: float, difficulty_after: float) -> float:
        """The shaping term F of one step."""
        before = self.potential_weight * difficulty_before
        if outcome in _TERMINAL_OUTCOMES:
            return -before
        return self.discount * (self.potential_weight * difficulty_after) - before

    def reward(self, context: RewardContext) -> StrategyBreakdown:
        base = _default_breakdown(context, self.base)
        shaping = self.shaping(context.outcome, context.difficulty_before, context.difficulty_after)
        components = (*_base_components(base), ("shaping", shaping))
        return _finish(self.name, base, components, False)

    def initial_reference(self, first_observation: ObservedSetPerformance) -> float | None:
        return None

    def next_reference(self, reference: float | None, observation: ObservedSetPerformance) -> float | None:
        return None


# ----------------------------------------------------------------------------------------
# Registry
# ----------------------------------------------------------------------------------------


def make_strategy(
    name: str, base: RewardConfig, *, discount: float | None = None, **parameters: object
) -> RewardStrategy | None:
    """Build a strategy by name; return None for "default" (the legacy code path).

    `parameters` override the documented defaults of the strategy by keyword; the constructor
    validates every value, and an unknown parameter name is a TypeError. `discount` is
    REQUIRED for "potential_shaping" and REJECTED (ValueError) for every other name when
    given, so that it is never silently ignored. Unknown names raise ValueError.
    """
    if not isinstance(name, str) or name not in STRATEGY_NAMES:
        raise ValueError(f"unknown reward strategy {name!r}; expected one of {STRATEGY_NAMES}")
    if name == "potential_shaping":
        if discount is None:
            raise ValueError("potential_shaping needs the learner's discount (discount=...)")
        return replace(PotentialShapingReward(base, discount), **parameters)
    if discount is not None:
        raise ValueError(f"discount is only meaningful for potential_shaping, not for {name!r}")
    if name == "default":
        if parameters:
            raise ValueError(f"the default reward takes no parameters, got {sorted(parameters)}")
        return None
    if name == "difficulty_weighted":
        return replace(DifficultyWeightedReward(base), **parameters)
    if name == "gated_improvement":
        return replace(GatedImprovementReward(base), **parameters)
    return replace(SafeProgressionReward(base), **parameters)
