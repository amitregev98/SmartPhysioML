"""Metrics, statistics, verdict rules and CSV helpers of the DEV-008 experiments.

SYNTHETIC, SIMULATION-ONLY, NON-CLINICAL. High reward is not evidence of rehabilitation
benefit; the reward-independent measures (completion, accuracy, quality, difficulty index)
are reported next to every reward number.

The definitions below are the PRE-REGISTERED ones of `workflow/tasks/DEV-008/PLAN.md`
(sections 4.6 and 4.8), fixed before any run. `docs/EXPERIMENTS.md` documents them and the
CSV schema. Nothing here depends on matplotlib or pandas (NumPy and the standard library only).

Overview:

- `difficulty_index`: equal-weight difficulty in [0, 1] (descriptive, no clinical meaning).
- `session_metrics` -> `SessionMetrics` (one session) -> `aggregate` -> `RunMetrics` (one evaluation).
- `bootstrap_ci`, `summarize`, `paired_verdict`, `h3_verdict`, `overall_verdict`: statistics.
- `hypothesis_rows`: the H1, H2, H2b, H3 tables from per-replicate values.
- column constants and `write_csv`: the output schema.
"""

import csv
import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DIMENSIONS, HARDER_DIRECTION, DifficultyConfig, DifficultyState
from backend.reward import RewardConfig, RewardOutcome, reward_for_step
from backend.training.evaluation import FAMILY_BOOTSTRAP, seed_sequence
from backend.training.runner import EpisodeLog, TrainingConfig

SYNTHETIC_LABEL = "SYNTHETIC_NON_CLINICAL"
REWARD_NAMES: tuple[str, ...] = ("default", "challenge")
DISCOUNT = 0.9  # gamma of the agents; used for the discounted return metric (RQ-12)
BOOTSTRAP_LEVEL = 0.95

# ----------------------------------------------------------------------------------------
# Difficulty index and session metrics
# ----------------------------------------------------------------------------------------


def difficulty_index(state: DifficultyState, config: DifficultyConfig) -> float:
    """Equal-weight difficulty of a state in [0, 1] (descriptive; no clinical meaning).

    Per dimension h = level/(n-1) if a higher level is harder, (n-1-level)/(n-1) if a higher
    level is easier (0 if the dimension has one level). D = (h_angle + h_zone + h_reps) / 3.
    """
    total = 0.0
    for dimension in DIMENSIONS:
        count = config.level_count(dimension)
        level = state.level(dimension)
        if count == 1:
            part = 0.0
        elif HARDER_DIRECTION[dimension] == +1:
            part = level / (count - 1)
        else:
            part = (count - 1 - level) / (count - 1)
        total += part
    return total / len(DIMENSIONS)


@dataclass(frozen=True)
class SessionMetrics:
    """Metrics of one session. "Adapted sets" are sets 2..J, the sets whose difficulty a policy chose.

    Set 1 is played at the initial state for every method and is not stored by the runner.
    The sums are over the adapted sets.
    """

    sets_played: int  # J
    completed: bool
    quit: bool
    first_set_quit: bool
    safety_stop: bool
    adapted_sets: int
    hits: int
    reps: int  # repetitions performed
    required: int  # repetitions required
    quality_sum: float  # sum of quality * repetitions performed
    difficulty_sum: float
    angle_level_sum: int
    zone_level_sum: int
    reps_level_sum: int
    angle_deg_sum: float
    tolerance_deg_sum: float
    required_reps_sum: int
    final_state: tuple[int, int, int]
    final_difficulty_index: float
    final_angle_deg: float
    final_tolerance_deg: float
    final_reps: int
    adjustments: int  # executed actions that are not KEEP
    harder: int
    easier: int
    net_direction: int
    overrides: int
    returns: Mapping[str, tuple[float, float]]  # reward name -> (return, discounted return)


