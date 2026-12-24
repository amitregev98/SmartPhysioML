"""ALG-003 AC-5: the experimental empirical-distribution Dyna-Q model (`experiments/empirical_dyna.py`, D-083 Proposed).

Fixed seeds; chi-square at alpha = 1e-4; exact identities bit for bit. Opt-in experimental code only.
"""

import copy
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import EpsilonSchedule, QLearningConfig
from experiments.empirical_dyna import EmpiricalDynaQAgent
from experiments.mdp_validation import chi_square_critical

ROOT = Path(__file__).resolve().parents[1]
CONFIG = QLearningConfig(0.1, 0.9, EpsilonSchedule(initial=0.2), 0.0)
MASK = np.array([True, True, False])


def _emp(n: int = 0, seed: int = 0, mean_reward: bool = False, n_states: int = 6) -> EmpiricalDynaQAgent:
    return EmpiricalDynaQAgent(n_states, 3, CONFIG, n, np.random.default_rng([seed, 0]), np.random.default_rng([seed, 1]),
                               mean_reward=mean_reward)


def test_counts_merge_identical_outcomes_in_first_observation_order() -> None:
    agent = _emp()
    for r, s2 in ((1.0, 2), (0.5, 3), (1.0, 2), (1.0, 2), (0.5, 3), (2.0, 4)):
        agent.learn(0, 1, r, s2, MASK, terminal=False, truncated=False)
    m = tuple(MASK.tolist())
    assert agent.model_counts(0, 1) == (((1.0, 2, False, False, m), 3), ((0.5, 3, False, False, m), 2), ((2.0, 4, False, False, m), 1))
    assert agent.distinct_outcomes() == 3 and agent.observed_pairs == ((0, 1),)


def test_mean_reward_variant_keys_on_next_state_and_averages_reward() -> None:
    agent = _emp(mean_reward=True)
    for r in (1.0, 2.0, 4.0):
        agent.learn(0, 0, r, 2, MASK, terminal=False, truncated=False)
    m = tuple(MASK.tolist())
    assert agent.model_counts(0, 0) == (((2, False, False, m), 3),)
    assert agent.model_entry(0, 0, (2, False, False, m))[0] == pytest.approx(7.0 / 3.0)


def test_draw_distribution_matches_counts_chi_square() -> None:
    """P(key) = N(key) / N(s, a): 30 000 planning draws, chi-square alpha = 1e-4."""
    agent = _emp()
    weights = {0: 5, 1: 3, 2: 1, 3: 1}  # key index -> count, reward = key index, terminal so y = r
    for key, count in weights.items():
        for _ in range(count):
            agent.learn(0, 0, float(key), 0, None, terminal=True, truncated=False)
    draws = {k: 0 for k in weights}
    original = agent.update

    def spy(state, action, reward, next_state, next_mask, *, terminal, truncated):  # noqa: ANN001, ANN202
        draws[int(reward)] += 1
        return original(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)

    setattr(agent, "update", spy)  # instance attribute shadows the method; plan_pair calls self.update
    agent.plan(30000)
    total = sum(weights.values())
    observed = np.array([draws[k] for k in weights], dtype=float)
    expected = np.array([30000 * weights[k] / total for k in weights])
    statistic = float(((observed - expected) ** 2 / expected).sum())
    assert statistic < chi_square_critical(1e-4, len(weights) - 1)


def test_bit_identical_to_all_outcomes_when_every_outcome_is_distinct() -> None:
    """Same streams, continuous rewards (all outcomes distinct): identical Q, counters and generator states."""
    emp = EmpiricalDynaQAgent(8, 3, CONFIG, 7, np.random.default_rng(1), np.random.default_rng(2))
    allo = DynaQAgent(8, 3, CONFIG, DynaQConfig(7, ModelKind.ALL_OUTCOMES), np.random.default_rng(1), np.random.default_rng(2))
    env = np.random.default_rng(3)
    s = 0
    for _ in range(400):
        a_emp, a_all = emp.select_action(s, MASK), allo.select_action(s, MASK)
        assert a_emp == a_all
        r, s2 = float(env.normal()), int(env.integers(8))
        terminal = bool(env.random() < 0.1)
        truncated = (not terminal) and bool(env.random() < 0.1)
        for agent in (emp, allo):
            agent.learn(s, a_emp, r, s2, None if terminal else MASK, terminal=terminal, truncated=truncated)
        s = s2
    assert np.array_equal(emp.q_table, allo.q_table)
    assert emp.planning_updates == allo.planning_updates == 400 * 7
    assert emp._planning_rng.bit_generator.state == allo._planning_rng.bit_generator.state  # noqa: SLF001
    assert emp.distinct_outcomes() == 400


