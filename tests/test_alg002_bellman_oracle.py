"""ALG-002: Bellman update of `QLearningAgent` by hand, against an independent oracle, kinds, masks, numerics.

PLAN 5.1 (HC-1..HC-6), 5.2 (oracle differential), 5.3 (terminal / truncated / continue), 5.4 (masks) and
5.10 (numerical stability). Existing coverage that is cited, not repeated: H1-H7 in tests/test_q_learning.py,
runner-level terminal/truncated semantics in tests/test_mdp_episode_semantics.py (ALG-001), R1-R4 in
tests/test_reference_mdp_learning.py.

The update under test (spec EQ1, alpha and gamma as given):
    y = r                                       if terminal
    y = r + gamma * max_{a' in M(s')} Q(s', a') otherwise (continue or truncated)
    Q(s, a) <- Q(s, a) + alpha * (y - Q(s, a)),  delta = y - Q(s, a)
"""

import json
import math
import warnings
from pathlib import Path

import numpy as np
import pytest

from backend.core.performance import simulation_example_performance_config
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig
from experiments.mdp_validation import guard_mask
from experiments.q_learning_usefulness import pretrain_module, train, training_config, valid_masks
from experiments.q_learning_validation import oracle_update

ROOT = Path(__file__).resolve().parents[1]


def agent(n_states: int, n_actions: int, alpha: float, gamma: float, q0: float, seed: int = 0) -> QLearningAgent:
    """An agent with non-default settings (so a hard-coded default cannot pass)."""
    return QLearningAgent(n_states, n_actions, QLearningConfig(alpha, gamma, EpsilonSchedule(0.0), q0), np.random.default_rng(seed))


def mask(*bits: int) -> np.ndarray:
    """Boolean mask from 0/1 values."""
    return np.array([bool(b) for b in bits])


# ----- HC-1: a dyadic sequence, exact equality ------------------------------------------------------------

M0, M1 = mask(1, 0, 0), mask(1, 0, 1)
HC1 = [  # (s, a, r, s', next mask, terminal, truncated, expected delta, expected new Q(s, a))
    (0, 0, -2.0, 1, M1, False, False, -2.5, -0.25),  # V(1) = max(Q[1,0], Q[1,2]) = 1 -> y = -2 + 0.5 = -1.5
    (1, 2, 4.0, 0, None, True, False, 3.0, 2.5),  # terminal: y = 4
    (1, 0, 1.0, 0, M0, False, False, -0.125, 0.9375),  # masked V(0) = Q[0,0] = -0.25 -> y = 0.875
    (0, 0, 0.0, 1, M1, False, True, 1.5, 0.5),  # truncated bootstraps: V(1) = max(0.9375, 2.5) -> y = 1.25
    (1, 2, 4.0, 0, None, True, False, 1.5, 3.25),  # terminal again: 2.5 + 0.5 * 1.5
]


@pytest.mark.parametrize("method", ["update", "learn"])
def test_hc1_dyadic_sequence_exact(method: str) -> None:
    """HC-1: Q0 = 1, alpha = gamma = 0.5. Every value is dyadic, so `==` is required; one entry changes per step."""
    ag = agent(2, 3, 0.5, 0.5, 1.0)
    for s, a, r, s2, m, terminal, truncated, delta, new in HC1:
        before = ag.q_table
        result = getattr(ag, method)(s, a, r, s2, m, terminal=terminal, truncated=truncated)
        if method == "update":
            assert result == delta
        after = ag.q_table
        assert after[s, a] == new
        changed = np.argwhere(after != before)
        assert changed.tolist() == [[s, a]]
    assert ag.q_table.tolist() == [[0.5, 1.0, 1.0], [0.9375, 1.0, 3.25]]
    if method == "learn":
        assert ag.update_counts.tolist() == [[2, 0, 0], [1, 0, 2]] and ag.real_steps == 5
    else:
        assert ag.update_counts.sum() == 0 and ag.real_steps == 0


