"""ALG-003 Cycle 1 independent review tests (Reviewer).

Written from PLAN.md §4.2 / §4.3.5 and the Dyna-Q algorithm itself, not from the Developer's tests:

- an independent tabular Dyna-Q oracle (plain NumPy, none of the project's agent classes) that replays a real
  Model B course recorded from the runner, for LAST_OBSERVATION, ALL_OUTCOMES and the empirical model;
- the (1 - alpha)^(1 + K) identity and its binomial mean derived exactly (not by Monte Carlo), and the
  alpha_eff table of the Part 3 draft;
- the empirical model as a maximum-likelihood estimate, including the mask-in-key change (N-1);
- n = 0 equal to Q-Learning bit for bit on a course;
- JS/Python parity of the planning sequence (node, skipped without node);
- recomputation of reported numbers from results/alg003/raw.pkl (skipped when the git-ignored results are absent);
- R-1: the pre-registered decision rules must react to the overall verdict strings that `overall_verdict` returns.

alpha = 0.1, gamma = 0.9 are the experimental values of `spec_example_config`. All values are [SIM]; nothing here is
clinical.
"""

import copy
import json
import math
import pickle
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import fields, replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from backend.core.performance import simulation_example_performance_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS
from backend.rl.model_b import ModelBStateSpace
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import make_streams
from experiments.empirical_dyna import EmpiricalDynaQAgent
from experiments.q_learning_usefulness import final_state, make_gate, training_config

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "alg003"
RAW = RESULTS / "raw.pkl"
NODE = shutil.which("node")
JS_REVIEW = ROOT / "tests" / "review" / "alg003_js_review.mjs"
ALPHA, GAMMA = 0.1, 0.9

Step = tuple[int, int, float, int, np.ndarray | None, bool, bool]


# ----------------------------------------------------------------------------------------------------------
# Independent oracle
# ----------------------------------------------------------------------------------------------------------


def _td(q: np.ndarray, s: int, a: int, r: float, s2: int, mask: np.ndarray | None, terminal: bool) -> None:
    y = r if terminal else r + GAMMA * float(np.max(q[s2][mask]))
    q[s, a] = q[s, a] + ALPHA * (y - q[s, a])


def oracle_dyna(q0: np.ndarray, steps: list[Step], n: int, rng: np.random.Generator, kind: str) -> tuple[np.ndarray, int]:
    """Tabular Dyna-Q from the algorithm: direct update, model update, n uniform planning updates over pairs.

    kind: 'last' (overwrite), 'all' (append, draw one stored outcome), 'emp' (counts per distinct outcome key,
    draw j uniform in [0, N) and take the key whose cumulative interval contains j, keys in first-seen order).
    """
    q = q0.copy()
    pairs: list[tuple[int, int]] = []
    model: dict[tuple[int, int], Any] = {}
    planned = 0
    for s, a, r, s2, mask, terminal, truncated in steps:
        _td(q, s, a, r, s2, mask, terminal)
        stored = None if terminal or mask is None else mask.copy()
        out = (r, s2, stored, terminal, truncated)
        if (s, a) not in model:
            pairs.append((s, a))
            model[(s, a)] = [] if kind == "all" else {} if kind == "emp" else None
        if kind == "last":
            model[(s, a)] = out
        elif kind == "all":
            model[(s, a)].append(out)
        else:
            k = (r, s2, terminal, truncated, None if stored is None else tuple(bool(x) for x in stored))
            entry = model[(s, a)].get(k)
            model[(s, a)][k] = [out, 1] if entry is None else [entry[0], entry[1] + 1]
        for _ in range(n):
            ps, pa = pairs[int(rng.integers(len(pairs)))]
            stored_model = model[(ps, pa)]
            if kind == "last":
                o = stored_model
            elif kind == "all":
                o = stored_model[int(rng.integers(len(stored_model)))]
            else:
                j = int(rng.integers(sum(c for _, c in stored_model.values())))
                for o, c in stored_model.values():
                    if j < c:
                        break
                    j -= c
            _td(q, ps, pa, o[0], o[1], o[2], o[3])
            planned += 1
    return q, planned


class _Log:
    def __init__(self) -> None:
        self.steps: list[Step] = []


