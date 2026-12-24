"""Tests of the tabular Q-Learning agent (backend/rl/q_learning.py). All values are experimental."""

import numpy as np
import pytest

from backend.rl.q_learning import (
    EpsilonSchedule,
    QLearningAgent,
    QLearningConfig,
    spec_example_config,
)

ABS = 1e-12


def make_agent(
    n_states: int = 3,
    n_actions: int = 3,
    *,
    alpha: float = 0.1,
    gamma: float = 0.9,
    epsilon: EpsilonSchedule | None = None,
    q0: float = 0.0,
    seed: int = 0,
) -> QLearningAgent:
    config = QLearningConfig(alpha, gamma, epsilon or EpsilonSchedule(0.0), q0)
    return QLearningAgent(n_states, n_actions, config, np.random.default_rng(seed))


def mask(*flags: bool) -> np.ndarray:
    return np.array(flags, dtype=bool)


# --- hand-calculated example H1-H7 (PLAN section 4.5) ---------------------------------------------

M0 = mask(True, True, False)
M1 = mask(True, True, True)
M2 = mask(True, False, True)
MASKS = np.stack([M0, M1, M2])
MASK_OF = {0: M0, 1: M1, 2: M2}

# name, s, a, r, s', terminal, truncated, V(s') used (None if unused), target y, delta, new Q(s, a)
HAND_EXAMPLE = [
    ("H1", 0, 1, 2.0, 1, False, False, 0.0, 2.0, 2.0, 0.2),
    ("H2", 1, 0, 1.0, 0, False, False, 0.2, 1.18, 1.18, 0.118),
    ("H3", 2, 0, -1.0, 2, False, False, 0.0, -1.0, -1.0, -0.1),
    ("H4", 2, 2, -2.0, 2, False, False, 0.0, -2.0, -2.0, -0.2),
    ("H5", 1, 2, 0.5, 2, False, False, -0.1, 0.41, 0.41, 0.041),
    ("H6", 0, 0, 3.0, 1, True, False, None, 3.0, 3.0, 0.3),
    ("H7", 0, 1, 1.0, 1, False, True, 0.118, 1.1062, 0.9062, 0.29062),
]


def run_hand_example(agent: QLearningAgent) -> None:
    for name, s, a, r, s2, terminal, truncated, _, target, delta, new_q in HAND_EXAMPLE:
        next_mask = None if terminal else MASK_OF[s2]
        y = agent.td_target(r, s2, next_mask, terminal=terminal, truncated=truncated)
        assert y == pytest.approx(target, abs=ABS), name
        before = agent.q_table
        returned_delta = agent.update(s, a, r, s2, next_mask, terminal=terminal, truncated=truncated)
        assert returned_delta == pytest.approx(delta, abs=ABS), name
        assert agent.q_table[s, a] == pytest.approx(new_q, abs=ABS), name
        changed = np.argwhere(agent.q_table != before)
        assert changed.tolist() in ([[s, a]],), name  # I-1: exactly one entry changes
        # update() does not count; learn() is what counts (checked below)
        assert agent.real_steps == 0


def test_hand_example_h1_to_h7_exact_with_update_and_td_target() -> None:
    agent = make_agent()
    run_hand_example(agent)
    expected = [[0.3, 0.29062, 0.0], [0.118, 0.0, 0.041], [-0.1, 0.0, -0.2]]
    assert np.allclose(agent.q_table, expected, rtol=0, atol=ABS)
    assert agent.q_table[2, 1] == 0.0  # masked entry never touched: exactly Q0
    assert agent.update_counts.sum() == 0  # update() leaves the counters alone
    assert agent.planning_updates == 0