def session_metrics(
    log: EpisodeLog,
    config: TrainingConfig,
    reward_configs: Mapping[str, RewardConfig],
    gamma: float = DISCOUNT,
) -> SessionMetrics:
    """Metrics of one `EpisodeLog` (definitions: PLAN section 4.6).

    A first-set quit has no decision, so its return is 0 and it has no adapted sets (the
    runner applies no reward without a decision; the same for every method).
    """
    difficulty = config.difficulty
    steps = log.steps
    last_outcome = steps[-1].reward_outcome if steps else None

    hits = reps = required = required_reps_sum = 0
    quality_parts: list[float] = []
    d_parts: list[float] = []
    levels = [0, 0, 0]
    angle_deg: list[float] = []
    tolerance_deg: list[float] = []
    for step in steps:
        observation = step.observation
        done = observation.completed_repetitions
        reps += done
        required += observation.required_repetitions
        if done > 0:
            accuracy = observation.target_accuracy
            quality = observation.movement_quality
            if accuracy is None or quality is None:
                # Unreachable for simulator logs: repetitions performed imply both are defined.
                raise TypeError("a set with completed repetitions must have target_accuracy and movement_quality")
            # accuracy = hits / done exactly, so round() recovers the integer number of hits.
            hits += round(accuracy * done)
            quality_parts.append(quality * done)
        settings = difficulty.settings_for(step.next_state)
        d_parts.append(difficulty_index(step.next_state, difficulty))
        for position, level in enumerate(step.next_state.as_tuple()):
            levels[position] += level
        angle_deg.append(settings.target_angle_deg)
        tolerance_deg.append(settings.target_zone_tolerance_deg)
        required_reps_sum += settings.required_repetitions

    final_state = steps[-1].next_state if steps else config.initial_state
    final_settings = difficulty.settings_for(final_state)
    directions = [difficulty_direction(step.executed_action) for step in steps]
    returns = {}
    for name, reward_config in reward_configs.items():
        rewards = [reward_for_step(s.observation, s.reward_outcome, reward_config).total for s in steps]
        discounted = [gamma**t * r for t, r in enumerate(rewards)]  # gamma^(t-1) with t = 1, 2, ...
        returns[name] = (math.fsum(rewards), math.fsum(discounted))

    return SessionMetrics(
        sets_played=1 + len(steps),
        completed=last_outcome is RewardOutcome.SESSION_COMPLETED,
        quit=log.first_set_quit or last_outcome is RewardOutcome.PATIENT_QUIT,
        first_set_quit=log.first_set_quit,
        safety_stop=last_outcome is RewardOutcome.SAFETY_STOP,
        adapted_sets=len(steps),
        hits=hits,
        reps=reps,
        required=required,
        quality_sum=math.fsum(quality_parts),
        difficulty_sum=math.fsum(d_parts),
        angle_level_sum=levels[0],
        zone_level_sum=levels[1],
        reps_level_sum=levels[2],
        angle_deg_sum=math.fsum(angle_deg),
        tolerance_deg_sum=math.fsum(tolerance_deg),
        required_reps_sum=required_reps_sum,
        final_state=final_state.as_tuple(),
        final_difficulty_index=difficulty_index(final_state, difficulty),
        final_angle_deg=final_settings.target_angle_deg,
        final_tolerance_deg=final_settings.target_zone_tolerance_deg,
        final_reps=final_settings.required_repetitions,
        adjustments=sum(step.executed_action is not Action.KEEP for step in steps),
        harder=sum(d > 0 for d in directions),
        easier=sum(d < 0 for d in directions),
        net_direction=sum(directions),
        overrides=sum(step.overridden for step in steps),
        returns=returns,
    )


