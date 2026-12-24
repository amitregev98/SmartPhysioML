"""Independent reviewer tests for DEV-007 (Dyna-Q) and the DEV-006 review fixes R-1..R-3.

Expected values are derived from DEV-007 PLAN.md sections 4.3-4.6, not from the
implementation. The oracle below is a pure-Python Dyna-Q written from PLAN section 4.4 with
the draw order of DEV-006 PLAN (exploration) and DEV-007 PLAN (planning). All numbers are
[SIM] test values.
"""

import math
from fractions import Fraction

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace
from backend.safety.constraints import LevelRangeConstraint, SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training import MaskMode, TrainingConfig, make_streams, run_training

DIFF = simulation_example_config()
SPACE = StateSpace(DIFF)
START = DifficultyState(2, 1, 1)
KINDS = (ModelKind.LAST_OBSERVATION, ModelKind.ALL_OUTCOMES)

# Toy MDP of PLAN 4.6: M(0) = [T,T,F], M(1) = [T,T,T], M(2) = [T,F,T].
TOY_MASKS = np.array([[True, True, False], [True, True, True], [True, False, True]])


def qcfg(alpha=0.1, gamma=0.9, eps=0.0, q0=0.0) -> QLearningConfig:
    return QLearningConfig(alpha, gamma, EpsilonSchedule(eps, 1.0, 0.0), q0)


def dyna(n_s, n_a, n, kind=ModelKind.LAST_OBSERVATION, *, cfg=None, e_seed=0, p_seed=1) -> DynaQAgent:
    return DynaQAgent(
        n_s, n_a, cfg or qcfg(), DynaQConfig(n, kind), np.random.default_rng(e_seed), np.random.default_rng(p_seed)
    )


# --- 1. Hand examples D1-D3 re-derived with exact rationals --------------------------------------


class FractionTable:
    """Exact Q-table with the TD rule of PLAN 4.4 (masked max, terminal -> y = r)."""

    def __init__(self, n_s: int, n_a: int) -> None:
        self.q = [[Fraction(0)] * n_a for _ in range(n_s)]

    def update(self, s, a, r, s2, terminal) -> Fraction:
        r = Fraction(r)
        if terminal:
            y = r
        else:
            y = r + Fraction(9, 10) * max(self.q[s2][b] for b in range(3) if TOY_MASKS[s2][b])
        delta = y - self.q[s][a]
        self.q[s][a] += Fraction(1, 10) * delta
        return delta


def test_d1_rederived_exactly() -> None:
    exact = FractionTable(3, 3)
    expected = []
    exact.update(0, 1, 2, 1, False)
    expected.append(exact.q[0][1])
    for _ in range(2):  # one observed pair: every planning draw is (0, 1)
        exact.update(0, 1, 2, 1, False)
        expected.append(exact.q[0][1])
    assert expected == [Fraction(1, 5), Fraction(38, 100), Fraction(542, 1000)]
    assert expected[-1] == 2 - 2 * Fraction(9, 10) ** 3  # closed form of the plan

    # Agent: n = 0, 1, 2 show each intermediate value; the planning seed is irrelevant.
    for n, value in enumerate(expected):
        for p_seed in (0, 5, 99):
            agent = dyna(3, 3, n, p_seed=p_seed)
            agent.learn(0, 1, 2.0, 1, TOY_MASKS[1].copy(), terminal=False, truncated=False)
            assert agent.q_table[0, 1] == pytest.approx(float(value), abs=1e-12)
            assert agent.real_steps == 1 and agent.planning_updates == n
            assert agent.observed_pairs == ((0, 1),)
            assert agent.update_counts.sum() == 1  # planning is not a real update
            q = agent.q_table
            q[0, 1] = 0.0
            assert not q.any()  # nothing else touched


