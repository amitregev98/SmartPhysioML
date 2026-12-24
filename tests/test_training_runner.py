"""Tests of the training runner (backend/training). All numbers are [SIM] test values."""

import ast
from collections.abc import Callable
from dataclasses import dataclass, replace

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.reward import (
    RewardOutcome,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.rl.episode import make_transition
from backend.rl.q_learning import EpsilonSchedule, QLearningAgent, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_index
from backend.safety.constraints import LevelRangeConstraint, SafetyContext
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training import (
    EpsilonDecayTrigger,
    MaskMode,
    TrainingConfig,
    make_streams,
    mask_table,
    reward_outcome_of,
    run_episode,
    run_training,
    selection_mask,
)
from tests.test_package_boundaries import BACKEND_DIR

DIFFICULTY = simulation_example_config()
SPACE = StateSpace(DIFFICULTY)
REWARD = simulation_example_reward_config()
START = DifficultyState(2, 1, 1)
RANGE = LevelRangeConstraint(DifficultyState(0, 1, 0), DifficultyState(3, 2, 2))  # [SIM] demo range
KEEP_INDEX = action_index(Action.KEEP)


def training_config(**overrides: object) -> TrainingConfig:
    values: dict = dict(difficulty=DIFFICULTY, reward=REWARD, initial_state=START, sets_per_session=5, episodes=10)
    values.update(overrides)
    return TrainingConfig(**values)


def plain_gate() -> SafetyGate:
    return SafetyGate(DIFFICULTY)


def range_gate() -> SafetyGate:
    return SafetyGate(DIFFICULTY, [RANGE])


def greedy_config(epsilon: float = 0.0) -> QLearningConfig:
    return replace(spec_example_config(), epsilon=EpsilonSchedule(epsilon, 1.0, 0.0))


# --- test doubles -------------------------------------------------------------------------------


@dataclass(frozen=True)
class FakeObservation:
    """The seven observable fields and nothing else."""

    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


@dataclass(frozen=True)
class FakeResult:
    """A played set that has an `observation` and nothing else (in particular no hidden data)."""

    observation: FakeObservation


class FakePatient:
    """Returns the DEV-005 example E1 observation: R/R repetitions, accuracy 0.8, quality 0.7, 5 s per rep.

    `quit_when(session, set_number)` (both 1-based) makes the patient quit during that set.
    """

    def __init__(self, quit_when: Callable[[int, int], bool] = lambda session, set_number: False) -> None:
        self._quit_when = quit_when
        self.sessions = 0
        self.set_number = 0

    def start_session(self) -> None:
        self.sessions += 1
        self.set_number = 0

    def perform_set(self, settings: ExerciseSettings) -> FakeResult:
        self.set_number += 1
        required = settings.required_repetitions
        if self._quit_when(self.sessions, self.set_number):
            return FakeResult(FakeObservation(required, 1, False, True, 0.5, 0.5, 5.0))
        return FakeResult(FakeObservation(required, required, True, False, 0.8, 0.7, 5.0 * required))


class SpyAgent(QLearningAgent):
    """A real agent that records every `learn` call (types included)."""

    def __init__(self, n_states: int, n_actions: int, config: QLearningConfig, exploration_rng: np.random.Generator) -> None:
        super().__init__(n_states, n_actions, config, exploration_rng)
        self.calls: list[dict] = []

    def learn(self, state, action, reward, next_state, next_mask, *, terminal, truncated) -> None:
        self.calls.append(
            dict(state=state, action=action, reward=reward, next_state=next_state, next_mask=next_mask,
                 terminal=terminal, truncated=truncated)
        )
        super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)


def spy_agent(seed: int = 0, config: QLearningConfig | None = None) -> SpyAgent:
    return SpyAgent(SPACE.size, NUMBER_OF_ACTIONS, config or greedy_config(), np.random.default_rng(seed))


# --- runner trace (PLAN 4.7) ----------------------------------------------------------------------


