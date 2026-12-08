"""Independent reviewer tests for DEV-006 (tabular Q-Learning + training runner).

Expected values are derived from PLAN.md sections 4.3-4.7, not from the implementation.
All numbers are [SIM] test values.
"""

import ast
import math
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.transitions import apply_action, valid_actions
from backend.reward import (
    RewardOutcome,
    reward_for_step,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_at, action_index, action_mask
from backend.safety.constraints import LevelRangeConstraint, SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training import MaskMode, TrainingConfig, make_streams, run_episode, run_training

ROOT = Path(__file__).resolve().parents[2]
DIFF = simulation_example_config()
SPACE = StateSpace(DIFF)
START = DifficultyState(2, 1, 1)
KEEP = action_index(Action.KEEP)


def agent_with(n_s: int, n_a: int, *, alpha=0.1, gamma=0.9, eps=0.0, decay=1.0, q0=0.0, seed=0) -> QLearningAgent:
    cfg = QLearningConfig(alpha, gamma, EpsilonSchedule(eps, decay, 0.0), q0)
    return QLearningAgent(n_s, n_a, cfg, np.random.default_rng(seed))


# --- 1. Hand example re-derived with exact rationals --------------------------------------------


def test_hand_example_rederived_with_fractions() -> None:
    alpha, gamma = Fraction(1, 10), Fraction(9, 10)
    masks = [[True, True, False], [True, True, True], [True, False, True]]
    q = [[Fraction(0)] * 3 for _ in range(3)]
    rows = [  # s, a, r, s', flag
        (0, 1, Fraction(2), 1, "n"), (1, 0, Fraction(1), 0, "n"), (2, 0, Fraction(-1), 2, "n"),
        (2, 2, Fraction(-2), 2, "n"), (1, 2, Fraction(1, 2), 2, "n"), (0, 0, Fraction(3), 1, "term"),
        (0, 1, Fraction(1), 1, "trunc"),
    ]
    agent = agent_with(3, 3)
    np_masks = np.array(masks)
    for s, a, r, s2, flag in rows:
        if flag == "term":
            y = r
        else:
            y = r + gamma * max(q[s2][b] for b in range(3) if masks[s2][b])
        delta = y - q[s][a]
        q[s][a] = q[s][a] + alpha * delta
        kw = dict(terminal=flag == "term", truncated=flag == "trunc")
        nm = None if flag == "term" else np_masks[s2]
        assert agent.td_target(float(r), s2, nm, **kw) == pytest.approx(float(y), abs=1e-12)
        got_delta = agent.update(s, a, float(r), s2, nm, **kw)
        assert got_delta == pytest.approx(float(delta), abs=1e-12)
    expected = [[Fraction(3, 10), Fraction(29062, 100000), 0], [Fraction(118, 1000), 0, Fraction(41, 1000)],
                [Fraction(-1, 10), 0, Fraction(-2, 10)]]
    assert q == expected  # the plan's table is exact
    np.testing.assert_allclose(agent.q_table, np.array(expected, dtype=float), rtol=0, atol=1e-12)
    assert agent.q_table[2, 1] == 0.0  # masked, never touched, exactly Q0
    # update() must not count anything (DEV-007 contract)
    assert agent.real_steps == 0 and agent.update_counts.sum() == 0 and agent.planning_updates == 0
    assert agent.greedy_policy(np_masks).tolist() == [0, 0, 0]


# --- 2. Independent oracle compared step by step ------------------------------------------------


class OracleQ:
    """Pure-Python Q-Learning written from PLAN 4.3/4.4 only."""

    def __init__(self, n_s, n_a, alpha, gamma, eps0, decay, eps_min, q0, rng):
        self.q = [[q0] * n_a for _ in range(n_s)]
        self.alpha, self.gamma, self.eps0, self.decay, self.eps_min = alpha, gamma, eps0, decay, eps_min
        self.k = 0
        self.rng = rng
        self.counts = [[0] * n_a for _ in range(n_s)]

    def eps(self):
        return max(self.eps_min, self.eps0 * self.decay**self.k)

    def select(self, s, mask):
        allowed = [a for a, ok in enumerate(mask) if ok]
        u = self.rng.random()
        if u < self.eps():
            return allowed[int(self.rng.integers(len(allowed)))]
        best_v = max(self.q[s][a] for a in allowed)
        best = [a for a in allowed if self.q[s][a] == best_v]
        if len(best) == 1:
            return best[0]
        return best[int(self.rng.integers(len(best)))]

    def learn(self, s, a, r, s2, mask2, terminal, truncated):
        if terminal:
            y = r
        else:
            y = r + self.gamma * max(self.q[s2][b] for b, ok in enumerate(mask2) if ok)
        self.q[s][a] = self.q[s][a] + self.alpha * (y - self.q[s][a])
        self.counts[s][a] += 1


@pytest.mark.parametrize("seed", range(6))
def test_agent_matches_independent_oracle_on_random_masked_mdp(seed: int) -> None:
    env = np.random.default_rng(10_000 + seed)
    n_s, n_a = int(env.integers(2, 7)), int(env.integers(2, 8))
    alpha = float(env.uniform(0.05, 1.0))
    gamma = float(env.uniform(0.0, 0.99))
    eps0, decay, q0 = float(env.uniform(0, 1)), 0.97, float(env.uniform(-2, 2))
    cfg = QLearningConfig(alpha, gamma, EpsilonSchedule(eps0, decay, 0.0), q0)
    agent = QLearningAgent(n_s, n_a, cfg, np.random.default_rng(seed))
    oracle = OracleQ(n_s, n_a, alpha, gamma, eps0, decay, 0.0, q0, np.random.default_rng(seed))
    # Coarse rewards create exact ties so the tie-break path is exercised.
    for step in range(3000):
        s = int(env.integers(n_s))
        mask = env.random(n_a) < 0.5
        mask[int(env.integers(n_a))] = True
        a_agent = agent.select_action(s, mask)
        a_oracle = oracle.select(s, mask.tolist())
        assert a_agent == a_oracle, step
        assert mask[a_agent]
        s2 = int(env.integers(n_s))
        mask2 = env.random(n_a) < 0.5
        mask2[int(env.integers(n_a))] = True
        r = float(env.integers(-3, 4)) / 2
        kind = env.integers(3)
        terminal, truncated = bool(kind == 1), bool(kind == 2)
        agent.learn(s, a_agent, r, s2, None if terminal else mask2, terminal=terminal, truncated=truncated)
        oracle.learn(s, a_oracle, r, s2, mask2.tolist(), terminal, truncated)
        if step % 97 == 0:
            agent.decay_epsilon()
            oracle.k += 1
        assert agent.epsilon == oracle.eps()
    assert agent.q_table.tolist() == oracle.q  # bit-identical
    assert agent.update_counts.tolist() == oracle.counts
    assert agent.real_steps == 3000 and agent.planning_updates == 0


# --- 3. Adversarial masks -----------------------------------------------------------------------


def test_masked_out_huge_values_never_selected_nor_bootstrapped() -> None:
    agent = agent_with(2, 4, eps=0.0, q0=0.0)
    # Make forbidden entries look excellent: Q(1, 1) and Q(1, 3) = large via direct terminal updates.
    for _ in range(200):
        agent.update(1, 1, 1000.0, 0, None, terminal=True, truncated=False)
        agent.update(1, 3, 1000.0, 0, None, terminal=True, truncated=False)
        agent.update(1, 0, -5.0, 0, None, terminal=True, truncated=False)
        agent.update(1, 2, -7.0, 0, None, terminal=True, truncated=False)
    mask1 = np.array([True, False, True, False])
    q1 = agent.q_table[1]
    for _ in range(100):
        assert agent.select_action(1, mask1) == 0
    assert agent.greedy_action(1, mask1) == 0
    # All allowed values are negative; a zero-fill or unmasked max would be wrong.
    y = agent.td_target(0.0, 1, mask1, terminal=False, truncated=False)
    assert y == pytest.approx(0.9 * q1[0], abs=1e-12)
    y_trunc = agent.td_target(0.0, 1, mask1, terminal=False, truncated=True)
    assert y_trunc == y
    # Exploration with eps = 1 also stays inside the mask, and visits both allowed actions.
    explorer = agent_with(2, 4, eps=1.0, seed=3)
    seen = {explorer.select_action(1, mask1) for _ in range(500)}
    assert seen == {0, 2}


def test_single_allowed_action_draws_no_tie_break_number() -> None:
    """Greedy branch with a unique maximiser consumes exactly one random number (PLAN 4.4)."""
    agent = agent_with(1, 5, eps=0.0, seed=42)
    ref = np.random.default_rng(42)
    mask = np.array([False, False, True, False, False])
    for _ in range(10):
        assert agent.select_action(0, mask) == 2
        ref.random()
    # Both generators are at the same position: the next draw must be equal.
    assert agent._rng.random() == ref.random()


def test_terminal_and_truncated_together_raise_and_change_nothing() -> None:
    agent = agent_with(2, 2)
    before = agent.q_table
    with pytest.raises(ValueError):
        agent.learn(0, 0, 1.0, 1, np.array([True, True]), terminal=True, truncated=True)
    assert np.array_equal(agent.q_table, before)
    assert agent.real_steps == 0 and agent.update_counts.sum() == 0
    with pytest.raises(ValueError):
        agent.update(0, 0, 1.0, 1, None, terminal=False, truncated=True)


# --- 4. I-4 bound by a long seeded random run ---------------------------------------------------


@pytest.mark.parametrize("alpha", [0.1, 1.0])
def test_q_stays_inside_minus_fifty_fifty_over_long_random_run(alpha: float) -> None:
    reward = simulation_example_reward_config()
    r_min, r_max = reward.min_total, reward.max_total
    assert (r_min, r_max) == (-5.0, 5.0)
    low, high = r_min / (1 - 0.9), r_max / (1 - 0.9)
    agent = agent_with(4, 3, alpha=alpha, eps=0.5, seed=7)
    env = np.random.default_rng(99)
    full = np.ones(3, dtype=bool)
    for _ in range(40_000):
        s = int(env.integers(4))
        a = agent.select_action(s, full)
        # Adversarial: states 0-1 always pay r_max and stay in 0-1, states 2-3 always pay r_min
        # and stay in 2-3, so the values are driven to the bounds +-50 themselves.
        good = s < 2
        r = r_max if good else r_min
        s2 = int(env.integers(2)) if good else int(env.integers(2, 4))
        agent.learn(s, a, r, s2, full, terminal=False, truncated=bool(env.random() < 0.1))
    q = agent.q_table
    assert np.isfinite(q).all()
    assert q.min() >= low - 1e-9 and q.max() <= high + 1e-9
    assert q.max() > 49 and q.min() < -49  # the run actually reached the bound


@pytest.mark.parametrize("reward_name", ["default", "challenge"])
@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_runner_q_bounds_all_profiles(profile: str, reward_name: str) -> None:
    reward = simulation_example_reward_config()
    if reward_name == "challenge":
        reward = replace(reward, challenge=simulation_example_challenge_config())
    cfg = TrainingConfig(DIFF, reward, START, 5, 25)
    streams = make_streams(11)
    agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    run_training(agent, SyntheticPatient(get_profile(profile), streams.patient), SafetyGate(DIFF), cfg)
    q = agent.q_table
    assert np.isfinite(q).all()
    assert q.min() >= min(0.0, reward.min_total / 0.1) - 1e-9
    assert q.max() <= max(0.0, reward.max_total / 0.1) + 1e-9


# --- 5. Runner: proposed vs executed, masks, reward timing, no hidden data ----------------------


@dataclass(frozen=True)
class Obs:
    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


@dataclass(frozen=True)
class Played:
    observation: Obs  # nothing else: no hidden data available at all


class ScriptedPatient:
    """Accuracy encodes the set number, so the reward reveals which set it came from."""

    def __init__(self, quit_at_set: int | None = None):
        self.quit_at_set = quit_at_set
        self.set_no = 0
        self.history: list[Obs] = []

    def start_session(self) -> None:
        self.set_no = 0
        self.history = []

    def perform_set(self, settings: ExerciseSettings) -> Played:
        self.set_no += 1
        n = settings.required_repetitions
        if self.quit_at_set == self.set_no:
            obs = Obs(n, 0, False, True, None, None, 0.0)
        else:
            obs = Obs(n, n, True, False, 0.1 * self.set_no, 0.5, 4.0 * n)
        self.history.append(obs)
        return Played(obs)


class AlternatingConstraint:
    """Test-only constraint that depends on the context: on odd set counts only KEEP and decreases."""

    name = "alternating"

    def permitted_actions(self, state, config, context):
        if context.completed_sets % 2 == 1:
            return frozenset(a for a in Action if a is Action.KEEP or a.name.startswith("DECREASE"))
        return frozenset(Action)


class Spy(QLearningAgent):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.selects: list[tuple] = []
        self.learns: list[tuple] = []

    def select_action(self, state, mask):
        self.selects.append((state, mask.copy()))
        return super().select_action(state, mask)

    def learn(self, state, action, reward, next_state, next_mask, *, terminal, truncated):
        self.learns.append((state, action, reward, next_state, None if next_mask is None else next_mask.copy(),
                            terminal, truncated))
        for v in (state, action, next_state):
            assert type(v) is int
        assert type(reward) is float and type(terminal) is bool and type(truncated) is bool
        assert next_mask is None or (isinstance(next_mask, np.ndarray) and next_mask.dtype == np.bool_)
        super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)