def test_hand_example_with_learn_counters_and_greedy_policy() -> None:
    agent = make_agent()
    for _, s, a, r, s2, terminal, truncated, *_ in HAND_EXAMPLE:
        agent.learn(s, a, r, s2, None if terminal else MASK_OF[s2], terminal=terminal, truncated=truncated)
    expected = [[0.3, 0.29062, 0.0], [0.118, 0.0, 0.041], [-0.1, 0.0, -0.2]]
    assert np.allclose(agent.q_table, expected, rtol=0, atol=ABS)
    assert agent.update_counts.tolist() == [[1, 2, 0], [1, 0, 1], [1, 0, 1]]
    assert agent.real_steps == 7
    assert agent.planning_updates == 0
    assert agent.greedy_policy(MASKS).tolist() == [0, 0, 0]  # 0.3 > 0.29062; 0.118 max; -0.1 > -0.2
    assert agent.greedy_action(0, M0) == 0
    assert agent.greedy_action(2, M2) == 0


def test_hand_example_contrast_unmasked_max_would_differ_at_h5() -> None:
    """H5 with an UNMASKED max would read Q(2,1) = 0 and give 0.05, not 0.041."""
    agent = make_agent()
    for _, s, a, r, s2, terminal, truncated, *_ in HAND_EXAMPLE[:4]:
        agent.learn(s, a, r, s2, MASK_OF[s2], terminal=terminal, truncated=truncated)
    all_true = mask(True, True, True)
    assert agent.td_target(0.5, 2, all_true, terminal=False, truncated=False) == pytest.approx(0.5, abs=ABS)
    assert agent.td_target(0.5, 2, M2, terminal=False, truncated=False) == pytest.approx(0.41, abs=ABS)
    unmasked = make_agent()
    for _, s, a, r, s2, terminal, truncated, *_ in HAND_EXAMPLE[:4]:
        unmasked.learn(s, a, r, s2, all_true, terminal=terminal, truncated=truncated)
    unmasked.learn(1, 2, 0.5, 2, all_true, terminal=False, truncated=False)
    assert unmasked.q_table[1, 2] == pytest.approx(0.05, abs=ABS)


def test_hand_example_contrast_h6_bootstrapped_and_h7_terminal() -> None:
    agent = make_agent()
    for _, s, a, r, s2, terminal, truncated, *_ in HAND_EXAMPLE[:5]:
        agent.learn(s, a, r, s2, MASK_OF[s2], terminal=terminal, truncated=truncated)
    # H6 as a normal step would bootstrap: y = 3 + 0.9 * 0.118 = 3.1062 -> Q(0,0) = 0.31062
    assert agent.td_target(3.0, 1, M1, terminal=False, truncated=False) == pytest.approx(3.1062, abs=ABS)
    agent.learn(0, 0, 3.0, 1, None, terminal=True, truncated=False)
    assert agent.q_table[0, 0] == pytest.approx(0.3, abs=ABS)  # not 0.31062
    # H7 as a terminal step would give y = 1: Q(0,1) = 0.2 + 0.1 * 0.8 = 0.28
    assert agent.td_target(1.0, 1, M1, terminal=True, truncated=False) == pytest.approx(1.0, abs=ABS)
    agent.learn(0, 1, 1.0, 1, M1, terminal=False, truncated=True)
    assert agent.q_table[0, 1] == pytest.approx(0.29062, abs=ABS)  # not 0.28


# --- epsilon schedule ---------------------------------------------------------------------------


def test_epsilon_schedule_values() -> None:
    schedule = EpsilonSchedule(0.9, 0.9999, 0.0)
    assert schedule.value(0) == 0.9
    assert schedule.value(2) == pytest.approx(0.899820009, abs=1e-12)
    assert schedule.value(30000) == pytest.approx(0.9 * 0.9999**30000, abs=1e-12)
    assert schedule.value(30000) == pytest.approx(0.0448, abs=1e-3)
    assert EpsilonSchedule(0.5).value(10**6) == 0.5  # constant by default
    assert EpsilonSchedule(0.5, 0.5, 0.2).value(10) == 0.2  # floor


