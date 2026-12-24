"""Experimental reward for one decision step (EQ9 components). SIMULATION-ONLY.

Every weight, threshold and normalisation constant in this module's example
configurations is a simulation placeholder: not clinical, not approved, to be validated
([SIM], [APPROVAL]). Nothing here is a medical device or may inform clinical decisions.

Specification (EQ9, Spec 4.4.3): reward = Accuracy + Movement Quality + Time +
Completion - Quit Penalty. The specification defines no component function, weight or
scale, so the definitions below are proposals (D-034). Default formulas, with
R = required repetitions, m = completed repetitions, A = target accuracy,
Q = movement quality, T = completion time and outcome o:

    s_acc  = A  (0 if missing)             s_q = Q  (0 if missing)
    s_time = 0 if m = 0, else with tau = T / m:
             1 if tau <= tau_ok;  0 if tau >= tau_max;
             (tau_max - tau) / (tau_max - tau_ok) in between
    s_comp = m / R

    total = fsum(w_a s_acc, w_q s_q, w_t s_time, w_c s_comp,
                 b if o = SESSION_COMPLETED, challenge, -P if o = PATIENT_QUIT)

Optional "optimal challenge" term (OFF by default, EXPERIMENTAL): a bump function of the
accuracy, see `challenge_score`. It encodes a target success rate, which is a difficulty
target that is not approved. See docs/RESEARCH_NOTES.md for its risks.

What the reward reads: only the seven observable fields listed in
`ObservedSetPerformance`. It never reads hidden simulator state. Data categories:

| Category                     | Examples                            | Used here          |
|------------------------------|-------------------------------------|--------------------|
| Measured performance         | hit fraction, repetitions, time     | yes                |
| Simulated observations       | the simulator's observation fields  | yes, same interface|
| Inferred effort / challenge  | success band, quality as "control"  | optional term only |
| True discomfort / exhaustion | not measurable without self-report  | never              |

Termination rules (Q-16, D-030): a patient quit carries the quit penalty; a safety stop
carries none (the agent did not choose it); the session bonus is only for a completed
session. The reward never permits or forbids an action: the safety layer keeps the final
say.

Missing data contributes 0 ("no measurement, no reward") and is named in `missing`.
Invalid data raises; nothing is clamped or coerced, because a reward computed from
corrupted data would silently corrupt learning.

This module imports nothing from `backend`; the mapping from the episode types of
`backend.rl` is done by the training loop (see `RewardOutcome`).
"""

import math
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class RewardOutcome(Enum):
    """Kind of decision step, as far as the reward is concerned.

    The values equal the strings of the episode module, and the training loop maps
    (StepOutcome, TerminationReason) to this enum:

    - (CONTINUE, none)                    -> CONTINUE
    - (SESSION_COMPLETED, none)           -> SESSION_COMPLETED
    - (EARLY_TERMINATION, PATIENT_QUIT)   -> PATIENT_QUIT
    - (EARLY_TERMINATION, SAFETY_STOP)    -> SAFETY_STOP
    """

    CONTINUE = "continue"
    SESSION_COMPLETED = "session_completed"
    PATIENT_QUIT = "patient_quit"
    SAFETY_STOP = "safety_stop"


class ObservedSetPerformance(Protocol):
    """The seven observable fields the reward reads (structural type, no import needed)."""

    @property
    def required_repetitions(self) -> int: ...

    @property
    def completed_repetitions(self) -> int: ...

    @property
    def completed(self) -> bool: ...

    @property
    def early_termination(self) -> bool: ...

    @property
    def target_accuracy(self) -> float | None: ...

    @property
    def movement_quality(self) -> float | None: ...

    @property
    def completion_time_s(self) -> float: ...


class InvalidObservationError(ValueError):
    """The observation has a bad value or contradicts itself or the outcome."""