def test_runner_masks_reward_timing_and_executed_action() -> None:
    gate = SafetyGate(DIFF, [AlternatingConstraint()])
    cfg = TrainingConfig(DIFF, simulation_example_reward_config(), START, 5, 1)
    agent = Spy(SPACE.size, NUMBER_OF_ACTIONS, replace(spec_example_config(), epsilon=EpsilonSchedule(1.0)),
                np.random.default_rng(5))
    patient = ScriptedPatient()
    log = run_episode(agent, patient, gate, cfg, 0)
    steps = log.steps
    assert len(steps) == 4 and len(agent.learns) == 4
    state = START
    for t, (step, sel, learned) in enumerate(zip(steps, agent.selects, agent.learns), start=1):
        expected_mask = action_mask(gate.permitted_actions(state, SafetyContext(completed_sets=t)))
        assert np.array_equal(sel[1], expected_mask)
        assert step.proposed_action is step.executed_action and not step.overridden
        assert learned[1] == action_index(step.executed_action)
        next_state = apply_action(state, step.executed_action, DIFF)
        assert step.next_state == next_state and learned[3] == SPACE.index_of(next_state)
        # reward of step t comes from set t+1
        outcome = RewardOutcome.SESSION_COMPLETED if t == 4 else RewardOutcome.CONTINUE
        expected_r = reward_for_step(patient.history[t], outcome, cfg.reward).total
        assert learned[2] == expected_r and step.reward == expected_r
        if t < 4:
            nm = action_mask(gate.permitted_actions(next_state, SafetyContext(completed_sets=t + 1)))
            assert np.array_equal(learned[4], nm) and learned[5:] == (False, False)
        else:
            assert learned[4] is None and learned[5:] == (True, False)
        state = next_state


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_valid_mode_learns_keep_on_overrides_and_permitted_mode_never_overrides(profile: str) -> None:
    rng_gate = LevelRangeConstraint(DifficultyState(0, 1, 0), DifficultyState(3, 2, 2))
    gate = SafetyGate(DIFF, [rng_gate])
    for mode in (MaskMode.PERMITTED, MaskMode.VALID):
        streams = make_streams(3)
        cfg = TrainingConfig(DIFF, simulation_example_reward_config(), START, 5, 30, mask_mode=mode)
        agent = Spy(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
        log = run_training(agent, SyntheticPatient(get_profile(profile), streams.patient), gate, cfg)
        steps = [s for e in log.episodes for s in e.steps]
        assert len(steps) == len(agent.learns) == log.real_steps
        for step, learned in zip(steps, agent.learns):
            ctx = SafetyContext(completed_sets=step.decision)
            assert step.executed_action in gate.permitted_actions(step.state, ctx)
            assert learned[1] == action_index(step.executed_action)
            assert step.proposed_action in valid_actions(step.state, DIFF)
            if step.overridden:
                assert step.executed_action is Action.KEEP and step.proposed_action is not Action.KEEP
                assert step.override_reasons == ("level_range",)
            for level, lo, hi in zip(step.next_state.as_tuple(), (0, 1, 0), (3, 2, 2)):
                assert lo <= level <= hi
        overrides = sum(s.overridden for s in steps)
        assert overrides == log.override_count
        if mode is MaskMode.PERMITTED:
            assert overrides == 0
            assert all(s.proposed_action is s.executed_action for s in steps)
        else:
            assert overrides > 0
            counts = np.zeros((SPACE.size, NUMBER_OF_ACTIONS), dtype=np.int64)
            for s in steps:
                counts[s.state_index, action_index(s.executed_action)] += 1
            assert np.array_equal(counts, agent.update_counts)


# --- 6. Truncation end to end -------------------------------------------------------------------


def test_safety_stop_hook_truncates_and_bootstraps_with_nonzero_q0() -> None:
    q0 = 1.0
    cfg_q = replace(spec_example_config(), epsilon=EpsilonSchedule(0.0), initial_q=q0)
    agent = Spy(SPACE.size, NUMBER_OF_ACTIONS, cfg_q, np.random.default_rng(0))
    patient = ScriptedPatient(quit_at_set=2)  # also quits: the safety stop must take precedence
    cfg = TrainingConfig(DIFF, simulation_example_reward_config(), START, 5, 1)
    calls = []

    def rule(next_set, next_state):
        calls.append((next_set, next_state))
        return next_set == 2

    log = run_episode(agent, patient, SafetyGate(DIFF), cfg, 0, safety_stop_rule=rule)
    (step,) = log.steps
    assert calls == [(2, step.next_state)]
    assert step.reward_outcome is RewardOutcome.SAFETY_STOP and step.truncated and not step.terminal
    expected_r = reward_for_step(patient.history[1], RewardOutcome.SAFETY_STOP, cfg.reward).total
    assert step.reward == expected_r and step.reward >= 0.0  # no quit penalty
    s, a, r, s2, nm, term, trunc = agent.learns[0]
    assert nm is not None and (term, trunc) == (False, True)
    y = r + 0.9 * q0  # every allowed entry of s2 is still Q0
    assert agent.q_table[s, a] == pytest.approx(q0 + 0.1 * (y - q0), abs=1e-12)
    assert agent.decay_count == 0  # a safety stop is not a successful session


def test_first_set_quit_no_learning_and_no_default_decay() -> None:
    agent = Spy(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), np.random.default_rng(0))
    cfg = TrainingConfig(DIFF, simulation_example_reward_config(), START, 5, 3)
    log = run_training(agent, ScriptedPatient(quit_at_set=1), SafetyGate(DIFF), cfg)
    assert all(e.first_set_quit and e.steps == () for e in log.episodes)
    assert agent.learns == [] and agent.selects == [] and agent.decay_count == 0


