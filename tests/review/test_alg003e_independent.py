"""ALG-003E Cycle 1: independent reviewer checks. [SIM] numbers only; nothing here is clinical.

The checks do not use the Developer's experiment modules (`experiments/root_causes.py`,
`experiments/profile_audit.py`). They use the backend, the pretrain script and the raw CSV outputs in
`results/alg003e/` (git-ignored). Tests that need those outputs are skipped when they are missing.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.performance import PerformanceLevel
from backend.core.transitions import valid_actions
from backend.rl.model_b import ModelBStateSpace
from backend.safety.constraints import SafetyContext
from backend.simulation.profiles import get_profile

ROOT = Path(__file__).resolve().parents[2]
RC = ROOT / "results" / "alg003e" / "root_causes"
PA = ROOT / "results" / "alg003e" / "profiles"
PROFILES = ["limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"]
# Working-copy bytes (core.autocrlf). Version 1 (ALG-003E, commit 0f1b6f4): the prior the E0 record was made with.
PRIOR_SHA256_V1 = "521d8da08ac238d9ca040b2051ffe11150427562d0039d3767ab2f3cf31c8518"
# PR #10 replaced the prior on purpose (mixed targets, D-098); the pin now guards that prior against overwrites.
PRIOR_SHA256 = "b2f93d36d3705826a7fc41ee2ff724a1582183c6794739a9650f4d0f00a6a5bb"

needs_rc = pytest.mark.skipif(not (RC / "runs.csv").exists(), reason="results/alg003e/root_causes not generated")
needs_pa = pytest.mark.skipif(not (PA / "claims.csv").exists(), reason="results/alg003e/profiles not generated")


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _i(row: dict[str, str], key: str) -> int:
    return int(float(row[key])) if row.get(key) not in ("", None) else 0


def _sums(rows: list[dict[str, str]]) -> dict[str, dict[str, float]]:
    acc: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        for key in ("needed", "appropriate", "wrong", "infeasible", "completed", "sessions", "needed_harder", "keep_needed",
                    "guard_changed", "decisions"):
            acc[r["profile"]][key] += _i(r, key)
    return acc


def _macro(acc: dict[str, dict[str, float]], num: str, den: str) -> float:
    return float(np.mean([acc[p][num] / acc[p][den] for p in PROFILES]))


@pytest.fixture(scope="module")
def runs() -> list[dict[str, str]]:
    return _rows(RC / "runs.csv")


# --------------------------------------------------------------------------------------------------
# AC-1: the committed prior is unchanged
# --------------------------------------------------------------------------------------------------


def test_prior_sha256_unchanged() -> None:
    digest = hashlib.sha256((ROOT / "docs" / "js" / "model" / "dyna_q_prior.json").read_bytes()).hexdigest()
    assert digest == PRIOR_SHA256


# --------------------------------------------------------------------------------------------------
# M1 premise: infeasible corners derived from first principles
# --------------------------------------------------------------------------------------------------


def test_infeasible_corners_are_exactly_the_two_grid_corners() -> None:
    config = simulation_example_config()
    no_harder, no_easier = [], []
    for a in range(len(config.target_angles_deg)):
        for z in range(len(config.target_zone_tolerances_deg)):
            for r in range(len(config.repetition_counts)):
                state = DifficultyState(a, z, r)
                directions = {difficulty_direction(act) for act in valid_actions(state, config)}
                if +1 not in directions:
                    no_harder.append((a, z, r))
                if -1 not in directions:
                    no_easier.append((a, z, r))
    assert no_harder == [(4, 0, 3)]
    assert no_easier == [(0, 2, 0)]


# --------------------------------------------------------------------------------------------------
# M1, M2, M3, M5 from the raw per-course counts (own aggregation, not the Developer's classify)
# --------------------------------------------------------------------------------------------------


@needs_rc
def test_m1_rule_identity_holds_per_course(runs: list[dict[str, str]]) -> None:
    rule = [r for r in runs if r["experiment"] == "E1" and r["policy"] in ("rule_plain", "rule_guarded")]
    assert len(rule) == 2 * 5 * 6 * 15
    for r in rule:
        assert _i(r, "appropriate") == _i(r, "needed") - _i(r, "infeasible")
        assert _i(r, "wrong") == 0


@needs_rc
def test_m2_guarded_wrong_is_zero_everywhere(runs: list[dict[str, str]]) -> None:
    guarded = [r for r in runs if (r["experiment"] == "E1" and r["policy"] in ("prior_guarded", "rule_guarded", "rstar_constructed_nondeployable"))
               or (r["experiment"] == "E5" and r["eval_gate"] == "both") or r["experiment"] == "E6"]
    assert guarded
    assert sum(_i(r, "wrong") for r in guarded) == 0
    unguarded = _sums([r for r in runs if r["experiment"] == "E1" and r["policy"] == "prior_unguarded"])
    assert all(unguarded[p]["wrong"] > 0 for p in PROFILES)


@needs_rc
def test_m3_fixed_start_never_appropriate(runs: list[dict[str, str]]) -> None:
    fixed = [r for r in runs if r["policy"] == "fixed_start"]
    assert fixed and all(_i(r, "appropriate") == 0 and _i(r, "wrong") == 0 for r in fixed)


@needs_rc
def test_accuracy_none_branch_never_reached(runs: list[dict[str, str]]) -> None:
    assert sum(_i(r, "accuracy_none") for r in runs) == 0


@needs_rc
def test_m5_bound_is_valid_and_below_0_9_on_advanced() -> None:
    courses = _rows(RC / "e1_m5_courses.csv")
    assert len(courses) == 2250
    best: dict[str, float] = defaultdict(float)
    for r in courses:
        n, rs, e, h, ae = (int(r[k]) for k in ("needed", "room_start", "easier_moves", "harder_moves", "appropriate_easier"))
        assert rs == 5  # L1 distance from (2, 1, 1) to (4, 0, 3)
        assert h <= rs + e  # each harder move uses one unit of room, each easier move returns one
        bound = min(1.0, (rs + e + ae) / n)
        assert float(r["observed_appropriate"]) <= bound + 1e-6
        if r["profile"] == "advanced":
            best[r["policy"]] = max(best[r["policy"]], bound)
    assert max(best.values()) < 0.9
    assert best["rule_plain"] == pytest.approx(0.2407, abs=1e-4)
    assert best["prior_guarded"] == pytest.approx(0.3404, abs=1e-4)
    assert best["rstar_constructed_nondeployable"] == pytest.approx(0.625, abs=1e-4)


# --------------------------------------------------------------------------------------------------
# E0a and the headline numbers recomputed from runs.csv
# --------------------------------------------------------------------------------------------------


@needs_rc
def test_published_seed77_cells_recomputed(runs: list[dict[str, str]]) -> None:
    def seed77(policy: str) -> dict[str, dict[str, float]]:
        return _sums([r for r in runs if r["experiment"] == "E1" and r["policy"] == policy and r["eval_seed"] == "77"])

    prior, rule, fixed = seed77("prior_guarded"), seed77("rule_plain"), seed77("fixed_start")
    assert round(_macro(prior, "appropriate", "needed"), 2) == 0.68
    assert round(prior["advanced"]["appropriate"] / prior["advanced"]["needed"], 2) == 0.01
    assert round(_macro(prior, "completed", "sessions"), 2) == 1.00
    assert round(_macro(rule, "appropriate", "needed"), 2) == 0.86
    assert round(rule["advanced"]["appropriate"] / rule["advanced"]["needed"], 2) == 0.14
    assert round(_macro(fixed, "completed", "sessions"), 2) == 0.78
    # M1 decomposition of the 86 %: five profiles at (almost) 1, advanced at 0.14
    assert sorted(round(rule[p]["appropriate"] / rule[p]["needed"], 2) for p in PROFILES) == [0.14, 1.0, 1.0, 1.0, 1.0, 1.0]


@needs_rc
def test_e0_record() -> None:
    e0 = json.loads((RC / "e0.json").read_text(encoding="utf-8"))
    assert e0["e0a_passed"] and e0["e0b_passed"]
    assert e0["e0b_max_abs_dq"] <= 5e-7
    assert e0["e0b_differing_greedy_states"] == []
    assert e0["prior_sha256_before"] == e0["prior_sha256_after"] == PRIOR_SHA256_V1  # a version-1 record
    assert all(r["match"] == "True" for r in _rows(RC / "e0a_reproduction.csv"))


# --------------------------------------------------------------------------------------------------
# Causal claims about advanced, recomputed from the raw outputs
# --------------------------------------------------------------------------------------------------


@needs_rc
def test_advanced_chain_numbers(runs: list[dict[str, str]]) -> None:
    prior = _sums([r for r in runs if r["experiment"] == "E1" and r["policy"] == "prior_guarded"])["advanced"]
    assert prior["needed"] == 5661
    assert prior["needed_harder"] / prior["needed"] == pytest.approx(0.9966, abs=1e-4)
    assert prior["keep_needed"] / prior["needed"] == pytest.approx(0.9823, abs=1e-4)
    # E2: D-055 changes the greedy action at 88.5 % of advanced decisions; D-048 at none
    d055 = _sums([r for r in runs if r["policy"] == "prior_gate_d055"])["advanced"]
    d048 = _sums([r for r in runs if r["policy"] == "prior_gate_d048"])["advanced"]
    assert d055["guard_changed"] / d055["decisions"] == pytest.approx(0.8855, abs=1e-4)
    assert d048["guard_changed"] == 0
    # E4: sigma 3 -> 5 counterfactual
    sw = [r for r in runs if r["policy"] == "prior counterfactual [precision_sd_deg]"]
    base = [r for r in runs if r["policy"] == "prior counterfactual [none]"]
    app = sum(_i(r, "appropriate") for r in sw) / sum(_i(r, "needed") for r in sw)
    app0 = sum(_i(r, "appropriate") for r in base) / sum(_i(r, "needed") for r in base)
    assert app == pytest.approx(0.792, abs=1e-3) and app - app0 == pytest.approx(0.774, abs=1e-3)
    # HS-3: decision-weighted share of other profiles' updates (pooled share is higher, 0.746)
    visits = _rows(RC / "e5_visits_advanced_states.csv")
    w = sum(int(r["advanced_needed_decisions_seed77"]) for r in visits)
    weighted = sum(float(r["share_other_profiles"]) * int(r["advanced_needed_decisions_seed77"]) for r in visits) / w
    assert weighted == pytest.approx(0.643, abs=1e-3)


@needs_rc
def test_e3_mixture_is_the_update_weighted_mean_of_profile_gains() -> None:
    reward = [r for r in _rows(RC / "e3_reward.csv") if r["reward"] == "training_spec_D050"]
    for m in _rows(RC / "e3_zone_mixture.csv"):
        gains = {r["profile"]: float(r["gain"]) for r in reward if r["state_index"] == m["state_index"]
                 and r["decision"] == m["decision"] and r["action"] == "DECREASE_ZONE"}
        mix = sum(float(m[f"update_share_{p}"]) * gains[p] for p in PROFILES if float(m[f"update_share_{p}"]) > 0)
        assert mix == pytest.approx(float(m["mixture_gain_DECREASE_ZONE"]), abs=2e-6)
    start = {r["action"]: float(r["gain"]) for r in reward if r["profile"] == "advanced" and r["difficulty"] == "2 1 1"
             and r["level"] == "HIGH" and r["decision"] == "1"}
    assert start["INCREASE_ANGLE"] == pytest.approx(-0.253, abs=1e-3)
    assert start["INCREASE_REPS"] == pytest.approx(-0.252, abs=1e-3)
    assert start["DECREASE_ZONE"] == pytest.approx(0.154, abs=1e-3)


@needs_rc
def test_ensemble_vs_members_and_gtrain_contrast(runs: list[dict[str, str]]) -> None:
    def adv(rows: list[dict[str, str]]) -> float:
        s = _sums(rows)["advanced"]
        return s["appropriate"] / s["needed"]

    b0 = {seed: adv([r for r in runs if r["policy"] == "B0" and r["checkpoint"] == "30000" and r["eval_gate"] == "both"
                     and r["train_seed"] == seed]) for seed in ("2026", "11", "12", "13", "14")}
    ens = adv([r for r in runs if r["policy"] == "ensemble deployed"])
    assert np.mean(list(b0.values())) == pytest.approx(0.105, abs=1e-3)
    assert ens == pytest.approx(0.011, abs=1e-3)
    # The member mean is dominated by one seed: 3 of 5 members are at or below 0.06.
    assert sum(v <= 0.06 for v in b0.values()) == 3
    gt = {seed: adv([r for r in runs if r["policy"] == "G-train" and r["checkpoint"] == "30000" and r["eval_gate"] == "both"
                     and r["train_seed"] == seed]) for seed in ("2026", "11", "12")}
    diffs = sorted(gt[s] - b0[s] for s in gt)
    assert len(diffs) == 3 and np.mean(diffs) == pytest.approx(0.123, abs=1e-3)
    # With 3 paired values the percentile bootstrap CI is the sample range (P(all three resampled = min) = 1/27 > 2.5 %).
    assert diffs[0] == pytest.approx(0.066, abs=1e-3) and diffs[-1] == pytest.approx(0.193, abs=1e-3)


@needs_rc
def test_gtrain_guarded_and_unguarded_evaluations_identical(runs: list[dict[str, str]]) -> None:
    gt = [r for r in runs if r["policy"] == "G-train"]
    cols = [c for c in gt[0] if c not in ("eval_gate", "label")]
    by: dict[tuple[str, ...], dict[str, tuple[str, ...]]] = defaultdict(dict)
    for r in gt:
        by[(r["train_seed"], r["checkpoint"], r["profile"], r["course"])][r["eval_gate"]] = tuple(r[c] for c in cols)
    assert by and all(len(v) == 2 and len(set(v.values())) == 1 for v in by.values())


# --------------------------------------------------------------------------------------------------
# Mechanism behind the G-train identity, on a fresh small guarded training (pretrain script, not the
# Developer's replicated loop)
# --------------------------------------------------------------------------------------------------


def _load_pretrain() -> ModuleType:
    spec = importlib.util.spec_from_file_location("alg003e_review_pretrain", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


REPRESENTATIVE_ACCURACY = {PerformanceLevel.LOW: 0.0, PerformanceLevel.MEDIUM: 0.75, PerformanceLevel.HIGH: 1.0}


def test_guarded_training_never_touches_blocked_pairs_so_unguarded_greedy_equals_guarded() -> None:
    pw = _load_pretrain()
    # Module globals set through the module namespace (same effect as attribute assignment; typed for pyright).
    vars(pw).update(SESSIONS_PER_PROFILE=40, SEED=2026)  # 2 courses per profile
    agent, _ = pw.pretrain("B", guard=True)
    q, counts = agent.q_table, agent.update_counts
    config = pw.training_config().difficulty
    space = ModelBStateSpace(config)
    guarded, plain = pw.make_gate(config, True), pw.make_gate(config, False)
    mismatches, non_positive = [], []
    for s in range(space.size):
        d, level = space.state_at(s)
        context = SafetyContext(completed_sets=1, last_target_accuracy=REPRESENTATIVE_ACCURACY[level])
        g = np.array([a in guarded.permitted_actions(d, context) for a in Action])
        v = np.array([a in plain.permitted_actions(d, context) for a in Action])
        assert g[Action.KEEP.value]  # KEEP (index 0) is never blocked
        blocked = v & ~g
        assert np.all(counts[s, blocked] == 0)
        assert np.all(q[s, blocked] == 0.0)  # still the initial value Q0 = 0
        if q[s, g].max() <= 0.0:
            non_positive.append(s)
        if agent.greedy_action(s, v) != agent.greedy_action(s, g):
            mismatches.append(s)
    # Sufficient condition (not a theorem): if max over permitted Q > 0 = Q(blocked), the greedy actions agree.
    # A mismatch is possible only where the best permitted value is <= 0 (e.g. untrained permitted pairs at a
    # LOW state of a very short run); the full 30,000-session G-train runs never reached such a state at evaluation.
    assert set(mismatches) <= set(non_positive)


# --------------------------------------------------------------------------------------------------
# Profile audit: table vs profiles.py, and two exact-kernel claims recomputed independently
# --------------------------------------------------------------------------------------------------


def test_profile_audit_markdown_table_matches_get_profile() -> None:
    text = (ROOT / "docs" / "PROFILE_AUDIT.md").read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if re.match(r"^\| [^|]+ \| `[a-z_]+` \|", line)]
    assert len(rows) == 13
    for line in rows:
        cells = [c.strip() for c in line.strip("|").split("|")]
        field = cells[1].strip("`")
        for name, cell in zip(PROFILES, cells[2:8]):
            assert float(cell) == pytest.approx(getattr(get_profile(name), field)), (field, name)
    identical = {f for f in ("noise_increase_at_full_fatigue", "quit_rate", "reach_capacity_deg")
                 if len({getattr(get_profile(p), f) for p in PROFILES}) == 1}
    assert identical == {"noise_increase_at_full_fatigue", "quit_rate"}
    assert "Tsiakas" in text and "doi" not in text.lower()  # only the source cited by S-B; no new reference


def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _p_high_keep_history(profile_name: str, theta: float, tau: float, reps: int, sets: int) -> list[float]:
    """Own kernel of patient.py: P(accuracy >= 0.9) per set under a KEEP history, integrated over C_n.

    Valid only where no quit can happen (strain <= s* on every repetition), which is asserted.
    """
    p = get_profile(profile_name)
    nodes, weights = np.polynomial.hermite_e.hermegauss(80)
    weights = weights / math.sqrt(2.0 * math.pi)
    out = np.zeros(sets)
    need = math.ceil(0.9 * reps - 1e-12)
    for x, w in zip(nodes, weights):
        c = p.reach_capacity_deg * math.exp(p.session_variability_sd * x)
        f = 0.0
        for j in range(sets):
            if j > 0:
                f *= 1.0 - p.recovery_between_sets
            pmf = np.array([1.0])
            for _ in range(reps):
                a_k = c * (1.0 - p.reach_loss_at_full_fatigue * f)
                d_k = theta / a_k
                if w > 1e-12:
                    assert max(0.0, d_k - 1.0) + f <= p.quit_strain_tolerance
                aim = min(theta, a_k)
                sd = p.precision_sd_deg * (1.0 + p.noise_increase_at_full_fatigue * f)
                hit = _phi((theta + tau - aim) / sd) - _phi((theta - tau - aim) / sd)
                pmf = np.convolve(pmf, [1.0 - hit, hit])
                f = min(1.0, f + p.fatigue_per_rep * d_k)
            out[j] += w * pmf[need:].sum()
    return list(out)


@needs_pa
def test_advanced_p_high_at_start_and_corner_independent_kernel() -> None:
    claims = {r["claim_id"]: json.loads(r["values"]) for r in _rows(PA / "claims.csv")}
    start = _p_high_keep_history("advanced", 90.0, 10.0, 5, 5)
    corner = _p_high_keep_history("advanced", 150.0, 5.0, 10, 5)
    assert start[0] == pytest.approx(0.995, abs=1e-3)
    assert np.allclose(start, claims["C-adv-2"]["p_high_2_1_1_sets1to5"], atol=1e-4)
    assert np.allclose(corner, claims["C-adv-2"]["p_high_4_0_3_sets1to5"], atol=1e-3)


@needs_pa
def test_gradually_improving_capacity_reaches_165() -> None:
    claims = {r["claim_id"]: json.loads(r["values"]) for r in _rows(PA / "claims.csv")}
    p = get_profile("gradually_improving")
    expected = [(p.reach_capacity_deg + p.improvement_per_session_deg * n) * math.exp(p.session_variability_sd ** 2 / 2) for n in range(20)]
    assert np.allclose(claims["C-gi-1"]["mean_capacity"], expected, atol=1e-3)
    assert p.reach_capacity_deg + p.improvement_per_session_deg * 19 == 165.0
    assert claims["C-fs-2"] == {"eligible": 60, "holds": 57, "strict": 48}