@pytest.mark.parametrize("seed", range(40))
def test_runner_trace_gives_exact_rewards_and_q_values(seed: int) -> None:
    agent = spy_agent(seed)
    config = training_config(sets_per_session=3, episodes=1)
    log = run_training(agent, FakePatient(), plain_gate(), config)
    (episode,) = log.episodes
    first, second = episode.steps
    assert (first.decision, second.decision) == (1, 2)
    assert first.reward == pytest.approx(3.375, abs=1e-12)
    assert second.reward == pytest.approx(4.375, abs=1e-12)
    assert (first.terminal, second.terminal) == (False, True)
    assert (first.truncated, second.truncated) == (False, False)
    assert first.reward_outcome is RewardOutcome.CONTINUE and second.reward_outcome is RewardOutcome.SESSION_COMPLETED
    assert first.state == START and first.state_index == SPACE.index_of(START)
    assert first.next_state_index == second.state_index  # the chain of states is consistent
    assert [call["next_mask"] is None for call in agent.calls] == [False, True]  # None only when terminal

    q = agent.q_table
    i0, a1 = first.state_index, action_index(first.executed_action)
    i1, a2 = second.state_index, action_index(second.executed_action)
    assert q[i0, a1] == pytest.approx(0.3375, abs=1e-12) or (i0, a1) == (i1, a2)
    if (i0, a1) == (i1, a2):
        assert q[i0, a1] == pytest.approx(0.3375 + 0.1 * (4.375 - 0.3375), abs=1e-12)  # 0.74125
        assert q[i0, a1] == pytest.approx(0.74125, abs=1e-12)
    else:
        assert q[i0, a1] == pytest.approx(0.3375, abs=1e-12)
        assert q[i1, a2] == pytest.approx(0.4375, abs=1e-12)
    assert np.count_nonzero(q) == (1 if (i0, a1) == (i1, a2) else 2)


def test_runner_trace_covers_both_branches_over_seeds() -> None:
    same_pair = set()
    for seed in range(40):
        agent = spy_agent(seed)
        log = run_training(agent, FakePatient(), plain_gate(), training_config(sets_per_session=3, episodes=1))
        first, second = log.episodes[0].steps
        same_pair.add((first.state_index, first.executed_action) == (second.state_index, second.executed_action))
    assert same_pair == {True, False}


# --- wiring ---------------------------------------------------------------------------------------


def test_learn_receives_executed_action_next_mask_at_next_decision_and_reward_of_next_set() -> None:
    agent = spy_agent(1)
    gate = range_gate()
    config = training_config(sets_per_session=4, episodes=3, mask_mode=MaskMode.PERMITTED)
    log = run_training(agent, FakePatient(), gate, config)
    records = [step for episode in log.episodes for step in episode.steps]
    assert len(records) == len(agent.calls) == log.real_steps
    for record, call in zip(records, agent.calls):
        assert call["state"] == record.state_index
        assert call["action"] == action_index(record.executed_action)
        assert call["next_state"] == record.next_state_index
        assert call["reward"] == record.reward
        assert call["terminal"] == record.terminal and call["truncated"] == record.truncated
        if record.terminal:
            assert call["next_mask"] is None
        else:
            expected = selection_mask(
                record.next_state, SafetyContext(completed_sets=record.decision + 1), gate, config, config.mask_mode
            )
            assert (call["next_mask"] == expected).all()
        # reward of step t = reward of the observation of set t+1, with the mapped outcome (E1 values)
        assert record.reward == pytest.approx(4.375 if record.reward_outcome is RewardOutcome.SESSION_COMPLETED else 3.375)
        assert record.observation.required_repetitions == DIFFICULTY.settings_for(record.next_state).required_repetitions


def test_spy_agent_receives_only_plain_python_and_numpy_bool_data() -> None:
    agent = spy_agent(2)
    run_training(
        agent,
        SyntheticPatient(get_profile("intermediate"), np.random.default_rng(5)),
        range_gate(),
        training_config(episodes=15),
    )
    assert agent.calls
    for call in agent.calls:
        assert type(call["state"]) is int and type(call["action"]) is int and type(call["next_state"]) is int
        assert type(call["reward"]) is float
        assert type(call["terminal"]) is bool and type(call["truncated"]) is bool
        mask = call["next_mask"]
        assert mask is None or (isinstance(mask, np.ndarray) and mask.dtype == np.bool_)


