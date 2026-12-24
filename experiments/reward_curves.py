"""Reward curves and a descriptive diagnostic of the experimental reward (SIMULATION-ONLY).

Run from the repository root:

    .venv\\Scripts\\python.exe -m experiments.reward_curves --seed 2026 [--svg-dir results/reward_curves]

It prints the [SIM] reward configuration, one-at-a-time score curves, the termination
table, the worked examples E1-E8 of the DEV-005 plan and a diagnostic: the mean reward of
a first set at an easy, a medium and a hard setting for each synthetic profile. Without
`--svg-dir` nothing is written to disk. With it, one SVG line chart per curve is written
(standard library only, no plotting library).

All numbers are simulation placeholders, not clinical values, and this is not a medical
device. The diagnostic is DESCRIPTIVE: no [SIM] value may be changed after seeing it
without a recorded rationale that does not refer to agent or reward performance
(docs/RESEARCH_NOTES.md section 6.4).
"""

import argparse
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import (
    InvalidObservationError,
    RewardConfig,
    RewardOutcome,
    challenge_score,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
    time_score,
)
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import all_profiles
from experiments.console import use_utf8_output

BANNER = "SIMULATION-ONLY. Not clinically validated. Not a medical device."
SAMPLES_PER_CELL = 200  # [SIM] first sets per (profile, demo state) in section [5]
# Demo states of section [5]: (label, (angle level, zone level, repetitions level)).
DEMO_STATES = (("easy", (0, 2, 0)), ("medium", (2, 1, 1)), ("hard", (4, 0, 3)))
TAU_GRID = (0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 16.0)  # seconds per repetition
ACCURACY_GRID = (0.0, 0.3, 0.45, 0.6, 0.75, 0.9, 0.95, 1.0)
QUALITY_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)


@dataclass(frozen=True)
class Obs:
    """A hand-made observation (the seven observable fields) for the curves and examples."""

    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


# Reference observation of the one-at-a-time curves: a completed set, 5 s per repetition.
BASE = Obs(5, 5, True, False, 0.8, 0.7, 25.0)
E3_OBS = Obs(5, 2, False, True, 0.5, 0.6, 14.0)  # a set cut short after 2 of 5 repetitions
E4_OBS = Obs(5, 0, False, True, None, None, 0.0)  # a quit before the first repetition
E6_OBS = Obs(3, 3, True, False, 1.0, 0.95, 9.0)  # a perfect, fast set


def _worked_examples(plain: RewardConfig, shaped: RewardConfig):
    """The eight examples of the plan: (name, text, observation, outcome, config)."""
    cont, done = RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED
    quit_, stop = RewardOutcome.PATIENT_QUIT, RewardOutcome.SAFETY_STOP
    return (
        ("E1", "completed set", BASE, cont, plain),
        ("E2", "same, session completed", BASE, done, plain),
        ("E3", "quit after 2 of 5", E3_OBS, quit_, plain),
        ("E4", "quit before any repetition", E4_OBS, quit_, plain),
        ("E5", "same as E3, safety stop", E3_OBS, stop, plain),
        ("E6", "perfect fast set", E6_OBS, cont, plain),
        ("E7", "E6, challenge ON", E6_OBS, cont, shaped),
        ("E8", "E1, challenge ON", BASE, cont, shaped),
    )


def _fmt(value: float, decimals: int = 4) -> str:
    return f"{value:.{decimals}f}"


# --- curves (pure functions that give (x, y) points) -----------------------------------------


def time_curve(config: RewardConfig, xs: Sequence[float]) -> list[tuple[float, float]]:
    """s_time as a function of seconds per repetition."""
    return [(x, time_score(x, config.time_score)) for x in xs]


def challenge_curve(shaped: RewardConfig, xs: Sequence[float]) -> list[tuple[float, float]]:
    """g(A) as a function of the accuracy (needs a config with the challenge term)."""
    assert shaped.challenge is not None
    return [(x, challenge_score(x, shaped.challenge)) for x in xs]


def total_curve(config: RewardConfig, field: str, xs: Sequence[float]) -> list[tuple[float, float]]:
    """Total reward of the reference observation when one field changes (outcome CONTINUE)."""
    return [(x, reward_for_step(replace(BASE, **{field: x}), RewardOutcome.CONTINUE, config).total) for x in xs]