def _is_finite_number(value: int | float) -> bool:
    """True if an int or float is finite as a float.

    `math.isfinite(10**400)` raises a bare OverflowError (the int does not fit a float).
    Such an int is not a usable number here, so it counts as "not finite" and the callers
    raise their own, named error (DEV-005 review R-1).
    """
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _is_real(value: object) -> bool:
    """True for a finite int or float that is not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and _is_finite_number(value)


def _config_real(name: str, value: object, *, low: float = 0.0, positive: bool = False) -> float:
    """Validate a configuration number and return it as float.

    TypeError for a non-number or a bool; ValueError for NaN, infinity or a value
    below `low` (or not > `low` when `positive`).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {value!r}")
    if not _is_finite_number(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    if value < low or (positive and value <= low):
        raise ValueError(f"{name} must be {'>' if positive else '>='} {low}, got {value!r}")
    return float(value)


@dataclass(frozen=True)
class TimeScoreConfig:
    """Seconds per completed repetition that give a full and a zero time score ([SIM])."""

    full_score_seconds_per_rep: float  # tau_ok > 0
    zero_score_seconds_per_rep: float  # tau_max > tau_ok

    def __post_init__(self) -> None:
        ok = _config_real("full_score_seconds_per_rep", self.full_score_seconds_per_rep, positive=True)
        zero = _config_real("zero_score_seconds_per_rep", self.zero_score_seconds_per_rep, positive=True)
        if zero <= ok:
            raise ValueError("zero_score_seconds_per_rep must be greater than full_score_seconds_per_rep")
        object.__setattr__(self, "full_score_seconds_per_rep", ok)
        object.__setattr__(self, "zero_score_seconds_per_rep", zero)


@dataclass(frozen=True)
class ChallengeShapingConfig:
    """EXPERIMENTAL optimal-challenge term: full score for an accuracy inside a band.

    The band is a target success rate, i.e. a difficulty target that is not approved
    ([SIM], [APPROVAL]).
    """

    weight: float  # >= 0
    band_low: float  # 0 <= band_low <= band_high <= 1
    band_high: float
    ramp: float  # > 0: distance outside the band over which the score falls to 0
    # D-050 (Proposed), both optional; the defaults keep the original bump function:
    floor: float = 0.0  # in [-1, 0]: lowest score BELOW the band ("too hard" may go negative)
    ramp_high: float | None = None  # > 0: ramp ABOVE the band ("too easy"); None = `ramp`

    def __post_init__(self) -> None:
        weight = _config_real("weight", self.weight)
        low = _config_real("band_low", self.band_low)
        high = _config_real("band_high", self.band_high)
        ramp = _config_real("ramp", self.ramp, positive=True)
        if not low <= high <= 1.0:
            raise ValueError("the band must satisfy 0 <= band_low <= band_high <= 1")
        if isinstance(self.floor, bool) or not isinstance(self.floor, (int, float)):
            raise TypeError(f"floor must be a real number, got {self.floor!r}")
        if not _is_finite_number(self.floor) or not -1.0 <= self.floor <= 0.0:  # no OverflowError (B-04)
            raise ValueError(f"floor must be in [-1, 0], got {self.floor!r}")
        ramp_high = ramp if self.ramp_high is None else _config_real("ramp_high", self.ramp_high, positive=True)
        object.__setattr__(self, "weight", weight)
        object.__setattr__(self, "band_low", low)
        object.__setattr__(self, "band_high", high)
        object.__setattr__(self, "ramp", ramp)
        object.__setattr__(self, "floor", float(self.floor))
        object.__setattr__(self, "ramp_high", ramp_high)


@dataclass(frozen=True)
class RewardConfig:
    """All weights and thresholds of the reward. Every value is [SIM] and unapproved."""

    accuracy_weight: float  # w_a >= 0
    movement_quality_weight: float  # w_q >= 0
    time_weight: float  # w_t >= 0
    completion_weight: float  # w_c >= 0
    session_completion_bonus: float  # b >= 0
    quit_penalty: float  # P >= 0, a magnitude that is subtracted
    time_score: TimeScoreConfig
    challenge: ChallengeShapingConfig | None = None  # OFF by default
    # D-050 (Proposed): cost of every step whose executed action changed the difficulty
    # (spec 4.4.4: avoid frequent adjustments). 0 = off, the default.
    change_cost: float = 0.0

    def __post_init__(self) -> None:
        for name in (
            "accuracy_weight",
            "movement_quality_weight",
            "time_weight",
            "completion_weight",
            "session_completion_bonus",
            "quit_penalty",
            "change_cost",
        ):
            object.__setattr__(self, name, _config_real(name, getattr(self, name)))
        if not isinstance(self.time_score, TimeScoreConfig):
            raise TypeError(f"time_score must be a TimeScoreConfig, got {self.time_score!r}")
        if self.challenge is not None and not isinstance(self.challenge, ChallengeShapingConfig):
            raise TypeError(f"challenge must be a ChallengeShapingConfig or None, got {self.challenge!r}")
        if not math.isfinite(self.max_total):
            raise ValueError("the sum of all positive weights overflows")

    @property
    def max_total(self) -> float:
        """Largest possible total: every component at its maximum, no quit penalty.

        Returns infinity if the sum overflows (the constructor rejects such a config).
        """
        challenge_weight = self.challenge.weight if self.challenge is not None else 0.0
        try:
            return math.fsum(
                (
                    self.accuracy_weight,
                    self.movement_quality_weight,
                    self.time_weight,
                    self.completion_weight,
                    self.session_completion_bonus,
                    challenge_weight,
                )
            )
        except OverflowError:
            return math.inf

    @property
    def min_total(self) -> float:
        """Smallest possible total: quit penalty, change cost and the lowest challenge score."""
        challenge_low = self.challenge.weight * self.challenge.floor if self.challenge is not None else 0.0
        return math.fsum((-self.quit_penalty, -self.change_cost, challenge_low))


@dataclass(frozen=True)
class RewardBreakdown:
    """The reward of one step, split into its components."""

    accuracy: float
    movement_quality: float
    time: float
    completion: float
    session_completion_bonus: float
    challenge: float
    quit_penalty: float  # >= 0, subtracted in `total`
    total: float
    outcome: RewardOutcome
    missing: tuple[str, ...]  # subset of ("accuracy", "movement_quality", "time"), in this order
    challenge_enabled: bool
    change_cost: float = 0.0  # >= 0, subtracted in `total` (D-050)


def time_score(seconds_per_repetition: float, config: TimeScoreConfig) -> float:
    """Time score in [0, 1]: 1 up to tau_ok, 0 from tau_max, linear in between."""
    if not _is_real(seconds_per_repetition) or seconds_per_repetition < 0:
        raise InvalidObservationError(f"seconds per repetition must be finite and >= 0, got {seconds_per_repetition!r}")
    tau_ok = config.full_score_seconds_per_rep
    tau_max = config.zero_score_seconds_per_rep
    if seconds_per_repetition <= tau_ok:
        return 1.0
    if seconds_per_repetition >= tau_max:
        return 0.0
    score = (tau_max - seconds_per_repetition) / (tau_max - tau_ok)
    return min(1.0, max(0.0, score))  # the clamp only guards against rounding


def challenge_score(accuracy: float, config: ChallengeShapingConfig) -> float:
    """Optimal-challenge score g(A) in [floor, 1] (EXPERIMENTAL).

    1 inside [band_low, band_high]. Below the band it falls linearly over `ramp` and keeps
    falling down to `floor` (0 by default; negative = "too hard is bad", D-050). Above the band
    it falls linearly over `ramp_high` (default `ramp`) and stops at 0 ("too easy is worth little").
    """
    if not _is_real(accuracy) or not 0.0 <= accuracy <= 1.0:
        raise InvalidObservationError(f"accuracy must be a finite number in [0, 1], got {accuracy!r}")
    if accuracy < config.band_low:
        return max(config.floor, 1.0 - (config.band_low - accuracy) / config.ramp)
    if accuracy > config.band_high:
        ramp_high = config.ramp if config.ramp_high is None else config.ramp_high
        return max(0.0, 1.0 - (accuracy - config.band_high) / ramp_high)
    return 1.0


def _read(observation: object, name: str) -> object:
    """Read one observable field; an object without it is a TypeError."""
    try:
        return getattr(observation, name)
    except AttributeError:
        raise TypeError(f"observation has no field {name!r}: {type(observation).__name__}") from None


def _read_int(observation: object, name: str) -> int:
    value = _read(observation, name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {value!r}")
    return value


def _read_bool(observation: object, name: str) -> bool:
    value = _read(observation, name)
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a bool, got {value!r}")
    return value


def _read_fraction(observation: object, name: str) -> float | None:
    """A fraction in [0, 1] or None."""
    value = _read(observation, name)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number or None, got {value!r}")
    if not _is_finite_number(value) or not 0.0 <= value <= 1.0:
        raise InvalidObservationError(f"{name} must be in [0, 1], got {value!r}")
    return float(value)


def _check_outcome(outcome: RewardOutcome, completed: bool, early_termination: bool) -> None:
    """Termination table: the outcome must agree with the observation."""
    if outcome in (RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED):
        if not completed or early_termination:
            raise InvalidObservationError(f"{outcome.name} needs a completed set without early termination")
    elif outcome is RewardOutcome.PATIENT_QUIT and not early_termination:
        raise InvalidObservationError("PATIENT_QUIT needs early_termination = True")
    # SAFETY_STOP accepts any consistent observation, also one with no repetition.


def reward_for_step(
    observation: ObservedSetPerformance,
    outcome: RewardOutcome,
    config: RewardConfig,
    *,
    difficulty_changed: bool = False,
) -> RewardBreakdown:
    """Compute the reward of one decision step from the observation of the next set.

    `difficulty_changed` (D-050) is True when the executed action was not KEEP; it only matters
    when `config.change_cost` > 0.

    Raises TypeError for objects of the wrong type (including an observation without
    the seven fields) and InvalidObservationError for bad or contradictory values.
    """
    if not isinstance(outcome, RewardOutcome):
        raise TypeError(f"outcome must be a RewardOutcome, got {outcome!r}")
    if not isinstance(config, RewardConfig):
        raise TypeError(f"config must be a RewardConfig, got {config!r}")

    required = _read_int(observation, "required_repetitions")  # R
    done = _read_int(observation, "completed_repetitions")  # m
    completed = _read_bool(observation, "completed")
    early_termination = _read_bool(observation, "early_termination")
    accuracy = _read_fraction(observation, "target_accuracy")  # A
    quality = _read_fraction(observation, "movement_quality")  # Q
    seconds = _read(observation, "completion_time_s")  # T
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise TypeError(f"completion_time_s must be a real number, got {seconds!r}")

    if required < 1:
        raise InvalidObservationError(f"required_repetitions must be >= 1, got {required}")
    if not 0 <= done <= required:
        raise InvalidObservationError(f"completed_repetitions must be in [0, {required}], got {done}")
    if completed != (done == required):
        raise InvalidObservationError("completed must be True exactly when every repetition was performed")
    if completed and early_termination:
        raise InvalidObservationError("a completed set cannot have early_termination = True")
    if done == 0 and (accuracy is not None or quality is not None):
        raise InvalidObservationError("accuracy and quality must be None when no repetition was performed")
    if not _is_finite_number(seconds) or seconds < 0:
        raise InvalidObservationError(f"completion_time_s must be finite and >= 0, got {seconds!r}")
    _check_outcome(outcome, completed, early_termination)
    if not isinstance(difficulty_changed, bool):
        raise TypeError(f"difficulty_changed must be a bool, got {difficulty_changed!r}")

    # Scores in [0, 1]; a missing measurement scores 0 and is reported.
    accuracy_score = 0.0 if accuracy is None else accuracy
    quality_score = 0.0 if quality is None else quality
    seconds_per_rep = seconds / done if done > 0 else 0.0
    time_part = time_score(seconds_per_rep, config.time_score) if done > 0 else 0.0
    completion_score = done / required  # s_comp = m / R

    missing = tuple(
        name
        for name, is_missing in (
            ("accuracy", accuracy is None),
            ("movement_quality", quality is None),
            ("time", done == 0),
        )
        if is_missing
    )

    accuracy_reward = config.accuracy_weight * accuracy_score
    quality_reward = config.movement_quality_weight * quality_score
    time_reward = config.time_weight * time_part
    completion_reward = config.completion_weight * completion_score
    bonus = config.session_completion_bonus if outcome is RewardOutcome.SESSION_COMPLETED else 0.0
    challenge = 0.0
    if config.challenge is not None and accuracy is not None:
        challenge = config.challenge.weight * challenge_score(accuracy, config.challenge)
    penalty = config.quit_penalty if outcome is RewardOutcome.PATIENT_QUIT else 0.0  # never on SAFETY_STOP
    change = config.change_cost if difficulty_changed else 0.0

    total = math.fsum(
        (accuracy_reward, quality_reward, time_reward, completion_reward, bonus, challenge, -penalty)
    )
    if change:
        total = math.fsum((total, -change))  # D-050, applied after the EQ9 sum
    return RewardBreakdown(
        accuracy=accuracy_reward,
        movement_quality=quality_reward,
        time=time_reward,
        completion=completion_reward,
        session_completion_bonus=bonus,
        challenge=challenge,
        quit_penalty=penalty,
        total=total,
        outcome=outcome,
        missing=missing,
        challenge_enabled=config.challenge is not None,
        change_cost=change,
    )


def simulation_example_reward_config() -> RewardConfig:
    """Example configuration. SIMULATION-ONLY placeholder values, not clinical, challenge OFF.

    Unit weights (EQ9 is an unweighted sum). The quit penalty 5.0 exceeds the sum of the
    four weights, so every quit step is negative. The time thresholds 4 s and 12 s per
    repetition lie on the simulator's time scale (a circularity caveat, see the docs).
    """
    return RewardConfig(
        accuracy_weight=1.0,
        movement_quality_weight=1.0,
        time_weight=1.0,
        completion_weight=1.0,
        session_completion_bonus=1.0,
        quit_penalty=5.0,
        time_score=TimeScoreConfig(full_score_seconds_per_rep=4.0, zero_score_seconds_per_rep=12.0),
        challenge=None,
    )


def simulation_example_challenge_config() -> ChallengeShapingConfig:
    """Example optimal-challenge term. SIMULATION-ONLY placeholder band, EXPERIMENTAL, unapproved."""
    return ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3)
