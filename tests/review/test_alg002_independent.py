"""ALG-002 independent review tests (Reviewer, Cycle 1). SIMULATION-ONLY; nothing here is clinical.

Everything under test is checked against the Reviewer's OWN code:
- `_rv_update`: a pure-Python Q-Learning oracle (no import from backend.rl or the experiment modules);
- `_rv_value_iteration` and the environments E1, E2, E3 and E3-original, rebuilt from the PLAN 6.2 text
  and the E3 redesign recorded in IMPLEMENTATION.md 1.1 (not imported from experiments/);
- `tests/review/alg002_js_oracle_check.mjs`: a separate node helper with its own PRNG.
The developer's experiment modules are used only to RE-RUN a job (the code under test), never to compute
the expected value. Tests that read `results/alg002/**` (git-ignored) skip when the outputs are missing.
"""

from __future__ import annotations

import csv
import json
import math
import random
import shutil
import statistics
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "alg002"
JS_HELPER = ROOT / "tests" / "review" / "alg002_js_oracle_check.mjs"
GAMMA = 0.9
ALPHA = 0.1


# ----- the Reviewer's oracle ---------------------------------------------------------------------


def _rv_update(q: list[list[float]], s: int, a: int, r: float, s2: int, mask2: list[bool] | None,
               terminal: bool, alpha: float, gamma: float) -> float:
    """Q(s,a) += alpha * (y - Q(s,a)); y = r if terminal else r + gamma * max over mask2 of Q(s2, .)."""
    if terminal:
        y = r
    else:
        assert mask2 is not None
        y = r + gamma * max(v for v, m in zip(q[s2], mask2) if m)
    old = q[s][a]
    q[s][a] = old + alpha * (y - old)
    return y - old


def _agent(n_s: int, n_a: int, alpha: float, gamma: float, q0: float, seed: int = 0, eps: float = 0.0) -> QLearningAgent:
    return QLearningAgent(n_s, n_a, QLearningConfig(alpha, gamma, EpsilonSchedule(eps, 1.0, 0.0), q0), np.random.default_rng(seed))


def _random_sequence(seed: int, n_s: int, n_a: int, n: int, p_terminal: float) -> list[tuple]:
    """Transitions with a FRESH random next-state mask per transition (context-dependent masks, as the
    Model B guards produce), self-loops allowed, r in [-7, 9], kinds continue / terminal / truncated."""
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        s, a, s2 = rnd.randrange(n_s), rnd.randrange(n_a), rnd.randrange(n_s)
        r = rnd.uniform(-7.0, 9.0)
        u = rnd.random()
        terminal = u < p_terminal
        truncated = (not terminal) and u < p_terminal + 0.15
        mask = [rnd.random() < 0.5 for _ in range(n_a)]
        mask[rnd.randrange(n_a)] = True
        out.append((s, a, r, s2, None if terminal else mask, terminal, truncated))
    return out


# ----- 1. hand calculations (different from HC-1..HC-6) -----------------------------------------