def test_d2_rederived_exactly() -> None:
    exact = FractionTable(3, 3)
    agent = dyna(3, 3, 0)
    for s, a, r, s2, term in ((2, 0, -1, 2, False), (1, 1, 3, 0, True), (2, 2, -2, 2, False)):
        exact.update(s, a, r, s2, term)
        agent.learn(s, a, float(r), s2, None if term else TOY_MASKS[s2].copy(), terminal=term, truncated=False)
    assert (exact.q[2][0], exact.q[1][1], exact.q[2][2]) == (Fraction(-1, 10), Fraction(3, 10), Fraction(-2, 10))

    d1 = exact.update(1, 1, 3, 0, True)
    assert (d1, exact.q[1][1]) == (Fraction(27, 10), Fraction(57, 100))
    assert agent.plan_pair(1, 1) == pytest.approx(2.7, abs=1e-12)
    assert agent.q_table[1, 1] == pytest.approx(0.57, abs=1e-12)

    d2 = exact.update(2, 0, -1, 2, False)
    assert (d2, exact.q[2][0]) == (Fraction(-99, 100), Fraction(-199, 1000))
    assert agent.plan_pair(2, 0) == pytest.approx(-0.99, abs=1e-12)
    assert agent.q_table[2, 0] == pytest.approx(-0.199, abs=1e-12)
    # An unmasked max would have used Q(2,1) = 0 and given -0.19: the stored mask was used.
    assert agent.q_table[2, 0] != pytest.approx(-0.19, abs=1e-6)

    with pytest.raises(KeyError):
        agent.plan_pair(0, 0)
    assert agent.real_steps == 3 and agent.planning_updates == 2
    q = agent.q_table
    for s, a in ((2, 1), (0, 0), (0, 1), (0, 2), (1, 0), (1, 2)):
        assert q[s, a] == 0.0


@pytest.mark.parametrize("kind", KINDS)
def test_d3_rederived_exactly(kind: ModelKind) -> None:
    exact = FractionTable(3, 3)
    agent = dyna(3, 3, 0, kind)
    for r in (1, 3):
        exact.update(0, 0, r, 1, True)
        agent.learn(0, 0, float(r), 1, None, terminal=True, truncated=False)
    assert exact.q[0][0] == Fraction(39, 100)
    assert agent.q_table[0, 0] == pytest.approx(0.39, abs=1e-12)
    rewards = [o.reward for o in agent.model_outcomes(0, 0)]
    assert rewards == ([3.0] if kind is ModelKind.LAST_OBSERVATION else [1.0, 3.0])
    if kind is ModelKind.LAST_OBSERVATION:
        exact.update(0, 0, 3, 1, True)
        agent.plan_pair(0, 0)
        assert exact.q[0][0] == Fraction(651, 1000)
        assert agent.q_table[0, 0] == pytest.approx(0.651, abs=1e-12)


# --- 2. Pure-Python oracle compared step by step ---------------------------------------------------


class OracleDynaQ:
    """Dyna-Q from PLAN 4.4 in plain Python floats and lists (no code shared with the agent)."""

    def __init__(self, n_s, n_a, alpha, gamma, eps, q0, n, kind, e_rng, p_rng) -> None:
        self.q = [[q0] * n_a for _ in range(n_s)]
        self.n_a, self.alpha, self.gamma, self.eps, self.n, self.kind = n_a, alpha, gamma, eps, n, kind
        self.e_rng, self.p_rng = e_rng, p_rng
        self.model: dict[tuple[int, int], list[tuple]] = {}
        self.pairs: list[tuple[int, int]] = []
        self.real = 0
        self.planning = 0

    def select(self, s, mask) -> int:
        allowed = [a for a in range(self.n_a) if mask[a]]
        u = self.e_rng.random()
        if u < self.eps:
            return allowed[int(self.e_rng.integers(len(allowed)))]
        best = max(self.q[s][a] for a in allowed)
        ties = [a for a in allowed if self.q[s][a] == best]
        if len(ties) == 1:
            return ties[0]
        return ties[int(self.e_rng.integers(len(ties)))]

    def _update(self, s, a, r, s2, mask2, terminal) -> None:
        if terminal:
            y = r
        else:
            y = r + self.gamma * max(self.q[s2][b] for b in range(self.n_a) if mask2[b])
        old = self.q[s][a]
        self.q[s][a] = old + self.alpha * (y - old)

    def learn(self, s, a, r, s2, mask2, terminal, truncated) -> None:
        self._update(s, a, r, s2, mask2, terminal)
        self.real += 1
        outcome = (r, s2, None if terminal else list(mask2), terminal, truncated)
        if (s, a) not in self.model:
            self.pairs.append((s, a))
            self.model[(s, a)] = []
        if self.kind is ModelKind.LAST_OBSERVATION:
            self.model[(s, a)] = [outcome]
        else:
            self.model[(s, a)].append(outcome)
        for _ in range(self.n):
            ps, pa = self.pairs[int(self.p_rng.integers(len(self.pairs)))]
            outs = self.model[(ps, pa)]
            if self.kind is ModelKind.LAST_OBSERVATION:
                o = outs[0]
            else:
                o = outs[int(self.p_rng.integers(len(outs)))]
            self._update(ps, pa, o[0], o[1], o[2], o[3])
            self.planning += 1


