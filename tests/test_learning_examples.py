"""Worked examples of the learning material, computed with the REAL code (EDU-002 PLAN section 4.3).

Each test computes a value with the production code, asserts the constant that the Hebrew
documents quote, and asserts that the formatted constant occurs in the named learning file, so a
document and the code cannot drift apart silently.

If a constant here differs from a hand computation in a plan, the code wins and the documents
follow the code (the differences are listed in the EDU-002 IMPLEMENTATION.md).

Documents that are written in a later developer call are listed in
`tests.test_learning_docs.PENDING_FILES`; the document check of such a file is skipped while the
file does not exist. Call 3 empties that set, which switches these checks on.

All randomness is seeded. The documents say "as of this version of the code" for outputs that
depend on a seed.
"""

from pathlib import Path

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.transitions import InvalidActionError, apply_action, valid_actions
from backend.reward import RewardOutcome, reward_for_step, simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import StateSpace, action_mask
from backend.safety.constraints import LevelRangeConstraint, SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetObservation, SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training import MaskMode, TrainingConfig, make_streams, run_training
from experiments.analysis import difficulty_index
from tests.test_learning_docs import PENDING_FILES

LEARNING = Path(__file__).resolve().parent.parent / "learning"
ALL_TRUE = np.ones(7, dtype=bool)


def assert_documented(filename: str, *tokens: str) -> None:
    """Every token occurs verbatim in `learning/<filename>` (skipped while a pending file is absent)."""
    path = LEARNING / filename
    if filename in PENDING_FILES and not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    missing = [token for token in tokens if token not in text]
    assert not missing, f"{filename} does not contain {missing}"


def fresh_q_agent(learning_rate: float | None = None) -> QLearningAgent:
    config = spec_example_config()
    if learning_rate is not None:
        config = QLearningConfig(learning_rate, config.discount, config.epsilon, config.initial_q)
    return QLearningAgent(60, 7, config, np.random.default_rng(1))


def learn_29_1(agent: QLearningAgent, *, terminal: bool = False) -> None:
    """The transition (29, INCREASE_ANGLE) -> 41 with reward 3.375 (the E1 reward of the reward example)."""
    agent.learn(29, 1, 3.375, 41, None if terminal else ALL_TRUE, terminal=terminal, truncated=False)


def test_w1_state_indexing() -> None:
    space = StateSpace(simulation_example_config())
    assert space.size == 60
    assert space.index_of(DifficultyState(2, 1, 1)) == 29
    assert space.index_of(DifficultyState(3, 1, 1)) == 41
    assert space.index_of(DifficultyState(2, 2, 1)) == 33
    assert space.index_of(DifficultyState(4, 2, 3)) == 59
    assert space.state_at(29) == DifficultyState(2, 1, 1)
    for name in ("ALGORITHM_GUIDE.md", "CODE_WALKTHROUGH.md"):
        assert_documented(name, "`(2,1,1)` -> 29", "`(3,1,1)` -> 41", "`(2,2,1)` -> 33", "`(4,2,3)` -> 59", "`state_at(29)`")


def test_w2_reward_examples() -> None:
    config = simulation_example_reward_config()
    continuing = SetObservation(5, 5, True, False, 0.8, 2.0, 0.7, 25.0)
    quitting = SetObservation(5, 2, False, True, 0.5, 3.0, 0.6, 14.0)
    step = reward_for_step(continuing, RewardOutcome.CONTINUE, config)
    assert step.time == pytest.approx(0.875, abs=1e-12)  # 25 s / 5 repetitions = 5 s per repetition
    assert step.total == pytest.approx(3.375, abs=1e-12)
    assert reward_for_step(continuing, RewardOutcome.SESSION_COMPLETED, config).total == pytest.approx(4.375, abs=1e-12)
    assert reward_for_step(quitting, RewardOutcome.PATIENT_QUIT, config).total == pytest.approx(-2.875, abs=1e-12)
    assert reward_for_step(quitting, RewardOutcome.SAFETY_STOP, config).total == pytest.approx(2.125, abs=1e-12)
    for name in ("ALGORITHM_GUIDE.md", "CODE_WALKTHROUGH.md"):
        assert_documented(name, "0.875", "3.375", "4.375", "-2.875")


def test_w3_reward_of_the_real_simulator_observation() -> None:
    patient = SyntheticPatient(get_profile("intermediate"), np.random.default_rng([2026, 5]))
    patient.start_session()
    config = simulation_example_config()
    observation = patient.perform_set(config.settings_for(DifficultyState(2, 1, 1))).observation
    breakdown = reward_for_step(observation, RewardOutcome.CONTINUE, simulation_example_reward_config())
    # 16.46 s / 5 repetitions = 3.29 s per repetition, below the 4 s full-score threshold.
    assert breakdown.time == 1.0
    quality = observation.movement_quality
    assert quality is not None  # repetitions were performed in this set, so quality is defined
    assert breakdown.total == pytest.approx(0.8 + quality + 1.0 + 1.0, abs=1e-12)
    assert breakdown.total == pytest.approx(3.7436487367458664, abs=1e-12)
    assert_documented("CODE_WALKTHROUGH.md", repr(breakdown.total))
    assert_documented("ALGORITHM_GUIDE.md", "3.7436")