def test_hc1_contrasts_unmasked_max_and_truncation_as_terminal() -> None:
    """U3 with an unmasked max would read Q[0,1] = 1 (y = 1.5, Q = 1.25); U4 as terminal would give y = 0, Q = -0.125."""
    ag = agent(2, 3, 0.5, 0.5, 1.0)
    for s, a, r, s2, m, terminal, truncated, _, _ in HC1[:2]:
        ag.update(s, a, r, s2, m, terminal=terminal, truncated=truncated)
    assert ag.td_target(1.0, 0, M0, terminal=False, truncated=False) == 0.875
    assert ag.td_target(1.0, 0, mask(1, 1, 1), terminal=False, truncated=False) == 1.5
    ag.update(1, 0, 1.0, 0, M0, terminal=False, truncated=False)
    assert ag.td_target(0.0, 1, M1, terminal=True, truncated=False) == 0.0
    assert ag.td_target(0.0, 1, M1, terminal=False, truncated=True) == 1.25


def test_hc2_self_loop_closed_form() -> None:
    """HC-2: s' = s, r = 1: Q_{k+1} = 0.1 + 0.99 Q_k, so Q_k = 10 (1 - 0.99^k) (contraction 1 - alpha (1 - gamma))."""
    ag = agent(1, 1, 0.1, 0.9, 0.0)
    m = mask(1)
    values = []
    for _ in range(2000):
        ag.update(0, 0, 1.0, 0, m, terminal=False, truncated=False)
        values.append(ag.q_table[0, 0])
    assert values[0] == pytest.approx(0.1, abs=1e-15) and values[1] == pytest.approx(0.199, abs=1e-15)
    assert values[2] == pytest.approx(0.29701, abs=1e-15)
    assert values[99] == pytest.approx(6.33967659, abs=1e-8)
    for k, v in enumerate(values, start=1):
        assert abs(v - 10 * (1 - 0.99**k)) <= 1e-10


def test_hc3_terminal_only_closed_form() -> None:
    """HC-3: terminal r = 5: Q_k = 5 (1 - 0.9^k); Q_10 = 3.2566077995."""
    ag = agent(1, 1, 0.1, 0.9, 0.0)
    for k in range(1, 11):
        ag.update(0, 0, 5.0, 0, None, terminal=True, truncated=False)
        assert abs(ag.q_table[0, 0] - 5 * (1 - 0.9**k)) <= 1e-10
    assert ag.q_table[0, 0] == pytest.approx(3.2566077995, abs=1e-10)


@pytest.mark.parametrize("order, qa, qb", [("BA", 0.009, 0.1), ("AB", 0.0, 0.1)])
def test_hc4_online_order_dependence(order: str, qa: float, qb: float) -> None:
    """HC-4: A -> B (r = 0, continue), B terminal (r = 1). The update reads the CURRENT table (online)."""
    ag = agent(2, 1, 0.1, 0.9, 0.0)
    for step in order:
        if step == "A":
            ag.update(0, 0, 0.0, 1, mask(1), terminal=False, truncated=False)
        else:
            ag.update(1, 0, 1.0, 0, None, terminal=True, truncated=False)
    assert ag.q_table[0, 0] == pytest.approx(qa, abs=1e-15) and ag.q_table[1, 0] == pytest.approx(qb, abs=1e-15)


@pytest.mark.parametrize("terminal, truncated", [(False, False), (False, True), (True, False)])
def test_hc5_alpha_one_gamma_zero_is_replacement(terminal: bool, truncated: bool) -> None:
    """HC-5: alpha = 1, gamma = 0: Q(s, a) equals the reward of the last update exactly, for every kind."""
    ag = agent(2, 2, 1.0, 0.0, 7.0)
    for r in (3.25, -1.5, 0.0, 12.0):
        ag.update(0, 1, r, 1, None if terminal else mask(1, 1), terminal=terminal, truncated=truncated)
        assert ag.q_table[0, 1] == r


def test_hc6_terminal_target_ignores_and_does_not_validate_the_mask() -> None:
    """HC-6 (characterisation, not a defect): terminal returns r before the mask is checked."""
    ag = agent(2, 3, 0.1, 0.9, 0.0)
    assert ag.td_target(2.5, 1, np.zeros(3, dtype=bool), terminal=True, truncated=False) == 2.5
    assert ag.td_target(2.5, 1, None, terminal=True, truncated=False) == 2.5


# ----- oracle differential ---------------------------------------------------------------------------------