def test_patient_quit_mid_session_is_terminal_with_penalty_and_no_decay() -> None:
    agent = Spy(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), np.random.default_rng(0))
    cfg = TrainingConfig(DIFF, simulation_example_reward_config(), START, 5, 1)
    log = run_episode(agent, ScriptedPatient(quit_at_set=3), SafetyGate(DIFF), cfg, 0)
    assert len(log.steps) == 2
    last = log.steps[-1]
    assert last.reward_outcome is RewardOutcome.PATIENT_QUIT and last.terminal and not last.truncated
    assert agent.learns[-1][4] is None
    assert last.reward < 0
    assert agent.decay_count == 0


# --- 7. Reproducibility -------------------------------------------------------------------------


def test_make_streams_is_seedsequence_spawn_three_in_order() -> None:
    streams = make_streams(2026)
    children = np.random.SeedSequence(2026).spawn(3)
    for gen, child in zip((streams.patient, streams.exploration, streams.planning), children):
        assert gen.random(5).tolist() == np.random.default_rng(child).random(5).tolist()


def test_two_runs_same_seed_identical_and_planning_stream_untouched() -> None:
    def run(seed):
        streams = make_streams(seed)
        agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
        cfg = TrainingConfig(DIFF, simulation_example_reward_config(), START, 5, 20)
        log = run_training(agent, SyntheticPatient(get_profile("variable"), streams.patient), SafetyGate(DIFF), cfg)
        return log, agent.q_table, streams.planning.random()

    a, b, c = run(8), run(8), run(9)
    assert a[0] == b[0] and np.array_equal(a[1], b[1])
    assert a[0] != c[0]
    fresh_planning = np.random.default_rng(np.random.SeedSequence(8).spawn(3)[2]).random()
    assert a[2] == fresh_planning  # plain Q-Learning never draws from the planning stream


