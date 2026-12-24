"""Per-term reward analysis over every Model A cell (RES-003). SIMULATION-ONLY.

Descriptive evidence for `docs/REWARD_RESEARCH.md`. Nothing here trains an agent, changes the
reward or is a clinical result. Every number is a property of the synthetic simulator and of
the [SIM] placeholder reward configuration.

What it prints (stdout only; it writes no file):

[1] For each profile: the mean first-set reward of every one of the 60 Model A cells, the cell
    with the highest mean (with the paired difference to the easiest cell and its standard
    error), and the Spearman rank correlation between the difficulty index D (D-042) and the
    mean total, for the default reward and with the experimental challenge term ON.
[2] For each profile: per-term means (accuracy, quality, time, completion, quit penalty) and
    the quit rate at the easiest, the start and the hardest cell, plus the Spearman correlation
    of each term with D over the 60 cells.
[3] Candidate C1 (difficulty-weighted success, M = 1 + kappa * D): the D of the one-step-greedy
    cell for several kappa values. This is a one-step property of the reward on first sets,
    not the behaviour of a learning agent.
[4] Break-even quit hazard: the per-set quit probability h at which a harder option that pays
    more per completed set has the same expected discounted value as an easy option without
    quits (closed-form recursion, no simulation).

Sampling: one fresh patient per (profile, cell, sample); the generator is seeded with
(seed, profile index, sample), the same scheme as `experiments/reward_curves.py`, so every
cell of a profile sees the same random numbers (common random numbers) and differences between
cells are paired. An early termination is scored as PATIENT_QUIT, otherwise CONTINUE.
Only first sets are simulated (fatigue starts at 0): within-session fatigue is not covered.

Run: .venv\\Scripts\\python.exe -m experiments.reward_term_analysis --seed 2026 --samples 200
"""

import argparse
import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config
from backend.reward import (
    RewardConfig,
    RewardOutcome,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import all_profiles
from experiments.analysis import difficulty_index
from experiments.console import use_utf8_output

BANNER = "SIMULATION-ONLY. Not clinically validated. Not a medical device."
DEFAULT_SEED = 2026
DEFAULT_SAMPLES = 200  # [SIM] first sets per (profile, cell)
EASIEST = (0, 2, 0)  # 30 deg, 15 deg, 3 repetitions
START = (2, 1, 1)  # 90 deg, 10 deg, 5 repetitions (the experiments' initial state)
HARDEST = (4, 0, 3)  # 150 deg, 5 deg, 10 repetitions
KAPPAS = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)  # [SIM] C1 values shown, none is a recommendation
TERMS = ("accuracy", "movement_quality", "time", "completion", "quit_penalty")


@dataclass(frozen=True)
class CellStats:
    """Mean first-set reward terms of one (profile, cell)."""

    levels: tuple[int, int, int]
    difficulty: float  # D in [0, 1]
    quit_rate: float
    accuracy: float  # mean weighted term
    movement_quality: float
    time: float
    completion: float
    quit_penalty: float  # mean magnitude, subtracted in the total
    performance: float  # mean r_perf = accuracy + quality + time + completion terms
    total_default: float
    total_challenge: float
    totals_default: tuple[float, ...]  # per sample, for paired differences

    def term(self, name: str) -> float:
        """Mean of one term by name (one of TERMS)."""
        return float(getattr(self, name))


def all_cells(config: DifficultyConfig) -> list[tuple[int, int, int]]:
    """Every Model A cell as a level tuple, in lexicographic order."""
    n_angle, n_zone, n_reps = config.level_counts
    return list(itertools.product(range(n_angle), range(n_zone), range(n_reps)))


def cell_statistics(
    profile_index: int,
    levels: tuple[int, int, int],
    *,
    seed: int,
    samples: int,
    difficulty: DifficultyConfig,
    plain: RewardConfig,
    shaped: RewardConfig,
) -> CellStats:
    """Simulate `samples` first sets of one profile at one cell and average the reward terms."""
    profile = all_profiles()[profile_index]
    state = DifficultyState(*levels)
    settings = difficulty.settings_for(state)
    rows: list[tuple[float, ...]] = []
    for sample in range(samples):
        rng = np.random.default_rng([seed, profile_index, sample])
        patient = SyntheticPatient(profile, rng)
        patient.start_session()
        observation = patient.perform_set(settings).observation
        outcome = RewardOutcome.PATIENT_QUIT if observation.early_termination else RewardOutcome.CONTINUE
        base = reward_for_step(observation, outcome, plain)
        with_challenge = reward_for_step(observation, outcome, shaped)
        rows.append(
            (
                1.0 if observation.early_termination else 0.0,
                base.accuracy,
                base.movement_quality,
                base.time,
                base.completion,
                base.quit_penalty,
                base.total,
                with_challenge.total,
            )
        )
    means = np.mean(np.array(rows), axis=0)
    accuracy, quality, time_term, completion = (float(v) for v in means[1:5])
    return CellStats(
        levels=levels,
        difficulty=difficulty_index(state, difficulty),
        quit_rate=float(means[0]),
        accuracy=accuracy,
        movement_quality=quality,
        time=time_term,
        completion=completion,
        quit_penalty=float(means[5]),
        performance=math.fsum((accuracy, quality, time_term, completion)),
        total_default=float(means[6]),
        total_challenge=float(means[7]),
        totals_default=tuple(row[6] for row in rows),
    )


