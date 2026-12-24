"""ALG-001 Phase 1: terminal / truncated semantics of every runner, row by row (PLAN sections 3.8, 5.5, 8.7).

The table of the specification (IMPLEMENTATION.md section 7):

| outcome           | Model A runner | Model B, D-052 off | Model B, D-052 on (pre-training, app) |
|-------------------|----------------|--------------------|---------------------------------------|
| CONTINUE          | bootstrap      | bootstrap          | bootstrap                             |
| SESSION_COMPLETED | y = r          | y = r              | bootstrap from (d_N, p_N), its mask   |
| PATIENT_QUIT      | y = r          | y = r              | y = r                                 |
| SAFETY_STOP       | bootstrap      | never produced     | never produced                        |

A recording agent double captures the flags passed to `learn`; a scripted patient fixes the outcomes.
Also: first-set quit, quit in the last set, N = 2, the logged flags (F-10), the epsilon decay rule,
the stored Dyna-Q outcome, and the pre-training course boundary (F-9, on a reduced configuration).
"""

import importlib.util
import io
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config
from backend.core.performance import PerformanceLevel, simulation_example_performance_config
from backend.reward import RewardOutcome, simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_index
from backend.safety.constraints import (
    NoEasierAfterHighAccuracyConstraint,
    NoHarderAfterLowAccuracyConstraint,
    SafetyContext,
)
from backend.safety.gate import SafetyGate
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import EpisodeLog, EpsilonDecayTrigger, TrainingConfig, run_episode, selection_mask

ROOT = Path(__file__).resolve().parents[1]
CONFIG = simulation_example_config()
PERFORMANCE = simulation_example_performance_config()
SPACE_A = StateSpace(CONFIG)
SPACE_B = ModelBStateSpace(CONFIG)
START = DifficultyState(2, 1, 1)
GATE = SafetyGate(CONFIG, [NoHarderAfterLowAccuracyConstraint(0.6), NoEasierAfterHighAccuracyConstraint(0.9)])


@dataclass(frozen=True)
class _Observation:
    required_repetitions: int
    completed_repetitions: int
    completed: bool
    early_termination: bool
    target_accuracy: float | None
    movement_quality: float | None
    completion_time_s: float


@dataclass(frozen=True)
class _Played:
    observation: _Observation


class _ScriptedPatient:
    """Completes every set with the given accuracy, except a quit (0 repetitions) at set `quit_at`."""

    def __init__(self, accuracy: float = 0.8, quit_at: int | None = None) -> None:
        self.accuracy = accuracy
        self.quit_at = quit_at
        self.sets = 0

    def start_session(self) -> None:
        self.sets = 0

    def perform_set(self, settings: ExerciseSettings) -> _Played:
        self.sets += 1
        reps = settings.required_repetitions
        if self.sets == self.quit_at:
            return _Played(_Observation(reps, 0, False, True, None, None, 0.0))
        return _Played(_Observation(reps, reps, True, False, self.accuracy, 0.7, 3.0 * reps))


@dataclass
class _Learned:
    state: int
    action: int
    reward: float
    next_state: int
    next_mask: np.ndarray | None
    terminal: bool
    truncated: bool


class _RecordingAgent:
    """LearningAgent double: always proposes `action`, records every `learn` call and every decay."""

    def __init__(self, n_states: int, action: Action = Action.KEEP) -> None:
        self.n_states = n_states
        self.n_actions = NUMBER_OF_ACTIONS
        self.epsilon = 0.5
        self.action = action
        self.calls: list[_Learned] = []
        self.decays = 0

    def select_action(self, state: int, mask: np.ndarray) -> int:
        return action_index(self.action)

    def greedy_action(self, state: int, mask: np.ndarray) -> int:
        return action_index(self.action)

    def learn(self, state: int, action: int, reward: float, next_state: int, next_mask: np.ndarray | None,
              *, terminal: bool, truncated: bool) -> None:
        self.calls.append(_Learned(state, action, reward, next_state, None if next_mask is None else next_mask.copy(),
                                   terminal, truncated))

    def decay_epsilon(self) -> None:
        self.decays += 1


def _config(sets: int = 5, trigger: EpsilonDecayTrigger = EpsilonDecayTrigger.SUCCESSFUL_EPISODE) -> TrainingConfig:
    return TrainingConfig(difficulty=CONFIG, reward=simulation_example_reward_config(), initial_state=START,
                          sets_per_session=sets, episodes=1, epsilon_decay_trigger=trigger)