# --- 8. Structure: information hiding and boundaries --------------------------------------------


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    return names


def test_agent_and_runner_imports_hide_the_simulator() -> None:
    import sys

    q_imports = _imports(ROOT / "backend" / "rl" / "q_learning.py")
    assert all(m.split(".")[0] in sys.stdlib_module_names | {"numpy"} for m in q_imports), q_imports
    runner_imports = _imports(ROOT / "backend" / "training" / "runner.py")
    assert not any(m.startswith("backend.simulation") for m in runner_imports), runner_imports
    for path in (ROOT / "backend" / "rl").rglob("*.py"):
        for m in _imports(path):
            assert not m.startswith(("backend.safety", "backend.training", "backend.simulation", "backend.reward")), (
                path,
                m,
            )
    for path in (ROOT / "backend").rglob("*.py"):
        if "training" in path.parts:
            continue
        assert not any(m.startswith("backend.training") for m in _imports(path)), path


def test_agent_public_signatures_carry_no_patient_objects() -> None:
    import inspect

    for name in ("select_action", "greedy_action", "td_target", "update", "learn"):
        params = inspect.signature(getattr(QLearningAgent, name)).parameters
        assert set(params) <= {"self", "state", "mask", "action", "reward", "next_state", "next_mask",
                               "terminal", "truncated"}, (name, list(params))