def test_rv1_hand_sequence_exact() -> None:
    """RV-1. 3 states x 2 actions, Q0 = -2, alpha = 0.25, gamma = 0.75. All values dyadic, exact `==`.

    V1 (0,1, r=6,  s'=1 continue, M=[F,T]): y = 6 + .75(-2) = 4.5; d = 6.5; Q01 = -2 + 1.625 = -0.375
    V2 (1,1, r=-1, s'=0 truncated, M=[T,T]): V = max(-2, -0.375) = -0.375; y = -1.28125; d = 0.71875;
       Q11 = -2 + 0.1796875 = -1.8203125
    V3 (2,0, r=3,  s'=2 continue self-loop, M=[T,F]): y = 3 + .75(-2) = 1.5; d = 3.5; Q20 = -1.125
    V4 (0,0, r=-4, terminal): y = -4; d = -2; Q00 = -2.5
    V5 (0,1, r=0,  s'=2 continue, M=[F,T]; the forbidden Q20 = -1.125 is the larger entry):
       y = .75(-2) = -1.5; d = -1.125; Q01 = -0.375 - 0.28125 = -0.65625
       (unmasked max would give y = -0.84375 and Q01 = -0.4921875).
    """
    seq = [(0, 1, 6.0, 1, [False, True], False, False), (1, 1, -1.0, 0, [True, True], False, True),
           (2, 0, 3.0, 2, [True, False], False, False), (0, 0, -4.0, 2, None, True, False),
           (0, 1, 0.0, 2, [False, True], False, False)]
    agent = _agent(3, 2, 0.25, 0.75, -2.0)
    deltas = [agent.update(s, a, r, s2, None if m is None else np.array(m), terminal=t, truncated=tr) for s, a, r, s2, m, t, tr in seq]
    assert deltas == [6.5, 0.71875, 3.5, -2.0, -1.125]
    assert agent.q_table.tolist() == [[-2.5, -0.65625], [-2.0, -1.8203125], [-1.125, -2.0]]
    learner = _agent(3, 2, 0.25, 0.75, -2.0)
    for s, a, r, s2, m, t, tr in seq:
        learner.learn(s, a, r, s2, None if m is None else np.array(m), terminal=t, truncated=tr)
    assert learner.q_table.tolist() == agent.q_table.tolist()
    assert learner.update_counts.tolist() == [[1, 2], [0, 1], [1, 0]]
    assert learner.real_steps == 5


def test_rv2_terminal_gamma_one_dyadic_closed_form() -> None:
    """RV-2. Terminal pair, alpha = 0.5, gamma = 1, r = 3, Q0 = 1: Q_k = 3 - 2 * 0.5**k exactly (k <= 50)."""
    agent = _agent(1, 1, 0.5, 1.0, 1.0)
    for k in range(1, 51):
        agent.learn(0, 0, 3.0, 0, None, terminal=True, truncated=False)
        assert agent.q_table[0, 0] == 3.0 - 2.0 * 0.5**k


# ----- 2. oracle differential (Python and JS) ------------------------------------------------------


@pytest.mark.parametrize("alpha,gamma,q0,p_term", [(0.1, 0.9, 0.0, 0.2), (0.3, 0.95, 0.75, 0.2), (0.7, 1.0, -4.0, 0.35)])
def test_oracle_bit_equal_python(alpha: float, gamma: float, q0: float, p_term: float) -> None:
    seq = _random_sequence(int(alpha * 1000 + q0 * 7 + 13), 6, 4, 6000, p_term)
    oracle = [[q0] * 4 for _ in range(6)]
    agent = _agent(6, 4, alpha, gamma, q0)
    learner = _agent(6, 4, alpha, gamma, q0)
    for s, a, r, s2, m, t, tr in seq:
        d_rv = _rv_update(oracle, s, a, r, s2, m, t, alpha, gamma)
        d_ag = agent.update(s, a, r, s2, None if m is None else np.array(m), terminal=t, truncated=tr)
        learner.learn(s, a, r, s2, None if m is None else np.array(m), terminal=t, truncated=tr)
        assert d_ag == d_rv
    assert agent.q_table.tolist() == oracle
    assert learner.q_table.tolist() == oracle
    assert int(learner.update_counts.sum()) == learner.real_steps == len(seq)