def test_runner_works_with_a_patient_that_has_no_hidden_state() -> None:
    log = run_training(spy_agent(), FakePatient(), plain_gate(), training_config(episodes=5))
    assert log.real_steps == 5 * 4


def test_runner_source_never_mentions_hidden_simulator_data_outside_docstrings() -> None:
    banned = ("latent", "fatigue", "capacity", "snapshot")
    problems = []
    for path in sorted((BACKEND_DIR / "training").rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        docstring_lines: set[int] = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body:
                first = node.body[0]
                if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                    assert first.end_lineno is not None  # ast.parse always sets end_lineno
                    docstring_lines.update(range(first.lineno, first.end_lineno + 1))
        for number, line in enumerate(source.splitlines(), start=1):
            if number not in docstring_lines and any(word in line.lower() for word in banned):
                problems.append(f"{path.name}:{number}: {line.strip()}")
    assert not problems, problems


def test_first_set_quit_gives_an_empty_episode_and_no_learning() -> None:
    agent = spy_agent()
    patient = FakePatient(quit_when=lambda session, set_number: session == 2 and set_number == 1)
    log = run_training(agent, patient, plain_gate(), training_config(episodes=3, sets_per_session=3))
    quit_episode = log.episodes[1]
    assert quit_episode.first_set_quit and quit_episode.steps == ()
    assert quit_episode.total_reward == 0.0 and quit_episode.outcome is None
    assert not log.episodes[0].first_set_quit and not log.episodes[2].first_set_quit
    assert len(agent.calls) == 2 * 2  # only the two other sessions learned (2 decisions each)


def test_patient_quit_is_terminal_with_penalty_and_no_next_mask() -> None:
    agent = spy_agent()
    patient = FakePatient(quit_when=lambda session, set_number: set_number == 3)
    log = run_training(agent, patient, plain_gate(), training_config(episodes=1, sets_per_session=5))
    steps = log.episodes[0].steps
    assert [s.reward_outcome for s in steps] == [RewardOutcome.CONTINUE, RewardOutcome.PATIENT_QUIT]
    assert steps[-1].terminal and not steps[-1].truncated
    # E3-like observation: 0.5 + 0.5 + time(5 s/rep -> 0.875) + 1/R completion - 5
    required = steps[-1].observation.required_repetitions
    assert steps[-1].reward == pytest.approx(0.5 + 0.5 + 0.875 + 1 / required - 5.0, abs=1e-12)
    assert agent.calls[-1]["next_mask"] is None
    assert log.episodes[0].outcome is RewardOutcome.PATIENT_QUIT


def test_safety_stop_rule_truncates_without_quit_penalty_and_still_bootstraps() -> None:
    agent = spy_agent()
    config = training_config(episodes=2, sets_per_session=5)
    log = run_training(agent, FakePatient(), plain_gate(), config, safety_stop_rule=lambda n, state: n == 2)
    for episode in log.episodes:
        (step,) = episode.steps  # the stop ends the episode after the first decision
        assert step.reward_outcome is RewardOutcome.SAFETY_STOP
        assert step.truncated and not step.terminal
        assert step.reward == pytest.approx(3.375, abs=1e-12)  # no quit penalty, no session bonus
    assert all(call["truncated"] and not call["terminal"] and call["next_mask"] is not None for call in agent.calls)
    assert log.safety_stop_count == 2


def test_safety_stop_has_precedence_over_a_patient_quit_and_carries_no_penalty() -> None:
    patient = FakePatient(quit_when=lambda session, set_number: set_number == 2)
    log = run_training(
        spy_agent(), patient, plain_gate(), training_config(episodes=1), safety_stop_rule=lambda n, state: n == 2
    )
    (step,) = log.episodes[0].steps
    assert step.reward_outcome is RewardOutcome.SAFETY_STOP and step.truncated
    assert step.reward > 0  # the penalty is for a patient quit only


# --- epsilon decay -------------------------------------------------------------------------------


def quits_in_even_sessions(session: int, set_number: int) -> bool:
    return session % 2 == 0 and set_number == 3


def test_epsilon_decays_once_per_successful_episode_by_default() -> None:
    agent = spy_agent(config=greedy_config(0.5))
    log = run_training(agent, FakePatient(quits_in_even_sessions), plain_gate(), training_config(episodes=10))
    completed = sum(e.outcome is RewardOutcome.SESSION_COMPLETED for e in log.episodes)
    assert completed == 5 and agent.decay_count == 5
    assert agent.decay_count < 10  # quits did not decay


def test_epsilon_decay_every_episode_trigger_includes_quits_and_first_set_quits() -> None:
    agent = spy_agent()
    patient = FakePatient(lambda session, set_number: (session == 1 and set_number == 1) or quits_in_even_sessions(session, set_number))
    config = training_config(episodes=10, epsilon_decay_trigger=EpsilonDecayTrigger.EVERY_EPISODE)
    run_training(agent, patient, plain_gate(), config)
    assert agent.decay_count == 10


def test_first_set_quit_does_not_decay_epsilon_by_default() -> None:
    agent = spy_agent()
    run_training(agent, FakePatient(lambda s, n: n == 1), plain_gate(), training_config(episodes=4))
    assert agent.decay_count == 0


def test_step_record_logs_the_epsilon_used_at_the_decision() -> None:
    agent = spy_agent(config=replace(spec_example_config(), epsilon=EpsilonSchedule(0.8, 0.5, 0.0)))
    log = run_training(agent, FakePatient(), plain_gate(), training_config(episodes=2, sets_per_session=3))
    first_episode, second_episode = log.episodes
    assert {s.epsilon for s in first_episode.steps} == {0.8}
    assert {s.epsilon for s in second_episode.steps} == {0.4}


# --- safety: proposed versus executed ----------------------------------------------------------


def in_range(state: DifficultyState) -> bool:
    return all(low <= level <= high for level, low, high in
               zip(state.as_tuple(), RANGE.lowest.as_tuple(), RANGE.highest.as_tuple()))


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_permitted_mode_never_overrides_and_stays_in_range(profile: str) -> None:
    gate = range_gate()
    for seed in (1, 2):
        streams = make_streams(seed)
        agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
        config = training_config(episodes=30, mask_mode=MaskMode.PERMITTED)
        log = run_training(agent, SyntheticPatient(get_profile(profile), streams.patient), gate, config)
        assert log.override_count == 0
        for episode in log.episodes:
            for step in episode.steps:
                context = SafetyContext(completed_sets=step.decision)
                assert step.executed_action in gate.permitted_actions(step.state, context)
                assert step.proposed_action is step.executed_action and not step.overridden
                assert in_range(step.state) and in_range(step.next_state)


@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_valid_mode_overrides_are_replaced_by_keep_and_keep_is_learned(profile: str) -> None:
    gate = range_gate()
    streams = make_streams(3)
    agent = SpyAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    config = training_config(episodes=40, mask_mode=MaskMode.VALID)
    log = run_training(agent, SyntheticPatient(get_profile(profile), streams.patient), gate, config)
    steps = [step for episode in log.episodes for step in episode.steps]
    overridden = [step for step in steps if step.overridden]
    assert log.override_count == len(overridden) > 0
    for step, call in zip(steps, agent.calls):
        context = SafetyContext(completed_sets=step.decision)
        assert step.executed_action in gate.permitted_actions(step.state, context)
        assert call["action"] == action_index(step.executed_action)  # the executed action is learned
        assert in_range(step.state) and in_range(step.next_state)
        if step.overridden:
            assert step.executed_action is Action.KEEP and step.proposed_action is not Action.KEEP
            assert step.override_reasons == ("level_range",)
            assert step.next_state == step.state
            assert call["action"] == KEEP_INDEX != action_index(step.proposed_action)


def test_valid_mode_counts_grow_at_keep_not_at_the_forbidden_proposal() -> None:
    gate = range_gate()
    streams = make_streams(4)
    agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, greedy_config(1.0), streams.exploration)
    config = training_config(episodes=60, mask_mode=MaskMode.VALID)
    log = run_training(agent, SyntheticPatient(get_profile("advanced"), streams.patient), gate, config)
    expected = np.zeros((SPACE.size, NUMBER_OF_ACTIONS), dtype=np.int64)
    for episode in log.episodes:
        for step in episode.steps:
            expected[step.state_index, action_index(step.executed_action)] += 1
    assert (agent.update_counts == expected).all()
    # forbidden proposals (outside the range) were never counted as such
    context = SafetyContext(completed_sets=1)
    for step in (s for e in log.episodes for s in e.steps if s.overridden):
        assert agent.update_counts[step.state_index, action_index(step.proposed_action)] == 0 or (
            step.proposed_action in gate.permitted_actions(step.state, context)
        )