def _wrap_learn(agent: QLearningAgent, log: _Log) -> None:
    original = agent.learn

    def learn(state: int, action: int, reward: float, next_state: int, next_mask: np.ndarray | None, *, terminal: bool,
              truncated: bool) -> None:
        log.steps.append((state, action, float(reward), next_state, None if next_mask is None else next_mask.copy(), terminal,
                          truncated))
        original(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)

    vars(agent)["learn"] = learn  # instance attribute shadows the method; only recording is added


def _course(agent: QLearningAgent, profile: str, seed: int, sessions: int, guarded: bool) -> None:
    config = training_config()
    gate = make_gate(guarded)
    perf = simulation_example_performance_config()
    patient = SyntheticPatient(get_profile(profile), make_streams(seed).patient)
    state = config.initial_state
    for k in range(sessions):
        log, _ = run_episode_model_b(agent, patient, gate, replace(config, initial_state=state), perf, k, continue_across_sessions=True)
        state = final_state(log, state)


def _config() -> QLearningConfig:
    return replace(spec_example_config(), epsilon=EpsilonSchedule(0.3))


@pytest.mark.parametrize(
    ("kind", "n", "profile", "guarded"),
    [("last", 100, "limited", True), ("last", 5, "variable", False), ("all", 10, "fatigue_sensitive", True), ("emp", 10, "advanced", False),
     ("emp", 20, "gradually_improving", True)],
)
def test_project_agent_matches_independent_oracle_on_a_recorded_model_b_course(kind: str, n: int, profile: str, guarded: bool) -> None:
    space = ModelBStateSpace(training_config().difficulty)
    streams = make_streams(4242)
    if kind == "emp":
        agent: QLearningAgent = EmpiricalDynaQAgent(space.size, NUMBER_OF_ACTIONS, _config(), n, streams.exploration, streams.planning)
    else:
        model_kind = ModelKind.LAST_OBSERVATION if kind == "last" else ModelKind.ALL_OUTCOMES
        agent = DynaQAgent(space.size, NUMBER_OF_ACTIONS, _config(), DynaQConfig(n, model_kind), streams.exploration, streams.planning)
    q0 = np.random.default_rng(7).normal(0.0, 3.0, size=(space.size, NUMBER_OF_ACTIONS))
    agent.load_q_table(q0)
    planning_clone = copy.deepcopy(streams.planning)
    log = _Log()
    _wrap_learn(agent, log)
    _course(agent, profile, 4242, 25, guarded)
    assert len(log.steps) > 50
    assert any(st[6] for st in log.steps), "the course must contain truncated (D-052) steps"
    q_oracle, planned = oracle_dyna(q0, log.steps, n, planning_clone, kind)
    assert planned == agent.planning_updates == n * len(log.steps)
    np.testing.assert_allclose(agent.q_table, q_oracle, rtol=0.0, atol=1e-12)
    # planning generator advanced exactly as the oracle's copy
    assert planning_clone.bit_generator.state == streams.planning.bit_generator.state


def test_n0_equals_q_learning_bit_for_bit_on_a_course() -> None:
    space = ModelBStateSpace(training_config().difficulty)
    qs, explore_states, planning_states = [], [], []
    for factory in ("ql", "last", "all", "emp"):
        st = make_streams(99)
        before = copy.deepcopy(st.planning.bit_generator.state)
        if factory == "ql":
            agent: QLearningAgent = QLearningAgent(space.size, NUMBER_OF_ACTIONS, _config(), st.exploration)
        elif factory == "emp":
            agent = EmpiricalDynaQAgent(space.size, NUMBER_OF_ACTIONS, _config(), 0, st.exploration, st.planning)
        else:
            kind = ModelKind.LAST_OBSERVATION if factory == "last" else ModelKind.ALL_OUTCOMES
            agent = DynaQAgent(space.size, NUMBER_OF_ACTIONS, _config(), DynaQConfig(0, kind), st.exploration, st.planning)
        _course(agent, "fatigue_sensitive", 99, 30, True)
        qs.append(agent.q_table.copy())
        explore_states.append(st.exploration.bit_generator.state)
        planning_states.append(st.planning.bit_generator.state == before)
    assert all(np.array_equal(qs[0], q) for q in qs[1:])
    assert all(s == explore_states[0] for s in explore_states[1:])
    assert all(planning_states)