@dataclass(frozen=True)
class RunMetrics:
    """Aggregate of the sessions of one evaluation (or one training block). None = undefined.

    Rates are over sessions. `accuracy`, `quality` and `rep_completion` are POOLED over
    repetitions (repetition-weighted). `mean_*` difficulty values are over all adapted sets of
    all sessions; `final_*_mean` values are over sessions.
    """

    completion_rate: float
    quit_rate: float
    first_set_quit_rate: float
    mean_sets_played: float
    accuracy: float | None
    quality: float | None
    rep_completion: float | None
    mean_difficulty_index: float | None
    mean_angle_level: float | None
    mean_zone_level: float | None
    mean_reps_level: float | None
    mean_angle_deg: float | None
    mean_tolerance_deg: float | None
    mean_required_reps: float | None
    final_difficulty_index_mean: float
    final_angle_deg_mean: float
    final_tolerance_deg_mean: float
    final_reps_mean: float
    modal_final_state: str
    adjustments_per_session: float
    harder_per_session: float
    easier_per_session: float
    net_direction_per_session: float
    overrides_total: int
    return_default_mean: float
    return_challenge_mean: float
    disc_return_default_mean: float
    disc_return_challenge_mean: float


RUN_METRIC_COLUMNS: tuple[str, ...] = tuple(f.name for f in fields(RunMetrics))