def test_start_outside_the_range_only_moves_toward_it() -> None:
    gate = range_gate()
    outside = DifficultyState(4, 1, 1)  # angle level above the [SIM] range
    streams = make_streams(5)
    agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    config = training_config(initial_state=outside, episodes=20)
    log = run_training(agent, SyntheticPatient(get_profile("intermediate"), streams.patient), gate, config)
    for episode in log.episodes:
        for step in episode.steps:
            assert step.next_state.target_angle_level <= step.state.target_angle_level
            assert step.next_state.target_angle_level >= RANGE.lowest.target_angle_level


# --- masks ---------------------------------------------------------------------------------------


def test_selection_masks_contain_keep_and_follow_the_mode() -> None:
    gate = range_gate()
    config = training_config()
    context = SafetyContext(completed_sets=1)
    valid_table = mask_table(SPACE, gate, context, MaskMode.VALID)
    permitted_table = mask_table(SPACE, gate, context, MaskMode.PERMITTED)
    assert valid_table.shape == permitted_table.shape == (SPACE.size, NUMBER_OF_ACTIONS)
    assert valid_table.dtype == permitted_table.dtype == np.bool_
    assert valid_table[:, KEEP_INDEX].all() and permitted_table[:, KEEP_INDEX].all()
    assert (permitted_table <= valid_table).all() and (permitted_table != valid_table).any()
    top = DifficultyState(4, 2, 3)
    mask = selection_mask(top, context, plain_gate(), config, MaskMode.PERMITTED)
    assert not mask[action_index(Action.INCREASE_ANGLE)] and mask[action_index(Action.DECREASE_ANGLE)]
    assert permitted_table[SPACE.index_of(START)].tolist() == selection_mask(
        START, context, gate, config, MaskMode.PERMITTED
    ).tolist()