def _node(mode: str, payload: dict) -> dict:
    raw = subprocess.run(["node", str(JS_HELPER), mode], input=json.dumps(payload), capture_output=True, text=True,
                         check=True, cwd=ROOT, timeout=120)
    return json.loads(raw.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_oracle_bit_equal_js_planning_zero() -> None:
    alpha, gamma, q0 = 0.3, 0.95, 0.75
    seq = _random_sequence(4242, 6, 4, 3000, 0.2)
    oracle = [[q0] * 4 for _ in range(6)]
    deltas = [_rv_update(oracle, s, a, r, s2, m, t, alpha, gamma) for s, a, r, s2, m, t, _ in seq]
    out = _node("replay", {"nS": 6, "nA": 4, "alpha": alpha, "gamma": gamma, "q0": q0,
                           "transitions": [list(x) for x in seq]})
    assert out["deltas"] == deltas
    assert out["q"] == oracle
    assert out["qLearn"] == oracle
    assert out["realSteps"] == len(seq)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_js_persistence_round_trip_independent() -> None:
    seq = _random_sequence(77, 6, 4, 800, 0.2)
    out = _node("persist", {"nS": 6, "nA": 4, "alpha": 0.1, "gamma": 0.9, "q0": 0.0, "transitions": [list(x) for x in seq]})
    assert out["maxDiff"] <= 5e-7
    assert out["idempotent"] is True
    assert out["realSteps"] == out["original"] == len(seq)


# ----- 3. epsilon-greedy with ties and exploration combined ------------------------------------------


def _selection_probabilities(row: list[float], mask: list[bool], eps: float) -> list[float]:
    allowed = [a for a, m in enumerate(mask) if m]
    best = max(row[a] for a in allowed)
    ties = [a for a in allowed if row[a] == best]
    return [(eps / len(allowed) + ((1 - eps) / len(ties) if a in ties else 0.0)) if mask[a] else 0.0 for a in range(len(row))]


ROW = [5.0, 2.0, 5.0, 9.0, -1.0, 0.0]
MASK = [True, True, True, False, True, True]  # forbidden index 3 holds the largest value


def test_epsilon_greedy_mixed_tie_statistics_python() -> None:
    """P(each of t tied maximisers) = (1-eps)/t + eps/k; P(other allowed) = eps/k; forbidden 0 (5 sigma)."""
    eps, n = 0.4, 50_000
    agent = _agent(1, 6, 0.1, 0.9, 0.0, seed=314159, eps=eps)
    agent.load_q_table(np.array([ROW]))
    counts = np.bincount([agent.select_action(0, np.array(MASK)) for _ in range(n)], minlength=6)
    probs = _selection_probabilities(ROW, MASK, eps)
    assert probs[0] == pytest.approx(0.38) and probs[1] == pytest.approx(0.08)
    for a, p in enumerate(probs):
        assert abs(counts[a] - n * p) <= 5 * math.sqrt(n * p * (1 - p)) + (0 if p else 0), (a, counts[a], n * p)
    assert counts[3] == 0
    assert agent.greedy_action(0, np.array(MASK)) == 0


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_epsilon_greedy_mixed_tie_statistics_js() -> None:
    eps, n = 0.4, 50_000
    out = _node("select", {"row": ROW, "mask": MASK, "epsilon": eps, "n": n, "seed": 2718})
    probs = _selection_probabilities(ROW, MASK, eps)
    for a, p in enumerate(probs):
        assert abs(out["counts"][a] - n * p) <= 5 * math.sqrt(n * p * (1 - p)), (a, out["counts"][a], n * p)
    assert out["counts"][3] == 0
    assert out["greedy"] == 0


def test_epsilon_schedule_values_and_decay_counter() -> None:
    sched = EpsilonSchedule(0.9, 0.9999, 0.0)
    for k in (0, 1, 300, 30_000):
        assert sched.value(k) == pytest.approx(0.9 * 0.9999**k, rel=1e-12)
    # finite total exploration: sum_k 0.9 * 0.9999**k = 0.9 / 1e-4 = 9000 (not GLIE)
    assert 0.9 / (1 - 0.9999) == pytest.approx(9000.0)
    agent = QLearningAgent(2, 2, QLearningConfig(0.1, 0.9, sched, 0.0), np.random.default_rng(1))
    for _ in range(300):
        agent.decay_epsilon()
    assert agent.epsilon == pytest.approx(0.9 * 0.9999**300) and agent.epsilon == pytest.approx(0.87340, abs=1e-5)


# ----- 4. the Reviewer's reference environments and value iteration ------------------------------


NX, NY = 4, 3
MOVES = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)]  # KEEP, X+, X-, Y+, Y-


def _u(x: int, y: int) -> float:
    return 1.0 - 0.25 * abs(x - 2) - 0.25 * abs(y - 1)