def test_agent_epsilon_follows_decay_count() -> None:
    agent = make_agent(epsilon=EpsilonSchedule(0.9, 0.5, 0.1))
    assert agent.epsilon == 0.9 and agent.decay_count == 0
    agent.decay_epsilon()
    agent.decay_epsilon()
    assert agent.decay_count == 2
    assert agent.epsilon == pytest.approx(0.225, abs=ABS)


def test_spec_example_config_uses_specification_values() -> None:
    config = spec_example_config()
    assert config.learning_rate == 0.1 and config.discount == 0.9 and config.initial_q == 0.0
    assert config.epsilon == EpsilonSchedule(0.9, 0.9999, 0.0)


# --- validation (nothing is clamped) ------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs, error",
    [
        (dict(initial=1.5), ValueError),
        (dict(initial=-0.1), ValueError),
        (dict(initial=float("nan")), ValueError),
        (dict(initial=True), TypeError),
        (dict(initial="0.5"), TypeError),
        (dict(initial=0.5, decay_factor=0.0), ValueError),
        (dict(initial=0.5, decay_factor=1.5), ValueError),
        (dict(initial=0.5, minimum=0.6), ValueError),
        (dict(initial=0.5, minimum=-0.1), ValueError),
        (dict(initial=0.5, minimum=float("inf")), ValueError),
        (dict(initial=10**400), ValueError),
    ],
)
def test_invalid_epsilon_schedule(kwargs: dict, error: type[Exception]) -> None:
    with pytest.raises(error):
        EpsilonSchedule(**kwargs)


def test_epsilon_schedule_value_rejects_bad_counts() -> None:
    schedule = EpsilonSchedule(0.5)
    for bad, error in ((-1, ValueError), (1.0, TypeError), (True, TypeError)):
        with pytest.raises(error):
            schedule.value(bad)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int decay count must be rejected


@pytest.mark.parametrize(
    "alpha, gamma, q0, error",
    [
        (0.0, 0.9, 0.0, ValueError),
        (1.1, 0.9, 0.0, ValueError),
        (float("nan"), 0.9, 0.0, ValueError),
        (0.1, -0.1, 0.0, ValueError),
        (0.1, 1.1, 0.0, ValueError),
        (0.1, 0.9, float("inf"), ValueError),
        (0.1, 0.9, float("nan"), ValueError),
        (True, 0.9, 0.0, TypeError),
        (0.1, "0.9", 0.0, TypeError),
        (0.1, 0.9, None, TypeError),
    ],
)
def test_invalid_config(alpha: object, gamma: object, q0: object, error: type[Exception]) -> None:
    with pytest.raises(error):
        QLearningConfig(alpha, gamma, EpsilonSchedule(0.1), q0)  # pyright: ignore[reportArgumentType]  # invalid-input: parametrized non-real learning parameters must be rejected


def test_config_boundaries_are_accepted_and_epsilon_type_checked() -> None:
    QLearningConfig(1.0, 0.0, EpsilonSchedule(0.0))
    QLearningConfig(1e-9, 1.0, EpsilonSchedule(1.0))
    with pytest.raises(TypeError):
        QLearningConfig(0.1, 0.9, 0.1)  # pyright: ignore[reportArgumentType]  # invalid-input: a float is not an EpsilonSchedule


def test_invalid_agent_construction() -> None:
    config, rng = spec_example_config(), np.random.default_rng(0)
    for n_states, n_actions, error in (
        (0, 3, ValueError), (3, 0, ValueError), (-1, 3, ValueError),
        (True, 3, TypeError), (3, 2.0, TypeError), ("3", 3, TypeError),
    ):
        with pytest.raises(error):
            QLearningAgent(n_states, n_actions, config, rng)  # pyright: ignore[reportArgumentType]  # invalid-input: parametrized non-int table sizes must be rejected
    with pytest.raises(TypeError):
        QLearningAgent(3, 3, config, np.random.RandomState(0))  # pyright: ignore[reportArgumentType]  # invalid-input: a legacy RandomState is not a Generator
    with pytest.raises(TypeError):
        QLearningAgent(3, 3, "config", rng)  # pyright: ignore[reportArgumentType]  # invalid-input: a string is not a QLearningConfig