# ----------------------------------------------------------------------------------------------------------
# (1 - alpha)^(1 + K): exact derivation
# ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("m", "n"), [(1, 37), (3, 37), (7, 100), (4, 0)])
def test_fixed_target_contraction_with_replayed_k(m: int, n: int) -> None:
    agent = DynaQAgent(10, 2, QLearningConfig(ALPHA, GAMMA, EpsilonSchedule(1.0), 0.0), DynaQConfig(n), np.random.default_rng(1),
                       np.random.default_rng(2))
    for p in range(m - 1):
        agent.learn(p, 1, -2.0 + p, p, None, terminal=True, truncated=False)
    q_before = np.full((10, 2), 4.0)
    agent.load_q_table(q_before)
    clone = copy.deepcopy(agent._planning_rng)  # noqa: SLF001 - review replays the private planning stream
    k = sum(int(clone.integers(m)) == m - 1 for _ in range(n))
    agent.learn(9, 0, 1.5, 9, None, terminal=True, truncated=False)
    assert math.isclose(agent.q_table[9, 0] - 1.5, (1 - ALPHA) ** (1 + k) * (4.0 - 1.5), rel_tol=1e-12)


@pytest.mark.parametrize("m", [1, 2, 5, 10, 50, 200])
@pytest.mark.parametrize("n", [0, 1, 5, 10, 20, 50, 100])
def test_binomial_mean_closed_form_and_alpha_eff_table(m: int, n: int) -> None:
    p = 1.0 / m
    exact = math.fsum(math.comb(n, k) * p**k * (1 - p) ** (n - k) * (1 - ALPHA) ** (1 + k) for k in range(n + 1))
    assert math.isclose(exact, (1 - ALPHA) * (1 - ALPHA / m) ** n, rel_tol=1e-9)
    table = {  # Part 3 draft §3.5 (IMPLEMENTATION.md Cycle 1), 3 decimals
        1: (0.100, 0.190, 0.469, 0.686, 0.891, 0.995, 1.000), 2: (0.100, 0.145, 0.304, 0.461, 0.677, 0.931, 0.995),
        5: (0.100, 0.118, 0.187, 0.265, 0.399, 0.672, 0.881), 10: (0.100, 0.109, 0.144, 0.186, 0.264, 0.456, 0.671),
        50: (0.100, 0.102, 0.109, 0.118, 0.135, 0.186, 0.263), 200: (0.100, 0.100, 0.102, 0.105, 0.109, 0.122, 0.144),
    }
    reported = table[m][(0, 1, 5, 10, 20, 50, 100).index(n)]
    # 1e-3, not 5e-4: three cells are double-rounded in the draft (0.187, 0.456, 0.105 vs 0.1865, 0.4555, 0.1045; R-5)
    assert abs((1 - exact) - reported) <= 1e-3


# ----------------------------------------------------------------------------------------------------------
# Empirical model = maximum-likelihood estimate (mask in the key)
# ----------------------------------------------------------------------------------------------------------


def test_empirical_model_counts_are_the_mle_and_masks_split_keys() -> None:
    agent = EmpiricalDynaQAgent(6, 3, QLearningConfig(ALPHA, GAMMA, EpsilonSchedule(1.0), 0.0), 0, np.random.default_rng(3),
                                np.random.default_rng(4))
    m1, m2 = np.array([True, True, False]), np.array([True, False, False])
    data = [(1.0, 2, m1, False, False)] * 5 + [(1.0, 2, m2, False, False)] * 3 + [(0.0, 3, None, True, False)] * 2 + [(1.0, 2, m1, False, True)] * 4
    order = np.random.default_rng(5).permutation(len(data))
    for i in order:
        r, s2, mask, term, trunc = data[i]
        agent.learn(0, 1, r, s2, mask, terminal=term, truncated=trunc)
    counts = dict(agent.model_counts(0, 1))
    expected = {(1.0, 2, False, False, (True, True, False)): 5, (1.0, 2, False, False, (True, False, False)): 3,
                (0.0, 3, True, False, None): 2, (1.0, 2, False, True, (True, True, False)): 4}
    assert counts == expected
    for key in expected:
        _, _, mask, term, _ = agent.model_entry(0, 1, key)
        assert (mask is None) == term
        if mask is not None:
            assert tuple(bool(x) for x in mask) == key[4] and not mask.flags.writeable
    # draws from planning: frequencies -> counts / N (chi-square, 3 dof, alpha 1e-4 critical value 21.108)
    n_total, draws = sum(expected.values()), 28000
    clone = copy.deepcopy(agent._planning_rng)  # noqa: SLF001
    hits = dict.fromkeys(expected, 0)
    keys = list(counts)  # first-observation order
    for _ in range(draws):
        clone.integers(1)  # the pair draw (m = 1)
        j = int(clone.integers(n_total))
        for key in keys:
            if j < counts[key]:
                hits[key] += 1
                break
            j -= counts[key]
    chi2 = sum((hits[k] - draws * c / n_total) ** 2 / (draws * c / n_total) for k, c in expected.items())
    assert chi2 < 21.108, chi2
    assert agent.distinct_outcomes() == 4


