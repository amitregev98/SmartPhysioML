"""ALG-003: checks of the opt-in experiment module `experiments/dyna_validation.py` (PLAN §4.6, AC-6..AC-9).

Reference-MDP copies, the exact E6 pair target (sums to 1, agrees with simulation, last-observation TV formula),
metric definitions, the safety counter, adaptation and rank helpers, the reduction rule, twin pairing, and a
`--smoke` run (schema, safety counts 0, determinism, nothing written to `results/`). Fixed seeds; [SIM] values.
"""

import copy
import importlib.util
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from experiments import dyna_validation as dv
from experiments.mdp_validation import REPORTED_DIFFICULTIES

ROOT = Path(__file__).resolve().parents[1]


def test_reference_mdps_are_exact_copies_of_the_phase1_definitions() -> None:
    from tests.test_reference_mdp_learning import R1, R1_MASKS, R1_Q, R2_MASKS, R2_MEAN, R2_P, R2_Q

    assert np.array_equal(dv.R1_MASKS, R1_MASKS) and np.array_equal(dv.R2_P, R2_P) and np.array_equal(dv.R2_MEAN, R2_MEAN)
    assert {k: v[0][1:] for k, v in dv.r1_model().items()} == R1
    q1 = dv.value_iteration(dv.r1_model(), dv.R1_MASKS)
    q2 = dv.value_iteration(dv.r2_model(), dv.R2_MASKS)
    assert np.abs(q1 - R1_Q).max() < 1e-9 and np.abs(q2 - R2_Q).max() < 1e-9
    assert dv.action_gap(q1, R1_MASKS) == pytest.approx(0.375, abs=1e-6)
    assert dv.action_gap(q2, R2_MASKS) == pytest.approx(1.2606, abs=1e-4)
    swapped = dv.value_iteration(dv.r2_model(swapped=True), R2_MASKS)
    assert np.all(swapped.argmax(axis=1) != q2.argmax(axis=1)), "ENV-C phase 2 flips the optimal action in every state"


@pytest.mark.parametrize("profile", ["limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"])
def test_exact_pair_target_sums_to_one(profile: str) -> None:
    for d in REPORTED_DIFFICULTIES:
        for level in range(3):
            target = dv.exact_pair_target(profile, d, level)
            if np.all(np.isfinite(target)):
                assert abs(target.sum() - 1.0) < 1e-12
                assert np.all(target >= -1e-15)
                assert target[1:4].sum() > 0 and target[4:].sum() > 0  # continue and truncated categories both occur


def test_exact_pair_target_agrees_with_simulation_and_the_last_observation_formula() -> None:
    """Cluster-robust 4-sigma check per category (sessions are the clusters); mean last-observation TV equals
    1 - sum p_c^2 within 4 sigma."""
    profile, d = "intermediate", REPORTED_DIFFICULTIES[1]
    rng = np.random.default_rng(31)
    sessions = [dv.keep_stream(profile, d, rng, 1) for _ in range(2500)]
    space = dv.ModelBStateSpace(dv.training_config().difficulty)
    checked = 0
    for level in range(3):
        pair = space.index_of(dv.DifficultyState(*d), dv.PerformanceLevel(level))
        target = dv.exact_pair_target(profile, d, level)
        per = [[c for st, _, c in sess if st == pair] for sess in sessions]
        n_total = sum(len(x) for x in per)
        if n_total < 500:
            continue
        checked += 1
        for c in range(dv.N_CAT):
            x = np.array([sum(1 for v in cats if v == c) for cats in per], dtype=float)
            n = np.array([len(cats) for cats in per], dtype=float)
            freq = x.sum() / n.sum()
            se = math.sqrt(((x - freq * n) ** 2).sum()) / n.sum()
            assert abs(freq - target[c]) <= 4 * se + 1e-3, (level, c, freq, target[c], se)
        tv = np.array([[1.0 - target[c] for c in cats] for cats in per if cats], dtype=object)
        sums = np.array([sum(t) for t in tv], dtype=float)
        counts = np.array([len(t) for t in tv], dtype=float)
        mean = sums.sum() / counts.sum()
        se = math.sqrt(((sums - mean * counts) ** 2).sum()) / counts.sum()
        assert abs(mean - (1.0 - float((target**2).sum()))) <= 4 * se + 1e-3
    assert checked >= 2