def test_learn_is_update_plus_counters_for_subclassing() -> None:
    calls = []

    class Sub(QLearningAgent):
        def update(self, *args, **kwargs):
            calls.append(args)
            return super().update(*args, **kwargs)

    agent = Sub(2, 2, spec_example_config(), np.random.default_rng(0))
    agent.learn(0, 1, 1.0, 1, np.array([True, False]), terminal=False, truncated=False)
    assert len(calls) == 1 and agent.real_steps == 1 and agent.update_counts[0, 1] == 1
    agent.update(1, 0, 1.0, 0, None, terminal=True, truncated=False)
    assert agent.real_steps == 1 and agent.update_counts.sum() == 1


def test_epsilon_schedule_formula() -> None:
    sched = EpsilonSchedule(0.9, 0.9999, 0.0)
    assert sched.value(2) == pytest.approx(0.899820009, abs=1e-12)
    assert sched.value(30_000) == pytest.approx(0.9 * math.exp(30_000 * math.log(0.9999)), rel=1e-9)
    floor = EpsilonSchedule(0.5, 0.5, 0.1)
    assert [floor.value(k) for k in range(4)] == [0.5, 0.25, 0.125, 0.1]
    agent = QLearningAgent(1, 2, QLearningConfig(0.1, 0.9, floor), np.random.default_rng(0))
    for k in range(4):
        assert agent.epsilon == floor.value(k)
        agent.decay_epsilon()