def _ranks(values: Sequence[float]) -> list[float]:
    """Ranks starting at 1, ties get the average rank."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return ranks


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Spearman rank correlation (Pearson correlation of average ranks). NaN if a side is constant."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("spearman needs two sequences of equal length >= 2")
    rx, ry = np.array(_ranks(xs)), np.array(_ranks(ys))
    dx, dy = rx - rx.mean(), ry - ry.mean()
    denominator = math.sqrt(float(np.sum(dx * dx)) * float(np.sum(dy * dy)))
    if denominator == 0.0:
        return math.nan
    return float(np.sum(dx * dy)) / denominator


def c1_one_step_value(cell: CellStats, kappa: float, quit_penalty: float) -> float:
    """Expected one-step C1 reward of a first set: (1 + kappa D) E[r_perf] - P h (CONTINUE/quit only)."""
    return (1.0 + kappa * cell.difficulty) * cell.performance - quit_penalty * cell.quit_rate


def discounted_value(per_set_reward: float, quit_reward: float, hazard: float, gamma: float, steps: int) -> float:
    """Value of `steps` decisions with a constant per-set quit hazard.

    V_0 = 0;  V_k = (1 - h) (x + gamma V_{k-1}) + h y, where x is the reward of a set that is
    completed and y the reward of a quit step (terminal, no bootstrap).
    """
    if not 0.0 <= hazard <= 1.0:
        raise ValueError("hazard must be in [0, 1]")
    value = 0.0
    for _ in range(steps):
        value = (1.0 - hazard) * (per_set_reward + gamma * value) + hazard * quit_reward
    return value


def break_even_hazard(
    easy_reward: float, hard_reward: float, quit_reward: float, gamma: float, steps: int
) -> float:
    """Hazard h* with V(hard, h*) = V(easy, 0). 0 if the hard option never pays more.

    V(hard, h) decreases in h whenever hard_reward > quit_reward, so bisection applies.
    Returns 1.0 if even h = 1 keeps the hard option at least as good.
    """
    target = discounted_value(easy_reward, quit_reward, 0.0, gamma, steps)
    if discounted_value(hard_reward, quit_reward, 0.0, gamma, steps) <= target:
        return 0.0
    if discounted_value(hard_reward, quit_reward, 1.0, gamma, steps) >= target:
        return 1.0
    low, high = 0.0, 1.0
    for _ in range(100):
        middle = (low + high) / 2.0
        if discounted_value(hard_reward, quit_reward, middle, gamma, steps) > target:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


def analyse_profile(
    profile_index: int, *, seed: int, samples: int, difficulty: DifficultyConfig,
    plain: RewardConfig, shaped: RewardConfig,
) -> list[CellStats]:
    """Statistics of every cell for one profile."""
    return [
        cell_statistics(profile_index, levels, seed=seed, samples=samples, difficulty=difficulty,
                        plain=plain, shaped=shaped)
        for levels in all_cells(difficulty)
    ]


def _by_levels(cells: Sequence[CellStats], levels: tuple[int, int, int]) -> CellStats:
    return next(cell for cell in cells if cell.levels == levels)


def _paired_difference(a: CellStats, b: CellStats) -> tuple[float, float]:
    """Mean and standard error of the per-sample difference a - b (common random numbers)."""
    diff = np.array(a.totals_default) - np.array(b.totals_default)
    se = float(np.std(diff, ddof=1) / math.sqrt(len(diff))) if len(diff) > 1 else math.nan
    return float(np.mean(diff)), se


def print_report(seed: int, samples: int) -> None:
    """Run the analysis and print sections [1]-[4]."""
    difficulty = simulation_example_config()
    plain = simulation_example_reward_config()
    shaped = replace(plain, challenge=simulation_example_challenge_config())
    profiles = all_profiles()
    results = [
        analyse_profile(i, seed=seed, samples=samples, difficulty=difficulty, plain=plain, shaped=shaped)
        for i in range(len(profiles))
    ]

    print(BANNER)
    print(f"Per-term reward analysis over all {len(results[0])} Model A cells; seed {seed}, {samples} first sets per cell.")
    print("Descriptive: a property of the simulator and the [SIM] reward placeholders, not of any agent or patient.")
    print()
    print("[1] Best cell per profile (mean first-set total) and Spearman rho(D, mean total) over the cells")
    print("  profile               best default (D, total)   best - easiest (SE)   rho_default  best challenge (D, total)  rho_challenge")
    for profile, cells in zip(profiles, results):
        best = max(cells, key=lambda c: c.total_default)
        best_ch = max(cells, key=lambda c: c.total_challenge)
        diff, se = _paired_difference(best, _by_levels(cells, EASIEST))
        rho = spearman([c.difficulty for c in cells], [c.total_default for c in cells])
        rho_ch = spearman([c.difficulty for c in cells], [c.total_challenge for c in cells])
        print(f"  {profile.name:<20}  {str(best.levels):<10} {best.difficulty:5.3f} {best.total_default:6.3f}"
              f"   {diff:+7.4f} ({se:6.4f})   {rho:+7.3f}     {str(best_ch.levels):<10} {best_ch.difficulty:5.3f}"
              f" {best_ch.total_challenge:6.3f}   {rho_ch:+7.3f}")
    print()

    print("[2] Per-term means (weighted terms, default reward) at easiest / start / hardest, and rho(D, term) over 60 cells")
    for profile, cells in zip(profiles, results):
        print(f"  {profile.name}")
        print("    cell        D      quit   acc    qual   time   comp   quitP  total")
        for label, levels in (("easiest", EASIEST), ("start", START), ("hardest", HARDEST)):
            c = _by_levels(cells, levels)
            print(f"    {label:<9} {c.difficulty:5.3f}  {c.quit_rate:5.3f}  {c.accuracy:5.3f}  {c.movement_quality:5.3f}"
                  f"  {c.time:5.3f}  {c.completion:5.3f}  {c.quit_penalty:5.3f}  {c.total_default:6.3f}")
        d_values = [c.difficulty for c in cells]
        rhos = "  ".join(f"{name} {spearman(d_values, [c.term(name) for c in cells]):+.3f}" for name in TERMS)
        print(f"    rho(D, term): {rhos}")
    print()

    print("[3] Candidate C1, one-step-greedy cell: D of argmax over cells of (1 + kappa D) E[r_perf] - P h")
    print("    (first sets only, no bonus; kappa values are [SIM] illustrations, not recommendations)")
    print("  profile             " + "".join(f"  k={k:<5}" for k in KAPPAS))
    for profile, cells in zip(profiles, results):
        picks = [max(cells, key=lambda c: c1_one_step_value(c, k, plain.quit_penalty)).difficulty for k in KAPPAS]
        print(f"  {profile.name:<20}" + "".join(f"  {d:7.3f}" for d in picks))
    print()

    print("[4] Break-even quit hazard h*: V(hard option, h*) = V(easy option, h = 0); quit step reward y = -P = -5")
    print("    x_easy = 4 (default cap per CONTINUE step). Under the default reward x_hard <= 4, so h* = 0.")
    print("    x_hard > 4 is only possible with a difficulty-aware reward (e.g. C1); gamma 0.9 [REQ, EQ17]")
    print("    gamma  steps  " + "".join(f"  x_hard={x:<4}" for x in (4.0, 4.4, 5.0, 6.0, 8.0)))
    for gamma in (0.9, 0.99):
        for steps in (1, 4):
            values = [break_even_hazard(4.0, x, -plain.quit_penalty, gamma, steps) for x in (4.0, 4.4, 5.0, 6.0, 8.0)]
            print(f"    {gamma:<5}  {steps:<5}" + "".join(f"  {h:11.4f}" for h in values))
    print()


def main(argv: Sequence[str] | None = None) -> int:
    """Command-line entry point. Returns 0."""
    use_utf8_output()
    parser = argparse.ArgumentParser(description="Per-term reward analysis (SIMULATION-ONLY).")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="master seed (default 2026)")
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES, help="first sets per cell (default 200)")
    args = parser.parse_args(argv)
    if args.samples < 2:
        parser.error("--samples must be >= 2")
    print_report(args.seed, args.samples)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
