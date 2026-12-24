"""ALG-003 (Phase 3): Dyna-Q execution sequence, model semantics, planning identities and Python persistence.

PLAN §4.1 candidates C-1..C-6, C-8 (Python side), C-13..C-15 and PY-1, PY-2. Every identity below is exact
mathematics checked to float precision; the Monte Carlo checks use fixed seeds and a 4-sigma band; the
chi-square check uses alpha = 1e-4. alpha = 0.1, gamma = 0.9 are the experimental values of
`spec_example_config`. Nothing here is a clinical statement.
"""

import copy
import hashlib
import json
import math
import pickle
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from backend.core.performance import simulation_example_performance_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS
from backend.safety.constraints import SafetyContext
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import make_streams, selection_mask
from experiments.empirical_dyna import EmpiricalDynaQAgent
from experiments.mdp_validation import chi_square_critical
from experiments.q_learning_usefulness import final_state, make_gate, training_config

ROOT = Path(__file__).resolve().parents[1]
PRIOR = ROOT / "docs" / "js" / "model" / "dyna_q_prior.json"
ALPHA, GAMMA = 0.1, 0.9
BUDGETS = (0, 1, 5, 10, 20, 50, 100)
CONFIG = QLearningConfig(ALPHA, GAMMA, EpsilonSchedule(initial=1.0), 0.0)
MASK3 = np.ones(3, dtype=bool)


def _dyna(n: int, kind: ModelKind = ModelKind.LAST_OBSERVATION, n_states: int = 12, n_actions: int = 3,
          seed: int = 0, config: QLearningConfig = CONFIG) -> DynaQAgent:
    return DynaQAgent(n_states, n_actions, config, DynaQConfig(n, kind), np.random.default_rng([seed, 0]),
                      np.random.default_rng([seed, 1]))


def _replayed_draws(rng: np.random.Generator, m: int, n: int) -> list[int]:
    """The pair indices `plan(n)` will draw (LAST_OBSERVATION: one draw per planning update)."""
    clone = copy.deepcopy(rng)
    return [int(clone.integers(m)) for _ in range(n)]


# ----- C-1 / C-4: the (1 - alpha)^(1 + K) identity ------------------------------------------------------------


@pytest.mark.parametrize("m", [1, 2, 5, 10])
@pytest.mark.parametrize("n", BUDGETS)
def test_planning_weight_on_old_value_matches_replayed_draw_count(m: int, n: int) -> None:
    """With terminal (fixed-target) outcomes: Q_after - y = (1 - alpha)^(1 + K) (Q_before - y), K = planning
    draws of the pair in this real step, reconstructed from a clone of the planning generator."""
    agent = _dyna(n, seed=10 * m + n)
    for pair in range(m - 1):  # m - 1 other pairs, all terminal (their targets are fixed too)
        agent.learn(pair, 0, float(pair), pair, None, terminal=True, truncated=False)
    q_before = np.random.default_rng(m * 1000 + n).normal(0.0, 5.0, size=agent.q_table.shape)
    agent.load_q_table(q_before)
    s, a, y = 11, 2, 3.25  # the pair of this real step: new, so the model has m pairs after its update
    draws = _replayed_draws(agent._planning_rng, m, n)  # noqa: SLF001 - test replays the private stream
    agent.learn(s, a, y, s, None, terminal=True, truncated=False)
    assert agent.observed_pairs[-1] == (s, a) and len(agent.observed_pairs) == m
    k = draws.count(m - 1)
    expected = (1.0 - ALPHA) ** (1 + k) * (q_before[s, a] - y)
    assert math.isclose(agent.q_table[s, a] - y, expected, rel_tol=1e-12, abs_tol=1e-15)
    assert agent.planning_updates == n * m  # n per real step, m real steps