def test_invalid_state_action_mask_reward_flags() -> None:
    agent = make_agent()
    ok = M1
    for bad, error in ((3, IndexError), (-1, IndexError), (1.0, TypeError), (True, TypeError), (None, TypeError)):
        with pytest.raises(error):
            agent.select_action(bad, ok)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int state index must be rejected
        with pytest.raises(error):
            agent.learn(bad, 0, 1.0, 0, ok, terminal=False, truncated=False)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int state index must be rejected
        with pytest.raises(error):
            agent.learn(0, bad, 1.0, 0, ok, terminal=False, truncated=False)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int action index must be rejected
        with pytest.raises(error):
            agent.learn(0, 0, 1.0, bad, ok, terminal=False, truncated=False)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int next-state index must be rejected
    bad_masks = (
        (np.array([1, 1, 1]), TypeError),  # not bool
        ([True, True, True], TypeError),  # not an ndarray
        (mask(True, True), ValueError),  # wrong shape
        (np.ones((3, 1), dtype=bool), ValueError),
        (mask(False, False, False), ValueError),  # empty mask
    )
    for bad_mask, error in bad_masks:
        with pytest.raises(error):
            agent.select_action(0, bad_mask)  # pyright: ignore[reportArgumentType]  # invalid-input: a mask that is not a bool ndarray must be rejected
        with pytest.raises(error):
            agent.greedy_action(0, bad_mask)  # pyright: ignore[reportArgumentType]  # invalid-input: a mask that is not a bool ndarray must be rejected
        with pytest.raises(error):
            agent.learn(0, 0, 1.0, 1, bad_mask, terminal=False, truncated=False)  # pyright: ignore[reportArgumentType]  # invalid-input: a next mask that is not a bool ndarray must be rejected
    for reward, error in (
        (True, TypeError), ("1", TypeError), (None, TypeError),
        (float("nan"), ValueError), (float("inf"), ValueError), (-float("inf"), ValueError), (10**400, ValueError),
    ):
        with pytest.raises(error):
            agent.learn(0, 0, reward, 1, ok, terminal=False, truncated=False)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-real reward must be rejected
    for flags in (dict(terminal=1, truncated=False), dict(terminal=False, truncated=None)):
        with pytest.raises(TypeError):
            agent.learn(0, 0, 1.0, 1, ok, **flags)  # pyright: ignore[reportArgumentType]  # invalid-input: non-bool terminal/truncated flags must be rejected
    assert agent.real_steps == 0 and agent.update_counts.sum() == 0  # failed calls changed nothing
    assert (agent.q_table == 0).all()


def test_greedy_policy_validation() -> None:
    agent = make_agent()
    for bad, error in (
        (np.ones((3, 3)), TypeError),
        (np.ones((2, 3), dtype=bool), ValueError),
        (np.stack([M0, M1, mask(False, False, False)]), ValueError),
    ):
        with pytest.raises(error):
            agent.greedy_policy(bad)


def test_terminal_and_truncated_together_is_an_error() -> None:
    agent = make_agent()
    with pytest.raises(ValueError):
        agent.td_target(1.0, 1, M1, terminal=True, truncated=True)
    with pytest.raises(ValueError):
        agent.learn(0, 0, 1.0, 1, M1, terminal=True, truncated=True)
    assert agent.real_steps == 0


def test_next_mask_none_is_only_accepted_when_terminal() -> None:
    agent = make_agent()
    assert agent.td_target(2.0, 1, None, terminal=True, truncated=False) == 2.0
    for truncated in (False, True):
        with pytest.raises(ValueError):
            agent.td_target(2.0, 1, None, terminal=False, truncated=truncated)
    # a terminal step ignores a given next mask, even an empty one
    assert agent.td_target(2.0, 1, mask(False, False, False), terminal=True, truncated=False) == 2.0


