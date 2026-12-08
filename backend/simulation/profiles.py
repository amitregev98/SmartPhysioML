"""Latent parameters of the six synthetic patient profiles (SIMULATION-ONLY).

EVERY NUMBER IN THIS FILE IS SIMULATION-ONLY. The values were chosen only so that
the profiles span the example difficulty configuration (D-027). They come from no
clinical data and no literature, and they must never be presented as clinical values.
Clinical values are TBD, requires validation.

Symbols (they match docs/RESEARCH_NOTES.md, "Synthetic patient model"):

    A0      reach_capacity_deg               abstract capacity angle (not anatomical)
    sigma   precision_sd_deg                 spread of the reached angle
    phi     fatigue_per_rep                  fatigue gained per repetition at demand 1
    rho     recovery_between_sets            share of fatigue lost between two sets
    kappa   reach_loss_at_full_fatigue       share of capacity lost at fatigue 1
    nu      noise_increase_at_full_fatigue   extra spread at fatigue 1
    g       improvement_per_session_deg      exogenous capacity gain per session
    sigma_day  session_variability_sd        day-to-day variability (log scale)
    T0      seconds_per_rep                  time of one easy repetition
    sigma_T time_noise_sd                    time variability (log scale)
    sigma_q quality_noise_sd                 noise of the movement-quality proxy
    s_star  quit_strain_tolerance            strain the patient tolerates
    lam     quit_rate                        quit probability per unit of extra strain

Avoiding circular validation: these parameters describe a patient only. Nothing here
refers to a reward, a policy, a learning agent or an "optimal" difficulty, and the
values were fixed before any reward function or agent exists.
"""

import math
from dataclasses import dataclass, fields, replace


