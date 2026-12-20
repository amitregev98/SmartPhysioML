"""Synthetic patient: turns physical exercise settings into observed performance.

SIMULATION-ONLY. Every formula and number here is an engineering assumption, not a
clinical model. It is not a medical device and must not inform clinical decisions.

Idea: the patient has a latent reach capacity. Performance depends only on how the
physical demand (target angle, zone tolerance, repetitions) compares with that
capacity, on fatigue and on random noise. The class takes `ExerciseSettings` (physical
values), so it knows nothing about difficulty levels, actions or any other package.

Avoiding circular validation (the same statement is in docs/RESEARCH_NOTES.md):

1. Observations come only from latent patient parameters and the physical settings
   (capacity versus demand, fatigue, noise). No formula refers to a reward, a policy,
   an "optimal" difficulty, a target success rate or a learning agent.
2. The simulator has no notion of a "correct" difficulty.
3. Improvement over sessions is exogenous: it depends on the number of sessions only,
   never on the difficulty that was played.
4. Profile parameters were fixed before any reward function or agent existed.
5. `backend.simulation` must not import `backend.rl` or `backend.safety` (tested).
6. Limitation: evaluation on this simulator is model-based; conclusions hold for this
   simulator only.

Random draw order (fixed, so that two patients with the same seed see the same random
numbers, "common random numbers"):

- `start_session`: one `rng.standard_normal()`  (delta_n).
- every repetition: `rng.random()` (u_k), then `rng.standard_normal(3)` which gives
  (z_e, z_q, z_t). All four are drawn BEFORE the quit check, even if the patient quits.

Numerical guard (DEV-005, review finding R-1): extreme but individually valid profile
values (for example a huge `time_noise_sd`) can overflow `math.exp` or produce an infinite
or zero capacity. The simulator then raises `SimulationNumericalError` naming the
quantity. It never clamps, because clamping would silently change the model. The checks
only read values: for every ordinary profile the arithmetic, the results and the random
draws are unchanged. After this error the patient object must be discarded (the random
generator has already advanced and a set may be half played).
"""

import math
from dataclasses import dataclass

import numpy as np

from backend.core.difficulty import ExerciseSettings
from backend.simulation.profiles import PatientProfile


class SimulationNumericalError(ArithmeticError):
    """A simulator quantity became infinite, NaN, zero or overflowed.

    Raised instead of returning silently wrong numbers. Discard the patient afterwards.
    """


def _exp(name: str, x: float) -> float:
    """`math.exp(x)`, but an overflow is reported as `SimulationNumericalError`."""
    try:
        return math.exp(x)
    except OverflowError as error:
        raise SimulationNumericalError(f"{name}: exp({x!r}) overflows") from error


def _check_finite(name: str, x: float) -> None:
    """Raise `SimulationNumericalError` unless `x` is finite (not inf, not NaN)."""
    if not math.isfinite(x):
        raise SimulationNumericalError(f"{name} is not finite: {x!r}")


def _check_finite_positive(name: str, x: float) -> None:
    """Raise `SimulationNumericalError` unless `x` is finite and greater than zero."""
    _check_finite(name, x)
    if x <= 0.0:
        raise SimulationNumericalError(f"{name} must be > 0, got {x!r}")


@dataclass(frozen=True)
class SetObservation:
    """What a camera-based system could observe after one set."""

    required_repetitions: int
    completed_repetitions: int
    completed: bool  # completion status: every required repetition was performed
    early_termination: bool  # the patient stopped (quit) during this set
    target_accuracy: float | None  # fraction of performed reps inside the zone; None if none performed
    mean_target_error_deg: float | None  # mean |reached - target|; None if none performed
    movement_quality: float | None  # proxy in [0, 1]; None if none performed
    completion_time_s: float  # total time of the performed repetitions, >= 0


@dataclass(frozen=True)
class LatentSnapshot:
    """SIMULATION-ONLY hidden state. Not observable and not part of Model A."""

    session_index: int  # n, 0-based
    set_index: int  # j, 1-based within the session
    session_capacity_deg: float  # C_n
    fatigue_start: float  # F at the start of the set, in [0, 1]
    fatigue_end: float  # F after the last performed repetition, in [0, 1]


@dataclass(frozen=True)
class SetResult:
    """One played set: the settings, what was observed, and the hidden state."""

    settings: ExerciseSettings
    observation: SetObservation
    latent: LatentSnapshot