def test_non_finite_update_is_detected() -> None:
    """Defensive check: a huge but finite reward overflows the update arithmetic."""
    agent = make_agent(alpha=1.0, gamma=1.0, q0=1.7e308)
    with pytest.raises(FloatingPointError):
        agent.update(0, 0, 1.7e308, 0, M1, terminal=False, truncated=False)
    assert agent.q_table[0, 0] == 1.7e308  # unchanged


def test_tables_are_copies() -> None:
    agent = make_agent()
    table, counts = agent.q_table, agent.update_counts
    table[:] = 99.0
    counts[:] = 99
    assert (agent.q_table == 0).all() and (agent.update_counts == 0).all()
    assert agent.q_table is not agent.q_table
    agent.learn(0, 0, 1.0, 1, M1, terminal=False, truncated=False)
    assert (table == 99.0).all()  # the old copy does not follow the agent


# --- masked max, invariants -----------------------------------------------------------------------


def test_masked_max_ignores_forbidden_entries_even_if_larger() -> None:
    agent = make_agent(q0=0.0)
    agent.learn(1, 2, 100.0, 1, None, terminal=True, truncated=False)  # Q(1,2) = 10
    only_01 = mask(True, True, False)
    assert agent.td_target(0.0, 1, only_01, terminal=False, truncated=False) == pytest.approx(0.0, abs=ABS)
    assert agent.td_target(0.0, 1, M1, terminal=False, truncated=False) == pytest.approx(0.9 * 10.0, abs=ABS)


def test_never_updated_entries_keep_q0_exactly() -> None:
    agent = make_agent(q0=-3.5)
    agent.learn(0, 1, 1.0, 1, M1, terminal=False, truncated=False)
    table = agent.q_table
    untouched = np.ones(table.shape, dtype=bool)
    untouched[0, 1] = False
    assert (table[untouched] == -3.5).all()


def test_q_values_stay_inside_the_theoretical_bounds_on_random_toy_mdp() -> None:
    """Invariant I-4: with r in [r_min, r_max], r_min <= 0 <= r_max, gamma < 1, alpha in (0, 1],
    every Q stays in [min(Q0, r_min/(1-g)), max(Q0, r_max/(1-g))]."""
    r_min, r_max, gamma, q0 = -5.0, 5.0, 0.9, 20.0
    lower, upper = min(q0, r_min / (1 - gamma)), max(q0, r_max / (1 - gamma))
    for seed in range(5):
        rng = np.random.default_rng(seed)
        agent = make_agent(4, 4, alpha=0.5, gamma=gamma, q0=q0, seed=seed)
        for _ in range(2000):
            m = rng.random(4) < 0.6
            m[0] = True
            terminal = bool(rng.random() < 0.1)
            truncated = (not terminal) and bool(rng.random() < 0.1)
            agent.learn(int(rng.integers(4)), int(rng.integers(4)), float(rng.uniform(r_min, r_max)),
                        int(rng.integers(4)), m, terminal=terminal, truncated=truncated)
        table = agent.q_table
        assert np.isfinite(table).all()
        assert table.min() >= lower - 1e-9 and table.max() <= upper + 1e-9


# --- epsilon-greedy selection -------------------------------------------------------------------


def random_mask(rng: np.random.Generator, n: int) -> np.ndarray:
    while True:
        m = rng.random(n) < 0.5
        if m.any():
            return m


def test_select_action_never_returns_a_masked_out_index_property() -> None:
    for seed in range(4):
        rng = np.random.default_rng(100 + seed)
        agent = make_agent(5, 7, epsilon=EpsilonSchedule(float(rng.random())), seed=seed)
        agent._q[:] = rng.integers(-2, 3, size=(5, 7))  # integer values force many ties
        for _ in range(500):
            m, s = random_mask(rng, 7), int(rng.integers(5))
            before = agent.q_table
            a = agent.select_action(s, m)
            assert isinstance(a, int) and m[a]
            assert (agent.q_table == before).all()  # selection never changes Q