def random_masks(rng, n_s, n_a) -> np.ndarray:
    masks = rng.random((n_s, n_a)) < 0.6
    for s in range(n_s):
        if not masks[s].any():
            masks[s, rng.integers(n_a)] = True
    return masks


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("n", [0, 1, 3, 25])
@pytest.mark.parametrize("seed", [0, 11, 404])
def test_agent_matches_oracle_step_by_step(kind: ModelKind, n: int, seed: int) -> None:
    n_s, n_a, alpha, gamma, eps, q0 = 6, 4, 0.3, 0.8, 0.35, 0.5
    env = np.random.default_rng(10_000 + seed)
    masks = random_masks(env, n_s, n_a)
    cfg = qcfg(alpha, gamma, eps, q0)
    agent = DynaQAgent(n_s, n_a, cfg, DynaQConfig(n, kind), np.random.default_rng(seed), np.random.default_rng(seed + 1))
    oracle = OracleDynaQ(
        n_s, n_a, alpha, gamma, eps, q0, n, kind, np.random.default_rng(seed), np.random.default_rng(seed + 1)
    )
    state = int(env.integers(n_s))
    for _ in range(250):
        a_agent = agent.select_action(state, masks[state].copy())
        a_oracle = oracle.select(state, masks[state])
        assert a_agent == a_oracle
        assert masks[state][a_agent]
        next_state = int(env.integers(n_s))
        reward = float(env.normal(1.0, 2.0))
        u = env.random()
        terminal, truncated = bool(u < 0.15), bool(0.15 <= u < 0.25)
        caller_mask = None if terminal else masks[next_state].copy()
        agent.learn(state, a_agent, reward, next_state, caller_mask, terminal=terminal, truncated=truncated)
        if caller_mask is not None:
            caller_mask[:] = True  # the caller reuses its array: the model must not see this
        oracle.learn(state, a_oracle, reward, next_state, masks[next_state], terminal, truncated)
        assert agent.q_table.tolist() == oracle.q  # bitwise, same float operations
        assert agent.real_steps == oracle.real and agent.planning_updates == oracle.planning == n * oracle.real
        assert list(agent.observed_pairs) == oracle.pairs
        state = int(env.integers(n_s)) if (terminal or truncated) else next_state
    # Unobserved pairs keep exactly Q0 (Q0 != 0 here, so a stray update would show).
    q = agent.q_table
    observed = set(oracle.pairs)
    for s in range(n_s):
        for a in range(n_a):
            if (s, a) not in observed:
                assert q[s, a] == q0
                assert agent.update_counts[s, a] == 0


# --- 3. n = 0 equivalence (my own), stream isolation ---------------------------------------------


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("seed", [3, 8, 2026])
def test_n0_agent_level_bitwise_with_repeated_pairs(kind: ModelKind, seed: int) -> None:
    # Few states and actions: pairs repeat, so ALL_OUTCOMES holds many outcomes per pair;
    # n = 0 must still draw nothing from the planning generator.
    n_s, n_a = 3, 3
    env = np.random.default_rng(seed + 77)
    cfg = qcfg(0.2, 0.9, 0.5, 0.0)
    ql = QLearningAgent(n_s, n_a, cfg, np.random.default_rng(seed))
    p_rng = np.random.default_rng(seed + 1)
    before = p_rng.bit_generator.state
    dq = DynaQAgent(n_s, n_a, cfg, DynaQConfig(0, kind), np.random.default_rng(seed), p_rng)
    state = 0
    for _ in range(400):
        a1 = ql.select_action(state, TOY_MASKS[state])
        a2 = dq.select_action(state, TOY_MASKS[state])
        assert a1 == a2
        s2 = int(env.integers(n_s))
        r = float(env.normal())
        u = env.random()
        term, trunc = bool(u < 0.1), bool(0.1 <= u < 0.2)
        m = None if term else TOY_MASKS[s2]
        ql.learn(state, a1, r, s2, m, terminal=term, truncated=trunc)
        dq.learn(state, a2, r, s2, m, terminal=term, truncated=trunc)
        assert np.array_equal(ql.q_table, dq.q_table)
        state = 0 if (term or trunc) else s2
    assert p_rng.bit_generator.state == before
    assert dq.planning_updates == 0 and ql.planning_updates == 0
    assert np.array_equal(ql.update_counts, dq.update_counts) and ql.real_steps == dq.real_steps == 400
    if kind is ModelKind.ALL_OUTCOMES:
        assert sum(len(dq.model_outcomes(*p)) for p in dq.observed_pairs) == 400