class SyntheticPatient:
    """A simulated patient. Call `start_session` once per session, then `perform_set`."""

    def __init__(self, profile: PatientProfile, rng: np.random.Generator) -> None:
        if not isinstance(profile, PatientProfile):
            raise TypeError(f"profile must be a PatientProfile, got {profile!r}")
        if not isinstance(rng, np.random.Generator):
            raise TypeError(f"rng must be a numpy.random.Generator, got {type(rng).__name__}")
        self._profile = profile
        self._rng = rng
        self._sessions_started = 0
        self._session_active = False
        self._capacity = 0.0  # C_n of the current session
        self._fatigue = 0.0  # F
        self._set_counter = 0

    @property
    def profile(self) -> PatientProfile:
        """The latent parameters of this patient."""
        return self._profile

    @property
    def sessions_started(self) -> int:
        """Number of sessions started so far (n for the next session)."""
        return self._sessions_started

    @property
    def session_active(self) -> bool:
        """True while sets can be performed (False before the first session and after a quit)."""
        return self._session_active

    def start_session(self) -> None:
        """Start a new session: draw the day-to-day capacity and reset fatigue."""
        p = self._profile
        n = self._sessions_started
        delta = float(self._rng.standard_normal())  # delta_n ~ N(0, 1)
        # C_n = (A0 + g * n) * exp(sigma_day * delta_n): capacity of this session (> 0)
        capacity = (p.reach_capacity_deg + p.improvement_per_session_deg * n) * _exp(
            "session capacity factor", p.session_variability_sd * delta
        )
        # Checked before any attribute is assigned. The draw above already advanced the
        # random generator, so discard this patient if the check fails.
        _check_finite_positive("session capacity C_n", capacity)
        self._capacity = capacity
        self._fatigue = 0.0  # F = 0
        self._set_counter = 0
        self._sessions_started = n + 1
        self._session_active = True

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        """Play one set with the given physical settings and return the result.

        Raises RuntimeError if no session is active, TypeError for wrong settings.
        An early termination (quit) ends the session.
        """
        if not isinstance(settings, ExerciseSettings):
            raise TypeError(f"settings must be ExerciseSettings, got {settings!r}")
        if not self._session_active:
            raise RuntimeError("no active session: call start_session() first")

        p = self._profile
        theta = settings.target_angle_deg  # target angle
        tau = settings.target_zone_tolerance_deg  # zone tolerance
        required = settings.required_repetitions  # R

        self._set_counter += 1
        j = self._set_counter
        if j > 1:
            self._fatigue = (1.0 - p.recovery_between_sets) * self._fatigue  # F <- (1 - rho) F
        fatigue_start = self._fatigue

        hits = 0  # number of repetitions inside the zone
        total_error = 0.0  # sum of err_k
        total_quality = 0.0  # sum of q_k
        total_time = 0.0  # sum of t_k
        performed = 0  # m

        for k in range(required):
            # D-062: with mixed targets each repetition has its own angle (theta_k); otherwise theta.
            theta = settings.angle_of_repetition(k)
            # All four random numbers are drawn first, always in this order.
            u = float(self._rng.random())
            z_error, z_quality, z_time = (float(z) for z in self._rng.standard_normal(3))

            fatigue = self._fatigue  # F before this repetition
            # A_k = C_n * (1 - kappa * F): effective capacity (> 0 because kappa < 1)
            capacity = self._capacity * (1.0 - p.reach_loss_at_full_fatigue * fatigue)
            _check_finite_positive("effective capacity A_k", capacity)
            # d_k = theta / A_k: relative demand (> 1 means beyond capacity)
            demand = theta / capacity
            _check_finite("relative demand d_k", demand)
            # s_k = max(0, d_k - 1) + F: strain
            strain = max(0.0, demand - 1.0) + fatigue
            # p_k = min(1, lam * max(0, s_k - s_star)): quit probability before this repetition
            quit_probability = min(1.0, p.quit_rate * max(0.0, strain - p.quit_strain_tolerance))
            if u < quit_probability:
                break  # the patient stops; this repetition is not performed

            # aim_k = min(theta, A_k): aims at the target, or as far as the capacity allows
            aim = min(theta, capacity)
            # e_k = aim_k + sigma * (1 + nu * F) * z_e: reached angle
            reached = aim + p.precision_sd_deg * (1.0 + p.noise_increase_at_full_fatigue * fatigue) * z_error
            _check_finite("reached angle e_k", reached)
            error = abs(reached - theta)  # err_k = |e_k - theta|
            hits += 1 if error <= tau else 0  # hit_k = [err_k <= tau]
            # q_k = clip(exp(-s_k) + sigma_q * z_q, 0, 1): movement-quality proxy
            quality = min(1.0, max(0.0, math.exp(-strain) + p.quality_noise_sd * z_quality))
            # t_k = T0 * max(1, d_k) * (1 + F) * exp(sigma_T * z_t): time of the repetition
            seconds = (
                p.seconds_per_rep
                * max(1.0, demand)
                * (1.0 + fatigue)
                * _exp("repetition time factor", p.time_noise_sd * z_time)
            )
            _check_finite("repetition time t_k", seconds)
            # F <- min(1, F + phi * d_k): fatigue grows with demand
            self._fatigue = min(1.0, fatigue + p.fatigue_per_rep * demand)

            performed += 1
            total_error += error
            total_quality += quality
            total_time += seconds

        _check_finite("sum of errors", total_error)
        _check_finite("sum of qualities", total_quality)
        _check_finite("completion time", total_time)
        completed = performed == required
        observation = SetObservation(
            required_repetitions=required,
            completed_repetitions=performed,
            completed=completed,
            early_termination=not completed,
            target_accuracy=hits / performed if performed > 0 else None,
            mean_target_error_deg=total_error / performed if performed > 0 else None,
            movement_quality=total_quality / performed if performed > 0 else None,
            completion_time_s=total_time,
        )
        latent = LatentSnapshot(
            session_index=self._sessions_started - 1,
            set_index=j,
            session_capacity_deg=self._capacity,
            fatigue_start=fatigue_start,
            fatigue_end=self._fatigue,
        )
        if not completed:
            self._session_active = False  # a quit ends the session
        return SetResult(settings=settings, observation=observation, latent=latent)