def test_epsilon_zero_returns_a_maximiser_and_breaks_ties_only_among_maximisers() -> None:
    agent = make_agent(1, 5, epsilon=EpsilonSchedule(0.0), seed=3)
    agent._q[0] = [1.0, 7.0, 7.0, 9.0, 7.0]
    m = mask(True, True, True, False, True)  # the global maximum 9.0 is forbidden
    chosen = {agent.select_action(0, m) for _ in range(300)}
    assert chosen == {1, 2, 4}  # every maximiser of the allowed set appears, nothing else
    single = mask(True, False, False, True, False)
    assert {agent.select_action(0, single) for _ in range(50)} == {3}


def test_epsilon_one_reaches_every_allowed_action_and_only_those() -> None:
    agent = make_agent(1, 6, epsilon=EpsilonSchedule(1.0), seed=4)
    agent._q[0] = [0.0, 5.0, 0.0, 0.0, 0.0, 0.0]
    m = mask(True, True, False, True, False, True)
    chosen = [agent.select_action(0, m) for _ in range(500)]
    assert set(chosen) == {0, 1, 3, 5}


def test_select_action_follows_the_documented_draw_order() -> None:
    """Replica of PLAN 4.4 on an identical generator, for several epsilons and masks."""
    for epsilon in (0.0, 0.3, 1.0):
        for seed in range(3):
            agent = make_agent(3, 5, epsilon=EpsilonSchedule(epsilon), seed=seed)
            agent._q[:] = np.random.default_rng(seed).integers(0, 3, size=(3, 5))
            replica_rng = np.random.default_rng(seed)
            table_rng = np.random.default_rng(1000 + seed)
            for _ in range(200):
                m, s = random_mask(table_rng, 5), int(table_rng.integers(3))
                # replica
                u = replica_rng.random()
                if u < epsilon:
                    allowed = np.flatnonzero(m)
                    expected = int(allowed[replica_rng.integers(len(allowed))])
                else:
                    row = agent._q[s]
                    best = np.flatnonzero(m & (row == row[m].max()))
                    expected = int(best[0]) if len(best) == 1 else int(best[replica_rng.integers(len(best))])
                assert agent.select_action(s, m) == expected


def test_same_seed_same_selection_sequence_and_different_seed_differs() -> None:
    def sequence(seed: int) -> list[int]:
        agent = make_agent(1, 7, epsilon=EpsilonSchedule(0.5), seed=seed)
        m = np.ones(7, dtype=bool)
        return [agent.select_action(0, m) for _ in range(60)]

    assert sequence(1) == sequence(1)
    assert sequence(1) != sequence(2)


def test_greedy_action_is_deterministic_lowest_maximiser() -> None:
    agent = make_agent(1, 4, epsilon=EpsilonSchedule(1.0))
    agent._q[0] = [2.0, 5.0, 5.0, 5.0]
    assert agent.greedy_action(0, np.ones(4, dtype=bool)) == 1
    assert agent.greedy_action(0, mask(True, False, True, True)) == 2
    assert agent.greedy_action(0, mask(True, False, False, False)) == 0


def test_no_global_random_state_is_used() -> None:
    import ast
    from pathlib import Path

    source = (Path(__file__).resolve().parent.parent / "backend" / "rl" / "q_learning.py").read_text(encoding="utf-8")
    forbidden = {"seed", "rand", "randn", "randint", "random", "choice", "shuffle", "RandomState"}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute):
            if node.value.attr == "random" and node.attr in forbidden - {"random"}:
                pytest.fail(f"global numpy random function used: np.random.{node.attr}")
        if isinstance(node, ast.Import):
            assert all(alias.name != "random" for alias in node.names)