def _training(profile: str, episodes: int, mask_mode=MaskMode.PERMITTED) -> TrainingConfig:
    return TrainingConfig(
        difficulty=DIFF,
        reward=simulation_example_reward_config(),
        initial_state=START,
        sets_per_session=5,
        episodes=episodes,
        mask_mode=mask_mode,
    )


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("profile", ["limited", "variable", "fatigue_sensitive"])
@pytest.mark.parametrize("seed", [1, 42, 999])
def test_n0_runner_level_bitwise(kind: ModelKind, profile: str, seed: int) -> None:
    config = _training(profile, 40)
    gate = SafetyGate(DIFF)
    s1, s2 = make_streams(seed), make_streams(seed)
    planning_before = s2.planning.bit_generator.state
    ql = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), s1.exploration)
    dq = DynaQAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(0, kind), s2.exploration, s2.planning)
    log1 = run_training(ql, SyntheticPatient(get_profile(profile), s1.patient), gate, config)
    log2 = run_training(dq, SyntheticPatient(get_profile(profile), s2.patient), gate, config)
    assert log1 == log2
    assert np.array_equal(ql.q_table, dq.q_table)
    assert np.array_equal(ql.update_counts, dq.update_counts)
    assert ql.epsilon == dq.epsilon and ql.decay_count == dq.decay_count
    assert s2.planning.bit_generator.state == planning_before
    assert s1.exploration.bit_generator.state == s2.exploration.bit_generator.state
    assert s1.patient.bit_generator.state == s2.patient.bit_generator.state


@pytest.mark.parametrize("kind", KINDS)
def test_n0_runner_level_bitwise_with_truncation(kind: ModelKind) -> None:
    def rule(next_set: int, state: DifficultyState) -> bool:  # test hook only, not a stopping rule
        return next_set == 4 and state != START

    config = _training("intermediate", 30)
    gate = SafetyGate(DIFF)
    s1, s2 = make_streams(12), make_streams(12)
    ql = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), s1.exploration)
    dq = DynaQAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(0, kind), s2.exploration, s2.planning)
    log1 = run_training(ql, SyntheticPatient(get_profile("intermediate"), s1.patient), gate, config, safety_stop_rule=rule)
    log2 = run_training(dq, SyntheticPatient(get_profile("intermediate"), s2.patient), gate, config, safety_stop_rule=rule)
    assert log1 == log2 and log1.safety_stop_count > 0
    assert np.array_equal(ql.q_table, dq.q_table)
    assert any(o.truncated for p in dq.observed_pairs for o in dq.model_outcomes(*p))


@pytest.mark.parametrize("kind", KINDS)
def test_streams_are_isolated(kind: ModelKind) -> None:
    agent = dyna(3, 3, 0, kind, cfg=qcfg(eps=0.7), e_seed=5, p_seed=6)
    for s, a, r, s2 in ((0, 0, 1.0, 1), (1, 2, -1.0, 2), (2, 0, 0.5, 0), (0, 1, 2.0, 2)):
        agent.learn(s, a, r, s2, TOY_MASKS[s2], terminal=False, truncated=False)
    agent.learn(0, 0, 4.0, 1, TOY_MASKS[1], terminal=False, truncated=False)  # second outcome for ALL
    e_state = agent._rng.bit_generator.state  # read-only inspection of the inherited generator
    p_state = agent._planning_rng.bit_generator.state
    agent.plan(200)
    assert agent._rng.bit_generator.state == e_state  # planning never touches exploration
    assert agent._planning_rng.bit_generator.state != p_state  # and really uses its own stream
    p_state = agent._planning_rng.bit_generator.state
    for state in range(3):
        for _ in range(50):
            agent.select_action(state, TOY_MASKS[state])
    assert agent._planning_rng.bit_generator.state == p_state  # selection never touches planning


