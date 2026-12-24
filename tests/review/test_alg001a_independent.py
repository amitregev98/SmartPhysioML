"""ALG-001A independent review tests: MDP properties derived from the code and the docs.

Fast, seeded, read-only. Heavier evidence lives in the reviewer tools
`tests/review/alg001a_markov_experiments.py` and `tests/review/alg001a_transition_checks.py`.
SIMULATION-ONLY; no value here is clinical.
"""

import json
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.performance import PerformanceLevel, performance_level, simulation_example_performance_config
from backend.core.transitions import apply_action, valid_actions
from backend.rl.dyna_q import DynaQAgent, DynaQConfig
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import EpsilonSchedule, QLearningConfig
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_mask
from backend.safety.constraints import SafetyContext
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training.model_b_runner import run_episode_model_b
from tests.review.alg001a_transition_checks import ScriptedPatient, app_mask_of_level
import scripts.pretrain_web_agent as pre

ROOT = Path(__file__).resolve().parents[2]
CFG = simulation_example_config()
PERF = simulation_example_performance_config()
SPACE_B = ModelBStateSpace(CFG)
INIT = DifficultyState(2, 1, 1)


def _agent(planning: int, epsilon: float = 0.0) -> DynaQAgent:
    return DynaQAgent(
        SPACE_B.size, NUMBER_OF_ACTIONS, QLearningConfig(0.1, 0.9, EpsilonSchedule(epsilon)),
        DynaQConfig(planning_steps=planning), np.random.default_rng(1), np.random.default_rng(2),
    )


def test_model_a_difficulty_transition_is_deterministic_and_single_step() -> None:
    for state in StateSpace(CFG):
        for action in valid_actions(state, CFG):
            nxt = apply_action(state, action, CFG)
            changes = [b - a for a, b in zip(state.as_tuple(), nxt.as_tuple())]
            assert sum(abs(x) for x in changes) == (0 if action is Action.KEEP else 1)
            assert apply_action(state, action, CFG) == nxt  # same input, same output


def test_guarded_mask_is_a_function_of_the_model_b_level_for_every_observed_accuracy() -> None:
    gate = pre.make_gate(CFG, guard=True)
    accuracies = [k / n for n in range(1, 11) for k in range(n + 1)]  # every hits/R with R <= 10
    for state in StateSpace(CFG):
        for accuracy in accuracies:
            level = performance_level(accuracy, PERF).value
            permitted = gate.permitted_actions(state, SafetyContext(completed_sets=1, last_target_accuracy=accuracy))
            assert np.array_equal(action_mask(permitted), app_mask_of_level(state, level))


def test_guard_with_no_accuracy_differs_from_the_low_level_mask() -> None:
    """None counts as LOW for p but leaves the guard inactive; harmless only because None follows a quit."""
    gate = pre.make_gate(CFG, guard=True)
    permitted = gate.permitted_actions(INIT, SafetyContext(completed_sets=1, last_target_accuracy=None))
    assert performance_level(None, PERF) is PerformanceLevel.LOW
    assert any(difficulty_direction(a) > 0 for a in permitted)
    assert not app_mask_of_level(INIT, 0)[Action.INCREASE_ANGLE.value]


def test_completed_session_bootstraps_from_last_state_only_with_d052() -> None:
    config = pre.training_config()
    gate = pre.make_gate(CFG, guard=True)
    for continue_flag in (False, True):
        agent = _agent(planning=0)
        log, levels = run_episode_model_b(agent, ScriptedPatient([1, 1, 1, 1, 1], None), gate, config, PERF, 0,
                                          continue_across_sessions=continue_flag)
        last = log.steps[-1]
        (outcome,) = agent.model_outcomes(last.state_index, last.executed_action.value)
        assert outcome.terminal is (not continue_flag)
        assert outcome.truncated is continue_flag
        assert last.terminal is True  # the log keeps the D-023 marking either way
        if continue_flag:
            assert outcome.next_state == SPACE_B.index_of(last.next_state, levels[-1])
            assert outcome.next_mask is not None