@pytest.mark.parametrize("alpha, gamma, q0", [(0.1, 0.9, 0.0), (0.5, 0.5, 1.0), (1.0, 0.0, -3.0), (0.1, 1.0, 0.0)])
def test_update_is_bit_equal_to_the_independent_oracle(alpha: float, gamma: float, q0: float) -> None:
    """10 000 random transitions (7 x 5, self-loops included, kinds 0.6/0.2/0.2): every delta and entry equal (`==`)."""
    rng = np.random.default_rng([2002, int(alpha * 10), int(gamma * 10)])
    masks = np.ones((7, 5), dtype=bool)
    masks[:, 1:] = rng.random((7, 4)) < 0.6
    ag = agent(7, 5, alpha, gamma, q0)
    oracle = [[q0] * 5 for _ in range(7)]
    mask_lists = masks.tolist()
    for _ in range(10_000):
        s = int(rng.integers(7))
        a = int(rng.choice(np.flatnonzero(masks[s])))
        s2 = int(rng.integers(7))
        r = float(rng.uniform(-10, 10))
        u = rng.random()
        terminal, truncated = bool(u < 0.2), bool(0.2 <= u < 0.4)
        d1 = ag.update(s, a, r, s2, None if terminal else masks[s2], terminal=terminal, truncated=truncated)
        d2 = oracle_update(oracle, s, a, r, s2, None if terminal else mask_lists[s2], terminal, truncated, alpha, gamma)
        assert d1 == d2
    assert ag.q_table.tolist() == oracle


# ----- kinds and masks -------------------------------------------------------------------------------------


def test_continue_and_truncated_targets_agree_terminal_is_r() -> None:
    ag = agent(3, 3, 0.3, 0.8, 2.0)
    m = mask(1, 0, 1)
    cont = ag.td_target(1.0, 2, m, terminal=False, truncated=False)
    assert cont == ag.td_target(1.0, 2, m, terminal=False, truncated=True) == 1.0 + 0.8 * 2.0
    assert ag.td_target(1.0, 2, m, terminal=True, truncated=False) == 1.0
    with pytest.raises(ValueError):
        ag.td_target(1.0, 2, m, terminal=True, truncated=True)
    with pytest.raises(ValueError):
        ag.td_target(1.0, 2, None, terminal=False, truncated=True)


def test_selection_never_returns_a_forbidden_action_even_with_the_largest_value() -> None:
    rng = np.random.default_rng(55)
    for eps in (0.0, 0.3, 1.0):
        ag = QLearningAgent(1, 7, QLearningConfig(0.1, 0.9, EpsilonSchedule(eps)), np.random.default_rng(int(eps * 10)))
        for _ in range(1000):
            m = rng.random(7) < 0.5
            if not m.any():
                m[int(rng.integers(7))] = True
            q = rng.normal(size=(1, 7))
            q[0, ~m] = 1e6  # forbidden entries hold the largest values
            ag.load_q_table(q)
            assert m[ag.select_action(0, m)]
            assert m[ag.greedy_action(0, m)]


def test_forbidden_entry_never_enters_a_target_and_single_and_empty_masks() -> None:
    ag = agent(2, 3, 0.1, 0.9, 0.0)
    q = np.array([[0.0, 0.0, 0.0], [1.0, 1e6, 2.0]])
    ag.load_q_table(q)
    assert ag.td_target(0.0, 1, mask(1, 0, 1), terminal=False, truncated=False) == 0.9 * 2.0
    assert ag.td_target(0.0, 1, mask(1, 1, 1), terminal=False, truncated=False) == 0.9 * 1e6  # contrast
    assert ag.td_target(0.0, 1, mask(1, 0, 0), terminal=False, truncated=False) == 0.9 * 1.0  # single action
    for eps in (0.0, 1.0):
        single = QLearningAgent(2, 3, QLearningConfig(0.1, 0.9, EpsilonSchedule(eps)), np.random.default_rng(3))
        single.load_q_table(q)
        assert all(single.select_action(1, mask(0, 0, 1)) == 2 for _ in range(50))
    with pytest.raises(ValueError):
        ag.select_action(0, mask(0, 0, 0))
    with pytest.raises(ValueError):
        ag.td_target(0.0, 1, mask(0, 0, 0), terminal=False, truncated=False)