def test_planning_consumes_exactly_the_documented_draws() -> None:
    # LAST: one integers(P) per planning step; ALL: integers(P) then integers(#outcomes).
    for kind in KINDS:
        agent = dyna(3, 3, 0, kind, p_seed=21)
        for s, a, r, s2 in ((0, 0, 1.0, 1), (1, 2, -1.0, 2), (0, 0, 3.0, 1), (2, 2, 0.5, 0), (0, 0, 5.0, 1)):
            agent.learn(s, a, r, s2, TOY_MASKS[s2], terminal=False, truncated=False)
        replica = np.random.default_rng(21)
        pairs = list(agent.observed_pairs)
        for _ in range(100):
            s, a = pairs[int(replica.integers(len(pairs)))]
            if kind is ModelKind.ALL_OUTCOMES:
                replica.integers(len(agent.model_outcomes(s, a)))
        agent.plan(100)
        assert agent._planning_rng.bit_generator.state == replica.bit_generator.state


def test_all_outcomes_empirical_frequencies_through_q() -> None:
    # alpha = 1 and terminal outcomes: after plan_pair, Q equals the reward of the drawn outcome,
    # so the drawn outcome is visible through the public Q-table.
    agent = dyna(1, 1, 0, ModelKind.ALL_OUTCOMES, cfg=qcfg(alpha=1.0), p_seed=13)
    for r in (1.0, 1.0, 1.0, 3.0):
        agent.learn(0, 0, r, 0, None, terminal=True, truncated=False)
    draws = []
    for _ in range(4000):
        agent.plan_pair(0, 0)
        draws.append(agent.q_table[0, 0])
    assert set(draws) == {1.0, 3.0}
    assert abs(draws.count(1.0) / 4000 - 0.75) <= 0.03


def test_different_planning_seed_changes_q_and_same_seed_reproduces() -> None:
    def run(p_seed: int) -> np.ndarray:
        agent = dyna(3, 3, 10, cfg=qcfg(eps=0.5), e_seed=4, p_seed=p_seed)
        env = np.random.default_rng(55)
        state = 0
        for _ in range(60):
            a = agent.select_action(state, TOY_MASKS[state])
            s2 = int(env.integers(3))
            agent.learn(state, a, float(env.normal()), s2, TOY_MASKS[s2], terminal=False, truncated=False)
            state = s2
        return agent.q_table

    assert np.array_equal(run(7), run(7))
    assert not np.array_equal(run(7), run(8))


# --- 4. Model semantics, flags, validation ---------------------------------------------------------


def test_stored_masks_and_flags() -> None:
    agent = dyna(3, 3, 0)
    mask = TOY_MASKS[2].copy()
    agent.learn(0, 0, 1.0, 2, mask, terminal=False, truncated=True)
    mask[:] = [False, True, False]
    (o,) = agent.model_outcomes(0, 0)
    stored_mask = o.next_mask
    assert stored_mask is not None
    assert stored_mask.tolist() == [True, False, True] and not stored_mask.flags.writeable
    assert o.truncated and not o.terminal
    with pytest.raises(ValueError):
        stored_mask[0] = False
    agent.learn(1, 1, 2.0, 0, TOY_MASKS[0].copy(), terminal=True, truncated=False)  # mask given, terminal
    (t,) = agent.model_outcomes(1, 1)
    assert t.next_mask is None and t.terminal
    ro = TOY_MASKS[1].copy()
    ro.setflags(write=False)
    agent.learn(2, 2, 0.0, 1, ro, terminal=False, truncated=False)  # a read-only caller mask is accepted