def _ratio(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator > 0 else None


def aggregate(sessions: Sequence[SessionMetrics]) -> RunMetrics:
    """Run metrics of a non-empty sequence of sessions (definitions: PLAN section 4.6)."""
    if not sessions:
        raise ValueError("aggregate needs at least one session")
    count = len(sessions)

    def mean_of(values: Sequence[float]) -> float:
        return math.fsum(values) / count

    adapted = sum(s.adapted_sets for s in sessions)
    reps = sum(s.reps for s in sessions)
    # Modal final state: most frequent, ties broken by the lexicographically smallest tuple.
    final_counts = Counter(s.final_state for s in sessions)
    top = max(final_counts.values())
    modal = min(state for state, n in final_counts.items() if n == top)
    return RunMetrics(
        completion_rate=mean_of([s.completed for s in sessions]),
        quit_rate=mean_of([s.quit for s in sessions]),
        first_set_quit_rate=mean_of([s.first_set_quit for s in sessions]),
        mean_sets_played=mean_of([s.sets_played for s in sessions]),
        accuracy=_ratio(sum(s.hits for s in sessions), reps),
        quality=_ratio(math.fsum(s.quality_sum for s in sessions), reps),
        rep_completion=_ratio(reps, sum(s.required for s in sessions)),
        mean_difficulty_index=_ratio(math.fsum(s.difficulty_sum for s in sessions), adapted),
        mean_angle_level=_ratio(sum(s.angle_level_sum for s in sessions), adapted),
        mean_zone_level=_ratio(sum(s.zone_level_sum for s in sessions), adapted),
        mean_reps_level=_ratio(sum(s.reps_level_sum for s in sessions), adapted),
        mean_angle_deg=_ratio(math.fsum(s.angle_deg_sum for s in sessions), adapted),
        mean_tolerance_deg=_ratio(math.fsum(s.tolerance_deg_sum for s in sessions), adapted),
        mean_required_reps=_ratio(sum(s.required_reps_sum for s in sessions), adapted),
        final_difficulty_index_mean=mean_of([s.final_difficulty_index for s in sessions]),
        final_angle_deg_mean=mean_of([s.final_angle_deg for s in sessions]),
        final_tolerance_deg_mean=mean_of([s.final_tolerance_deg for s in sessions]),
        final_reps_mean=mean_of([s.final_reps for s in sessions]),
        modal_final_state=".".join(str(level) for level in modal),
        adjustments_per_session=mean_of([s.adjustments for s in sessions]),
        harder_per_session=mean_of([s.harder for s in sessions]),
        easier_per_session=mean_of([s.easier for s in sessions]),
        net_direction_per_session=mean_of([s.net_direction for s in sessions]),
        overrides_total=sum(s.overrides for s in sessions),
        return_default_mean=mean_of([s.returns["default"][0] for s in sessions]),
        return_challenge_mean=mean_of([s.returns["challenge"][0] for s in sessions]),
        disc_return_default_mean=mean_of([s.returns["default"][1] for s in sessions]),
        disc_return_challenge_mean=mean_of([s.returns["challenge"][1] for s in sessions]),
    )


def episodes_to_level(curve: Mapping[int, float], level: float) -> int | None:
    """First checkpoint (in increasing order) whose value is >= `level`; None if never (censored)."""
    for checkpoint in sorted(curve):
        if curve[checkpoint] >= level:
            return checkpoint
    return None


# ----------------------------------------------------------------------------------------
# Statistics: bootstrap, paired differences, verdict rules
# ----------------------------------------------------------------------------------------


def clean_values(values: Sequence[float | None] | NDArray[np.float64]) -> np.ndarray:
    """The defined values as a float array (None and NaN are dropped)."""
    return np.array([v for v in values if v is not None and not math.isnan(v)], dtype=np.float64)


def bootstrap_ci(
    values: Sequence[float | None] | NDArray[np.float64], rng: np.random.Generator, resamples: int, level: float = BOOTSTRAP_LEVEL
) -> tuple[float, float]:
    """Percentile bootstrap CI of the mean of the defined values.

    `idx = rng.integers(0, n, size=(B, n)); means = v[idx].mean(axis=1)`; the CI is the
    (1-level)/2 and (1+level)/2 quantiles of `means`. n = 1 gives (v, v); constant values give a
    degenerate CI; no defined value gives (nan, nan). Percentile CIs with few replicates are
    approximate.
    """
    v = clean_values(values)
    if len(v) == 0:
        return (math.nan, math.nan)
    if len(v) == 1:
        return (float(v[0]), float(v[0]))
    idx = rng.integers(0, len(v), size=(resamples, len(v)))
    means = v[idx].mean(axis=1)
    low, high = np.quantile(means, [(1.0 - level) / 2.0, (1.0 + level) / 2.0])
    return (float(low), float(high))


@dataclass(frozen=True)
class Summary:
    """n defined values, their mean, sample standard deviation (ddof = 1) and bootstrap CI."""

    n: int
    mean: float
    std: float
    ci_low: float
    ci_high: float


def summarize(values: Sequence[float | None], rng: np.random.Generator, resamples: int) -> Summary:
    """n, mean, std (nan if n < 2) and bootstrap CI of the defined values."""
    v = clean_values(values)
    if len(v) == 0:
        return Summary(0, math.nan, math.nan, math.nan, math.nan)
    low, high = bootstrap_ci(v, rng, resamples)
    std = float(v.std(ddof=1)) if len(v) >= 2 else math.nan
    return Summary(len(v), float(v.mean()), std, low, high)


def paired_differences(a: Sequence[float | None], b: Sequence[float | None]) -> list[float]:
    """Per-replicate differences a - b, only for replicates where both values are defined."""
    if len(a) != len(b):
        raise ValueError("paired sequences must have the same length (one value per replicate)")
    return [
        x - y
        for x, y in zip(a, b)
        if x is not None and y is not None and not math.isnan(x) and not math.isnan(y)
    ]


def paired_verdict(ci_low: float, ci_high: float) -> str:
    """`positive` if ci_low > 0, `negative` if ci_high < 0, otherwise `inconclusive`."""
    if math.isnan(ci_low) or math.isnan(ci_high):
        return "inconclusive"
    if ci_low > 0:
        return "positive"
    if ci_high < 0:
        return "negative"
    return "inconclusive"


def h3_verdict(delta_c_ci: tuple[float, float], delta_d_ci: tuple[float, float]) -> str:
    """H3 cell verdict from the CIs of the completion and difficulty differences (RL minus rule).

    "Significantly better" = CI entirely > 0, "significantly worse" = CI entirely < 0 (an
    analysis convention, not a clinical judgement). `better` if at least one is better and none
    worse; `worse` if at least one is worse and none better; `trade-off` if one is better and the
    other worse; otherwise `inconclusive`.
    """
    verdicts = (paired_verdict(*delta_c_ci), paired_verdict(*delta_d_ci))
    better = "positive" in verdicts
    worse = "negative" in verdicts
    if better and worse:
        return "trade-off"
    if better:
        return "better"
    if worse:
        return "worse"
    return "inconclusive"


def overall_verdict(cell_verdicts: Sequence[str], favourable: str, unfavourable: str) -> str:
    """Majority rule over the profile cells: `favourable`, `unfavourable` or `inconclusive`.

    Favourable if a majority of the cells (more than half; 4 of 6 profiles) is `favourable`
    and none is `unfavourable`; unfavourable if a majority is `unfavourable` and none
    `favourable`; otherwise `inconclusive`.
    """
    total = len(cell_verdicts)
    if total == 0:
        return "inconclusive"
    majority = total // 2 + 1
    good = sum(v == favourable for v in cell_verdicts)
    bad = sum(v == unfavourable for v in cell_verdicts)
    if good >= majority and bad == 0:
        return "favourable"
    if bad >= majority and good == 0:
        return "unfavourable"
    return "inconclusive"


# ----------------------------------------------------------------------------------------
# Output schema (documented in docs/EXPERIMENTS.md)
# ----------------------------------------------------------------------------------------

METHOD_ORDER: tuple[str, ...] = (
    "fixed_start",
    "fixed_easiest",
    "fixed_hardest",
    "rule_based",
    "q_learning",
    "dyna_q_n0",
    "dyna_q_n5",
    "dyna_q_n20",
    "dyna_q_n100",
    "dyna_q_all_n100",
)
BASELINE_METHODS: tuple[str, ...] = ("fixed_start", "fixed_easiest", "fixed_hardest", "rule_based")

EVAL_RUNS_COLUMNS: tuple[str, ...] = (
    "label", "method", "method_kind", "planning_steps", "model_kind", "profile", "reward_condition",
    "replicate", "training_seed", "episodes_trained", "eval_session_index", "sessions",
    *RUN_METRIC_COLUMNS,
    "auc_disc_return", "stability_policy_change", "episodes_to_level", "level_censored", "greedy_path",
    "real_steps", "real_sets_played", "planning_updates", "pairs_updated", "final_epsilon",
)  # fmt: skip
CHECKPOINT_COLUMNS: tuple[str, ...] = (
    "label", "method", "profile", "reward_condition", "replicate", "checkpoint_episode",
    "patient_session_index", "sessions", "completion_rate", "quit_rate", "accuracy", "quality",
    "mean_difficulty_index", "return_default_mean", "return_challenge_mean",
    "disc_return_default_mean", "disc_return_challenge_mean", "policy_change_fraction", "greedy_path",
    "greedy_path_changed", "real_steps_cum", "planning_updates_cum", "epsilon",
)  # fmt: skip
TRAINING_BLOCK_COLUMNS: tuple[str, ...] = (
    "label", "method", "profile", "reward_condition", "replicate", "block", "block_start", "block_end",
    "mean_training_reward", "completion_rate", "quit_rate", "first_set_quit_rate",
    "mean_difficulty_index", "adjustments_per_session", "overrides", "epsilon_end", "real_steps",
    "planning_updates",
)  # fmt: skip
SUMMARY_COLUMNS: tuple[str, ...] = (
    "label", "method", "profile", "reward_condition", "metric", "n", "mean", "std", "ci_low", "ci_high",
)  # fmt: skip
HYPOTHESES_COLUMNS: tuple[str, ...] = (
    "label", "hypothesis", "reward_condition", "profile", "method", "comparator", "metric", "n",
    "mean_diff", "ci_low", "ci_high", "verdict",
)  # fmt: skip
TIMING_COLUMNS: tuple[str, ...] = (
    "label", "method", "profile", "reward_condition", "replicate", "train_seconds", "checkpoint_seconds",
    "eval_seconds",
)  # fmt: skip

# Numeric columns of eval_runs.csv that get a row in summary.csv (the order defines metric_idx).
SUMMARY_METRICS: tuple[str, ...] = (
    *(name for name in RUN_METRIC_COLUMNS if name != "modal_final_state"),
    "auc_disc_return", "stability_policy_change", "episodes_to_level", "level_censored",
    "real_steps", "real_sets_played", "planning_updates", "pairs_updated", "final_epsilon",
)  # fmt: skip


def format_cell(value: object) -> str:
    """CSV text of a value: floats as repr(float(x)), None and NaN as an empty cell."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        return "" if math.isnan(value) else repr(float(value))
    return str(value)


def write_csv(path: Path, columns: Sequence[str], rows: Sequence[Mapping[str, object]]) -> None:
    """Write a CSV (UTF-8, \\n line endings). Every row gets `label` = SYNTHETIC_NON_CLINICAL."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            full = {"label": SYNTHETIC_LABEL, **row}
            unknown = set(full) - set(columns)
            if unknown:
                raise KeyError(f"columns not in the schema: {sorted(unknown)}")
            writer.writerow([format_cell(full.get(name)) for name in columns])


# ----------------------------------------------------------------------------------------
# Hypothesis tables (pre-registered rules, PLAN section 4.8)
# ----------------------------------------------------------------------------------------

# values[(method, profile, reward_condition, metric)] = one value per replicate (None = undefined)
ReplicateValues = Mapping[tuple[str, str, str, str], Sequence[float | None]]

H1_METHODS = ("dyna_q_n5", "dyna_q_n20", "dyna_q_n100")
OVERALL_WORDS = {
    "H1": {"favourable": "supported", "unfavourable": "contradicted", "inconclusive": "inconclusive"},
    "H2": {"favourable": "supported", "unfavourable": "contradicted", "inconclusive": "inconclusive"},
    "H3": {"favourable": "RL_better", "unfavourable": "RL_worse", "inconclusive": "mixed_or_inconclusive"},
}
EASIER_HARDER_WORDS = {"negative": "easier", "positive": "harder", "inconclusive": "inconclusive"}


def bootstrap_generator(
    master_seed: int,
    method: str,
    comparator: str | None,
    profile_index: int,
    reward_index: int,
    metric: str,
) -> np.random.Generator:
    """Bootstrap generator of one cell: indices into fixed ordered lists, so order never matters.

    key = (method_idx, comparator_idx + 1 or 0, profile_idx, reward_idx, metric_idx) in family 3.
    """
    comparator_key = 0 if comparator is None else METHOD_ORDER.index(comparator) + 1
    keys = (METHOD_ORDER.index(method), comparator_key, profile_index, reward_index, SUMMARY_METRICS.index(metric))
    return np.random.default_rng(seed_sequence(master_seed, FAMILY_BOOTSTRAP, *keys))


def summary_rows(
    values: ReplicateValues,
    methods: Sequence[str],
    profiles: Sequence[str],
    all_profiles: Sequence[str],
    master_seed: int,
    resamples: int,
) -> list[dict[str, object]]:
    """One summary.csv row per (method, profile, reward, metric), in the documented order."""
    rows = []
    for method in methods:
        for profile in profiles:
            for reward_index, reward in enumerate(REWARD_NAMES):
                for metric in SUMMARY_METRICS:
                    rng = bootstrap_generator(
                        master_seed, method, None, all_profiles.index(profile), reward_index, metric
                    )
                    stats = summarize(values[(method, profile, reward, metric)], rng, resamples)
                    rows.append(
                        {
                            "method": method, "profile": profile, "reward_condition": reward,
                            "metric": metric, "n": stats.n, "mean": stats.mean, "std": stats.std,
                            "ci_low": stats.ci_low, "ci_high": stats.ci_high,
                        }
                    )  # fmt: skip
    return rows


def hypothesis_rows(
    values: ReplicateValues,
    rl_methods: Sequence[str],
    profiles: Sequence[str],
    all_profiles: Sequence[str],
    master_seed: int,
    resamples: int,
) -> list[dict[str, object]]:
    """The H1, H2, H2b and H3 rows. Cell rows carry a profile, `OVERALL` rows the majority verdict."""
    rows: list[dict[str, object]] = []

    def paired(
        method: str, comparator: str, profile: str, reward_a: str, reward_b: str, reward_index: int, metric: str
    ) -> tuple[int, float, float, float]:
        """(n, mean_diff, ci_low, ci_high) of metric(method, reward_a) - metric(comparator, reward_b)."""
        diffs = paired_differences(
            values[(method, profile, reward_a, metric)], values[(comparator, profile, reward_b, metric)]
        )
        rng = bootstrap_generator(master_seed, method, comparator, all_profiles.index(profile), reward_index, metric)
        low, high = bootstrap_ci(diffs, rng, resamples)
        mean = float(np.mean(diffs)) if diffs else math.nan
        return len(diffs), mean, low, high

    def add(hypothesis: str, reward: str, profile: str, method: str, comparator: str, metric: str, stats, verdict):
        n, mean, low, high = stats
        rows.append(
            {
                "hypothesis": hypothesis, "reward_condition": reward, "profile": profile,
                "method": method, "comparator": comparator, "metric": metric, "n": n,
                "mean_diff": mean, "ci_low": low, "ci_high": high, "verdict": verdict,
            }
        )  # fmt: skip

    def add_overall(hypothesis: str, reward: str, method: str, comparator: str, metric: str, cells, fav, unfav):
        word = OVERALL_WORDS[hypothesis.split("-")[0]][overall_verdict(cells, fav, unfav)]
        add(hypothesis, reward, "OVERALL", method, comparator, metric, (len(cells), math.nan, math.nan, math.nan), word)

    # H1: AUC of the discounted-return curve under the training reward, Dyna-Q(n) minus Q-Learning.
    for reward_index, reward in enumerate(REWARD_NAMES):
        for method in (m for m in H1_METHODS if m in rl_methods):
            cells = []
            for profile in profiles:
                stats = paired(method, "q_learning", profile, reward, reward, reward_index, "auc_disc_return")
                verdict = paired_verdict(stats[2], stats[3])
                cells.append(verdict)
                add("H1", reward, profile, method, "q_learning", "auc_disc_return", stats, verdict)
            add_overall("H1", reward, method, "q_learning", "auc_disc_return", cells, "positive", "negative")

    # H2: final-evaluation difficulty index of RL methods minus fixed_start, default reward.
    learners = [m for m in rl_methods if m != "dyna_q_n0"]
    for method in learners:
        cells = []
        for profile in profiles:
            stats = paired(method, "fixed_start", profile, "default", "default", 0, "mean_difficulty_index")
            verdict = EASIER_HARDER_WORDS[paired_verdict(stats[2], stats[3])]
            cells.append(verdict)
            add("H2", "default", profile, method, "fixed_start", "mean_difficulty_index", stats, verdict)
        add_overall("H2", "default", method, "fixed_start", "mean_difficulty_index", cells, "easier", "harder")

    # H2b (descriptive): same method, challenge-trained minus default-trained.
    for method in learners:
        for profile in profiles:
            stats = paired(method, method, profile, "challenge", "default", 1, "mean_difficulty_index")
            verdict = EASIER_HARDER_WORDS[paired_verdict(stats[2], stats[3])]
            add("H2b", "challenge-default", profile, method, method, "mean_difficulty_index", stats, verdict)

    # H3: RL versus the rule baseline (and, secondary, versus fixed_start) on completion and difficulty.
    for hypothesis, comparator in (("H3", "rule_based"), ("H3-fixed", "fixed_start")):
        for reward_index, reward in enumerate(REWARD_NAMES):
            for method in learners:
                cells = []
                for profile in profiles:
                    delta_c = paired(method, comparator, profile, reward, reward, reward_index, "completion_rate")
                    delta_d = paired(method, comparator, profile, reward, reward, reward_index, "mean_difficulty_index")
                    add(hypothesis, reward, profile, method, comparator, "completion_rate", delta_c, paired_verdict(*delta_c[2:]))
                    add(hypothesis, reward, profile, method, comparator, "mean_difficulty_index", delta_d, paired_verdict(*delta_d[2:]))
                    verdict = h3_verdict(delta_c[2:], delta_d[2:])
                    cells.append(verdict)
                    add(hypothesis, reward, profile, method, comparator, "completion_rate+mean_difficulty_index",
                        (min(delta_c[0], delta_d[0]), math.nan, math.nan, math.nan), verdict)  # fmt: skip
                add_overall(hypothesis, reward, method, comparator, "completion_rate+mean_difficulty_index", cells, "better", "worse")
    return rows