@pytest.mark.parametrize("m", [1, 2, 5, 10])
@pytest.mark.parametrize("n", [1, 10, 100])
def test_expected_weight_matches_binomial_formula(m: int, n: int) -> None:
    """E[(1 - alpha)^(1 + K)] with K ~ Bin(n, 1/m) equals (1 - alpha)(1 - alpha/m)^n (Monte Carlo, 4 sigma)."""
    weights = []
    for seed in range(2000):
        agent = _dyna(n, seed=seed)
        for pair in range(m - 1):
            agent.learn(pair, 0, 0.0, pair, None, terminal=True, truncated=False)
        agent.load_q_table(np.ones(agent.q_table.shape))
        agent.learn(11, 2, 0.0, 11, None, terminal=True, truncated=False)  # y = 0, Q_before = 1
        weights.append(agent.q_table[11, 2])
    values = np.array(weights)
    formula = (1.0 - ALPHA) * (1.0 - ALPHA / m) ** n
    sigma = values.std(ddof=1) / math.sqrt(len(values))
    assert abs(values.mean() - formula) <= 4.0 * sigma + 1e-15, (values.mean(), formula, sigma)


def test_single_pair_weight_after_one_step_with_n_100_is_0_9_power_101() -> None:
    """ALG-001A R-6 / T4: the online app's first step plans 100 times on the only observed pair."""
    agent = _dyna(100)
    agent.load_q_table(np.ones(agent.q_table.shape))
    agent.learn(0, 0, 0.0, 0, None, terminal=True, truncated=False)
    assert math.isclose(agent.q_table[0, 0], 0.9**101, rel_tol=1e-12)
    assert math.isclose(0.9**101, 2.391e-05, rel_tol=1e-3)


# ----- C-2: masks in planning ------------------------------------------------------------------------------


def test_planning_target_uses_the_stored_mask() -> None:
    """A planning update computes the same target as the direct update of the stored outcome (same mask)."""
    agent = _dyna(0)
    q = np.zeros(agent.q_table.shape)
    q[4] = [10.0, 2.0, 5.0]  # action 0 holds the max but is forbidden by the stored mask
    agent.load_q_table(q)
    mask = np.array([False, True, True])
    agent.learn(1, 1, 0.5, 4, mask, terminal=False, truncated=False)
    before = agent.q_table[1, 1]
    expected_y = 0.5 + GAMMA * 5.0
    assert math.isclose(agent.td_target(0.5, 4, mask, terminal=False, truncated=False), expected_y)
    delta = agent.plan_pair(1, 1)
    assert delta == expected_y - before
    assert agent.q_table[1, 1] == before + ALPHA * (expected_y - before)


def test_model_mask_is_not_aliased() -> None:
    """Mutating the caller's mask after `learn` does not change the stored mask (C-2c); it is read-only."""
    agent = _dyna(0)
    mask = np.array([True, True, False])
    agent.learn(0, 0, 1.0, 2, mask, terminal=False, truncated=False)
    mask[:] = [False, False, True]
    stored = agent.model_outcomes(0, 0)[0].next_mask
    assert stored is not None and stored.tolist() == [True, True, False]
    with pytest.raises(ValueError):
        stored[0] = False


def _course(agent: QLearningAgent, profile: str, seed: int, sessions: int, guarded: bool, learn: bool = True) -> list:
    """One patient course through the Model B runner with D-052 on (as pre-training and the app)."""
    config = training_config()
    gate = make_gate(guarded)
    perf = simulation_example_performance_config()
    patient = SyntheticPatient(get_profile(profile), make_streams(seed).patient)
    state, logs = config.initial_state, []
    for k in range(sessions):
        log, _ = run_episode_model_b(agent, patient, gate, replace(config, initial_state=state), perf, k, learn=learn,
                                     continue_across_sessions=True)
        logs.append(log)
        state = final_state(log, state)
    return logs