def test_quit_stays_terminal_with_d052() -> None:
    config = pre.training_config()
    agent = _agent(planning=0)
    log, _ = run_episode_model_b(agent, ScriptedPatient([1, 1, 1, 1, 1], 3), pre.make_gate(CFG, guard=True),
                                 config, PERF, 0, continue_across_sessions=True)
    last = log.steps[-1]
    (outcome,) = agent.model_outcomes(last.state_index, last.executed_action.value)
    assert outcome.terminal and not outcome.truncated and outcome.next_mask is None
    assert outcome.reward < 0


@pytest.mark.parametrize("planning", [0, 5, 100])
def test_planning_on_a_single_observed_pair_leaves_weight_0_9_power_n_plus_1_on_the_old_value(planning: int) -> None:
    agent = _agent(planning)
    q = np.zeros((SPACE_B.size, NUMBER_OF_ACTIONS))
    q[10, 0], q[11, :] = 20.0, 30.0
    agent.load_q_table(q)
    mask = np.ones(NUMBER_OF_ACTIONS, dtype=bool)
    agent.learn(10, 0, 3.0, 11, mask, terminal=False, truncated=False)
    target = 3.0 + 0.9 * 30.0
    remaining = (agent.q_table[10, 0] - target) / (20.0 - target)
    assert math.isclose(remaining, 0.9 ** (planning + 1), rel_tol=1e-9)


def test_same_model_b_state_and_action_has_set_dependent_outcome_distribution() -> None:
    """Fatigue is hidden: for fatigue_sensitive at the initial difficulty, KEEP after a HIGH or MEDIUM
    set leads to a quit far more often late in the session than after set 1 (seeded, 3000 sessions)."""
    rng = np.random.default_rng([7, 3])
    settings = CFG.settings_for(INIT)
    quits = {1: [0, 0], 3: [0, 0]}
    for _ in range(3000):
        patient = SyntheticPatient(get_profile("fatigue_sensitive"), rng)
        patient.start_session()
        obs = patient.perform_set(settings).observation
        for t in range(1, 5):
            if obs.early_termination:
                break
            level = performance_level(obs.target_accuracy, PERF)
            obs = patient.perform_set(settings).observation
            if t in quits and level is not PerformanceLevel.LOW:
                quits[t][0] += obs.early_termination
                quits[t][1] += 1
    early, late = quits[1][0] / quits[1][1], quits[3][0] / quits[3][1]
    assert quits[1][1] > 500 and quits[3][1] > 500
    assert late - early > 0.1


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_python_and_javascript_sessions_learn_identical_q_tables() -> None:
    scenarios = [{"fractions": [0.7, 0.5, 0.95, 0.8, 0.6], "quitAtSet": None}, {"fractions": [0.4, 0.4, 1, 1, 1], "quitAtSet": 3}]
    raw = subprocess.run(["node", str(ROOT / "tests" / "review" / "alg001a_session_crosscheck.mjs"), json.dumps(scenarios)],
                         capture_output=True, text=True, check=True, cwd=ROOT).stdout
    prior = np.array(json.loads((ROOT / "docs" / "js" / "model" / "dyna_q_prior.json").read_text(encoding="utf-8"))["q"])
    for scenario, js in zip(scenarios, json.loads(raw)):
        agent = _agent(planning=0)
        agent.load_q_table(prior)
        log, _ = run_episode_model_b(agent, ScriptedPatient(scenario["fractions"], scenario["quitAtSet"]),
                                     pre.make_gate(CFG, guard=True), pre.training_config(), PERF, 0,
                                     continue_across_sessions=True)
        assert [s.executed_action.name for s in log.steps] == js["actions"]
        assert np.array_equal(agent.q_table, np.array(js["q"]))