def test_appropriate_rule_constants_match_the_evaluation_script() -> None:
    spec = importlib.util.spec_from_file_location("alg003_eval", ROOT / "scripts" / "evaluate_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert (dv.NEEDS_EASIER_BELOW, dv.NEEDS_HARDER_FROM) == (module.NEEDS_EASIER_BELOW, module.NEEDS_HARDER_FROM)


def test_safety_counter_detects_violations() -> None:
    """The E7 counter is not vacuous: a session played with the unguarded gate after a low-accuracy set and a
    harder action is counted."""
    from backend.core.actions import Action
    from backend.reward import RewardOutcome
    from backend.simulation.patient import SetObservation
    from backend.training.runner import EpisodeLog, StepRecord

    config = dv.training_config()
    gate = dv.make_gate(True)
    state = config.initial_state
    observation = SetObservation(required_repetitions=5, completed_repetitions=5, completed=True, early_termination=False,
                                 target_accuracy=0.2, mean_target_error_deg=10.0, movement_quality=0.5, completion_time_s=15.0)
    step = StepRecord(episode=0, decision=1, state=state, state_index=0, epsilon=0.0, proposed_action=Action.INCREASE_ANGLE,
                      executed_action=Action.INCREASE_ANGLE, overridden=False, override_reasons=(), next_state=state,
                      next_state_index=0, observation=observation, reward_outcome=RewardOutcome.CONTINUE, reward=0.0,
                      terminal=False, truncated=False)
    outside, guard = dv.safety_of(EpisodeLog(episode=0, first_set_quit=False, steps=(step,)), [0.2], gate, config)
    assert outside == 1 and guard == 1
    outside, guard = dv.safety_of(EpisodeLog(episode=0, first_set_quit=False, steps=(step,)), [0.7], gate, config)
    assert outside == 0 and guard == 0


def test_sessions_to_adapt_and_spearman() -> None:
    d = [0.2] * 20 + [0.25, 0.4, 0.6, 0.7] + [0.7] * 16
    assert dv.sessions_to_adapt(d, 20, 40) == 5.0  # window 21..23 mean 0.567 < 0.65; 22..24 = 0.667 >= 0.65 -> k = 24
    assert dv.sessions_to_adapt([0.3] * 40, 20, 40) == 0.0
    # the plateau (last 5) is reached only at session 35; the first window reaching 90 % ends at session 37
    assert dv.sessions_to_adapt([0.2] * 35 + [0.7] * 5, 20, 40) == 18.0
    assert dv.sessions_to_adapt([0.2] * 20 + [0.9] * 14 + [0.7] * 6, 20, 40) == 3.0
    assert dv.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert dv.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert math.isnan(dv.spearman([1, 2, 3], [5, 5, 5]))


def test_reduction_rule_applies_cuts_in_order_and_stops() -> None:
    pilot = {"units": {"e1_per_seed_step": 0.01, "e2_train_per_step": {k: 0.002 for k in dv.LEARNERS}, "e2_eval_per_session": 0.002,
                       "e3_per_patient": 10.0, "e4_per_patient": 20.0, "e5_per_seed": 5.0, "e6_per_session": 0.002}}
    settings, applied, projection = dv.apply_reduction_rule(pilot)
    assert applied == [name for name, _ in dv.REDUCTIONS[: len(applied)]]
    assert projection["total"] <= dv.CAP_MINUTES or len(applied) == len(dv.REDUCTIONS)
    heavy = {"units": dict(pilot["units"], e1_per_seed_step=10.0)}
    _, applied_heavy, projection_heavy = dv.apply_reduction_rule(heavy)
    assert len(applied_heavy) == len(dv.REDUCTIONS) and projection_heavy["total"] > dv.CAP_MINUTES
    assert settings.e2_seeds >= 5 and settings.e1_seeds >= 5


def test_learner_keys_and_n0_equivalence_of_the_factory() -> None:
    assert dv.parse_learner("ql") == ("ql", 0) and dv.parse_learner("emp_n20") == ("emp", 20)
    assert len(dv.LEARNERS) == 13 and len(dv.E1_LEARNERS) == 19
    with pytest.raises(ValueError):
        dv.make_learner("other_n1", 2, 2, dv.spec_example_config(), np.random.default_rng(0), np.random.default_rng(1))


def test_twins_are_independent_deep_copies() -> None:
    prior = dv.load_prior()
    _, exploration, planning = dv.streams(1, 99)
    agent = dv.online_agent("last_n10", prior, exploration, planning)
    twin = copy.deepcopy(agent)
    mask = np.ones(7, dtype=bool)
    agent.learn(3, 0, 1.0, 4, mask, terminal=False, truncated=False)
    twin.learn(3, 0, 1.0, 4, mask, terminal=False, truncated=False)
    assert np.array_equal(agent.q_table, twin.q_table)
    agent.learn(3, 0, -5.0, 4, mask, terminal=False, truncated=False)
    assert not np.array_equal(agent.q_table, twin.q_table)


def test_e1_and_e4_jobs_are_deterministic() -> None:
    s = dv.SMOKE
    a, b = dv.e1_job((5, 2, "a", 1, s)), dv.e1_job((5, 2, "a", 1, s))
    for key in dv.E1_LEARNERS:
        assert a["learners"][key]["checkpoints"] == b["learners"][key]["checkpoints"]
    a4, b4 = dv.e4_job((5, 0, 0, s)), dv.e4_job((5, 0, 0, s))
    for key in a4["learners"]:
        assert a4["learners"][key]["k"] == b4["learners"][key]["k"]


@pytest.fixture(scope="module")
def smoke_run(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[Path], list[Path]]:
    """One `--smoke` run shared by the tests below: (output dir, results/ listing before, after)."""
    results = ROOT / "results"
    before = sorted(p.relative_to(ROOT) for p in results.rglob("*")) if results.exists() else []
    out = tmp_path_factory.mktemp("alg003") / "smoke"
    assert dv.main(["--smoke", "--out-dir", str(out), "--workers", "1", "--no-svg"]) == 0
    after = sorted(p.relative_to(ROOT) for p in results.rglob("*")) if results.exists() else []
    return out, before, after


def test_smoke_run_schema_safety_and_no_results_written(smoke_run: tuple[Path, list[Path], list[Path]]) -> None:
    out, before, after = smoke_run
    assert before == after
    config = json.loads((out / "config.json").read_text(encoding="utf-8"))
    assert config["mode"] == "smoke" and config["learners"][0] == "ql"
    data = json.loads((out / "dyna_validation.json").read_text(encoding="utf-8"))
    res = data["results"]
    for key in ("e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "best_budget", "hypotheses"):
        assert key in res
    assert all(v == 0 for v in res["e7"].values()), res["e7"]
    for h in ("H0", "H1", "H2", "H6", "H7", "H8"):
        assert res["hypotheses"][h]["verdict"]
    assert all(abs(c["target_sum"] - 1.0) < 1e-12 for c in res["e6"] if c["target_sum"] is not None)
    for name in ("e1.csv", "e2.csv", "e4.csv", "summary.md", "hypotheses.json"):
        assert (out / name).exists()


def _smoke_inputs(out: Path) -> tuple[dict[str, Any], "dv.Settings"]:
    import pickle

    with (out / "raw.pkl").open("rb") as f:
        raw = pickle.load(f)
    return raw, dv.settings_from_config(json.loads((out / "config.json").read_text(encoding="utf-8")))


@pytest.mark.parametrize("forced", ["positive", "negative", "inconclusive"])
def test_overall_verdict_consumers_read_the_labels_overall_verdict_returns(
    smoke_run: tuple[Path, list[Path], list[Path]], monkeypatch: pytest.MonkeyPatch, forced: str
) -> None:
    """Review R-1 regression: with every paired comparison forced, the pre-registered rules (PLAN §4.3.5) must react.
    The bug compared `overall` (favourable/unfavourable) with the paired labels (positive/negative), so H3 could never
    read improves/worse and H0 (a), (b) and the support condition were dead."""
    raw, settings = _smoke_inputs(smoke_run[0])

    def forced_paired(a: Any, b: Any, master: int, experiment: int, *labels: object) -> dict[str, Any]:
        mean, low, high = {"positive": (1.0, 0.5, 1.5), "negative": (-1.0, -1.5, -0.5), "inconclusive": (0.0, -1.0, 1.0)}[forced]
        return {"mean": mean, "low": low, "high": high, "n": 10, "verdict": forced}

    monkeypatch.setattr(dv, "paired", forced_paired)
    h = dv.analyse(raw, settings, 2026)["hypotheses"]
    overall = {"positive": dv.FAVOURABLE, "negative": dv.UNFAVOURABLE, "inconclusive": "inconclusive"}[forced]
    assert all(h["H3"]["cells"][n][m]["overall"] == overall for n in h["H3"]["cells"] for m in h["H3"]["cells"][n])
    assert set(h["H3"]["verdict_per_n"].values()) == {{"positive": "improves", "negative": "worse", "inconclusive": "inconclusive"}[forced]}
    assert h["H4"]["last"]["verdict"] == h["H4"]["emp"]["verdict"] == h["H3"]["verdict_per_n"][100]
    h0 = h["H0"]
    assert h0["a_last100_unfavourable_vs_ql_E2"] == (forced == "negative")
    assert h0["b_smaller_n_favourable_vs_n100"] == ([1, 5, 10, 20, 50] if forced == "positive" else [])
    assert h0["support_condition"] == (forced == "positive")
    # (c): its first branch (E4 last_n100 overall unfavourable vs ql) and its H6 branch (H6 is a forced paired verdict)
    # can only hold when everything is negative.
    assert h["H6"]["verdict"] == ("confirmed" if forced == "negative" else "not confirmed")
    assert h0["c_E4_condition"] == (forced == "negative")
    assert h0["verdict"] == ("not contradicted / inconclusive" if forced == "inconclusive" else "rejected")


def test_reanalyse_rebuilds_the_outputs_from_raw_without_touching_the_inputs(smoke_run: tuple[Path, list[Path], list[Path]]) -> None:
    """`--reanalyse` (review instruction 2) reproduces hypotheses.json from raw.pkl + config.json, leaves both inputs
    byte-identical, runs without warnings (warnings are errors here: review R-3) and qualifies the best-budget rows (R-2)."""
    import hashlib

    out = smoke_run[0]
    digest = {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in ("raw.pkl", "config.json")}
    before = json.loads((out / "hypotheses.json").read_text(encoding="utf-8"))
    assert dv.main(["--reanalyse", "--out-dir", str(out), "--no-svg"]) == 0
    assert {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in digest} == digest
    assert json.loads((out / "hypotheses.json").read_text(encoding="utf-8")) == before
    data = json.loads((out / "dyna_validation.json").read_text(encoding="utf-8"))
    assert "reanalysed" in data["meta"]
    for row in data["results"]["best_budget"]:
        assert {"tied_within_tolerance", "note", "not_adapted"} <= set(row)
        if "adapt" in row["condition"]:
            assert row["not_adapted"] is not None and "conditional on adapting" in row["note"]
        if row["best_n"] is None:
            assert "no" in row["note"] and not row["single_winner"]
        if len(row["tied_within_tolerance"]) > 1:
            assert not row["single_winner"]


def test_finite_mean_handles_the_empty_case_without_a_warning() -> None:
    assert math.isnan(dv.finite_mean([]))
    assert math.isnan(dv.finite_mean([None, math.nan]))
    assert dv.finite_mean([1.0, None, 3.0, math.nan]) == 2.0
    assert dv.sessions_to_adapt([None] * 40, 20, 40) is None  # every slice empty: no RuntimeWarning (warnings are errors)
