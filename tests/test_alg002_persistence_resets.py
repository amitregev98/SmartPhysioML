"""ALG-002: persistence, reproducibility and the absence of accidental resets (PLAN 5.7, 5.8, 5.9).

Characterisation tests pin CURRENT behaviour where the PLAN expects a limitation rather than a bug:
- C-8: `load_q_table` keeps update counts, the epsilon decay count and the real-step count; Python saves
  no decay count or generator state, so resuming training from a saved table would restart epsilon at eps0
  (no caller resumes training today; D-080 Proposed, item a).
- C-11: `scripts/pretrain_web_agent.py` keeps the seed in a module global that `_train_b_with_seed`
  reassigns (D-081 Proposed). The script is loaded into a PRIVATE module object with tiny monkeypatched
  budgets; nothing is written and the committed prior is never touched.
Existing coverage cited: same-seed logs (tests/test_training_runner.py), frozen evaluation
(tests/test_evaluation_protocol.py), chunked training (tests/test_evaluation_protocol.py), INT-001
compatibility (tests/test_int001_compat.py).
"""

import importlib.util
import json
from dataclasses import replace
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from backend.core.performance import simulation_example_performance_config
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import StateSpace
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training.evaluation import FAMILY_EVAL, GreedyAgentPolicy, evaluate_policy
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import make_streams, run_episode
from experiments.q_learning_usefulness import make_gate, train, training_config, valid_masks

ROOT = Path(__file__).resolve().parents[1]
PERF = simulation_example_performance_config()


def trained_model_a(sessions: int = 50, seed: int = 3) -> QLearningAgent:
    """A small Model A agent trained with the pre-training settings (level-bounds gate)."""
    config = training_config()
    streams = make_streams(seed)
    ag = QLearningAgent(StateSpace(config.difficulty).size, 7, spec_example_config(), streams.exploration)
    gate = make_gate(False)
    for k in range(sessions):
        run_episode(ag, SyntheticPatient(get_profile(PROFILE_NAMES[k % 6]), streams.patient), gate, config, k)
    return ag


def test_python_json_round_trip_is_bit_exact() -> None:
    ag = trained_model_a()
    text = json.dumps(ag.q_table.tolist())
    fresh = QLearningAgent(ag.n_states, ag.n_actions, spec_example_config(), np.random.default_rng(0))
    fresh.load_q_table(np.array(json.loads(text)))
    assert np.array_equal(fresh.q_table, ag.q_table)
    masks = valid_masks("A")
    assert np.array_equal(fresh.greedy_policy(masks), ag.greedy_policy(masks))


def test_load_q_table_validation_and_c8_characterisation() -> None:
    ag = trained_model_a()
    counts, decays, steps = ag.update_counts, ag.decay_count, ag.real_steps
    assert steps > 0 and decays > 0
    with pytest.raises(ValueError):
        ag.load_q_table(np.zeros((3, 7)))
    for bad in (np.nan, np.inf, -np.inf):
        table = ag.q_table
        table[0, 0] = bad
        with pytest.raises(ValueError):
            ag.load_q_table(table)
    ag.load_q_table(np.zeros(ag.q_table.shape))
    # C-8: counters are KEPT although the table was replaced (stale for the new table).
    assert np.array_equal(ag.update_counts, counts) and ag.decay_count == decays and ag.real_steps == steps
    # A fresh agent that loads a saved table restarts epsilon at eps0 (the decay count is not saved).
    fresh = QLearningAgent(ag.n_states, 7, spec_example_config(), np.random.default_rng(0))
    fresh.load_q_table(ag.q_table)
    assert fresh.epsilon == 0.9 and fresh.decay_count == 0


def test_prior_format_rounding_bound() -> None:
    """The prior export rounds to 6 decimals: every entry changes by <= 5e-7 (C-9; greedy flips recorded separately)."""
    q = trained_model_a(200).q_table
    rounded = np.array([[round(float(v), 6) for v in row] for row in q])
    assert np.abs(rounded - q).max() <= 5e-7 + 1e-15


def _guarded_loop(seed: int, sessions: int, guarded: bool) -> tuple[QLearningAgent, list[tuple]]:
    config = training_config()
    streams = make_streams(seed)
    ag = QLearningAgent(ModelBStateSpace(config.difficulty).size, 7, spec_example_config(), streams.exploration)
    gate = make_gate(guarded)
    logs = []
    for k in range(sessions):
        log, levels = run_episode_model_b(ag, SyntheticPatient(get_profile(PROFILE_NAMES[k % 6]), streams.patient), gate,
                                          config, PERF, k, continue_across_sessions=True)
        logs.append((log, levels))
    return ag, logs