def _lattice() -> tuple[list[list[bool]], list[int]]:
    masks = []
    for s in range(NX * NY):
        x, y = divmod(s, NY)
        masks.append([0 <= x + dx < NX and 0 <= y + dy < NY for dx, dy in MOVES])
    masks[2 * NY + 2][4] = False  # Y- forbidden at (2, 2)
    return masks, [s for s in range(NX * NY) if s // NY <= 2]


def _rv_envs() -> dict[str, tuple[list[list[bool]], list[int], dict]]:
    """outcomes[(s, a)] = list of (p, mean reward, noise, next state, terminal)."""
    masks, dec = _lattice()
    e1: dict = {}
    e2: dict = {}
    for s in dec:
        x, y = divmod(s, NY)
        for a, (dx, dy) in enumerate(MOVES):
            if not masks[s][a]:
                continue
            x2, y2 = x + dx, y + dy
            s2 = x2 * NY + y2
            cost = 0.1 if a else 0.0
            e1[(s, a)] = [(1.0, -2.0, 0.0, s2, True)] if x2 == 3 else [(1.0, _u(x2, y2) - cost, 0.0, s2, False)]

            def land(t: int, p: float) -> list:
                tx, ty = divmod(t, NY)
                if tx == 3:
                    return [(p, -2.0, 0.0, t, True)]
                r = _u(tx, ty) - cost
                if tx == 2:
                    return [(0.05 * p, -2.0, 0.0, t, True), (0.95 * p, r, 0.5, t, False)]
                return [(p, r, 0.5, t, False)]
            e2[(s, a)] = land(s, 1.0) if a == 0 else land(s2, 0.8) + land(s, 0.2)
    p3 = {(0, 0): (0.8, 0.2, 0.0), (0, 1): (0.1, 0.2, 0.7), (1, 0): (0.5, 0.5, 0.0), (1, 1): (0.0, 0.3, 0.7), (2, 0): (0.6, 0.2, 0.2)}

    def e3(means: dict, term_r: float, cont_r: float) -> dict:
        out = {k: [(p, means[k], 0.5, j, False) for j, p in enumerate(ps) if p > 0] for k, ps in p3.items()}
        out[(2, 1)] = [(0.5, term_r, 0.5, 2, True), (0.5, cont_r, 0.5, 2, False)]
        return out
    m3 = [[True, True]] * 3
    hi, lo = 2.0, -1.5
    return {
        "E1": (masks, dec, e1),
        "E2": (masks, dec, e2),
        "E3": (m3, [0, 1, 2], e3({(0, 0): hi, (0, 1): lo, (1, 0): lo, (1, 1): hi, (2, 0): hi}, lo + GAMMA * hi / (1 - GAMMA), lo)),
        "E3-original": (m3, [0, 1, 2], e3({(0, 0): 1.0, (0, 1): 0.0, (1, 0): 0.2, (1, 1): 1.5, (2, 0): 2.0}, -1.0, 0.5)),
    }


def _rv_value_iteration(masks: list[list[bool]], outcomes: dict) -> dict:
    q = {k: 0.0 for k in outcomes}
    n_a = len(masks[0])

    def v(s: int) -> float:
        vals = [q[(s, a)] for a in range(n_a) if masks[s][a] and (s, a) in q]
        return max(vals) if vals else 0.0
    for _ in range(20_000):
        new = {k: sum(p * (r + (0.0 if t else GAMMA * v(s2))) for p, r, _, s2, t in outs) for k, outs in outcomes.items()}
        diff = max(abs(new[k] - q[k]) for k in q)
        q = new
        if diff < 1e-13:
            return q
    raise AssertionError("no convergence")


def _gap_sd_bound(masks: list[list[bool]], dec: list[int], outcomes: dict, q: dict) -> tuple[float, float, float]:
    n_a = len(masks[0])
    gaps = []
    for s in dec:
        vals = [q[(s, a)] for a in range(n_a) if masks[s][a]]
        best = max(vals)
        others = [x for x in vals if x < best - 1e-9]
        if others:
            gaps.append(best - max(others))
    sds = []
    for k, outs in outcomes.items():
        var = 0.0
        for p, r, noise, s2, t in outs:
            base = r + (0.0 if t else GAMMA * max(q[(s2, a)] for a in range(n_a) if masks[s2][a] and (s2, a) in q))
            for e in (-noise, noise):
                var += 0.5 * p * (base + e - q[k]) ** 2
        sds.append(math.sqrt(var))
    sd = max(sds)
    bound = 4 * ALPHA * sd / math.sqrt(1 - (1 - ALPHA * (1 - GAMMA)) ** 2)
    return min(gaps), sd, bound


def test_reference_envs_q_star_gap_and_bound() -> None:
    envs = _rv_envs()
    q1 = _rv_value_iteration(envs["E1"][0], envs["E1"][2])
    v1 = {s: max(q1[(s, a)] for a in range(5) if envs["E1"][0][s][a]) for s in envs["E1"][1]}
    hand = {(2, 1): 10.0, (1, 1): 9.9, (2, 0): 9.9, (1, 0): 9.56, (0, 1): 9.56, (1, 2): 9.56, (2, 2): 9.004, (0, 0): 9.004, (0, 2): 9.004}
    for (x, y), val in hand.items():
        assert v1[x * NY + y] == pytest.approx(val, abs=1e-9)
    g1, _, _ = _gap_sd_bound(*envs["E1"], q1)
    assert g1 == pytest.approx(0.1504, abs=1e-9)  # (2,2): X- 9.004 vs KEEP 8.8536
    assert q1[(8, 0)] == pytest.approx(8.8536, abs=1e-9)
    g3o, sd3o, b3o = _gap_sd_bound(*envs["E3-original"], _rv_value_iteration(envs["E3-original"][0], envs["E3-original"][2]))
    assert g3o == pytest.approx(0.2317, abs=1e-4) and b3o == pytest.approx(19.695, abs=1e-3) and g3o < 2 * b3o
    q3 = _rv_value_iteration(envs["E3"][0], envs["E3"][2])
    g3, sd3, b3 = _gap_sd_bound(*envs["E3"], q3)
    assert g3 == pytest.approx(3.5, abs=1e-9) and sd3 == pytest.approx(0.5, abs=1e-9)
    assert b3 == pytest.approx(1.41776, abs=1e-5) and g3 >= 2 * b3
    assert all(q3[(s, a)] == pytest.approx(20.0 if (s, a) in ((0, 0), (1, 1), (2, 0)) else 16.5, abs=1e-9) for s in range(3) for a in range(2))


@pytest.mark.skipif(not (RESULTS / "reference" / "config.json").exists(), reason="reference outputs not present")
def test_recorded_q_star_matches_reviewer_value_iteration() -> None:
    config = json.loads((RESULTS / "reference" / "config.json").read_text(encoding="utf-8"))
    for name, (masks, _, outcomes) in _rv_envs().items():
        q = _rv_value_iteration(masks, outcomes)
        recorded = config["environments"][name]["q_star"]
        assert len(recorded) == len(q)
        for key, val in recorded.items():
            s, a = map(int, key.split(","))
            assert val == pytest.approx(q[(s, a)], abs=1e-9), (name, key)


def _final_rows() -> dict[tuple[str, str, int], dict[str, str]]:
    with (RESULTS / "reference" / "final.csv").open(encoding="utf-8") as fh:
        return {(r["env"], r["condition"], int(r["seed"])): r for r in csv.DictReader(fh)}


@pytest.mark.skipif(not (RESULTS / "reference" / "final.csv").exists(), reason="reference outputs not present")
def test_truncation_as_terminal_bias_matches_reviewer_fixed_point() -> None:
    """Predict the ORACLE-TRUNC-AS-TERMINAL bias from the expected-update fixed point.

    EPS1 behaviour, uniform start over the 9 decision states, H = 10. p(s,a) = share of the visits of (s,a)
    that happen at the last step (then y = r instead of r + gamma V). Fixed point:
    Q(s,a) = r + gamma (1 - p(s,a)) V(s') for continuing transitions. Its mean signed error over the 35
    decision pairs is compared with the reported median of the 10 seeds.

    The mean-field fixed point is -3.458; the recorded median at alpha = 0.1 is -2.938. The gap (+0.52) is
    the maximisation bias of the noisy constant-alpha table (the random last-step flag gives target sd of
    about gamma V sqrt(p(1-p)) ~ 3): a Reviewer run of the same oracle with alpha = 0.02 (400 000 steps,
    seeds 0-1) gives -3.36 / -3.71 at the end, i.e. close to the fixed point. Tolerance 0.75 therefore.
    """
    masks, dec, outcomes = _rv_envs()["E1"]
    q_star = _rv_value_iteration(masks, outcomes)
    d = {s: 1.0 / len(dec) for s in dec}
    visits: dict = {k: [0.0] * 10 for k in outcomes}
    for t in range(10):
        nxt = {s: 0.0 for s in dec}
        for s, mass in d.items():
            allowed = [a for a in range(5) if masks[s][a]]
            for a in allowed:
                w = mass / len(allowed)
                visits[(s, a)][t] += w
                _, _, _, s2, term = outcomes[(s, a)][0]
                if not term:
                    nxt[s2] += w
        d = nxt
    p_last = {k: v[9] / sum(v) for k, v in visits.items()}
    q = {k: 0.0 for k in outcomes}
    for _ in range(5000):
        new = {}
        for k, outs in outcomes.items():
            _, r, _, s2, term = outs[0]
            new[k] = r if term else r + GAMMA * (1 - p_last[k]) * max(q[(s2, a)] for a in range(5) if masks[s2][a])
        q = new
    predicted = statistics.fmean(q[k] - q_star[k] for k in q)
    rows = _final_rows()
    measured = statistics.median(float(rows[("E1", "ORACLE-TRUNC-AS-TERMINAL", s)]["signed_err"]) for s in range(10))
    assert measured == pytest.approx(-2.94, abs=0.01)
    assert predicted == pytest.approx(-3.4579, abs=1e-3)
    assert predicted < measured < 0 and abs(predicted - measured) < 0.75, (predicted, measured)


# ----- 5. re-runs of the reference experiment (code under test), checked with the Reviewer's Q* -------


def _check_run(env: str, cond: str, seed: int) -> tuple[float, float, float]:
    from experiments import q_learning_validation as qv
    masks, dec, outcomes = _rv_envs()[env]
    q_star = _rv_value_iteration(masks, outcomes)
    start = time.perf_counter()
    res = qv.run_job(qv.Job(env, cond, seed, 2026, 100_000, 1000, False))
    seconds = time.perf_counter() - start
    q = res.final_q
    n_a = len(masks[0])
    err = max(abs(q[s][a] - q_star[(s, a)]) for s in dec for a in range(n_a) if masks[s][a])
    agree = 0
    for s in dec:
        vals = [q[s][a] if masks[s][a] else -math.inf for a in range(n_a)]
        g = vals.index(max(vals))
        v_star = max(q_star[(s, a)] for a in range(n_a) if masks[s][a])
        agree += q_star[(s, g)] >= v_star - 1e-9
    row = _final_rows()[(env, cond, seed)]
    assert res.curve[-1]["max_err"] == float(row["max_err"])  # bit-identical to the recorded run
    return err, agree / len(dec), seconds


@pytest.mark.skipif(not (RESULTS / "reference" / "final.csv").exists(), reason="reference outputs not present")
@pytest.mark.parametrize("env,cond,seed", [("E1", "GEN-0", 3), ("E1", "GEN-pess", 7), ("E3", "GEN-0", 2), ("E3", "EPS0.1-0", 5)])
def test_ra1_ra3_rerun_with_reviewer_q_star(env: str, cond: str, seed: int) -> None:
    err, agreement, _ = _check_run(env, cond, seed)
    assert agreement == 1.0
    if env == "E1":
        assert err < 1e-6  # RA-1
    else:
        assert err <= 1.4177624  # RA-3: B of the redesigned E3


@pytest.mark.skipif(not (RESULTS / "reference" / "final.csv").exists(), reason="reference outputs not present")
def test_slow_e2_seed_reruns_in_seconds_and_reproduces() -> None:
    """E2 EPS0.1-opt seed 4 took 10 138 s in the recorded run; it is not compute-bound."""
    _, _, seconds = _check_run("E2", "EPS0.1-opt", 4)
    assert seconds < 60.0


def test_ra4_style_replay_with_reviewer_oracle(monkeypatch: pytest.MonkeyPatch) -> None:
    """Record every `learn` call of a production run (E2 SCHED-0, seed 3, 30 000 steps), replay it through the
    Reviewer's oracle with the Reviewer's own masks, and require a bit-equal final table."""
    from experiments import q_learning_validation as qv
    calls: list[tuple] = []

    class Recording(QLearningAgent):
        def learn(self, state, action, reward, next_state, next_mask, *, terminal, truncated):  # noqa: ANN001
            calls.append((state, action, reward, next_state, None if next_mask is None else next_mask.tolist(), terminal))
            super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)

    monkeypatch.setattr(qv, "QLearningAgent", Recording)
    res = qv.run_job(qv.Job("E2", "SCHED-0", 3, 2026, 30_000, 1000, False))
    masks, _, _ = _rv_envs()["E2"]
    q = [[0.0] * 5 for _ in range(NX * NY)]
    for s, a, r, s2, m, t in calls:
        if not t:
            assert m == masks[s2]
        _rv_update(q, s, a, r, s2, masks[s2], t, ALPHA, GAMMA)
    assert len(calls) == 30_000
    assert q == res.final_q