def test_terminal_flag_is_replayed_from_the_last_observation() -> None:
    # Same (s, a): CONTINUE at an earlier set, SESSION_COMPLETED (terminal) at the last set.
    # LAST replays only the latest context; ALL mixes both (RESEARCH_NOTES 10.4).
    last = dyna(3, 3, 0, ModelKind.LAST_OBSERVATION, cfg=qcfg(alpha=1.0))
    last.learn(1, 0, 0.0, 1, TOY_MASKS[1], terminal=False, truncated=False)  # Q(1,0) = 0
    last.learn(1, 1, 10.0, 1, None, terminal=True, truncated=False)  # Q(1,1) = 10
    last.learn(1, 0, 1.0, 1, None, terminal=True, truncated=False)  # last context: terminal
    last.plan_pair(1, 0)
    assert last.q_table[1, 0] == 1.0  # y = r: not bootstrapped although Q(1,1) = 10
    last.learn(1, 0, 1.0, 1, TOY_MASKS[1], terminal=False, truncated=False)
    # direct (alpha = 1): y = 1 + 0.9 * max(Q(1,0)=1, Q(1,1)=10, Q(1,2)=0) = 10
    assert last.q_table[1, 0] == pytest.approx(10.0, abs=1e-12)
    last.plan_pair(1, 0)
    # the stored outcome is now CONTINUE: planning bootstraps, y = 1 + 0.9 * 10 = 10
    assert last.q_table[1, 0] == pytest.approx(10.0, abs=1e-12)
    (o,) = last.model_outcomes(1, 0)
    assert not o.terminal

    mixed = dyna(3, 3, 0, ModelKind.ALL_OUTCOMES)
    mixed.learn(1, 0, 0.0, 1, TOY_MASKS[1], terminal=False, truncated=False)
    mixed.learn(1, 0, 1.0, 1, None, terminal=True, truncated=False)
    assert [o.terminal for o in mixed.model_outcomes(1, 0)] == [False, True]


def test_last_observation_self_loop_planning_converges_to_the_infinite_horizon_value() -> None:
    # Documents the mechanism behind the demo's start-state Q of about 39 (finding R-4): a pair
    # whose stored outcome is CONTINUE back into a state whose best entry is itself turns planning
    # into value iteration of a never-ending loop: Q -> r / (1 - gamma), whatever the real horizon.
    r = 3.9
    agent = dyna(1, 1, 0, cfg=qcfg())
    agent.learn(0, 0, r, 0, np.array([True]), terminal=False, truncated=False)
    agent.plan(2000)
    assert agent.q_table[0, 0] == pytest.approx(r / (1 - 0.9), rel=1e-6)


def test_validation() -> None:
    e = np.random.default_rng(0)
    with pytest.raises(ValueError):
        DynaQAgent(2, 2, qcfg(), DynaQConfig(1), e, e)
    for bad in (True, 1.0, np.int64(3), "1"):
        with pytest.raises(TypeError):
            DynaQConfig(bad)  # pyright: ignore[reportArgumentType]  # invalid-input: non-int planning_steps must raise TypeError
    with pytest.raises(ValueError):
        DynaQConfig(-1)
    with pytest.raises(TypeError):
        DynaQConfig(1, "last_observation")  # pyright: ignore[reportArgumentType]  # invalid-input: an unknown model_kind must raise
    with pytest.raises(TypeError):
        DynaQAgent(2, 2, qcfg(), DynaQConfig(1), e, np.random.RandomState(0))  # pyright: ignore[reportArgumentType]  # invalid-input: legacy RandomState is not a Generator and must be rejected
    with pytest.raises(TypeError):
        DynaQAgent(2, 2, qcfg(), 5, e, np.random.default_rng(1))  # pyright: ignore[reportArgumentType]  # invalid-input: an int in place of DynaQConfig must raise
    agent = dyna(2, 2, 3)
    agent.plan(0)  # empty model, zero steps: allowed, nothing happens
    with pytest.raises(RuntimeError):
        agent.plan(1)
    for bad in (-1,):
        with pytest.raises(ValueError):
            agent.plan(bad)
    with pytest.raises(TypeError):
        agent.plan(True)
    with pytest.raises(KeyError):
        agent.plan_pair(0, 0)
    with pytest.raises(IndexError):
        agent.plan_pair(5, 0)
    # A rejected learn adds nothing to the model and plans nothing.
    p_state = agent._planning_rng.bit_generator.state
    with pytest.raises(ValueError):
        agent.learn(0, 0, 1.0, 1, None, terminal=False, truncated=False)  # mask missing
    with pytest.raises(ValueError):
        agent.learn(0, 0, 1.0, 1, None, terminal=True, truncated=True)
    with pytest.raises(ValueError):
        agent.learn(0, 0, float("nan"), 1, None, terminal=True, truncated=False)
    assert agent.observed_pairs == () and agent.real_steps == 0 and agent.planning_updates == 0
    assert agent._planning_rng.bit_generator.state == p_state


# --- 5. Runner: safety, bounds, counters (R-3), what the agent receives ---------------------------