@pytest.mark.parametrize("guarded", [True, False])
def test_model_b_q_learning_is_reproducible(guarded: bool) -> None:
    a, logs_a = _guarded_loop(5, 60, guarded)
    b, logs_b = _guarded_loop(5, 60, guarded)
    c, _ = _guarded_loop(6, 60, guarded)
    assert np.array_equal(a.q_table, b.q_table) and np.array_equal(a.update_counts, b.update_counts)
    assert logs_a == logs_b
    assert not np.array_equal(a.q_table, c.q_table)


def test_training_helper_is_reproducible_and_seed_sensitive() -> None:
    first = train("B", 2026, "QL-B", 0, (0, 240), ("limited", "advanced"), 20)
    second = train("B", 2026, "QL-B", 0, (0, 240), ("limited", "advanced"), 20)
    other = train("B", 2026, "QL-B", 1, (0, 240), ("limited", "advanced"), 20)
    assert first[1] == second[1]
    assert all(np.array_equal(x.q, y.q) and np.array_equal(x.counts, y.counts) for x, y in zip(first[0], second[0]))
    assert not np.array_equal(first[0][-1].q, other[0][-1].q)


def _agent_state(ag: QLearningAgent) -> tuple:
    return (ag.q_table.tolist(), ag.update_counts.tolist(), ag.decay_count, ag.real_steps,
            json.dumps(ag._rng.bit_generator.state, sort_keys=True, default=int))  # noqa: SLF001 - read-only check


def test_no_reset_when_a_frozen_evaluation_runs_between_two_halves() -> None:
    """k sessions in one loop == k/2 + frozen evaluation (other patients) + k/2 (C-14)."""
    config = training_config()
    gate = make_gate(False)

    def loop(split: bool) -> tuple:
        streams = make_streams(8)
        ag = QLearningAgent(ModelBStateSpace(config.difficulty).size, 7, spec_example_config(), streams.exploration)
        for k in range(40):
            if split and k == 20:
                before = _agent_state(ag)
                for j in range(5):
                    patient = SyntheticPatient(get_profile("advanced"), np.random.default_rng([99, j]))
                    run_episode_model_b(ag, patient, make_gate(True), config, PERF, j, learn=False)
                assert _agent_state(ag) == before
            run_episode_model_b(ag, SyntheticPatient(get_profile(PROFILE_NAMES[k % 6]), streams.patient), gate, config, PERF, k,
                                continue_across_sessions=True)
        return _agent_state(ag)

    assert loop(False) == loop(True)


def test_evaluate_policy_leaves_the_agent_unchanged() -> None:
    ag = trained_model_a()
    before = _agent_state(ag)
    config = training_config()
    evaluate_policy(GreedyAgentPolicy(ag, StateSpace(config.difficulty)), get_profile("limited"), make_gate(False), config,
                    master_seed=1, family=FAMILY_EVAL, profile_index=0, replicate=0, sessions=10, session_index=0)
    assert _agent_state(ag) == before


def _private_pretrain_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("alg002_private_pretrain", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pretraining_loop_counters_and_c11_seed_global(monkeypatch: pytest.MonkeyPatch) -> None:
    prior_path = ROOT / "docs" / "js" / "model" / "dyna_q_prior.json"
    prior_bytes = prior_path.read_bytes()
    pw = _private_pretrain_module()
    monkeypatch.setattr(pw, "SESSIONS_PER_PROFILE", 40)
    monkeypatch.setattr(pw, "COURSE_SESSIONS", 20)
    monkeypatch.setattr(pw, "PLANNING_STEPS", 0)
    agent, stats = pw.pretrain("B", guard=False)
    assert stats["sessions"] == 240
    assert stats["realSteps"] == int(agent.update_counts.sum()) == agent.real_steps > 0  # no reset across courses
    assert stats["planningUpdates"] == 0
    again, _ = pw.pretrain("B", guard=False)
    assert np.array_equal(agent.q_table, again.q_table)
    # C-11: _train_b_with_seed reassigns the module global, so a later pretrain("A") silently uses seed 11.
    assert pw.SEED == 2026
    pw._train_b_with_seed(11)  # noqa: SLF001
    assert pw.SEED == 11
    after, _ = pw.pretrain("A", guard=False)
    monkeypatch.setattr(pw, "SEED", 11)
    with_11, _ = pw.pretrain("A", guard=False)
    monkeypatch.setattr(pw, "SEED", 2026)
    with_2026, _ = pw.pretrain("A", guard=False)
    assert np.array_equal(after.q_table, with_11.q_table)
    assert not np.array_equal(after.q_table, with_2026.q_table)
    assert prior_path.read_bytes() == prior_bytes