def test_stored_mask_is_a_function_of_the_next_state_under_the_guarded_gate() -> None:
    """C-2b: every stored mask for a next state s' is the same, and equals the guarded selection mask of s'
    recomputed from a representative accuracy of its performance level (D-072)."""
    config = training_config()
    space = ModelBStateSpace(config.difficulty)
    gate = make_gate(True)
    representative = {0: 0.3, 1: 0.7, 2: 0.95}  # [SIM] accuracies inside LOW / MEDIUM / HIGH
    seen: dict[int, tuple[bool, ...]] = {}
    for p_index, profile in enumerate(PROFILE_NAMES):
        streams = make_streams(300 + p_index)
        agent = DynaQAgent(space.size, NUMBER_OF_ACTIONS, replace(spec_example_config(), epsilon=EpsilonSchedule(0.3)),
                           DynaQConfig(5, ModelKind.ALL_OUTCOMES), streams.exploration, streams.planning)
        _course(agent, profile, 300 + p_index, 30, guarded=True)
        for s, a in agent.observed_pairs:
            for outcome in agent.model_outcomes(s, a):
                if outcome.next_mask is None:
                    continue
                bits = tuple(bool(x) for x in outcome.next_mask)
                assert seen.setdefault(outcome.next_state, bits) == bits, outcome.next_state
    assert len(seen) > 20
    for s2, bits in seen.items():
        state, level = space.state_at(s2)
        context = SafetyContext(completed_sets=2, last_target_accuracy=representative[level.value])
        assert tuple(bool(x) for x in selection_mask(state, context, gate, config, config.mask_mode)) == bits


# ----- C-3 / C-16: sampling population --------------------------------------------------------------------


def test_planning_draw_counts_per_pair_are_uniform() -> None:
    """Planning samples uniformly over observed PAIRS (chi-square, alpha = 1e-4, 20 000 draws)."""
    agent = _dyna(0)
    pairs = [(s, s % 3) for s in range(7)]
    for s, a in pairs:
        agent.learn(s, a, 1.0, s, None, terminal=True, truncated=False)
    counts: dict[tuple[int, int], int] = {}
    original = agent.plan_pair

    def counting(state: int, action: int) -> float:
        counts[(state, action)] = counts.get((state, action), 0) + 1
        return original(state, action)

    setattr(agent, "plan_pair", counting)  # instance attribute shadows the method; plan() calls self.plan_pair
    agent.plan(20000)
    observed = np.array([counts.get(p, 0) for p in pairs], dtype=float)
    expected = 20000 / len(pairs)
    statistic = float(((observed - expected) ** 2 / expected).sum())
    assert statistic < chi_square_critical(1e-4, len(pairs) - 1)
    assert observed.sum() == 20000


# ----- C-5: n = 0 is Q-Learning at runner level ------------------------------------------------------------