def _check_real(name: str, value: object, low: float, high: float, *, high_open: bool = False) -> None:
    """Raise unless `value` is a finite real number (not bool) in [low, high] (or [low, high))."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    too_high = value >= high if high_open else value > high
    if value < low or too_high:
        raise ValueError(f"{name}={value} is outside the allowed range")


def _check_positive(name: str, value: object) -> None:
    """Raise unless `value` is a finite real number greater than zero."""
    _check_real(name, value, 0.0, math.inf)
    if value == 0:  # type: ignore[operator]
        raise ValueError(f"{name} must be > 0, got {value!r}")


@dataclass(frozen=True)
class PatientProfile:
    """Latent parameters of a synthetic patient. SIMULATION-ONLY, not clinical."""

    name: str
    reach_capacity_deg: float  # A0 > 0
    precision_sd_deg: float  # sigma > 0
    fatigue_per_rep: float  # phi >= 0
    recovery_between_sets: float  # rho in [0, 1]
    reach_loss_at_full_fatigue: float  # kappa in [0, 1)
    noise_increase_at_full_fatigue: float  # nu >= 0
    improvement_per_session_deg: float  # g >= 0
    session_variability_sd: float  # sigma_day >= 0
    seconds_per_rep: float  # T0 > 0
    time_noise_sd: float  # sigma_T >= 0
    quality_noise_sd: float  # sigma_q >= 0
    quit_strain_tolerance: float  # s_star >= 0
    quit_rate: float  # lam >= 0

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name:
            raise ValueError(f"name must be a non-empty string, got {self.name!r}")
        _check_positive("reach_capacity_deg", self.reach_capacity_deg)
        _check_positive("precision_sd_deg", self.precision_sd_deg)
        _check_real("fatigue_per_rep", self.fatigue_per_rep, 0.0, math.inf)
        _check_real("recovery_between_sets", self.recovery_between_sets, 0.0, 1.0)
        _check_real("reach_loss_at_full_fatigue", self.reach_loss_at_full_fatigue, 0.0, 1.0, high_open=True)
        _check_real("noise_increase_at_full_fatigue", self.noise_increase_at_full_fatigue, 0.0, math.inf)
        _check_real("improvement_per_session_deg", self.improvement_per_session_deg, 0.0, math.inf)
        _check_real("session_variability_sd", self.session_variability_sd, 0.0, math.inf)
        _check_positive("seconds_per_rep", self.seconds_per_rep)
        _check_real("time_noise_sd", self.time_noise_sd, 0.0, math.inf)
        _check_real("quality_noise_sd", self.quality_noise_sd, 0.0, math.inf)
        _check_real("quit_strain_tolerance", self.quit_strain_tolerance, 0.0, math.inf)
        _check_real("quit_rate", self.quit_rate, 0.0, math.inf)
        for field in fields(self):  # store numbers as plain floats (ints are accepted)
            if field.name != "name":
                object.__setattr__(self, field.name, float(getattr(self, field.name)))


# Shared defaults of the profile table (SIMULATION-ONLY).
_DEFAULTS = PatientProfile(
    name="defaults",
    reach_capacity_deg=110.0,
    precision_sd_deg=5.0,
    fatigue_per_rep=0.02,
    recovery_between_sets=0.5,  # rho
    reach_loss_at_full_fatigue=0.2,  # kappa
    noise_increase_at_full_fatigue=1.0,  # nu
    improvement_per_session_deg=0.0,  # g
    session_variability_sd=0.03,  # sigma_day
    seconds_per_rep=3.0,
    time_noise_sd=0.1,  # sigma_T
    quality_noise_sd=0.05,  # sigma_q
    quit_strain_tolerance=0.5,  # s_star
    quit_rate=0.2,  # lam
)


def _limited() -> PatientProfile:
    return replace(
        _DEFAULTS, name="limited", reach_capacity_deg=70.0, precision_sd_deg=8.0,
        fatigue_per_rep=0.03, seconds_per_rep=4.0, quit_strain_tolerance=0.3,
    )


def _intermediate() -> PatientProfile:
    return replace(_DEFAULTS, name="intermediate")  # the defaults themselves


def _advanced() -> PatientProfile:
    return replace(
        _DEFAULTS, name="advanced", reach_capacity_deg=160.0, precision_sd_deg=3.0,
        fatigue_per_rep=0.01, seconds_per_rep=2.5,
    )


def _fatigue_sensitive() -> PatientProfile:
    return replace(
        _DEFAULTS, name="fatigue_sensitive", fatigue_per_rep=0.08,
        recovery_between_sets=0.3, reach_loss_at_full_fatigue=0.3,
    )


def _gradually_improving() -> PatientProfile:
    return replace(
        _DEFAULTS, name="gradually_improving", reach_capacity_deg=70.0, precision_sd_deg=8.0,
        fatigue_per_rep=0.03, seconds_per_rep=4.0, improvement_per_session_deg=5.0,
    )


def _variable() -> PatientProfile:
    return replace(
        _DEFAULTS, name="variable", precision_sd_deg=7.0, session_variability_sd=0.15,
        time_noise_sd=0.2, quality_noise_sd=0.1,
    )


_FACTORIES = {
    "limited": _limited,
    "intermediate": _intermediate,
    "advanced": _advanced,
    "fatigue_sensitive": _fatigue_sensitive,
    "gradually_improving": _gradually_improving,
    "variable": _variable,
}

PROFILE_NAMES: tuple[str, ...] = tuple(_FACTORIES)


def get_profile(name: str) -> PatientProfile:
    """Return the profile with the given name. Raises KeyError for an unknown name."""
    if name not in _FACTORIES:
        raise KeyError(f"unknown profile {name!r}; available: {PROFILE_NAMES}")
    return _FACTORIES[name]()


def all_profiles() -> tuple[PatientProfile, ...]:
    """Return the six profiles in `PROFILE_NAMES` order."""
    return tuple(get_profile(name) for name in PROFILE_NAMES)


def profile_at_session(profile: PatientProfile, session_index: int) -> PatientProfile:
    """Return the profile of a patient who is about to start session number `session_index`.

    Only the session capacity depends on the session number n (docs/RESEARCH_NOTES.md,
    section 6.1): C_n = (A0 + g n) exp(sigma_day delta_n). A fresh patient built from the
    returned profile therefore plays its first session with the capacity that the original
    patient has in session n. Used by the evaluation protocol (DEV-008) to test a frozen
    policy on the patient it would face next. For g = 0 the profile is returned unchanged
    in value. `session_index` must be an int >= 0 (bool is rejected).
    """
    if isinstance(session_index, bool) or not isinstance(session_index, int):
        raise TypeError(f"session_index must be an int, got {session_index!r}")
    if session_index < 0:
        raise ValueError(f"session_index must be >= 0, got {session_index}")
    grown = profile.reach_capacity_deg + profile.improvement_per_session_deg * session_index
    return replace(profile, reach_capacity_deg=grown)