# ----- 6. usefulness verdicts recomputed from the raw CSV ---------------------------------------------


def _cells() -> list[dict[str, str]]:
    with (RESULTS / "usefulness" / "cells.csv").open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _vals(cells: list[dict[str, str]], arm: str, budget: int, gate: str, profile: str, metric: str) -> list[float]:
    sel = sorted((c for c in cells if c["arm"] == arm and int(c["budget"]) == budget and c["gate"] == gate and c["profile"] == profile),
                 key=lambda c: int(c["seed"]))
    v = [float(c[metric]) for c in sel]
    return v * 5 if len(v) == 1 else v


def _rv_verdict(diffs: list[float], seed: int) -> str:
    rng = np.random.default_rng(seed)
    arr = np.array(diffs)
    means = arr[rng.integers(0, len(arr), size=(4000, len(arr)))].mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return "positive" if low > 0 else "negative" if high < 0 else "inconclusive"


@pytest.mark.skipif(not (RESULTS / "usefulness" / "cells.csv").exists(), reason="usefulness outputs not present")
def test_usefulness_verdicts_recomputed() -> None:
    cells = _cells()
    profiles = ["limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"]
    expected = {("QL-B", "guarded"): "not shown", ("QL-B", "unguarded"): "partly useful",
                ("QL-A", "unguarded"): "partly useful", ("QL-A", "guarded"): "not shown"}
    for (arm, gate), verdict in expected.items():
        def diff(metric: str, other: str, profile: str = "all", arm2: str | None = None) -> list[float]:
            a = _vals(cells, arm, 30000, gate, profile, metric)
            b = _vals(cells, arm2 or other, 30000 if arm2 else -1, gate, "limited" if arm2 else profile, metric)
            return [x - y for x, y in zip(a, b)]
        u1 = _rv_verdict(diff("completion", "random"), 1) == "positive" and _rv_verdict(diff("band_time", "random"), 2) == "positive"
        u2c = _rv_verdict(diff("completion", "fixed_start"), 3)
        u2 = u2c == "positive" or (u2c != "negative" and _rv_verdict(diff("band_time", "fixed_start"), 4) == "positive")
        u3 = all(_rv_verdict(diff("completion", "fixed_start", p), 5) != "negative" for p in profiles)
        u4 = _rv_verdict(diff("D_mean", "", "advanced", arm2=arm), 6) == "positive"
        got = "learns a useful policy under this simulator" if u1 and u2 and u3 and u4 else "partly useful" if u1 and u2 else "not shown"
        assert got == verdict, (arm, gate, u1, u2, u3, u4)