def test_mask_key_is_invisible_when_masks_are_a_function_of_the_next_state() -> None:
    """With one mask per s' (one gate), keying by the mask changes nothing: planning equals ALL_OUTCOMES' empirical draw."""
    cfg = QLearningConfig(ALPHA, GAMMA, EpsilonSchedule(1.0), 0.0)
    emp = EmpiricalDynaQAgent(8, 3, cfg, 7, np.random.default_rng(10), np.random.default_rng(11))
    allo = DynaQAgent(8, 3, cfg, DynaQConfig(7, ModelKind.ALL_OUTCOMES), np.random.default_rng(10), np.random.default_rng(11))
    rng = np.random.default_rng(12)
    mask_of = {s2: np.array([True, bool(s2 % 2), bool(s2 % 3)]) for s2 in range(8)}
    for _ in range(300):
        s, a, s2 = int(rng.integers(8)), int(rng.integers(3)), int(rng.integers(8))
        r = float(rng.normal())  # continuous: every outcome distinct
        term = bool(rng.random() < 0.1)
        for agent in (emp, allo):
            agent.learn(s, a, r, s2, None if term else mask_of[s2], terminal=term, truncated=False)
    assert np.array_equal(emp.q_table, allo.q_table)


# ----------------------------------------------------------------------------------------------------------
# JS / Python planning parity and the C-9 validation (node)
# ----------------------------------------------------------------------------------------------------------