def test_selection_mask_rejects_a_bad_mode() -> None:
    with pytest.raises(TypeError):
        selection_mask(START, SafetyContext(1), plain_gate(), training_config(), "permitted")  # pyright: ignore[reportArgumentType]  # invalid-input: a string is not a MaskMode


# --- determinism, bounds, streams ---------------------------------------------------------------


def train(seed: int, profile: str = "intermediate", episodes: int = 25, reward=REWARD):
    streams = make_streams(seed)
    agent = QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS, spec_example_config(), streams.exploration)
    patient = SyntheticPatient(get_profile(profile), streams.patient)
    log = run_training(agent, patient, range_gate(), training_config(episodes=episodes, reward=reward))
    return agent, log


def test_same_seed_gives_identical_logs_and_q_tables_and_other_seed_differs() -> None:
    agent_1, log_1 = train(7)
    agent_2, log_2 = train(7)
    agent_3, log_3 = train(8)
    assert log_1 == log_2
    assert (agent_1.q_table == agent_2.q_table).all()
    assert (agent_1.update_counts == agent_2.update_counts).all()
    assert log_1 != log_3 and (agent_1.q_table != agent_3.q_table).any()


@pytest.mark.parametrize("reward_name", ["default", "challenge"])
@pytest.mark.parametrize("profile", PROFILE_NAMES)
def test_q_values_are_finite_and_inside_the_theoretical_bounds(profile: str, reward_name: str) -> None:
    reward = REWARD if reward_name == "default" else replace(REWARD, challenge=simulation_example_challenge_config())
    gamma = spec_example_config().discount
    lower = min(0.0, reward.min_total / (1 - gamma))
    upper = max(0.0, reward.max_total / (1 - gamma))
    for seed in (11, 12):
        agent, log = train(seed, profile, episodes=20, reward=reward)
        q = agent.q_table
        assert np.isfinite(q).all()
        assert q.min() >= lower - 1e-9 and q.max() <= upper + 1e-9
        assert all(reward.min_total <= s.reward <= reward.max_total for e in log.episodes for s in e.steps)