def test_runner_never_updates_a_pair_outside_the_guarded_mask() -> None:
    """200 Model B sessions with the guarded gate: every updated pair lies in guard_mask(difficulty, p) (D-048/D-055)."""
    from experiments.q_learning_usefulness import make_gate
    from backend.training.model_b_runner import run_episode_model_b
    from backend.training.runner import make_streams
    from backend.simulation.patient import SyntheticPatient
    from backend.simulation.profiles import PROFILE_NAMES, get_profile
    from backend.rl.q_learning import spec_example_config
    from dataclasses import replace

    config = training_config()
    space = ModelBStateSpace(config.difficulty)
    streams = make_streams(31)
    ag = QLearningAgent(space.size, 7, spec_example_config(), streams.exploration)
    gate = make_gate(True)
    perf = simulation_example_performance_config()
    for k in range(200):
        patient = SyntheticPatient(get_profile(PROFILE_NAMES[k % 6]), streams.patient)
        run_episode_model_b(ag, patient, gate, replace(config), perf, k, continue_across_sessions=True)
    counts = ag.update_counts
    allowed = np.array([guard_mask(*space.state_at(i), config.difficulty) for i in range(space.size)])
    assert counts.sum() > 0
    assert counts[~allowed].sum() == 0


# ----- numerical stability ---------------------------------------------------------------------------------


@pytest.mark.parametrize("q0", [0.0, 100.0, -100.0])
def test_invariant_interval_holds(q0: float) -> None:
    """For alpha in (0, 1] every Q stays in [L, U], L = min(Q0, r_min, r_min/(1-gamma)), U = max(Q0, r_max, r_max/(1-gamma)).

    Proof: a terminal target is r in [L, U]; a bootstrapped target is r + gamma V with V in [L, U], and
    r_min + gamma L >= L because L <= r_min / (1 - gamma) (same for U); the update is a convex combination.
    200 000 random updates per Q0, checked every 1000 steps.
    """
    r_min, r_max, gamma = -6.25, 5.0, 0.9
    low, high = min(q0, r_min, r_min / (1 - gamma)), max(q0, r_max, r_max / (1 - gamma))
    rng = np.random.default_rng(int(q0) + 1000)
    ag = agent(6, 4, 0.1, gamma, q0)
    m = np.ones(4, dtype=bool)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for i in range(200_000):
            u = rng.random()
            terminal = bool(u < 0.2)
            ag.update(int(rng.integers(6)), int(rng.integers(4)), float(rng.uniform(r_min, r_max)), int(rng.integers(6)),
                      None if terminal else m, terminal=terminal, truncated=bool(0.2 <= u < 0.4))
            if i % 1000 == 999:
                q = ag.q_table
                assert np.isfinite(q).all() and q.min() >= low and q.max() <= high


def test_committed_prior_lies_in_the_reward_interval() -> None:
    reward = pretrain_module().reward_config()
    assert (reward.min_total, reward.max_total) == (-6.25, 5.0)  # ALG-001A section 1.1
    prior = np.array(json.loads((ROOT / "docs" / "js" / "model" / "dyna_q_prior.json").read_text(encoding="utf-8"))["q"])
    assert prior.min() >= reward.min_total / (1 - 0.9) and prior.max() <= reward.max_total / (1 - 0.9)


def test_large_rewards_finite_then_overflow_raises_and_keeps_the_entry() -> None:
    ag = agent(1, 1, 0.1, 0.9, 0.0)
    m = mask(1)
    for _ in range(100):
        ag.update(0, 0, 1e300, 0, m, terminal=False, truncated=False)
    assert np.isfinite(ag.q_table).all()
    big = agent(1, 1, 0.1, 0.9, 0.0)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        big.update(0, 0, 1.7e308, 0, m, terminal=False, truncated=False)
        first = big.q_table[0, 0]
        assert first == 0.1 * 1.7e308
        with pytest.raises(FloatingPointError):
            big.update(0, 0, 1.7e308, 0, m, terminal=False, truncated=False)
    assert big.q_table[0, 0] == first


def test_long_model_b_run_stays_finite_and_bounded() -> None:
    """2000 mixture sessions (1920 = 16 rounds of 6 x 20) of pure Q-Learning Model B: Q in [-62.5, 50]."""
    checkpoints, _ = train("B", 2026, "QL-B", 77, (1920,), pretrain_module().PROFILE_NAMES, 20)
    q = checkpoints[-1].q
    assert np.isfinite(q).all() and q.min() >= -62.5 and q.max() <= 50.0
    assert math.isclose(checkpoints[-1].real_steps, float(checkpoints[-1].counts.sum()))
    assert (checkpoints[-1].counts[~valid_masks("B")] == 0).all()
