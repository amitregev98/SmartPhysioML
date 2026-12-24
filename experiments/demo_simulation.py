"""Command-line demonstration of the simulation foundation (SIMULATION-ONLY).

Run from the repository root:

    .venv\\Scripts\\python.exe -m experiments.demo_simulation --seed 2026

It shows the difficulty configuration, the state and action spaces, transitions, the
safety gate, episode outcomes and the synthetic patients. No learning agent and no
reward function are used. Nothing is written to disk. All numbers are simulation
assumptions, not clinical values, and this is not a medical device.
"""

import argparse
from collections.abc import Sequence
from typing import TypedDict

import numpy as np

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyConfig, DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.transitions import InvalidActionError, apply_action, valid_actions
from backend.rl.episode import make_transition
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import LevelRangeConstraint, SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetResult, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, all_profiles, get_profile
from experiments.console import use_utf8_output

SETS_PER_SESSION = 3  # [SIM] sets per session used in the demo
SESSIONS_SHOWN = 8  # [SIM] sessions of the capacity trace in section [5]
# Fixed configurations of section [6]: (label, angle level, zone level, repetitions level).
FIXED_CONFIGS = (("easy", (0, 2, 0)), ("medium", (2, 1, 1)), ("hard", (4, 0, 3)))


class _TransitionFlags(TypedDict):
    """Keyword arguments of `make_transition` that the demo varies (typed, so `**flags` is checked)."""

    next_set_number: int
    patient_stopped_early: bool
    safety_stop: bool


def _settings(config: DifficultyConfig, levels: tuple[int, int, int]) -> ExerciseSettings:
    """Physical settings of a state given as three levels."""
    return config.settings_for(DifficultyState(*levels))


def _section_rng(seed: int, section: int) -> np.random.Generator:
    """Independent generator per section, so sections do not influence each other."""
    return np.random.default_rng([seed, section])


def _fmt(value: float | None, decimals: int = 2) -> str:
    """Fixed-decimal text, or 'n/a' for None."""
    return "n/a" if value is None else f"{value:.{decimals}f}"


def _action_names(actions: Sequence[Action]) -> str:
    return ", ".join(action.name for action in actions)


def section_configuration(config: DifficultyConfig, space: StateSpace) -> None:
    """[1] Difficulty configuration."""
    print("[1] Difficulty configuration (SIMULATION-ONLY example, D-027)")
    angles = " ".join(f"{i}:{v:g}" for i, v in enumerate(config.target_angles_deg))
    zones = " ".join(f"{i}:{v:g}" for i, v in enumerate(config.target_zone_tolerances_deg))
    reps = " ".join(f"{i}:{v}" for i, v in enumerate(config.repetition_counts))
    print(f"  target angle levels (deg, abstract; not a clock position or anatomical angle): {angles}")
    print(f"  target zone tolerance levels (deg; larger = easier): {zones}")
    print(f"  repetition levels: {reps}")
    print(f"  |S| = {space.size} states, |A| = {NUMBER_OF_ACTIONS} actions")
    print()


def section_states(config: DifficultyConfig, space: StateSpace) -> None:
    """[2] State enumeration and valid actions."""
    print("[2] State enumeration and valid actions")
    print("  index  (angle, zone, reps)  angle_deg  tol_deg  reps  valid actions")
    for index in (0, 1, 2, 3, 29, 58, 59):
        state = space.state_at(index)
        settings = config.settings_for(state)
        print(
            f"  {index:5d}  {str(state.as_tuple()):<19}  {settings.target_angle_deg:9.1f}"
            f"  {settings.target_zone_tolerance_deg:7.1f}  {settings.required_repetitions:4d}"
            f"  {_action_names(valid_actions(state, config))}"
        )
    counts: dict[int, int] = {}
    for state in space:
        number = len(valid_actions(state, config))
        counts[number] = counts.get(number, 0) + 1
    summary = ", ".join(f"{number} x{counts[number]}" for number in sorted(counts))
    print(f"  valid-action counts (actions x states): {summary}")
    print()