def test_untouched_pairs_keep_q0_and_counters_match_the_log() -> None:
    agent, log = train(9)
    counts = agent.update_counts
    assert (agent.q_table[counts == 0] == 0.0).all()
    assert counts.sum() == agent.real_steps == log.real_steps
    assert log.planning_updates == 0 == agent.planning_updates


def test_make_streams_is_a_seed_sequence_spawn_in_a_fixed_order() -> None:
    streams = make_streams(2026)
    children = np.random.SeedSequence(2026).spawn(3)
    for generator, child in zip((streams.patient, streams.exploration, streams.planning), children):
        assert generator.random() == np.random.default_rng(child).random()
    draws = [g.random() for g in (make_streams(2026).patient, make_streams(2026).exploration, make_streams(2026).planning)]
    assert len(set(draws)) == 3  # the three streams are different
    assert make_streams(2026).patient.random() == make_streams(2026).patient.random()
    assert make_streams(1).patient.random() != make_streams(2).patient.random()


@pytest.mark.parametrize("bad, error", [(True, TypeError), (1.5, TypeError), ("1", TypeError), (-1, ValueError)])
def test_make_streams_validates_the_seed(bad: object, error: type[Exception]) -> None:
    with pytest.raises(error):
        make_streams(bad)  # pyright: ignore[reportArgumentType]  # invalid-input: a non-int seed must be rejected


def test_planning_stream_is_not_used_by_q_learning_so_it_does_not_perturb_the_patient() -> None:
    first = make_streams(3)
    second = make_streams(3)
    second.planning.random(1000)  # extra planning draws
    assert first.patient.random() == second.patient.random()


# --- configuration and mapping ---------------------------------------------------------------------


def test_training_config_validation() -> None:
    for kwargs, error in (
        (dict(sets_per_session=1), ValueError),
        (dict(sets_per_session=True), TypeError),
        (dict(sets_per_session=2.0), TypeError),
        (dict(episodes=0), ValueError),
        (dict(episodes=True), TypeError),
        (dict(mask_mode="permitted"), TypeError),
        (dict(epsilon_decay_trigger="every_episode"), TypeError),
        (dict(initial_state=DifficultyState(9, 0, 0)), ValueError),
    ):
        with pytest.raises(error):
            training_config(**kwargs)


def test_run_training_rejects_an_agent_of_the_wrong_size() -> None:
    patient, gate, config = FakePatient(), plain_gate(), training_config()
    with pytest.raises(ValueError):
        run_training(QLearningAgent(SPACE.size + 1, NUMBER_OF_ACTIONS, spec_example_config(), np.random.default_rng(0)),
                     patient, gate, config)
    with pytest.raises(ValueError):
        run_training(QLearningAgent(SPACE.size, NUMBER_OF_ACTIONS - 1, spec_example_config(), np.random.default_rng(0)),
                     patient, gate, config)


@pytest.mark.parametrize(
    "next_set, quit_flag, stop, outcome",
    [
        (2, False, False, RewardOutcome.CONTINUE),
        (3, False, False, RewardOutcome.SESSION_COMPLETED),
        (2, True, False, RewardOutcome.PATIENT_QUIT),
        (3, True, False, RewardOutcome.PATIENT_QUIT),
        (2, False, True, RewardOutcome.SAFETY_STOP),
        (2, True, True, RewardOutcome.SAFETY_STOP),
    ],
)
def test_reward_outcome_mapping(next_set: int, quit_flag: bool, stop: bool, outcome: RewardOutcome) -> None:
    step = make_transition(START, Action.KEEP, DIFFICULTY, next_set_number=next_set, sets_per_session=3,
                           patient_stopped_early=quit_flag, safety_stop=stop)
    assert reward_outcome_of(step) is outcome


def test_run_episode_returns_a_log_with_the_given_episode_number() -> None:
    log = run_episode(spy_agent(), FakePatient(), plain_gate(), training_config(), 42)
    assert log.episode == 42 and all(step.episode == 42 for step in log.steps)
    assert len(log.steps) == 4 and log.outcome is RewardOutcome.SESSION_COMPLETED
    assert log.total_reward == pytest.approx(3 * 3.375 + 4.375, abs=1e-12)