def completion_curve(config: RewardConfig) -> list[tuple[float, float]]:
    """Total reward against m / R for R = 5 and 5 s per repetition (safety stop: no penalty)."""
    points = []
    for done in range(0, 6):
        completed = done == 5
        obs = Obs(5, done, completed, not completed, 0.8 if done else None, 0.7 if done else None, 5.0 * done)
        outcome = RewardOutcome.CONTINUE if completed else RewardOutcome.SAFETY_STOP
        points.append((done / 5, reward_for_step(obs, outcome, config).total))
    return points


# --- SVG (standard library only) -------------------------------------------------------------


def svg_line_chart(title: str, x_label: str, y_label: str, series: dict[str, list[tuple[float, float]]]) -> str:
    """A small SVG line chart. Each series is drawn as one <polyline>."""
    width, height, left, right, top, bottom = 520, 340, 60, 20, 50, 50
    points = [p for line in series.values() for p in line]
    x_min, x_max = min(p[0] for p in points), max(p[0] for p in points)
    y_min, y_max = min(p[1] for p in points), max(p[1] for p in points)
    if x_max == x_min:
        x_max = x_min + 1.0
    if y_max == y_min:
        y_max = y_min + 1.0

    def px(x: float) -> float:
        return left + (x - x_min) / (x_max - x_min) * (width - left - right)

    def py(y: float) -> float:
        return height - bottom - (y - y_min) / (y_max - y_min) * (height - top - bottom)

    colours = ("#1f77b4", "#d62728", "#2ca02c")
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="white"/>',
        f'<text x="{width / 2:.1f}" y="20" text-anchor="middle" font-size="13">{escape(title)}</text>',
        f'<text x="{width / 2:.1f}" y="36" text-anchor="middle" font-size="10">'
        "SIMULATION-ONLY. Not clinical.</text>",
        f'<rect x="{left}" y="{top}" width="{width - left - right}" height="{height - top - bottom}" '
        'fill="none" stroke="black"/>',
        f'<text x="{width / 2:.1f}" y="{height - 10}" text-anchor="middle" font-size="11">{escape(x_label)}</text>',
        f'<text x="14" y="{height / 2:.1f}" text-anchor="middle" font-size="11" '
        f'transform="rotate(-90 14 {height / 2:.1f})">{escape(y_label)}</text>',
        f'<text x="{left}" y="{height - bottom + 14}" text-anchor="middle" font-size="10">{x_min:g}</text>',
        f'<text x="{width - right}" y="{height - bottom + 14}" text-anchor="middle" font-size="10">{x_max:g}</text>',
        f'<text x="{left - 4}" y="{height - bottom}" text-anchor="end" font-size="10">{y_min:.3g}</text>',
        f'<text x="{left - 4}" y="{top + 8}" text-anchor="end" font-size="10">{y_max:.3g}</text>',
    ]
    for index, (name, line) in enumerate(series.items()):
        colour = colours[index % len(colours)]
        coordinates = " ".join(f"{px(x):.2f},{py(y):.2f}" for x, y in line)
        parts.append(f'<polyline points="{coordinates}" fill="none" stroke="{colour}" stroke-width="2"/>')
        parts.append(
            f'<text x="{left + 8}" y="{top + 14 + 14 * index}" font-size="10" fill="{colour}">{escape(name)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _fine_grid(low: float, high: float, steps: int = 100) -> list[float]:
    return [low + (high - low) * i / steps for i in range(steps + 1)]


def write_svgs(directory: Path, plain: RewardConfig, shaped: RewardConfig) -> list[Path]:
    """Write one SVG per curve of section [2] and return the paths."""
    directory.mkdir(parents=True, exist_ok=True)
    tau_max = plain.time_score.zero_score_seconds_per_rep
    charts = {
        "time_score.svg": svg_line_chart(
            "Time score vs seconds per repetition", "seconds per repetition", "s_time",
            {"s_time": time_curve(plain, _fine_grid(0.0, 1.5 * tau_max))}),
        "challenge_score.svg": svg_line_chart(
            "Challenge term g(A), EXPERIMENTAL, OFF by default", "target accuracy A", "g(A)",
            {"g(A)": challenge_curve(shaped, _fine_grid(0.0, 1.0))}),
        "total_vs_accuracy.svg": svg_line_chart(
            "Total reward vs accuracy (completed set)", "target accuracy A", "total",
            {"challenge OFF": total_curve(plain, "target_accuracy", _fine_grid(0.0, 1.0)),
             "challenge ON": total_curve(shaped, "target_accuracy", _fine_grid(0.0, 1.0))}),
        "total_vs_quality.svg": svg_line_chart(
            "Total reward vs movement quality (completed set)", "movement quality Q", "total",
            {"challenge OFF": total_curve(plain, "movement_quality", _fine_grid(0.0, 1.0))}),
        "total_vs_completion.svg": svg_line_chart(
            "Total reward vs completed share m/R (safety stop below 1)", "m / R", "total",
            {"challenge OFF": completion_curve(plain)}),
    }
    paths = []
    for name, text in charts.items():
        path = directory / name
        path.write_text(text, encoding="utf-8")
        paths.append(path)
    return paths


# --- text sections ---------------------------------------------------------------------------


def section_configuration(plain: RewardConfig, shaped: RewardConfig) -> None:
    """[1] The [SIM] configuration."""
    print("[1] Reward configuration ([SIM] placeholders; EQ9 is an unweighted sum)")
    print(f"  weights: accuracy {plain.accuracy_weight:g}, movement quality {plain.movement_quality_weight:g}, "
          f"time {plain.time_weight:g}, completion {plain.completion_weight:g}")
    print(f"  session completion bonus b = {plain.session_completion_bonus:g}; quit penalty P = {plain.quit_penalty:g} "
          f"(> sum of the four weights, so every quit step is negative)")
    print(f"  time score: full up to {plain.time_score.full_score_seconds_per_rep:g} s per repetition, "
          f"zero from {plain.time_score.zero_score_seconds_per_rep:g} s (thresholds lie on the simulator's time scale: "
          f"a circularity caveat)")
    print(f"  total range without challenge: [{plain.min_total:g}, {plain.max_total:g}]")
    c = shaped.challenge
    assert c is not None
    print(f"  challenge term (EXPERIMENTAL, OFF by default): weight {c.weight:g}, band [{c.band_low:g}, {c.band_high:g}], "
          f"ramp {c.ramp:g}; range with it ON: [{shaped.min_total:g}, {shaped.max_total:g}]")
    print()


def section_curves(plain: RewardConfig, shaped: RewardConfig) -> None:
    """[2] One-at-a-time curves as text tables."""
    print("[2] One-at-a-time curves")
    print("  s_time against seconds per repetition tau")
    print("    tau    " + " ".join(f"{t:6g}" for t in TAU_GRID))
    print("    s_time " + " ".join(f"{y:6.4f}" for _, y in time_curve(plain, TAU_GRID)))
    print("  challenge term g against accuracy A (EXPERIMENTAL)")
    print("    A      " + " ".join(f"{a:6g}" for a in ACCURACY_GRID))
    print("    g      " + " ".join(f"{y:6.4f}" for _, y in challenge_curve(shaped, ACCURACY_GRID)))
    print(f"  total against accuracy A (completed set R=5, Q={BASE.movement_quality:g}, "
          f"{BASE.completion_time_s / 5:g} s per repetition, CONTINUE)")
    print("    A      " + " ".join(f"{a:6g}" for a in ACCURACY_GRID))
    print("    OFF    " + " ".join(f"{y:6.3f}" for _, y in total_curve(plain, "target_accuracy", ACCURACY_GRID)))
    print("    ON     " + " ".join(f"{y:6.3f}" for _, y in total_curve(shaped, "target_accuracy", ACCURACY_GRID)))
    print(f"  total against movement quality Q (A={BASE.target_accuracy:g}, challenge OFF)")
    print("    Q      " + " ".join(f"{q:6g}" for q in QUALITY_GRID))
    print("    total  " + " ".join(f"{y:6.3f}" for _, y in total_curve(plain, "movement_quality", QUALITY_GRID)))
    print("  total against completed share m/R (R=5, 5 s per repetition, A=0.8, Q=0.7; safety stop below 1)")
    curve = completion_curve(plain)
    print("    m/R    " + " ".join(f"{x:6g}" for x, _ in curve))
    print("    total  " + " ".join(f"{y:6.3f}" for _, y in curve))
    print()


def section_termination(plain: RewardConfig) -> None:
    """[3] Termination table: the same observation under all four outcomes."""
    print("[3] Termination table (quit penalty only on PATIENT_QUIT, bonus only on SESSION_COMPLETED)")
    for label, obs in (("completed set (E1 observation)", BASE), ("set cut short (E3 observation)", E3_OBS)):
        print(f"  {label}")
        for outcome in RewardOutcome:
            try:
                r = reward_for_step(obs, outcome, plain)
            except InvalidObservationError:
                print(f"    {outcome.name:<18} invalid for this observation (InvalidObservationError)")
                continue
            print(f"    {outcome.name:<18} bonus {r.session_completion_bonus:g}  quit penalty {r.quit_penalty:g}  "
                  f"total {_fmt(r.total)}")
    print()


def section_examples(plain: RewardConfig, shaped: RewardConfig) -> None:
    """[4] Worked examples E1-E8."""
    print("[4] Worked examples")
    print("  #   case                         acc     q     time   comp  bonus  chal   quit   total   missing")
    for name, text, obs, outcome, config in _worked_examples(plain, shaped):
        r = reward_for_step(obs, outcome, config)
        missing = ",".join(r.missing) if r.missing else "-"
        print(f"  {name}  {text:<27} {r.accuracy:5.3f} {r.movement_quality:5.3f} {r.time:6.3f} {r.completion:5.2f} "
              f"{r.session_completion_bonus:5.2f} {r.challenge:6.4f} {r.quit_penalty:5.2f} {r.total:8.4f}  {missing}")
    print()


def section_diagnostic(seed: int, plain: RewardConfig, shaped: RewardConfig) -> None:
    """[5] Mean reward of a first set per profile and demo state (descriptive only)."""
    levels = simulation_example_config()
    print(f"[5] Diagnostic: mean total of {SAMPLES_PER_CELL} first sets per profile and demo state "
          "(descriptive, simulated; an early termination is scored as PATIENT_QUIT, else CONTINUE)")
    print("    One fresh patient per (profile, state, sample); the generator depends on (seed, profile, sample),")
    print("    so the same sample index sees the same random numbers at the three states.")
    print("  profile              " + "".join(f"{label:>22}" for label, _ in DEMO_STATES))
    print("                       " + "".join(f"{'default / challenge':>22}" for _ in DEMO_STATES))
    for profile_index, profile in enumerate(all_profiles()):
        cells = []
        best = {"default": ("", -1e9), "challenge": ("", -1e9)}
        for label, state_levels in DEMO_STATES:
            settings = levels.settings_for(DifficultyState(*state_levels))
            totals_plain, totals_shaped = [], []
            for sample in range(SAMPLES_PER_CELL):
                rng = np.random.default_rng([seed, profile_index, sample])
                patient = SyntheticPatient(profile, rng)
                patient.start_session()
                observation = patient.perform_set(settings).observation
                outcome = RewardOutcome.PATIENT_QUIT if observation.early_termination else RewardOutcome.CONTINUE
                totals_plain.append(reward_for_step(observation, outcome, plain).total)
                totals_shaped.append(reward_for_step(observation, outcome, shaped).total)
            mean_plain, mean_shaped = float(np.mean(totals_plain)), float(np.mean(totals_shaped))
            cells.append(f"{mean_plain:9.3f} / {mean_shaped:9.3f}")
            if mean_plain > best["default"][1]:
                best["default"] = (label, mean_plain)
            if mean_shaped > best["challenge"][1]:
                best["challenge"] = (label, mean_shaped)
        print(f"  {profile.name:<20} " + "".join(f"{cell:>22}" for cell in cells)
              + f"   highest: default {best['default'][0]}, challenge {best['challenge'][0]}")
    print("  Reading: this is a description of the reward on the simulator, not a result about any agent or")
    print("  patient. If the easiest setting scores highest, the reward favours easy settings (Spec 4.8 III risk).")
    print()


def main(argv: Sequence[str] | None = None) -> int:
    """Run the script. Returns 0."""
    use_utf8_output()
    parser = argparse.ArgumentParser(description="Reward curves (SIMULATION-ONLY).")
    parser.add_argument("--seed", type=int, default=2026, help="seed of the diagnostic (default 2026)")
    parser.add_argument("--svg-dir", type=Path, default=None, help="write SVG charts to this directory (optional)")
    args = parser.parse_args(argv)

    plain = simulation_example_reward_config()
    shaped = replace(plain, challenge=simulation_example_challenge_config())

    print(BANNER)
    print("Reward weights and thresholds are placeholders; the diagnostic is descriptive. Seed:", args.seed)
    print()
    section_configuration(plain, shaped)
    section_curves(plain, shaped)
    section_termination(plain)
    section_examples(plain, shaped)
    section_diagnostic(args.seed, plain, shaped)
    if args.svg_dir is not None:
        for path in write_svgs(args.svg_dir, plain, shaped):
            print(f"wrote {path.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