def section_transitions(config: DifficultyConfig) -> None:
    """[3] Example transitions, the safety gate and the episode outcomes."""
    print("[3] Example transitions and safety gate")
    start = DifficultyState(2, 1, 1)
    for action in (Action.INCREASE_ANGLE, Action.INCREASE_ZONE, Action.KEEP):
        new_state = apply_action(start, action, config)
        direction = {1: "harder", -1: "easier", 0: "unchanged"}[difficulty_direction(action)]
        note = f"{direction} (larger zone)" if action is Action.INCREASE_ZONE else direction
        print(f"  {start.as_tuple()} --{action.name}--> {new_state.as_tuple()}   {note}")

    top = DifficultyState(4, 2, 3)
    try:
        apply_action(top, Action.INCREASE_ANGLE, config)
    except InvalidActionError as error:
        print(f"  {top.as_tuple()} --INCREASE_ANGLE--> rejected: InvalidActionError ({error})")

    lowest, highest = DifficultyState(0, 1, 0), DifficultyState(3, 2, 2)
    gate = SafetyGate(config, [LevelRangeConstraint(lowest, highest)])
    context = SafetyContext(completed_sets=1)
    print(f"  gate [SIM example LevelRangeConstraint lowest={lowest.as_tuple()} highest={highest.as_tuple()}]:")
    for state in (DifficultyState(3, 1, 1), DifficultyState(2, 1, 1)):
        decision = gate.review(state, Action.INCREASE_ANGLE, context)
        if decision.overridden:
            result = f"executed {decision.executed_action.name} (overridden: {', '.join(decision.reasons)})"
        else:
            result = f"executed {decision.executed_action.name}"
        print(f"    {state.as_tuple()} proposed {decision.proposed_action.name} -> {result}")

    print(f"  episode outcomes (sets per session = {SETS_PER_SESSION} [SIM]):")
    cases: tuple[tuple[str, _TransitionFlags], ...] = (
        ("continue", {"next_set_number": 2, "patient_stopped_early": False, "safety_stop": False}),
        ("session completed (terminal)", {"next_set_number": 3, "patient_stopped_early": False, "safety_stop": False}),
        ("patient quit (terminal)", {"next_set_number": 2, "patient_stopped_early": True, "safety_stop": False}),
        ("safety stop (truncated)", {"next_set_number": 2, "patient_stopped_early": False, "safety_stop": True}),
    )
    for label, flags in cases:
        step = make_transition(start, Action.KEEP, config, sets_per_session=SETS_PER_SESSION, **flags)
        print(
            f"    {label:<30} outcome={step.outcome.value} terminal={step.is_terminal} "
            f"truncated={step.is_truncated}"
        )
    print()


def section_profiles() -> None:
    """[4] Latent parameters of the six profiles."""
    print("[4] Synthetic patient profiles (latent parameters, SIMULATION-ONLY)")
    print(
        f"  {'name':<20}{'capacity_deg':>13}{'precision_sd':>13}{'fatigue/rep':>12}"
        f"{'recovery':>9}{'improve/session':>16}{'session_sd':>11}"
    )
    for p in all_profiles():
        print(
            f"  {p.name:<20}{p.reach_capacity_deg:13.1f}{p.precision_sd_deg:13.1f}"
            f"{p.fatigue_per_rep:12.3f}{p.recovery_between_sets:9.2f}"
            f"{p.improvement_per_session_deg:16.1f}{p.session_variability_sd:11.2f}"
        )
    print()


def trace_results(config: DifficultyConfig, seed: int) -> list[SetResult]:
    """Section [5] data: intermediate patient, fixed difficulty, no adaptation."""
    patient = SyntheticPatient(get_profile("intermediate"), _section_rng(seed, 5))
    settings = _settings(config, (2, 1, 1))
    patient.start_session()
    results = []
    for _ in range(SETS_PER_SESSION):
        if not patient.session_active:
            break
        results.append(patient.perform_set(settings))
    return results


def capacity_trace(seed: int, profile_name: str) -> list[float]:
    """Latent session capacity over several sessions (read from one easy set per session)."""
    config = simulation_example_config()
    easy = _settings(config, (0, 2, 0))
    patient = SyntheticPatient(get_profile(profile_name), _section_rng(seed, 55))
    capacities = []
    for _ in range(SESSIONS_SHOWN):
        patient.start_session()
        capacities.append(patient.perform_set(easy).latent.session_capacity_deg)
    return capacities


def section_trace(config: DifficultyConfig, seed: int) -> None:
    """[5] One session trace and the capacity over sessions."""
    levels = (2, 1, 1)
    print(f"[5] Session trace: intermediate, fixed difficulty {levels}, {SETS_PER_SESSION} sets, no adaptation")
    print("  set  reps  accuracy  quality  time_s  early_stop  fatigue start->end (latent)")
    for result in trace_results(config, seed):
        o, latent = result.observation, result.latent
        print(
            f"  {latent.set_index:3d}  {o.completed_repetitions:2d}/{o.required_repetitions:<2d}"
            f"  {_fmt(o.target_accuracy):>8}  {_fmt(o.movement_quality):>7}"
            f"  {o.completion_time_s:6.2f}  {str(o.early_termination):>10}"
            f"  {latent.fatigue_start:.3f} -> {latent.fatigue_end:.3f}"
        )
    print(f"  latent session capacity (deg) over {SESSIONS_SHOWN} sessions:")
    for name in ("gradually_improving", "variable"):
        values = " ".join(f"{c:.1f}" for c in capacity_trace(seed, name))
        print(f"    {name:<20} {values}")
    print()