@pytest.mark.skipif(not (RESULTS / "usefulness" / "cells.csv").exists(), reason="usefulness outputs not present")
def test_sc1_recomputed_budget_zero_equals_fixed_start() -> None:
    """Budget-0 QL cells (all-zero Q, lowest-index ties = KEEP) equal a fresh fixed_start evaluation (6 courses)."""
    from experiments import q_learning_usefulness as qu
    cells = _cells()
    for guarded in (True, False):
        counts, _ = qu.evaluate(qu.Player("fixed_start"), guarded, qu.FULL.profiles, 6, 20, 2026)
        for profile in qu.FULL.profiles:
            fresh = qu.metrics_of(counts[profile])
            for arm in ("QL-B", "QL-A"):
                for metric in ("completion", "band_time", "D_mean", "appropriate_all", "above90"):
                    expected = fresh[metric]
                    assert expected is not None
                    for v in _vals(cells, arm, 0, "guarded" if guarded else "unguarded", profile, metric):
                        assert v == pytest.approx(float(expected), abs=1e-12), (arm, profile, metric)


# ----- 7. R-12 and the sweep reading ------------------------------------------------------------------


@pytest.mark.skipif(not (RESULTS / "r12" / "results.json").exists(), reason="r12 outputs not present")
def test_r12a_advanced_rerun_and_rule() -> None:
    """Re-run E-R12a for `advanced`; with n = 3 courses the percentile CI is [min, max] of the 3 course diffs."""
    from experiments import q_learning_usefulness as qu
    out = qu.task_r12a(("advanced", 0, 2026, qu.FULL))
    cells = out["cells"]

    def mean_of(c: dict) -> float:
        return statistics.fmean(x["mean_step_reward"] for x in c["courses"])
    low = max((c for c in cells if c["difficulty"][0] <= 2), key=mean_of)
    high = max((c for c in cells if c["difficulty"][0] >= 3), key=mean_of)
    diffs = [h["mean_step_reward"] - lo["mean_step_reward"] for h, lo in zip(high["courses"], low["courses"])]
    recorded = json.loads((RESULTS / "r12" / "results.json").read_text(encoding="utf-8"))
    adv = recorded["r12a"]["advanced"]
    assert list(low["difficulty"]) == adv["best_low_angle"] and list(high["difficulty"]) == adv["best_high_angle"]
    assert statistics.fmean(diffs) == pytest.approx(adv["difference"], abs=1e-12)
    assert len(diffs) == 3
    assert adv["ci"][0] == pytest.approx(min(diffs), abs=1e-12) and adv["ci"][1] == pytest.approx(max(diffs), abs=1e-12)
    assert min(diffs) <= 0 < max(diffs)  # rule (i) fires because one course of three is not > 0
    assert recorded["classification"] == "(i) reward / Phase 4"
    assert recorded["r12b_seeds_above90_guarded"] == 1


@pytest.mark.skipif(not (RESULTS / "sweep" / "sweep.csv").exists(), reason="sweep outputs not present")
def test_sweep_reading_follows_rule() -> None:
    with (RESULTS / "sweep" / "sweep.csv").open(encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["setting"] != "default"]
    assert len(rows) == 10
    keys = ("completion_verdict", "band_time_verdict", "appropriate_feasible_verdict")
    dominating = [r["setting"] for r in rows if sum(r[k] == "positive" for k in keys) >= 2 and not any(r[k] == "negative" for k in keys)]
    assert dominating == []
    negatives = sorted(r["setting"] for r in rows if any(r[k] == "negative" for k in keys))
    # alpha = 0.05 is negative on completion too; P2.8 of the Part 2 draft omits it from its list (R-6).
    assert negatives == sorted(["alpha=0.05", "gamma=0.99", "eps=const0.05", "eps=0.9*0.999^k", "Q0=+50", "Q0=-62.5"])