def test_terminal_truncated_and_mask_are_stored() -> None:
    agent = _emp()
    agent.learn(0, 0, 1.0, 1, MASK, terminal=True, truncated=False)
    agent.learn(0, 0, 1.0, 1, MASK, terminal=False, truncated=True)
    terminal_entry = agent.model_entry(0, 0, (1.0, 1, True, False, None))
    truncated_entry = agent.model_entry(0, 0, (1.0, 1, False, True, tuple(MASK.tolist())))
    assert terminal_entry[2] is None and terminal_entry[3] is True
    mask = truncated_entry[2]
    assert mask is not None and mask.tolist() == MASK.tolist() and truncated_entry[4] is True
    with pytest.raises(ValueError):
        mask[0] = False  # read-only


def test_a_different_mask_for_the_same_outcome_is_a_separate_key() -> None:
    """Regression for the Cycle 1 E5 crash: an agent trained with the unguarded gate and used online with the
    guarded one sees the same (r, s') with another mask (F-8). Both are kept, each with its own mask."""
    agent = _emp()
    other = np.array([True, False, False])
    agent.learn(0, 0, 1.0, 1, MASK, terminal=False, truncated=False)
    agent.learn(0, 0, 1.0, 1, other, terminal=False, truncated=False)
    agent.learn(0, 0, 1.0, 1, other, terminal=False, truncated=False)
    assert [count for _, count in agent.model_counts(0, 0)] == [1, 2]
    stored = agent.model_entry(0, 0, (1.0, 1, False, False, tuple(other.tolist())))[2]
    assert stored is not None and stored.tolist() == other.tolist()


def test_unobserved_pairs_untouched_and_plan_pair_raises() -> None:
    agent = _emp(n=50)
    q0 = np.random.default_rng(9).normal(size=(6, 3))
    agent.load_q_table(q0)
    agent.learn(2, 1, 0.3, 4, MASK, terminal=False, truncated=False)
    agent.learn(4, 0, -0.2, 2, MASK, terminal=False, truncated=False)
    q = agent.q_table
    for s in range(6):
        for a in range(3):
            if (s, a) not in {(2, 1), (4, 0)}:
                assert q[s, a] == q0[s, a]
    with pytest.raises(KeyError):
        agent.plan_pair(0, 0)
    with pytest.raises(RuntimeError):
        _emp(n=0).plan(1)


def test_n0_draws_nothing_from_the_planning_stream() -> None:
    agent = _emp(n=0)
    state = copy.deepcopy(agent._planning_rng.bit_generator.state)  # noqa: SLF001
    for i in range(20):
        agent.learn(i % 6, i % 3, float(i), (i + 1) % 6, MASK, terminal=False, truncated=False)
    assert agent._planning_rng.bit_generator.state == state  # noqa: SLF001


def test_constructor_validation() -> None:
    rng = np.random.default_rng(0)
    with pytest.raises(ValueError):
        EmpiricalDynaQAgent(2, 3, CONFIG, 1, rng, rng)
    with pytest.raises(ValueError):
        EmpiricalDynaQAgent(2, 3, CONFIG, -1, rng, np.random.default_rng(1))
    with pytest.raises(TypeError):
        not_an_int: Any = 1.0  # deliberately the wrong type, to test the runtime check
        EmpiricalDynaQAgent(2, 3, CONFIG, not_an_int, rng, np.random.default_rng(1))


def test_nothing_in_backend_imports_the_experimental_model() -> None:
    for path in (ROOT / "backend").rglob("*.py"):
        assert "empirical_dyna" not in path.read_text(encoding="utf-8"), path
