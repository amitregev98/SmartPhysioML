"""Tests of the DEV-008 metrics, statistics, verdict rules and CSV helpers (AC-9, AC-10). SYNTHETIC."""

import math
from dataclasses import replace

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import (
    RewardOutcome,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.simulation.patient import SetObservation
from backend.training.runner import EpisodeLog, StepRecord, TrainingConfig
from experiments.analysis import (
    DISCOUNT,
    METHOD_ORDER,
    REWARD_NAMES,
    SUMMARY_METRICS,
    SYNTHETIC_LABEL,
    aggregate,
    bootstrap_ci,
    clean_values,
    difficulty_index,
    episodes_to_level,
    format_cell,
    h3_verdict,
    hypothesis_rows,
    overall_verdict,
    paired_differences,
    paired_verdict,
    session_metrics,
    summarize,
    write_csv,
)

DIFFICULTY = simulation_example_config()
START = DifficultyState(2, 1, 1)
DEFAULT_REWARD = simulation_example_reward_config()
REWARDS = {"default": DEFAULT_REWARD, "challenge": replace(DEFAULT_REWARD, challenge=simulation_example_challenge_config())}
CONFIG = TrainingConfig(difficulty=DIFFICULTY, reward=DEFAULT_REWARD, initial_state=START, sets_per_session=5, episodes=1)

A, B, C = 4 / 9, (0.75 + 0.5 + 1 / 3) / 3, (0.75 + 1.0 + 1 / 3) / 3  # D of (2,1,1), (3,1,1), (3,0,1)


# ----- difficulty index (AC-9) ---------------------------------------------------------------


def test_difficulty_index_reference_values() -> None:
    assert difficulty_index(DifficultyState(0, 2, 0), DIFFICULTY) == 0.0
    assert difficulty_index(DifficultyState(4, 0, 3), DIFFICULTY) == 1.0
    assert difficulty_index(START, DIFFICULTY) == pytest.approx(4 / 9)
    assert difficulty_index(DifficultyState(3, 1, 1), DIFFICULTY) == pytest.approx(B)


def test_difficulty_index_is_monotone_in_each_dimension_and_in_range() -> None:
    for a in range(5):
        for z in range(3):
            for r in range(4):
                value = difficulty_index(DifficultyState(a, z, r), DIFFICULTY)
                assert 0.0 <= value <= 1.0
                if a < 4:  # a larger angle is harder
                    assert difficulty_index(DifficultyState(a + 1, z, r), DIFFICULTY) > value
                if z < 2:  # a larger zone is easier
                    assert difficulty_index(DifficultyState(a, z + 1, r), DIFFICULTY) < value
                if r < 3:  # more repetitions are harder
                    assert difficulty_index(DifficultyState(a, z, r + 1), DIFFICULTY) > value


# ----- hand-built logs and the oracle (AC-9) -------------------------------------------------


def observation(required: int, done: int, accuracy: float | None, quality: float | None, seconds: float) -> SetObservation:
    return SetObservation(
        required_repetitions=required,
        completed_repetitions=done,
        completed=done == required,
        early_termination=done != required,
        target_accuracy=accuracy,
        mean_target_error_deg=None if done == 0 else 1.0,
        movement_quality=quality,
        completion_time_s=seconds,
    )


def step(decision: int, state: tuple[int, int, int], action: Action, next_state: tuple[int, int, int],
         obs: SetObservation, outcome: RewardOutcome) -> StepRecord:  # fmt: skip
    return StepRecord(
        episode=0, decision=decision, state=DifficultyState(*state), state_index=0, epsilon=0.5,
        proposed_action=action, executed_action=action, overridden=False, override_reasons=(),
        next_state=DifficultyState(*next_state), next_state_index=0, observation=obs, reward_outcome=outcome,
        reward=reward_for_step(obs, outcome, DEFAULT_REWARD).total,
        terminal=outcome is not RewardOutcome.CONTINUE, truncated=False,
    )  # fmt: skip


CONTINUE, COMPLETED, QUIT = RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED, RewardOutcome.PATIENT_QUIT

LOG_COMPLETED = EpisodeLog(0, False, (
    step(1, (2, 1, 1), Action.KEEP, (2, 1, 1), observation(5, 5, 0.8, 0.9, 15.0), CONTINUE),
    step(2, (2, 1, 1), Action.INCREASE_ANGLE, (3, 1, 1), observation(5, 5, 0.6, 0.8, 20.0), CONTINUE),
    step(3, (3, 1, 1), Action.DECREASE_ZONE, (3, 0, 1), observation(5, 5, 0.4, 0.7, 25.0), CONTINUE),
    step(4, (3, 0, 1), Action.INCREASE_ZONE, (3, 1, 1), observation(5, 5, 1.0, 1.0, 10.0), COMPLETED),
))  # fmt: skip
LOG_QUIT_MID = EpisodeLog(1, False, (
    step(1, (2, 1, 1), Action.KEEP, (2, 1, 1), observation(5, 5, 1.0, 1.0, 10.0), CONTINUE),
    step(2, (2, 1, 1), Action.INCREASE_ANGLE, (3, 1, 1), observation(5, 2, 0.5, 0.4, 8.0), QUIT),
))  # fmt: skip
LOG_FIRST_QUIT = EpisodeLog(2, True, ())
LOG_ZERO_REPS = EpisodeLog(3, False, (
    step(1, (2, 1, 1), Action.INCREASE_ANGLE, (3, 1, 1), observation(5, 0, None, None, 0.0), QUIT),
))  # fmt: skip


def test_completed_session_matches_the_hand_oracle() -> None:
    m = session_metrics(LOG_COMPLETED, CONFIG, REWARDS)
    assert (m.sets_played, m.completed, m.quit, m.first_set_quit, m.safety_stop) == (5, True, False, False, False)
    assert (m.adapted_sets, m.hits, m.reps, m.required) == (4, 14, 20, 20)
    assert m.quality_sum == pytest.approx(5 * (0.9 + 0.8 + 0.7 + 1.0))
    assert m.difficulty_sum == pytest.approx(A + B + C + B)
    assert (m.angle_level_sum, m.zone_level_sum, m.reps_level_sum) == (11, 3, 4)
    assert (m.angle_deg_sum, m.tolerance_deg_sum, m.required_reps_sum) == (450.0, 35.0, 20)
    assert m.final_state == (3, 1, 1) and m.final_difficulty_index == pytest.approx(B)
    assert (m.final_angle_deg, m.final_tolerance_deg, m.final_reps) == (120.0, 10.0, 5)
    assert (m.adjustments, m.harder, m.easier, m.net_direction, m.overrides) == (3, 2, 1, 1, 0)


def test_both_reward_columns_equal_a_recomputation_and_the_discounted_formula() -> None:
    m = session_metrics(LOG_COMPLETED, CONFIG, REWARDS)
    for name, reward_config in REWARDS.items():
        rewards = [reward_for_step(s.observation, s.reward_outcome, reward_config).total for s in LOG_COMPLETED.steps]
        ret, disc = m.returns[name]
        assert ret == pytest.approx(sum(rewards), abs=1e-12)
        assert disc == pytest.approx(rewards[0] + 0.9 * rewards[1] + 0.81 * rewards[2] + 0.729 * rewards[3], abs=1e-12)
    # the stored runner reward is the default reward, so the default column matches it as well
    assert m.returns["default"][0] == pytest.approx(LOG_COMPLETED.total_reward, abs=1e-12)
    assert m.returns["challenge"][0] != m.returns["default"][0]
    assert DISCOUNT == 0.9


def test_rescored_returns_charge_the_change_cost_for_executed_changes_only() -> None:
    """INT-001 review R-5 (AUD-002 B-01 class): rescoring passes `difficulty_changed` like the runner."""
    cost = 0.25  # [SIM] test value only
    costly = {"costly": replace(DEFAULT_REWARD, change_cost=cost)}
    m = session_metrics(LOG_COMPLETED, CONFIG, costly)
    base = session_metrics(LOG_COMPLETED, CONFIG, {"costly": DEFAULT_REWARD})
    changed = [s.executed_action is not Action.KEEP for s in LOG_COMPLETED.steps]
    assert changed == [False, True, True, True]
    expected = [
        reward_for_step(s.observation, s.reward_outcome, costly["costly"], difficulty_changed=c).total
        for s, c in zip(LOG_COMPLETED.steps, changed, strict=True)
    ]
    ret, disc = m.returns["costly"]
    assert ret == pytest.approx(math.fsum(expected), abs=1e-12)
    assert disc == pytest.approx(math.fsum(0.9**t * r for t, r in enumerate(expected)), abs=1e-12)
    assert base.returns["costly"][0] - ret == pytest.approx(3 * cost, abs=1e-12)  # three executed changes


def test_patient_quit_mid_session_and_zero_repetition_quit() -> None:
    m = session_metrics(LOG_QUIT_MID, CONFIG, REWARDS)
    assert (m.sets_played, m.completed, m.quit, m.first_set_quit) == (3, False, True, False)
    assert (m.hits, m.reps, m.required, m.adapted_sets) == (6, 7, 10, 2)
    assert m.quality_sum == pytest.approx(5 * 1.0 + 2 * 0.4)
    assert m.final_state == (3, 1, 1)
    z = session_metrics(LOG_ZERO_REPS, CONFIG, REWARDS)  # a quit set with m = 0: A and Q are None
    assert (z.hits, z.reps, z.required, z.quality_sum, z.quit) == (0, 0, 5, 0.0, True)
    assert z.difficulty_sum == pytest.approx(B) and z.adapted_sets == 1


def test_first_set_quit_has_no_steps_no_return_and_the_initial_state() -> None:
    m = session_metrics(LOG_FIRST_QUIT, CONFIG, REWARDS)
    assert (m.sets_played, m.completed, m.quit, m.first_set_quit, m.adapted_sets) == (1, False, True, True, 0)
    assert m.returns == {"default": (0.0, 0.0), "challenge": (0.0, 0.0)}
    assert m.final_state == (2, 1, 1) and m.final_difficulty_index == pytest.approx(A)
    assert (m.adjustments, m.harder, m.easier, m.net_direction) == (0, 0, 0, 0)


def test_aggregate_pools_repetitions_and_reports_undefined_values_as_none() -> None:
    sessions = [session_metrics(log, CONFIG, REWARDS) for log in (LOG_COMPLETED, LOG_QUIT_MID, LOG_FIRST_QUIT, LOG_ZERO_REPS)]
    r = aggregate(sessions)
    assert (r.completion_rate, r.quit_rate, r.first_set_quit_rate) == (0.25, 0.75, 0.25)
    assert r.mean_sets_played == pytest.approx((5 + 3 + 1 + 2) / 4)
    assert r.accuracy == pytest.approx(20 / 27)  # pooled, repetition weighted (not the mean of ratios)
    assert r.quality == pytest.approx((17.0 + 5.8) / 27)
    assert r.rep_completion == pytest.approx(27 / 35)
    assert r.mean_difficulty_index == pytest.approx((A + B + C + B + A + B + B) / 7)
    assert r.mean_angle_level == pytest.approx((11 + 5 + 3) / 7)
    assert r.modal_final_state == "3.1.1"
    assert r.adjustments_per_session == pytest.approx((3 + 1 + 0 + 1) / 4)
    assert r.overrides_total == 0
    assert r.return_default_mean == pytest.approx(
        (sessions[0].returns["default"][0] + sessions[1].returns["default"][0] + sessions[3].returns["default"][0]) / 4
    )


def test_aggregate_edge_cases() -> None:
    first_quit = session_metrics(LOG_FIRST_QUIT, CONFIG, REWARDS)
    only_quits = aggregate([first_quit, first_quit])
    assert only_quits.accuracy is None and only_quits.quality is None and only_quits.rep_completion is None
    assert only_quits.mean_difficulty_index is None and only_quits.mean_angle_deg is None
    assert only_quits.final_difficulty_index_mean == pytest.approx(A)
    completed = session_metrics(LOG_COMPLETED, CONFIG, REWARDS)
    assert aggregate([first_quit, completed]).modal_final_state == "2.1.1"  # tie: smallest tuple wins
    with pytest.raises(ValueError):
        aggregate([])


def test_episodes_to_level() -> None:
    curve = {25: 1.0, 50: 3.0, 75: 2.0, 100: 4.0}
    assert episodes_to_level(curve, 3.0) == 50
    assert episodes_to_level(curve, 0.5) == 25
    assert episodes_to_level(curve, 4.5) is None  # censored


# ----- bootstrap and verdict rules (AC-10) ---------------------------------------------------


def test_bootstrap_is_deterministic_and_ordered() -> None:
    values = [0.1, 0.5, 0.2, 0.9, 0.4, 0.3]
    first = bootstrap_ci(values, np.random.default_rng(5), 500)
    assert bootstrap_ci(values, np.random.default_rng(5), 500) == first
    assert bootstrap_ci(values, np.random.default_rng(6), 500) != first
    assert first[0] <= first[1]
    assert min(values) <= first[0] and first[1] <= max(values)


def test_bootstrap_degenerate_cases_and_dropped_values() -> None:
    assert bootstrap_ci([2.0, 2.0, 2.0], np.random.default_rng(1), 100) == (2.0, 2.0)
    assert bootstrap_ci([3.5], np.random.default_rng(1), 100) == (3.5, 3.5)
    low, high = bootstrap_ci([], np.random.default_rng(1), 100)
    assert math.isnan(low) and math.isnan(high)
    assert bootstrap_ci([None, 1.0, math.nan, 1.0], np.random.default_rng(1), 100) == (1.0, 1.0)
    assert len(clean_values([None, 1.0, math.nan, 2.0])) == 2


def test_summarize_counts_only_defined_values() -> None:
    s = summarize([1.0, None, 3.0, math.nan], np.random.default_rng(2), 200)
    assert s.n == 2 and s.mean == 2.0 and s.std == pytest.approx(math.sqrt(2.0))
    one = summarize([4.0], np.random.default_rng(2), 200)
    assert one.n == 1 and math.isnan(one.std) and (one.ci_low, one.ci_high) == (4.0, 4.0)
    none = summarize([None], np.random.default_rng(2), 200)
    assert none.n == 0 and math.isnan(none.mean)


def test_paired_differences_use_replicates_where_both_are_defined() -> None:
    assert paired_differences([3.0, None, 5.0, 1.0], [1.0, 2.0, math.nan, 0.5]) == [2.0, 0.5]
    with pytest.raises(ValueError):
        paired_differences([1.0], [1.0, 2.0])


@pytest.mark.parametrize(
    ("low", "high", "expected"),
    [(0.1, 0.5, "positive"), (-0.5, -0.1, "negative"), (-0.1, 0.5, "inconclusive"), (0.0, 0.0, "inconclusive"),
     (0.0, 0.3, "inconclusive"), (-0.3, 0.0, "inconclusive"), (math.nan, 1.0, "inconclusive")],
)  # fmt: skip
def test_paired_verdict(low: float, high: float, expected: str) -> None:
    assert paired_verdict(low, high) == expected


def test_h3_verdict_all_nine_combinations() -> None:
    better, worse, neither = (0.1, 0.4), (-0.4, -0.1), (-0.2, 0.2)
    table = {
        (better, better): "better", (better, neither): "better", (neither, better): "better",
        (worse, worse): "worse", (worse, neither): "worse", (neither, worse): "worse",
        (better, worse): "trade-off", (worse, better): "trade-off",
        (neither, neither): "inconclusive",
    }  # fmt: skip
    assert len(table) == 9
    for (c_ci, d_ci), expected in table.items():
        assert h3_verdict(c_ci, d_ci) == expected


def test_overall_verdict_majority_with_no_opposite_cell() -> None:
    f, u, n = "good", "bad", "none"
    assert overall_verdict([f, f, f, f, n, n], f, u) == "favourable"  # 4 of 6
    assert overall_verdict([f, f, f, n, n, n], f, u) == "inconclusive"  # only 3 of 6
    assert overall_verdict([f, f, f, f, f, u], f, u) == "inconclusive"  # a majority but one opposite
    assert overall_verdict([u, u, u, u, n, n], f, u) == "unfavourable"
    assert overall_verdict([u, u, u, u, u, f], f, u) == "inconclusive"
    assert overall_verdict([f, f], f, u) == "favourable"  # two profiles: majority is 2
    assert overall_verdict([f, n], f, u) == "inconclusive"
    assert overall_verdict([], f, u) == "inconclusive"


# ----- hypothesis tables on constructed values ---------------------------------------------------


def constructed_values(profiles: tuple[str, ...]) -> dict[tuple[str, str, str, str], list[float | None]]:
    rl = ["q_learning", "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100"]
    base = [0.0, 0.1, 0.2, 0.3]
    values: dict[tuple[str, str, str, str], list[float | None]] = {}
    for method in ["fixed_start", "rule_based", *rl]:
        for profile in profiles:
            for reward in REWARD_NAMES:
                for metric in SUMMARY_METRICS:
                    values[(method, profile, reward, metric)] = list(base)
    for reward in REWARD_NAMES:
        for profile in profiles:
            for method, shift in (("dyna_q_n5", 5.0), ("dyna_q_n20", -5.0)):
                values[(method, profile, reward, "auc_disc_return")] = [v + shift for v in base]
        # dyna_q_n100: better in the first profile only
        values[("dyna_q_n100", profiles[0], reward, "auc_disc_return")] = [v + 5.0 for v in base]
    for profile in profiles:  # q_learning is easier than fixed_start and has a lower completion rate
        values[("q_learning", profile, "default", "mean_difficulty_index")] = [v - 0.2 for v in base]
        values[("q_learning", profile, "default", "completion_rate")] = [v - 0.3 for v in base]
        values[("q_learning", profile, "challenge", "mean_difficulty_index")] = [v + 0.1 for v in base]
    return values


def test_hypothesis_rows_follow_the_pre_registered_rules() -> None:
    profiles = ("intermediate", "limited")
    rows = hypothesis_rows(constructed_values(profiles), ["q_learning", "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100"],
                           profiles, profiles, 2026, 200)  # fmt: skip

    def pick(hypothesis: str, method: str, reward: str, profile: str, metric: str | None = None) -> dict[str, object]:
        found = [r for r in rows if r["hypothesis"] == hypothesis and r["method"] == method
                 and r["reward_condition"] == reward and r["profile"] == profile
                 and (metric is None or r["metric"] == metric)]  # fmt: skip
        assert len(found) == 1, (hypothesis, method, reward, profile, metric)
        return found[0]

    for reward in REWARD_NAMES:
        assert pick("H1", "dyna_q_n5", reward, "OVERALL")["verdict"] == "supported"
        assert pick("H1", "dyna_q_n20", reward, "OVERALL")["verdict"] == "contradicted"
        assert pick("H1", "dyna_q_n100", reward, "OVERALL")["verdict"] == "inconclusive"
        assert pick("H1", "dyna_q_n5", reward, "limited")["verdict"] == "positive"
        assert pick("H1", "dyna_q_n20", reward, "limited")["verdict"] == "negative"
    assert not any(r["method"] == "dyna_q_n0" and r["hypothesis"] != "H1" for r in rows)  # n0 is excluded
    assert pick("H2", "q_learning", "default", "OVERALL")["verdict"] == "supported"
    assert pick("H2", "q_learning", "default", "limited")["verdict"] == "easier"
    assert pick("H2", "dyna_q_n5", "default", "limited")["verdict"] == "inconclusive"
    cell = pick("H2b", "q_learning", "challenge-default", "limited")
    assert cell["verdict"] == "harder" and cell["mean_diff"] == pytest.approx(0.3)
    # H3: completion worse (-0.3 vs rule_based), difficulty easier -> D "worse" is a CI < 0 -> worse on both
    h3 = pick("H3", "q_learning", "default", "limited", "completion_rate+mean_difficulty_index")
    assert h3["verdict"] == "worse"
    assert pick("H3", "q_learning", "default", "OVERALL", "completion_rate+mean_difficulty_index")["verdict"] == "RL_worse"
    assert pick("H3", "q_learning", "challenge", "limited", "completion_rate+mean_difficulty_index")["verdict"] == "better"
    assert pick("H3", "dyna_q_n5", "default", "OVERALL", "completion_rate+mean_difficulty_index")["verdict"] == "mixed_or_inconclusive"
    assert pick("H3-fixed", "q_learning", "default", "OVERALL", "completion_rate+mean_difficulty_index")["verdict"] == "RL_worse"
    assert rows == hypothesis_rows(constructed_values(profiles), ["q_learning", "dyna_q_n0", "dyna_q_n5", "dyna_q_n20", "dyna_q_n100"],
                                   profiles, profiles, 2026, 200)  # fmt: skip


def test_method_order_lists_every_method_once() -> None:
    assert len(set(METHOD_ORDER)) == len(METHOD_ORDER) == 10


# ----- CSV helpers (AC-11 support) ---------------------------------------------------------------


def test_format_cell() -> None:
    assert format_cell(None) == "" and format_cell(math.nan) == ""
    assert format_cell(0.1) == "0.1" and format_cell(np.float64(0.25)) == "0.25"
    assert format_cell(1 / 3) == repr(1 / 3)
    assert format_cell(True) == "1" and format_cell(False) == "0"
    assert format_cell(7) == "7" and format_cell(np.int64(8)) == "8"
    assert format_cell("2.1.1") == "2.1.1"


def test_write_csv_label_first_unix_newlines_and_unknown_columns(tmp_path) -> None:
    path = tmp_path / "out.csv"
    write_csv(path, ("label", "a", "b"), [{"a": 0.5, "b": None}, {"a": 2, "b": "x"}])
    raw = path.read_bytes()
    assert b"\r" not in raw
    assert raw.decode("utf-8").split("\n") == ["label,a,b", f"{SYNTHETIC_LABEL},0.5,", f"{SYNTHETIC_LABEL},2,x", ""]
    with pytest.raises(KeyError):
        write_csv(path, ("label", "a"), [{"a": 1, "zzz": 2}])