def _learners_n0(space_size: int, seed: int) -> dict[str, tuple[QLearningAgent, np.random.Generator]]:
    out: dict[str, tuple[QLearningAgent, np.random.Generator]] = {}
    for name in ("ql", "last", "all", "emp"):
        streams = make_streams(seed)
        if name == "ql":
            agent: QLearningAgent = QLearningAgent(space_size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
        elif name == "emp":
            agent = EmpiricalDynaQAgent(space_size, NUMBER_OF_ACTIONS, spec_example_config(), 0, streams.exploration,
                                        streams.planning)
        else:
            kind = ModelKind.LAST_OBSERVATION if name == "last" else ModelKind.ALL_OUTCOMES
            agent = DynaQAgent(space_size, NUMBER_OF_ACTIONS, spec_example_config(), DynaQConfig(0, kind), streams.exploration,
                               streams.planning)
        out[name] = (agent, streams.planning)
    return out


@pytest.mark.parametrize("guarded", [False, True])
def test_dyna_n0_equals_q_learning_at_runner_level(guarded: bool) -> None:
    """AC-4: six profiles x 3 seeds x 50 sessions, D-052 on: identical Q, counts, logs and exploration state;
    the planning generator is never touched."""
    size = ModelBStateSpace(training_config().difficulty).size
    for p_index, profile in enumerate(PROFILE_NAMES):
        for seed in (1, 2, 3):
            run_seed = 1000 * p_index + seed
            learners = _learners_n0(size, run_seed)
            logs = {name: _course(agent, profile, run_seed, 50, guarded) for name, (agent, _) in learners.items()}
            ref, _ = learners["ql"]
            fresh_planning = make_streams(run_seed).planning.bit_generator.state
            for name, (agent, planning) in learners.items():
                assert np.array_equal(agent.q_table, ref.q_table), (profile, seed, name)
                assert np.array_equal(agent.update_counts, ref.update_counts)
                assert agent.real_steps == ref.real_steps and agent.planning_updates == 0
                assert agent._rng.bit_generator.state == ref._rng.bit_generator.state  # noqa: SLF001
                assert planning.bit_generator.state == fresh_planning
                assert logs[name] == logs["ql"]


# ----- C-6: terminal / truncated storage and replay ----------------------------------------------------------


@pytest.mark.parametrize("kind", ["last", "all", "emp"])
def test_terminal_and_truncated_outcomes_replay_with_the_right_target(kind: str) -> None:
    def make() -> DynaQAgent | EmpiricalDynaQAgent:
        if kind == "emp":
            return EmpiricalDynaQAgent(5, 3, CONFIG, 0, np.random.default_rng(0), np.random.default_rng(1))
        return _dyna(0, ModelKind.LAST_OBSERVATION if kind == "last" else ModelKind.ALL_OUTCOMES, n_states=5)

    agent = make()
    q = np.zeros((5, 3))
    q[3] = [1.0, 4.0, 2.0]
    agent.load_q_table(q)
    agent.learn(0, 0, 2.0, 3, MASK3, terminal=True, truncated=False)  # terminal: y = r, no mask stored
    agent.learn(1, 0, 2.0, 3, MASK3, terminal=False, truncated=True)  # truncated: bootstraps, mask stored
    for s, y in ((0, 2.0), (1, 2.0 + GAMMA * 4.0)):
        before = agent.q_table[s, 0]
        assert math.isclose(agent.plan_pair(s, 0), y - before, rel_tol=0, abs_tol=1e-12)
    if isinstance(agent, DynaQAgent):
        assert agent.model_outcomes(0, 0)[0].next_mask is None
        assert agent.model_outcomes(1, 0)[0].next_mask is not None and agent.model_outcomes(1, 0)[0].truncated
    else:
        assert isinstance(agent, EmpiricalDynaQAgent)
        assert agent.model_entry(0, 0, (2.0, 3, True, False, None))[2] is None
        assert agent.model_entry(1, 0, (2.0, 3, False, True, (True, True, True)))[2] is not None
    # One pair: first terminal, later continuing. LAST keeps only the continuing one; ALL / emp keep both.
    agent.learn(2, 1, 1.0, 3, None, terminal=True, truncated=False)
    agent.learn(2, 1, 1.0, 3, MASK3, terminal=False, truncated=False)
    if isinstance(agent, DynaQAgent):
        stored = agent.model_outcomes(2, 1)
        assert [o.terminal for o in stored] == ([False] if kind == "last" else [True, False])
    else:
        assert isinstance(agent, EmpiricalDynaQAgent)
        assert [count for _, count in agent.model_counts(2, 1)] == [1, 1]


# ----- C-8 / C-15: streams ---------------------------------------------------------------------------------


def test_exploration_stream_is_independent_of_planning() -> None:
    """Planning never draws from the exploration generator: its state is unchanged by learn() and plan()."""
    agent = _dyna(100)
    agent.learn(0, 0, 1.0, 1, MASK3, terminal=False, truncated=False)
    state = agent._rng.bit_generator.state  # noqa: SLF001
    planning_state = agent._planning_rng.bit_generator.state  # noqa: SLF001
    agent.learn(1, 2, 0.0, 0, MASK3, terminal=False, truncated=False)
    agent.plan(500)
    assert agent._rng.bit_generator.state == state  # noqa: SLF001
    assert agent._planning_rng.bit_generator.state != planning_state  # noqa: SLF001


# ----- C-13 / C-14 / PY-2: the prior ---------------------------------------------------------------------


def _model_dir_digest() -> dict[str, str]:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT / "docs" / "js" / "model").iterdir())}