def test_w4_q_learning_updates() -> None:
    agent = fresh_q_agent()
    learn_29_1(agent)
    assert agent.q_table[29, 1] == pytest.approx(0.3375, abs=1e-12)
    agent.learn(41, 2, 4.375, 29, None, terminal=True, truncated=False)
    assert agent.q_table[41, 2] == pytest.approx(0.4375, abs=1e-12)
    learn_29_1(agent)  # target 3.375 + 0.9 * 0.4375 = 3.76875
    assert agent.q_table[29, 1] == pytest.approx(0.680625, abs=1e-12)

    terminal_variant = fresh_q_agent()
    learn_29_1(terminal_variant)
    terminal_variant.learn(41, 2, 4.375, 29, None, terminal=True, truncated=False)
    learn_29_1(terminal_variant, terminal=True)  # same step, but no bootstrap
    assert terminal_variant.q_table[29, 1] == pytest.approx(0.64125, abs=1e-12)

    for name in ("ALGORITHM_GUIDE.md", "CODE_WALKTHROUGH.md"):
        assert_documented(name, "0.3375", "0.4375", "0.680625", "0.64125")


def test_w4_td_errors() -> None:
    """`update` returns delta = y - Q(s, a); the guide quotes the three deltas of the W-4 sequence."""
    agent = fresh_q_agent()
    first = agent.update(29, 1, 3.375, 41, ALL_TRUE, terminal=False, truncated=False)
    second = agent.update(41, 2, 4.375, 29, None, terminal=True, truncated=False)
    third = agent.update(29, 1, 3.375, 41, ALL_TRUE, terminal=False, truncated=False)
    assert (first, second) == (pytest.approx(3.375, abs=1e-12), pytest.approx(4.375, abs=1e-12))
    assert third == pytest.approx(3.43125, abs=1e-12)  # 3.76875 - 0.3375
    assert agent.q_table[29, 1] == pytest.approx(0.3375 + 0.1 * third, abs=1e-12)
    assert_documented("ALGORITHM_GUIDE.md", "3.43125")


def test_w4_with_a_larger_learning_rate() -> None:
    agent = fresh_q_agent(learning_rate=0.5)
    learn_29_1(agent)
    assert agent.q_table[29, 1] == pytest.approx(1.6875, abs=1e-12)  # 0.5 * 3.375
    assert_documented("HANDS_ON_GUIDE.md", "1.6875")


def test_w5_dyna_q_planning() -> None:
    agent = DynaQAgent(
        60, 7, spec_example_config(), DynaQConfig(planning_steps=1), np.random.default_rng(1), np.random.default_rng(2)
    )
    learn_29_1(agent)
    assert agent.observed_pairs == ((29, 1),)
    assert agent.real_steps == 1
    assert agent.planning_updates == 1
    # direct update 0.3375, then one planning update on the stored target 3.375 (+ 0.9 * 0 for state 41)
    assert agent.q_table[29, 1] == pytest.approx(0.64125, abs=1e-12)
    assert agent.q_table[29, 1] == pytest.approx((1 - 0.9**2) * 3.375, abs=1e-12)
    stored = agent.model_outcomes(29, 1)
    assert len(stored) == 1 and stored[0].reward == 3.375 and stored[0].next_state == 41
    assert_documented("ALGORITHM_GUIDE.md", "0.64125", "planning_updates == 1", "real_steps == 1")
    assert_documented("CODE_WALKTHROUGH.md", "0.64125", "planning_updates == 1")


def test_w6_zero_planning_steps_equals_q_learning() -> None:
    plain = fresh_q_agent()
    dyna = DynaQAgent(
        60, 7, spec_example_config(), DynaQConfig(planning_steps=0), np.random.default_rng(1), np.random.default_rng(2)
    )
    for agent in (plain, dyna):
        learn_29_1(agent)
        agent.learn(41, 2, 4.375, 29, None, terminal=True, truncated=False)
    assert np.array_equal(plain.q_table, dyna.q_table)
    assert dyna.planning_updates == 0
    assert [plain.select_action(29, ALL_TRUE) for _ in range(20)] == [dyna.select_action(29, ALL_TRUE) for _ in range(20)]
    assert_documented("ALGORITHM_GUIDE.md", "planning_steps=0")


def test_w7_epsilon_schedule() -> None:
    schedule = EpsilonSchedule(0.9, 0.9999, 0.0)
    assert schedule.value(0) == 0.9
    assert schedule.value(300) == pytest.approx(0.9 * 0.9999**300, abs=1e-15)
    assert schedule.value(300) == pytest.approx(0.8733996700058261, abs=1e-12)
    assert_documented("ALGORITHM_GUIDE.md", "0.8733996700058261")