def _flags(agent: _RecordingAgent) -> list[tuple[bool, bool, bool]]:
    """(terminal, truncated, mask given) per learn call."""
    return [(c.terminal, c.truncated, c.next_mask is not None) for c in agent.calls]


CONTINUE = (False, False, True)
TERMINAL = (True, False, False)
BOOTSTRAP_TRUNCATED = (False, True, True)


def test_model_a_completed_session() -> None:
    agent = _RecordingAgent(SPACE_A.size)
    log = run_episode(agent, _ScriptedPatient(), GATE, _config(), 0)
    assert _flags(agent) == [CONTINUE] * 3 + [TERMINAL]
    assert [s.reward_outcome for s in log.steps][-1] is RewardOutcome.SESSION_COMPLETED
    assert [(s.terminal, s.truncated) for s in log.steps] == [(False, False)] * 3 + [(True, False)]
    assert agent.decays == 1


def test_model_a_quit_is_terminal_and_does_not_decay_by_default() -> None:
    agent = _RecordingAgent(SPACE_A.size)
    log = run_episode(agent, _ScriptedPatient(quit_at=3), GATE, _config(), 0)
    assert _flags(agent) == [CONTINUE, TERMINAL]
    assert log.steps[-1].reward_outcome is RewardOutcome.PATIENT_QUIT and agent.calls[-1].reward < 0
    assert agent.decays == 0
    every = _RecordingAgent(SPACE_A.size)
    run_episode(every, _ScriptedPatient(quit_at=3), GATE, _config(trigger=EpsilonDecayTrigger.EVERY_EPISODE), 0)
    assert every.decays == 1


def test_model_a_safety_stop_is_truncated_and_bootstraps() -> None:
    agent = _RecordingAgent(SPACE_A.size)
    log = run_episode(agent, _ScriptedPatient(), GATE, _config(), 0, safety_stop_rule=lambda n, s: n == 3)
    assert _flags(agent) == [CONTINUE, BOOTSTRAP_TRUNCATED]
    assert log.steps[-1].reward_outcome is RewardOutcome.SAFETY_STOP
    assert (log.steps[-1].terminal, log.steps[-1].truncated) == (False, True)
    assert agent.decays == 0


@pytest.mark.parametrize("continue_across_sessions", [False, True])
def test_model_b_completed_session_rows(continue_across_sessions: bool) -> None:
    """D-052 off: the last step is terminal. On: it is LEARNED as truncated from (d_N, p_N) with that
    state's guarded mask, while the LOG still says terminal=True, truncated=False (F-10)."""
    agent = _RecordingAgent(SPACE_B.size)
    log, levels = run_episode_model_b(agent, _ScriptedPatient(accuracy=0.95), GATE, _config(), PERFORMANCE, 0,
                                      continue_across_sessions=continue_across_sessions)
    last = BOOTSTRAP_TRUNCATED if continue_across_sessions else TERMINAL
    assert _flags(agent) == [CONTINUE] * 3 + [last]
    assert [(s.terminal, s.truncated) for s in log.steps][-1] == (True, False)  # logged outcome, not the target
    assert levels == (PerformanceLevel.HIGH,) * 5
    final = log.steps[-1]
    assert agent.calls[-1].next_state == SPACE_B.index_of(final.next_state, PerformanceLevel.HIGH)
    if continue_across_sessions:
        expected_mask = selection_mask(final.next_state, SafetyContext(completed_sets=5, last_target_accuracy=0.95),
                                       GATE, _config(), _config().mask_mode)
        mask = agent.calls[-1].next_mask
        assert mask is not None and np.array_equal(mask, expected_mask)
        assert not mask[action_index(Action.INCREASE_ZONE)]  # the D-055 guard is in the bootstrap mask
    assert agent.decays == 1