def _load_prior() -> dict:
    return json.loads(PRIOR.read_text(encoding="utf-8"))


def test_prior_has_no_model_and_loads_exactly() -> None:
    """C-13 / PY-2: the exported prior holds Q only (no model), so the app's first session starts with an empty
    model; `load_q_table` reproduces it exactly; the committed files are byte-unchanged."""
    before = _model_dir_digest()
    prior = _load_prior()
    assert "model" not in prior and "q" in prior
    q = np.array(prior["q"], dtype=float)
    agent = _dyna(100, n_states=prior["nStates"], n_actions=prior["nActions"])
    agent.load_q_table(q)
    assert np.array_equal(agent.q_table, q)
    assert agent.observed_pairs == ()
    assert _model_dir_digest() == before


def test_unobserved_pairs_keep_the_prior_exactly() -> None:
    """C-14: after one app-like session (prior, guarded gate, epsilon 0.05, n = 100, D-052) every pair that was
    never observed keeps its prior value bit for bit; observed pairs changed."""
    prior = np.array(_load_prior()["q"], dtype=float)
    streams = make_streams(7)
    agent = DynaQAgent(prior.shape[0], prior.shape[1], replace(spec_example_config(), epsilon=EpsilonSchedule(0.05)),
                       DynaQConfig(100), streams.exploration, streams.planning)
    agent.load_q_table(prior)
    _course(agent, "intermediate", 7, 1, guarded=True)
    observed = set(agent.observed_pairs)
    assert observed
    q = agent.q_table
    for s in range(prior.shape[0]):
        for a in range(prior.shape[1]):
            if (s, a) not in observed:
                assert q[s, a] == prior[s, a]
    assert any(q[s, a] != prior[s, a] for s, a in observed)


# ----- PY-1: pickle / deepcopy round trips -------------------------------------------------------------------


def _feed(agent: QLearningAgent, seed: int, steps: int) -> None:
    rng = np.random.default_rng(seed)
    for _ in range(steps):
        s = int(rng.integers(6))
        a = agent.select_action(s, MASK3)
        terminal = bool(rng.random() < 0.2)
        agent.learn(s, a, float(rng.normal()), int(rng.integers(6)), None if terminal else MASK3, terminal=terminal,
                    truncated=False)


def _fingerprint(agent: QLearningAgent) -> tuple:
    model: object
    if isinstance(agent, DynaQAgent):
        model = [(p, [(o.reward, o.next_state, None if o.next_mask is None else o.next_mask.tolist(), o.terminal, o.truncated)
                      for o in agent.model_outcomes(*p)]) for p in agent.observed_pairs]
        planning = agent._planning_rng.bit_generator.state  # noqa: SLF001
    else:
        assert isinstance(agent, EmpiricalDynaQAgent)
        model = [(p, agent.model_counts(*p)) for p in agent.observed_pairs]
        planning = agent._planning_rng.bit_generator.state  # noqa: SLF001
    return (agent.q_table.tobytes(), agent.update_counts.tobytes(), agent.real_steps, agent.planning_updates,
            agent._rng.bit_generator.state, planning, repr(model))  # noqa: SLF001


@pytest.mark.parametrize("kind", ["last", "all", "emp"])
@pytest.mark.parametrize("method", ["pickle", "deepcopy"])
def test_agent_round_trip_continues_bit_identically(kind: str, method: str) -> None:
    if kind == "emp":
        agent: QLearningAgent = EmpiricalDynaQAgent(6, 3, CONFIG, 10, np.random.default_rng(3), np.random.default_rng(4))
    else:
        agent = _dyna(10, ModelKind.LAST_OBSERVATION if kind == "last" else ModelKind.ALL_OUTCOMES, n_states=6)
    _feed(agent, 1, 60)
    twin = pickle.loads(pickle.dumps(agent)) if method == "pickle" else copy.deepcopy(agent)
    assert _fingerprint(twin) == _fingerprint(agent)
    _feed(agent, 2, 60)
    _feed(twin, 2, 60)
    assert _fingerprint(twin) == _fingerprint(agent)