class RecordingDynaQ(DynaQAgent):
    """Checks the types the runner passes to `learn` (no latent data reaches the agent)."""

    def learn(self, state, action, reward, next_state, next_mask, *, terminal, truncated) -> None:
        assert type(state) is int and type(action) is int and type(next_state) is int
        assert isinstance(reward, float)
        assert next_mask is None or (isinstance(next_mask, np.ndarray) and next_mask.dtype == np.bool_)
        assert type(terminal) is bool and type(truncated) is bool
        super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)


@pytest.mark.parametrize("profile", PROFILE_NAMES)
@pytest.mark.parametrize("kind", KINDS)
def test_n100_training_is_safe_finite_bounded(profile: str, kind: ModelKind) -> None:
    gate = SafetyGate(DIFF, [LevelRangeConstraint(DifficultyState(0, 1, 0), DifficultyState(3, 2, 2))])
    for mode in (MaskMode.PERMITTED, MaskMode.VALID):
        streams = make_streams(31)
        agent = RecordingDynaQ(
            SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(100, kind), streams.exploration, streams.planning
        )
        log = run_training(agent, SyntheticPatient(get_profile(profile), streams.patient), gate, _training(profile, 6, mode))
        steps = [s for e in log.episodes for s in e.steps]
        for step in steps:
            permitted = gate.permitted_actions(step.state, SafetyContext(completed_sets=step.decision))
            assert step.executed_action in permitted
        q = agent.q_table
        assert np.isfinite(q).all()
        r_max = max((abs(s.reward) for s in steps), default=0.0)
        assert np.abs(q).max() <= r_max / (1 - 0.9) + 1e-9
        assert log.real_steps == len(steps) == agent.real_steps
        assert log.planning_updates == 100 * len(steps) == agent.planning_updates


def test_r3_counters_are_per_run_for_a_reused_dyna_agent() -> None:
    streams = make_streams(5)
    agent = DynaQAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(4), streams.exploration, streams.planning)
    patient = SyntheticPatient(get_profile("intermediate"), streams.patient)
    gate = SafetyGate(DIFF)
    logs = [run_training(agent, patient, gate, _training("intermediate", k)) for k in (7, 3, 5)]
    for log in logs:
        n_steps = sum(len(e.steps) for e in log.episodes)
        assert log.real_steps == n_steps
        assert log.planning_updates == 4 * n_steps
    assert sum(log.real_steps for log in logs) == agent.real_steps
    assert sum(log.planning_updates for log in logs) == agent.planning_updates


# --- 6. CLI: n = 0 equals q-learning except the descriptive lines; R-1 -----------------------------


def _main_output(capsys, *args: str) -> str:
    from experiments.train_agent import main

    assert main(list(args)) == 0
    return capsys.readouterr().out


@pytest.mark.parametrize("model", ["last", "all"])
def test_cli_n0_equals_q_learning_except_descriptive_lines(capsys, model: str) -> None:
    common = ("--profile", "fatigue_sensitive", "--episodes", "40", "--seed", "17")
    q = _main_output(capsys, "--agent", "q-learning", *common).splitlines()
    d = _main_output(capsys, "--agent", "dyna-q", "--planning-steps", "0", "--model", model, *common).splitlines()
    descriptive = ("  agent: ", "  Dyna-Q: ", "  model size: ")
    q_rest = [line for line in q if not line.startswith(descriptive)]
    d_rest = [line for line in d if not line.startswith(descriptive)]
    assert q_rest == d_rest
    assert len(d) - len(q) == 2  # exactly the Dyna-Q configuration and model-size lines are added


def test_cli_dyna_q_is_deterministic_and_r1_mask_line(capsys) -> None:
    args = ("--agent", "dyna-q", "--planning-steps", "7", "--model", "all", "--episodes", "15", "--seed", "3")
    assert _main_output(capsys, *args) == _main_output(capsys, *args)
    out = _main_output(capsys, "--mask", "valid", "--safety", "level-range", "--episodes", "3")
    update_line = next(line for line in out.splitlines() if line.startswith("  update:"))
    assert "safety-permitted" not in update_line and "valid" in update_line
    out = _main_output(capsys, "--episodes", "3")
    update_line = next(line for line in out.splitlines() if line.startswith("  update:"))
    assert "safety-permitted mask" in update_line


def test_math_closed_forms_of_the_bias_section() -> None:
    # RESEARCH_NOTES 10.3 numbers: 0.9^100 ~ 2.66e-5 and 0.9^2 = 0.81.
    assert f"{0.9 ** 100:.2e}" == "2.66e-05"
    assert math.isclose(0.9**2, 0.81)