@pytest.mark.parametrize("continue_across_sessions", [False, True])
@pytest.mark.parametrize("quit_at", [3, 5])
def test_model_b_quit_is_terminal_with_and_without_d052(continue_across_sessions: bool, quit_at: int) -> None:
    """A quit, also in the LAST set (PATIENT_QUIT wins over completion), is terminal in both settings."""
    agent = _RecordingAgent(SPACE_B.size)
    log, levels = run_episode_model_b(agent, _ScriptedPatient(quit_at=quit_at), GATE, _config(), PERFORMANCE, 0,
                                      continue_across_sessions=continue_across_sessions)
    assert _flags(agent) == [CONTINUE] * (quit_at - 2) + [TERMINAL]
    assert log.steps[-1].reward_outcome is RewardOutcome.PATIENT_QUIT
    assert levels[-1] is PerformanceLevel.LOW  # 0 repetitions: accuracy None counts as LOW (not used: terminal)
    assert agent.decays == 0


def test_model_a_quit_in_the_last_set_is_a_quit() -> None:
    agent = _RecordingAgent(SPACE_A.size)
    log = run_episode(agent, _ScriptedPatient(quit_at=5), GATE, _config(), 0)
    assert _flags(agent) == [CONTINUE] * 3 + [TERMINAL]
    assert log.steps[-1].reward_outcome is RewardOutcome.PATIENT_QUIT


@pytest.mark.parametrize("model", ["A", "B"])
def test_first_set_quit_learns_nothing(model: str) -> None:
    for trigger, decays in ((EpsilonDecayTrigger.SUCCESSFUL_EPISODE, 0), (EpsilonDecayTrigger.EVERY_EPISODE, 1)):
        if model == "A":
            agent = _RecordingAgent(SPACE_A.size)
            log = run_episode(agent, _ScriptedPatient(quit_at=1), GATE, _config(trigger=trigger), 0)
        else:
            agent = _RecordingAgent(SPACE_B.size)
            log, levels = run_episode_model_b(agent, _ScriptedPatient(quit_at=1), GATE, _config(trigger=trigger),
                                              PERFORMANCE, 0, continue_across_sessions=True)
            assert levels == ()
        assert log.first_set_quit and log.steps == () and agent.calls == []
        assert agent.decays == decays


@pytest.mark.parametrize("continue_across_sessions", [False, True])
def test_two_sets_per_session_has_one_decision_that_is_also_the_last(continue_across_sessions: bool) -> None:
    agent = _RecordingAgent(SPACE_B.size)
    run_episode_model_b(agent, _ScriptedPatient(), GATE, _config(sets=2), PERFORMANCE, 0,
                        continue_across_sessions=continue_across_sessions)
    assert _flags(agent) == [BOOTSTRAP_TRUNCATED if continue_across_sessions else TERMINAL]
    model_a = _RecordingAgent(SPACE_A.size)
    run_episode(model_a, _ScriptedPatient(), GATE, _config(sets=2), 0)
    assert _flags(model_a) == [TERMINAL]


@pytest.mark.parametrize("continue_across_sessions", [False, True])
def test_dyna_q_stores_the_flags_it_learned(continue_across_sessions: bool) -> None:
    """The model keeps (r, s', mask or None, terminal, truncated) exactly as learned."""
    agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, spec_example_config(),
                       DynaQConfig(planning_steps=0, model_kind=ModelKind.ALL_OUTCOMES),
                       np.random.default_rng(3), np.random.default_rng(4))
    log, _ = run_episode_model_b(agent, _ScriptedPatient(), GATE, _config(), PERFORMANCE, 0,
                                 continue_across_sessions=continue_across_sessions)
    last = log.steps[-1]
    stored = agent.model_outcomes(last.state_index, action_index(last.executed_action))[-1]
    assert stored.next_state == last.next_state_index
    assert (stored.terminal, stored.truncated) == ((False, True) if continue_across_sessions else (True, False))
    assert (stored.next_mask is None) == (not continue_across_sessions)


# ----- F-10: nobody reads the logged flags to rebuild learning targets ----------------------------


def test_f10_no_consumer_reads_the_logged_terminal_or_truncated_flags() -> None:
    """F-10 refuted as a bug: the logged `StepRecord.terminal/truncated` differ from the learned flags under
    D-052 (asserted above), but no module of backend/training, scripts/ or experiments/ reads `.terminal` or
    `.truncated` of a record (it is documented in `run_episode_model_b`)."""
    readers = []
    for folder in ("backend/training", "scripts", "experiments"):
        for path in sorted((ROOT / folder).glob("*.py")):
            readers.extend(f"{path.relative_to(ROOT)}:{line}" for line in _attribute_reads(path.read_text(encoding="utf-8")))
    assert readers == []
    # Negative controls: the scan finds a real read and ignores strings, comments and other names.
    assert _attribute_reads("x = step.terminal\ny = record.truncated\n") == [1, 2]
    assert _attribute_reads("'step.terminal'  # step.truncated\nz = transition.is_terminal\n") == []