def _node(args: list[str], stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    assert NODE is not None
    return subprocess.run([NODE, str(JS_REVIEW), *args], cwd=ROOT, input=stdin, capture_output=True, text=True, encoding="utf-8",
                          timeout=300)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_js_planning_sequence_matches_the_oracle_given_the_same_uniform_draws() -> None:
    rng = np.random.default_rng(2026)
    n_states, n_actions, n = 12, 4, 9
    q0 = rng.normal(0.0, 2.0, size=(n_states, n_actions))
    steps: list[Step] = []
    for _ in range(60):
        s, a, s2 = int(rng.integers(n_states)), int(rng.integers(n_actions)), int(rng.integers(n_states))
        kind = int(rng.integers(3))  # 0 continue, 1 terminal, 2 truncated
        mask = rng.random(n_actions) < 0.6
        mask[int(rng.integers(n_actions))] = True
        steps.append((s, a, float(np.round(rng.normal(), 6)), s2, None if kind == 1 else mask, kind == 1, kind == 2))
    draws = rng.random(n * len(steps)).tolist()
    trace = {"nStates": n_states, "nActions": n_actions, "alpha": ALPHA, "gamma": GAMMA, "n": n, "q0": q0.tolist(), "draws": draws,
             "steps": [[s, a, r, s2, None if m is None else m.tolist(), t, tr] for s, a, r, s2, m, t, tr in steps]}
    proc = _node(["parity"], json.dumps(trace))
    assert proc.returncode == 0, proc.stderr
    js = json.loads(proc.stdout)
    # oracle with the same uniforms: index = floor(u * m), as rl.js `_randInt`
    q = q0.copy()
    pairs: list[tuple[int, int]] = []
    model: dict[tuple[int, int], tuple[float, int, np.ndarray | None, bool]] = {}
    it = iter(draws)
    for s, a, r, s2, mask, term, _tr in steps:
        _td(q, s, a, r, s2, mask, term)
        if (s, a) not in model:
            pairs.append((s, a))
        model[(s, a)] = (r, s2, None if term else mask, term)
        for _ in range(n):
            ps, pa = pairs[math.floor(next(it) * len(pairs))]
            o = model[(ps, pa)]
            _td(q, ps, pa, o[0], o[1], o[2], o[3])
    np.testing.assert_allclose(np.array(js["q"]), q, rtol=0.0, atol=1e-12)
    assert js["planningUpdates"] == n * len(steps) and js["drawsUsed"] == len(draws)


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_js_c9_validation_accepts_every_agent_a_real_session_stores() -> None:
    proc = _node(["sessions"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads(proc.stdout.strip().splitlines()[-1])
    assert report["documents"] >= 400 and report["rejected"] == 0
    assert report["terminalRows"] > 0 and report["truncatedRows"] > 0 and report["continuingRows"] > 0
    assert report["sameAsFromJSON"] == report["documents"]
    assert report["corruptRejected"] and report["nullStillLoads"] and report["fallbackNotSaved"]


# ----------------------------------------------------------------------------------------------------------
# Recomputation from the git-ignored results (skipped when absent)
# ----------------------------------------------------------------------------------------------------------

needs_raw = pytest.mark.skipif(not RAW.exists(), reason="results/alg003/raw.pkl not present (git-ignored)")


def _raw() -> dict[str, Any]:
    with RAW.open("rb") as f:
        return pickle.load(f)


def _ratio(a: float, b: float) -> float | None:
    return a / b if b else None


def _boot(values: list[float], seed: int) -> tuple[float, float, float]:
    v = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    means = v[rng.integers(0, len(v), size=(4000, len(v)))].mean(axis=1)
    return float(v.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


@needs_raw
def test_e4_numbers_recomputed_from_raw() -> None:
    e4 = _raw()["e4"]
    assert len(e4) == 180 and {r["profile"] for r in e4} == set(json.loads((RESULTS / "config.json").read_text("utf-8"))["settings"]["profiles"])

    def online(key: str, metric: str) -> list[float]:
        return [x for r in e4 if (x := r["learners"][key]["k"][20]["online"][metric]) is not None]

    assert round(float(np.mean(online("ql", "appropriate_all"))), 3) == 0.668
    assert round(float(np.mean(online("last_n100", "appropriate_all"))), 3) == 0.476
    assert round(float(np.mean(online("ql", "completion"))), 3) == 0.996
    assert round(float(np.mean(online("last_n100", "completion"))), 3) == 0.979

    def improve(key: str, num: str, den: str) -> list[float]:
        out = []
        for r in e4:
            a = _ratio(r["learners"][key]["k"][20]["eval"]["counts"][num], r["learners"][key]["k"][20]["eval"]["counts"][den])
            b = _ratio(r["prior_eval"]["counts"][num], r["prior_eval"]["counts"][den])
            if a is not None and b is not None:
                out.append(a - b)
        return out

    m, lo, hi = _boot(improve("last_n100", "completed", "sessions"), 1)
    assert (round(m, 3), abs(lo + 0.010) < 0.002, abs(hi + 0.003) < 0.002) == (-0.006, True, True), (m, lo, hi)
    m, lo, hi = _boot(improve("last_n100", "appropriate", "needed"), 2)
    assert round(m, 3) == -0.366 and abs(lo + 0.423) < 0.01 and abs(hi + 0.313) < 0.01, (m, lo, hi)
    assert hi < 0  # favourable on no primary: the second branch of H0 (c) holds with an independent bootstrap
    # H6: retention (all states) at k = 1, last_n100 - ql, paired by patient
    d = [r["learners"]["last_n100"]["k"][1]["retention_all"] - r["learners"]["ql"]["k"][1]["retention_all"] for r in e4]
    m, lo, hi = _boot(d, 3)
    assert hi < 0 and round(m, 4) == -0.0020
    # safety (E7) recomputed: no violations in any E4 learner
    assert all(r["learners"][k]["outside_permitted"] == 0 and r["learners"][k]["guard_violations"] == 0 for r in e4 for k in r["learners"])


@needs_raw
def test_best_budget_means_recomputed_from_raw() -> None:
    raw = _raw()
    rows = {(r["condition"], r["family"]): r for r in _csv(RESULTS / "best_budget.csv")}
    e4 = raw["e4"]
    means = {}
    for n in (0, 1, 5, 10, 20, 50, 100):
        key = "ql" if n == 0 else f"last_n{n}"
        means[n] = float(np.mean([x for r in e4 if (x := r["learners"][key]["k"][20]["online"]["appropriate_all"]) is not None]))
    reported = json.loads(rows[("E4 online appropriate_all@k20", "last")]["means"])
    assert all(abs(means[n] - reported[str(n)]) < 1e-12 for n in means)
    assert max(means, key=lambda n: means[n]) == 0
    # The ENV-C/emp row: every emp budget has no finite mean, so "best n = 0" is ql by construction (N-2).
    env_c = json.loads(rows[("E1 ENV-C adaptation steps (a)", "emp")]["means"])
    assert env_c["0"] is not None and all(env_c[str(n)] is None for n in (1, 5, 10, 20, 50, 100))
    # ENV-D: n = 50 vs 100 differ only at the 1e-12 floor
    env_d = json.loads(rows[("E1 ENV-D RMS@T1000 (a)", "last")]["means"])
    assert env_d["50"] < 1e-11 and env_d["100"] < 1e-11


def _csv(path: Path) -> list[dict[str, str]]:
    import csv

    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _settings(dv: Any) -> Any:
    cfg = json.loads((RESULTS / "config.json").read_text("utf-8"))["settings"]
    return dv.Settings(**{f.name: tuple(v) if isinstance(v := cfg[f.name], list) else v for f in fields(dv.Settings)})


def _analyse_with(monkeypatch: pytest.MonkeyPatch, paired: Callable[..., dict[str, Any]] | None) -> dict[str, Any]:
    from experiments import dyna_validation as dv

    if paired is not None:
        monkeypatch.setattr(dv, "paired", paired)
    return dv.analyse(_raw(), _settings(dv), 2026)["hypotheses"]


@needs_raw
@pytest.mark.filterwarnings("ignore:Mean of empty slice:RuntimeWarning")  # N-3, disclosed by the Developer
def test_r1_decision_rules_react_when_every_paired_comparison_is_favourable(monkeypatch: pytest.MonkeyPatch) -> None:
    """R-1. Force every paired comparison to be 'positive' (CI > 0). Then every `overall` verdict is favourable, so by
    the pre-registered rules H3 must read 'improves' for every n, and H0 (b) must list every n < 100 (each n is
    favourable vs n = 100 on both primaries). The analysis compares the overall strings with 'positive'/'negative',
    which `overall_verdict` never returns ('favourable'/'unfavourable'), so these branches are dead."""

    def always_positive(a: Any, b: Any, master: int, experiment: int, *labels: object) -> dict[str, Any]:
        return {"mean": 1.0, "low": 0.5, "high": 1.5, "n": 10, "verdict": "positive"}

    h = _analyse_with(monkeypatch, always_positive)
    assert all(h["H3"]["cells"][n][m]["overall"] == "favourable" for n in h["H3"]["cells"] for m in h["H3"]["cells"][n])
    assert set(h["H3"]["verdict_per_n"].values()) == {"improves"}
    assert h["H0"]["b_smaller_n_favourable_vs_n100"] == [1, 5, 10, 20, 50]


@needs_raw
@pytest.mark.filterwarnings("ignore:Mean of empty slice:RuntimeWarning")  # N-3, disclosed by the Developer
def test_h0_verdict_unchanged_when_the_overall_strings_are_read_correctly(monkeypatch: pytest.MonkeyPatch) -> None:
    """With the overall verdict strings mapped to what the rules expect, the reported verdicts do not change:
    H0 rejected only through (c); (a) and (b) do not hold; H3 and H4 inconclusive."""
    from experiments import analysis
    from experiments import dyna_validation as dv

    def mapped(cells: Any, fav: str, unf: str) -> str:
        r = analysis.overall_verdict(cells, fav, unf)
        return {"favourable": fav, "unfavourable": unf}.get(r, r)

    monkeypatch.setattr(dv, "overall_verdict", mapped)
    h = dv.analyse(_raw(), _settings(dv), 2026)["hypotheses"]
    assert h["H0"] == {"verdict": "rejected", "a_last100_unfavourable_vs_ql_E2": False, "b_smaller_n_favourable_vs_n100": [],
                       "c_E4_condition": True, "support_condition": False}
    assert set(h["H3"]["verdict_per_n"].values()) == {"inconclusive"}
    assert {h["H4"][f]["verdict"] for f in ("last", "emp")} == {"inconclusive"}