def test_w8_difficulty_index() -> None:
    config = simulation_example_config()
    assert difficulty_index(DifficultyState(2, 1, 1), config) == pytest.approx(4 / 9, abs=1e-12)
    assert difficulty_index(DifficultyState(0, 2, 0), config) == 0.0
    assert difficulty_index(DifficultyState(4, 0, 3), config) == 1.0
    assert_documented("EXPERIMENTS_GUIDE.md", "4/9")


def test_w9_safety_override() -> None:
    config = simulation_example_config()
    gate = SafetyGate(config, [LevelRangeConstraint(DifficultyState(0, 1, 0), DifficultyState(3, 2, 2))])
    context = SafetyContext(completed_sets=1)
    overridden = gate.review(DifficultyState(3, 1, 1), Action.INCREASE_ANGLE, context)
    assert overridden.executed_action is Action.KEEP
    assert overridden.overridden is True
    assert overridden.reasons == ("level_range",)
    allowed = gate.review(DifficultyState(2, 1, 1), Action.INCREASE_ANGLE, context)
    assert allowed.executed_action is Action.INCREASE_ANGLE and not allowed.overridden
    assert_documented("CODE_WALKTHROUGH.md", 'reasons=("level_range",)')


def test_w10_data_flow_section_six_output_is_unchanged() -> None:
    patient = SyntheticPatient(get_profile("intermediate"), np.random.default_rng([2026, 5]))
    patient.start_session()
    result = patient.perform_set(simulation_example_config().settings_for(DifficultyState(2, 1, 1)))
    assert_documented("DATA_FLOW.md", repr(result.latent), repr(result.observation))


def test_w11_actions_masks_and_selection() -> None:
    config = simulation_example_config()
    assert len(valid_actions(DifficultyState(2, 1, 1), config)) == 7
    assert len(valid_actions(DifficultyState(4, 2, 3), config)) == 4
    corner_mask = action_mask(valid_actions(DifficultyState(4, 2, 3), config))
    assert corner_mask.tolist() == [True, False, True, False, True, False, True]
    assert apply_action(DifficultyState(2, 1, 1), Action.INCREASE_ANGLE, config) == DifficultyState(3, 1, 1)
    assert apply_action(DifficultyState(2, 1, 1), Action.INCREASE_ZONE, config) == DifficultyState(2, 2, 1)
    with pytest.raises(InvalidActionError, match=r"INCREASE_ANGLE is invalid in state \(4, 2, 3\)"):
        apply_action(DifficultyState(4, 2, 3), Action.INCREASE_ANGLE, config)

    agent = fresh_q_agent()
    assert agent.epsilon == 0.9
    assert agent.select_action(29, ALL_TRUE) == 5  # seed 1, first draw, explore branch: INCREASE_REPS
    learn_29_1(agent)
    agent.learn(41, 2, 4.375, 29, None, terminal=True, truncated=False)
    assert agent.greedy_action(41, ALL_TRUE) == 2  # the only entry above 0 in row 41
    assert agent.greedy_action(5, ALL_TRUE) == 0  # an all-equal row: the lowest index (KEEP) wins

    assert_documented(
        "CODE_WALKTHROUGH.md",
        str(corner_mask.tolist()),
        "`5` (`INCREASE_REPS`)",
        "InvalidActionError: action INCREASE_ANGLE is invalid in state (4, 2, 3): level out of bounds",
    )


def test_w12_training_episode_trace() -> None:
    config = simulation_example_config()
    training = TrainingConfig(config, simulation_example_reward_config(), DifficultyState(2, 1, 1), 5, 3)
    streams = make_streams(2026)
    agent = QLearningAgent(60, 7, spec_example_config(), streams.exploration)
    patient = SyntheticPatient(get_profile("intermediate"), streams.patient)
    log = run_training(agent, patient, SafetyGate(config), training)

    first = log.episodes[0]
    assert not first.first_set_quit
    assert [step.state_index for step in first.steps] == [29, 25, 25, 25]
    assert [step.executed_action for step in first.steps] == [
        Action.DECREASE_ZONE,
        Action.KEEP,
        Action.KEEP,
        Action.KEEP,
    ]
    assert [step.reward_outcome for step in first.steps] == [
        RewardOutcome.CONTINUE,
        RewardOutcome.CONTINUE,
        RewardOutcome.CONTINUE,
        RewardOutcome.SESSION_COMPLETED,
    ]
    assert [(step.terminal, step.truncated) for step in first.steps] == [(False, False)] * 3 + [(True, False)]
    assert log.real_steps == 12 and log.planning_updates == 0 and log.override_count == 0
    assert agent.decay_count == 3  # three sessions ended with SESSION_COMPLETED

    rounded = [f"{step.reward:.4f}" for step in first.steps]
    assert rounded == ["3.4860", "3.9391", "3.1059", "4.8617"]
    assert f"{first.total_reward:.4f}" == "15.3926"
    assert_documented("CODE_WALKTHROUGH.md", *rounded, "15.3926")


def test_mask_mode_is_exported_for_the_documents() -> None:
    """CODE_WALKTHROUGH names `MaskMode.PERMITTED` and `MaskMode.VALID`; both exist in the public API."""
    assert {mode.name for mode in MaskMode} == {"PERMITTED", "VALID"}