def _attribute_reads(source: str) -> list[int]:
    """Lines of code (not strings or comments) with an attribute access `.terminal` or `.truncated`."""
    tokens = [t for t in tokenize.generate_tokens(io.StringIO(source).readline)
              if t.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT)]
    return [b.start[0] for a, b in zip(tokens, tokens[1:])
            if a.type == tokenize.OP and a.string == "." and b.type == tokenize.NAME and b.string in ("terminal", "truncated")]


# ----- F-9: the pre-training course boundary ---------------------------------------------------


def _load_pretrain() -> ModuleType:
    spec = importlib.util.spec_from_file_location("pretrain_web_agent_alg001", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_f9_last_session_of_a_course_bootstraps_although_the_patient_is_replaced(monkeypatch: pytest.MonkeyPatch) -> None:
    """F-9 confirmed (fix deferred, D-073 Proposed): with D-052, the last COMPLETED session of every course
    is learned as truncated (bootstrapping from (d_N, p_N)), but the next session of that profile is a NEW
    patient at the initial difficulty, so the premise of D-052 ("the next session continues from that level")
    does not hold there. Reduced configuration: courses of 2 sessions, 4 sessions per profile, no planning."""
    module = _load_pretrain()
    monkeypatch.setattr(module, "COURSE_SESSIONS", 2)
    monkeypatch.setattr(module, "SESSIONS_PER_PROFILE", 4)
    monkeypatch.setattr(module, "PLANNING_STEPS", 0)
    sessions: list[_Session] = []
    original = module.run_episode_model_b

    def recording_runner(agent: DynaQAgent, patient: object, gate: SafetyGate, config: TrainingConfig,
                         performance: object, episode: int, **kwargs: bool) -> tuple[EpisodeLog, tuple[PerformanceLevel, ...]]:
        before = agent.real_steps
        log, levels = original(agent, patient, gate, config, performance, episode, **kwargs)
        sessions.append(_Session(id(patient), config.initial_state, log, agent.real_steps - before,
                                 kwargs.get("continue_across_sessions", False)))
        return log, levels

    monkeypatch.setattr(module, "run_episode_model_b", recording_runner)
    learned: list[tuple[bool, bool]] = []
    original_learn = DynaQAgent.learn

    def recording_learn(self: DynaQAgent, state: int, action: int, reward: float, next_state: int,
                        next_mask: np.ndarray | None, *, terminal: bool, truncated: bool) -> None:
        learned.append((terminal, truncated))
        original_learn(self, state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)

    monkeypatch.setattr(DynaQAgent, "learn", recording_learn)
    agent, stats = module.pretrain("B", guard=False)
    assert stats["sessions"] == 24 and len(sessions) == 24 and agent.real_steps == len(learned)
    profiles = len(module.PROFILE_NAMES)
    # Session order: course c, position k (0 or 1), profile i -> index (2 c + k) * profiles + i.
    flags = iter(learned)
    per_session = [[next(flags) for _ in range(session.learned)] for session in sessions]
    checked = 0
    for index, session in enumerate(sessions):
        assert session.continue_across_sessions is True
        position, course = (index // profiles) % 2, index // (2 * profiles)
        steps = session.log.steps
        completed = bool(steps) and steps[-1].reward_outcome is RewardOutcome.SESSION_COMPLETED
        if position == 1 and course == 0 and completed:
            assert per_session[index][-1] == (False, True)  # bootstrapped across the course boundary
            successor = sessions[index + profiles]
            assert successor.patient != session.patient  # a new patient ...
            assert successor.start == module.training_config().initial_state  # ... at the initial level
            checked += 1
    assert checked >= 1, "no completed last-of-course session in the reduced run: the check would be vacuous"


@dataclass(frozen=True)
class _Session:
    patient: int  # id() of the patient object
    start: DifficultyState
    log: EpisodeLog
    learned: int  # number of learn calls in this session
    continue_across_sessions: bool