def cell_results(config: DifficultyConfig, seed: int, profile_name: str, levels: tuple[int, int, int],
                 samples: int) -> list[SetResult]:
    """Section [6] data: first set of `samples` fresh patients (one generator is shared)."""
    rng = _section_rng(seed, 6)
    settings = _settings(config, levels)
    results = []
    for _ in range(samples):
        patient = SyntheticPatient(get_profile(profile_name), rng)
        patient.start_session()
        results.append(patient.perform_set(settings))
    return results


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def section_grid(config: DifficultyConfig, seed: int, samples: int) -> None:
    """[6] Fixed configurations x profiles."""
    print(f"[6] Fixed configurations x profiles (mean over {samples} fresh patients, first set)")
    names = ", ".join(
        f"{label} {levels}={_label_of(config, levels)}" for label, levels in FIXED_CONFIGS
    )
    print(f"  configs: {names}")
    print(
        f"  {'profile':<20}{'config':<8}{'completion_rate':>16}{'mean_accuracy':>14}"
        f"{'mean_quality':>13}{'mean_time_s':>12}{'mean_fatigue_end':>17}"
    )
    for name in PROFILE_NAMES:
        for label, levels in FIXED_CONFIGS:
            results = cell_results(config, seed, name, levels, samples)
            observations = [r.observation for r in results]
            completion = sum(o.completed for o in observations) / samples
            accuracy = _mean([o.target_accuracy for o in observations if o.target_accuracy is not None])
            quality = _mean([o.movement_quality for o in observations if o.movement_quality is not None])
            time_s = sum(o.completion_time_s for o in observations) / samples
            fatigue = sum(r.latent.fatigue_end for r in results) / samples
            print(
                f"  {name:<20}{label:<8}{completion:16.3f}{_fmt(accuracy, 3):>14}"
                f"{_fmt(quality, 3):>13}{time_s:12.2f}{fatigue:17.3f}"
            )
    print()


def _label_of(config: DifficultyConfig, levels: tuple[int, int, int]) -> str:
    s = _settings(config, levels)
    return f"{s.target_angle_deg:g}/{s.target_zone_tolerance_deg:g}/{s.required_repetitions}"


def reproducibility_data(config: DifficultyConfig, seed: int) -> list[SetResult]:
    """A small fixed simulation: the section [5] trace plus one cell of section [6]."""
    return trace_results(config, seed) + cell_results(config, seed, "limited", (4, 0, 3), 10)


def section_reproducibility(config: DifficultyConfig, seed: int) -> None:
    """[7] Same seed twice gives identical results; another seed does not."""
    first = reproducibility_data(config, seed)
    second = reproducibility_data(config, seed)
    other = reproducibility_data(config, seed + 1)
    print("[7] Reproducibility")
    print(f"  same seed ({seed}) twice: identical results = {'yes' if first == second else 'no'}")
    print(f"  different seed ({seed + 1}): identical results = {'yes' if first == other else 'no'}")


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be >= 1")
    return value


def main(argv: Sequence[str] | None = None) -> int:
    """Run the demonstration and return the exit code (0 on success)."""
    use_utf8_output()
    parser = argparse.ArgumentParser(description="Simulation foundation demo (SIMULATION-ONLY).")
    parser.add_argument("--seed", type=int, default=2026, help="seed of all random generators")
    parser.add_argument("--sets", type=_positive_int, default=200, help="samples per cell in section [6]")
    args = parser.parse_args(argv)

    config = simulation_example_config()
    space = StateSpace(config)

    print("=== Adaptive Shoulder Rehabilitation: simulation foundation demo ===")
    print("SIMULATION-ONLY. Not clinically validated. Not a medical device.")
    print(f"No learning agent and no reward function are used. seed={args.seed}, sets per cell={args.sets}")
    print()
    section_configuration(config, space)
    section_states(config, space)
    section_transitions(config)
    section_profiles()
    section_trace(config, args.seed)
    section_grid(config, args.seed, args.sets)
    section_reproducibility(config, args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
