"""ALG-001 Cycle 2: tests of the state-representation experiment (PLAN.md Revision 2, R2.11).

The equivalence gate (R2.4) must pass before any experiment run: with the B0 encoder the mirrored runner
reproduces `run_episode_model_b` bit for bit (logs, levels, Q-table, update counts, Dyna-Q model and the
generator states), and `train_arm("B0", ...)` reproduces the pre-training agent.
"""

from dataclasses import dataclass, replace
import importlib.util
from pathlib import Path
import sys
from types import ModuleType

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState
from backend.core.performance import PerformanceLevel, simulation_example_performance_config
from backend.reward import RewardOutcome, reward_for_step, simulation_example_reward_config
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.model_b import ModelBStateSpace
from backend.rl.q_learning import spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS
from backend.simulation.patient import SetObservation, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training.model_b_runner import run_episode_model_b
from backend.training.runner import EpisodeLog, StepRecord, make_streams
from experiments import state_representation as sr
from experiments.version1 import pin_version1

ROOT = Path(__file__).resolve().parents[1]
CONFIG = sr.experiment_training_config()
DIFFICULTY = CONFIG.difficulty
PERFORMANCE = simulation_example_performance_config()


def _load_pretrain() -> ModuleType:
    spec = importlib.util.spec_from_file_location("pretrain_web_agent_alg001_c2", ROOT / "scripts" / "pretrain_web_agent.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    # ALG-001 Cycle 2 is version-1 historical research (experiments/version1.py): compare with the
    # version-1 protocol. The version-2 difference is pinned in tests/test_version1_pin.py.
    return pin_version1(module)


def _agent(n_states: int, seed: int, planning: int) -> tuple[DynaQAgent, np.random.Generator, np.random.Generator]:
    exploration, planning_rng = np.random.default_rng([seed, 1]), np.random.default_rng([seed, 2])
    agent = DynaQAgent(n_states, NUMBER_OF_ACTIONS, spec_example_config(),
                       DynaQConfig(planning_steps=planning, model_kind=ModelKind.LAST_OBSERVATION), exploration, planning_rng)
    return agent, exploration, planning_rng


def _same_model(a: DynaQAgent, b: DynaQAgent) -> bool:
    if a.observed_pairs != b.observed_pairs:
        return False
    for pair in a.observed_pairs:
        for x, y in zip(a.model_outcomes(*pair), b.model_outcomes(*pair), strict=True):
            if (x.reward, x.next_state, x.terminal, x.truncated) != (y.reward, y.next_state, y.terminal, y.truncated):
                return False
            if (x.next_mask is None) != (y.next_mask is None) or (x.next_mask is not None and y.next_mask is not None
                                                                  and not np.array_equal(x.next_mask, y.next_mask)):
                return False
    return True


# ----- equivalence gate (R2.4) ---------------------------------------------------------------------------


@pytest.mark.parametrize("profile_index", range(len(PROFILE_NAMES)))
@pytest.mark.parametrize("continue_across", [True, False])
def test_equivalence_gate_with_the_production_model_b_runner(profile_index: int, continue_across: bool) -> None:
    """Same seeds: learning sessions of a course, then frozen sessions; everything equal bit for bit."""
    boundary = sr.Boundary.D052 if continue_across else sr.Boundary.TERMINAL
    encoder = sr.ModelBEncoder(DIFFICULTY)
    gate = sr.make_gate(DIFFICULTY, guard=False)
    for seed in (3, 8):
        ref, ref_exp, ref_plan = _agent(encoder.n_states, seed, planning=10)
        mir, mir_exp, mir_plan = _agent(encoder.n_states, seed, planning=10)
        ref_rng, mir_rng = np.random.default_rng([seed, 9]), np.random.default_rng([seed, 9])
        ref_patient = SyntheticPatient(get_profile(PROFILE_NAMES[profile_index]), ref_rng)
        mir_patient = SyntheticPatient(get_profile(PROFILE_NAMES[profile_index]), mir_rng)
        ref_state = mir_state = CONFIG.initial_state
        for k in range(8):
            learn = k < 6
            ref_log, ref_levels = run_episode_model_b(ref, ref_patient, gate, replace(CONFIG, initial_state=ref_state),
                                                      PERFORMANCE, k, learn=learn, continue_across_sessions=continue_across)
            mir_log, mir_levels, pending = sr.run_episode_encoded(mir, mir_patient, gate, replace(CONFIG, initial_state=mir_state),
                                                                  PERFORMANCE, encoder, k, learn=learn, boundary=boundary)
            assert pending is None
            assert ref_log == mir_log and ref_levels == mir_levels
            ref_state, mir_state = sr.final_state(ref_log, ref_state), sr.final_state(mir_log, mir_state)
        assert np.array_equal(ref.q_table, mir.q_table) and np.array_equal(ref.update_counts, mir.update_counts)
        assert ref.epsilon == mir.epsilon and ref.real_steps == mir.real_steps and _same_model(ref, mir)
        for x, y in ((ref_exp, mir_exp), (ref_plan, mir_plan), (ref_rng, mir_rng)):
            assert x.bit_generator.state == y.bit_generator.state


def test_equivalence_gate_train_arm_b0_equals_the_pretraining_agent(monkeypatch: pytest.MonkeyPatch) -> None:
    """`train_arm("B0")` with 120 sessions = `pretrain("B", guard=False)` with SESSIONS_PER_PROFILE = 20."""
    pw = _load_pretrain()
    monkeypatch.setattr(pw, "SESSIONS_PER_PROFILE", 20)
    monkeypatch.setattr(pw, "PLANNING_STEPS", 10)
    monkeypatch.setattr(pw, "SEED", 4242)
    reference, _ = pw.pretrain("B", guard=False)
    saved, stats = sr.train_arm("B0", 4242, 120, (120,), (1.0, 2.0), planning_steps=10)
    assert stats["sessions"] == 120 and stats["real_steps"] == reference.real_steps
    assert np.array_equal(saved[-1].q_table, reference.q_table)
    assert np.array_equal(saved[-1].update_counts, reference.update_counts)


def test_shared_settings_equal_the_pretraining_script() -> None:
    pw = _load_pretrain()
    assert sr.spec_reward_config() == pw.reward_config()
    assert sr.experiment_training_config() == pw.training_config()
    assert (sr.COURSE_SESSIONS, sr.PLANNING_STEPS, sr.CHALLENGE_WEIGHT) == (pw.COURSE_SESSIONS, pw.PLANNING_STEPS, pw.CHALLENGE_WEIGHT)
    for guard in (False, True):
        ours, theirs = sr.make_gate(DIFFICULTY, guard), pw.make_gate(DIFFICULTY, guard)
        for state in ModelBStateSpace(DIFFICULTY).difficulty_space:
            for accuracy in (None, 0.0, 0.59, 0.6, 0.89, 0.9, 1.0):
                context = sr.SafetyContext(completed_sets=1, last_target_accuracy=accuracy)
                assert ours.permitted_actions(state, context) == theirs.permitted_actions(state, context)


def test_seed_derivation_is_the_registered_one() -> None:
    expected = int(np.random.SeedSequence(2026, spawn_key=(10, 3)).generate_state(1)[0])
    assert sr.family_seed(sr.FAMILY_TRAINING, 3) == expected
    assert len({sr.family_seed(f, 0) for f in (10, 11, 12, 13)}) == 4


# ----- encoders -----------------------------------------------------------------------------------------


def _obs(accuracy: float | None, reps: int = 5, done: int = 5, seconds: float = 15.0) -> SetObservation:
    return SetObservation(reps, done, done == reps, done < reps, accuracy, None if done == 0 else 2.0,
                          None if done == 0 else 0.8, seconds)


def _contexts(decisions: int = 4) -> list[sr.DecisionContext]:
    """Every (d, p, t, previous level) combination, with z = 1."""
    out = []
    levels = {PerformanceLevel.LOW: 0.3, PerformanceLevel.MEDIUM: 0.7, PerformanceLevel.HIGH: 1.0}
    for state in ModelBStateSpace(DIFFICULTY).difficulty_space:
        for level, acc in levels.items():
            for t in range(1, decisions + 1):
                for prev in (None, *levels.values()):
                    if (t == 1) != (prev is None):
                        continue
                    observations = (_obs(acc),) if prev is None else (*[_obs(prev)] * (t - 1), _obs(acc))
                    out.append(sr.DecisionContext(state, level, t, observations, 0))
    return out


@pytest.mark.parametrize("arm", ["B0", "Bt", "BF", "BH", "BO"])
def test_encoders_are_in_range_and_b0_matches_the_model_b_index(arm: str) -> None:
    encoder = sr.make_encoder(arm, DIFFICULTY, (0.95, 1.05))
    base = ModelBStateSpace(DIFFICULTY)
    seen = set()
    for ctx in _contexts():
        index = encoder.encode(ctx)
        assert 0 <= index < encoder.n_states
        seen.add(index)
        if arm == "B0":
            assert index == base.index_of(ctx.difficulty, ctx.level)
    assert encoder.n_states == {"B0": 180, "Bt": 720, "BF": 540, "BH": 720, "BO": 1080}[arm]
    if arm in ("Bt", "BH"):
        assert len(seen) == 720  # bijection: every combination of the product space is hit once


def test_encoders_are_bijective_on_their_product_space() -> None:
    bt, bh, bo = sr.SetIndexEncoder(DIFFICULTY), sr.HistoryEncoder(DIFFICULTY, PERFORMANCE), sr.OracleProfileEncoder(DIFFICULTY)
    base = sr.ModelBEncoder(DIFFICULTY)
    ctx = _contexts()[0]
    assert {bo.encode(replace(ctx, profile_index=i)) for i in range(6)} == {6 * base.encode(ctx) + i for i in range(6)}
    assert bt.encode(replace(ctx, decision=4)) == 4 * base.encode(ctx) + 3
    assert bh.encode(ctx) == 4 * base.encode(ctx) + 3  # t = 1: NONE
    with pytest.raises(ValueError):
        bt.encode(replace(ctx, decision=5))


@pytest.mark.parametrize("arm", ["B0", "Bt", "BF", "BH"])
def test_non_oracle_encoders_do_not_read_the_profile(arm: str) -> None:
    encoder = sr.make_encoder(arm, DIFFICULTY, (0.95, 1.05))
    for ctx in _contexts()[:200]:
        assert encoder.encode(replace(ctx, profile_index=None)) == encoder.encode(replace(ctx, profile_index=999))


def test_oracle_needs_the_profile_and_is_labelled_not_deployable() -> None:
    with pytest.raises(ValueError):
        sr.OracleProfileEncoder(DIFFICULTY).encode(replace(_contexts()[0], profile_index=None))
    assert "not deployable" in sr.arm_label("BO") and sr.arm_label("B0") == "B0"


def test_fatigue_proxy_and_bins_by_hand() -> None:
    first = _obs(0.8, seconds=15.0)  # 3 s per repetition
    assert sr.fatigue_proxy([first]) == 1.0
    assert sr.fatigue_proxy([first, _obs(0.8, seconds=18.0)]) == pytest.approx(1.2)
    assert sr.fatigue_proxy([first, _obs(None, done=0, seconds=0.0)]) is None
    encoder = sr.FatigueProxyEncoder(DIFFICULTY, 1.25, 1.5)
    base = _obs(0.8, seconds=10.0)  # 2 s per repetition (exact binary fractions below)
    assert encoder.fatigue_bin([base]) == 0
    assert encoder.fatigue_bin([base, _obs(0.8, seconds=12.5)]) == 1  # z = 1.25 exactly: bin 1
    assert encoder.fatigue_bin([base, _obs(0.8, seconds=15.0)]) == 2  # z = 1.5 exactly: bin 2
    assert encoder.fatigue_bin([first, _obs(None, done=0, seconds=0.0)]) == 2
    with pytest.raises(ValueError):
        sr.FatigueProxyEncoder(DIFFICULTY, 1.3, 1.1)


def test_cut_point_calibration_is_deterministic_and_uses_only_non_learning_policies() -> None:
    a, values = sr.calibrate_cut_points(1, 3)
    b, _ = sr.calibrate_cut_points(1, 3)
    assert a == b and a[0] < a[1] and len(values) > 10
    assert set(sr.REFERENCES) == {"rule_baseline", "fixed_start"}
    assert a == tuple(float(v) for v in np.quantile(np.array(values), [1 / 3, 2 / 3]))


# ----- TRUE_NEXT boundary ---------------------------------------------------------------------------------


@dataclass
class _Learn:
    state: int
    action: int
    reward: float
    next_state: int
    next_mask: np.ndarray | None
    terminal: bool
    truncated: bool


class RecordingAgent:
    """Always KEEP; records every learn call."""

    def __init__(self, n_states: int) -> None:
        self.n_states, self.n_actions, self.epsilon = n_states, NUMBER_OF_ACTIONS, 0.0
        self.calls: list[_Learn] = []

    def select_action(self, state: int, mask: np.ndarray) -> int:
        return 0

    def greedy_action(self, state: int, mask: np.ndarray) -> int:
        return 0

    def learn(self, state: int, action: int, reward: float, next_state: int, next_mask: np.ndarray | None, *,
              terminal: bool, truncated: bool) -> None:
        self.calls.append(_Learn(state, action, reward, next_state, next_mask, terminal, truncated))

    def decay_epsilon(self) -> None:
        pass


@dataclass(frozen=True)
class _Played:
    observation: SetObservation


class ScriptedPatient:
    """Plays scripted observations, one list per session."""

    def __init__(self, sessions: list[list[SetObservation]]) -> None:
        self._sessions, self._set = list(sessions), 0
        self._current: list[SetObservation] = []

    def start_session(self) -> None:
        self._current, self._set = self._sessions.pop(0), 0

    def perform_set(self, settings: object) -> _Played:
        self._set += 1
        return _Played(self._current[self._set - 1])


def _complete_session() -> list[SetObservation]:
    return [_obs(0.8, reps=5) for _ in range(5)]


def test_true_next_learns_the_pending_step_at_the_next_first_decision() -> None:
    encoder = sr.ModelBEncoder(DIFFICULTY)
    agent = RecordingAgent(encoder.n_states)
    patient = ScriptedPatient([_complete_session(), _complete_session()])
    gate = sr.make_gate(DIFFICULTY, guard=False)
    log1, _, pending = sr.run_episode_encoded(agent, patient, gate, CONFIG, PERFORMANCE, encoder, 0,
                                              boundary=sr.Boundary.TRUE_NEXT)
    assert sr.completed(log1) and pending is not None and len(agent.calls) == 3  # the last step is held
    log2, _, pending2 = sr.run_episode_encoded(agent, patient, gate, CONFIG, PERFORMANCE, encoder, 1,
                                               boundary=sr.Boundary.TRUE_NEXT, pending=pending)
    held = agent.calls[3]
    first_decision_index = log2.steps[0].state_index
    assert (held.state, held.reward, held.next_state) == (pending.state_index, pending.reward, first_decision_index)
    assert held.truncated and not held.terminal and held.next_mask is not None
    assert first_decision_index == encoder.encode(sr.DecisionContext(CONFIG.initial_state, PerformanceLevel.MEDIUM, 1,
                                                                     (_obs(0.8),)))
    assert pending2 is not None and len(agent.calls) == 3 + 1 + 3  # nothing is learned twice


def test_true_next_first_set_quit_and_course_end_make_the_pending_step_terminal() -> None:
    encoder = sr.ModelBEncoder(DIFFICULTY)
    agent = RecordingAgent(encoder.n_states)
    quit_first = [_obs(None, done=0, seconds=0.0)]
    patient = ScriptedPatient([_complete_session(), quit_first])
    gate = sr.make_gate(DIFFICULTY, guard=False)
    _, _, pending = sr.run_episode_encoded(agent, patient, gate, CONFIG, PERFORMANCE, encoder, 0, boundary=sr.Boundary.TRUE_NEXT)
    assert pending is not None
    log, _, after = sr.run_episode_encoded(agent, patient, gate, CONFIG, PERFORMANCE, encoder, 1,
                                           boundary=sr.Boundary.TRUE_NEXT, pending=pending)
    assert log.first_set_quit and after is None
    assert agent.calls[-1].terminal and agent.calls[-1].next_mask is None and len(agent.calls) == 4
    sr.learn_pending_terminal(agent, pending)  # what train_arm does at the end of a course
    assert agent.calls[-1].terminal and not agent.calls[-1].truncated


def test_d052_and_terminal_boundaries_learn_the_last_step_immediately() -> None:
    encoder = sr.ModelBEncoder(DIFFICULTY)
    gate = sr.make_gate(DIFFICULTY, guard=False)
    for boundary, terminal in ((sr.Boundary.D052, False), (sr.Boundary.TERMINAL, True)):
        agent = RecordingAgent(encoder.n_states)
        _, _, pending = sr.run_episode_encoded(agent, ScriptedPatient([_complete_session()]), gate, CONFIG, PERFORMANCE,
                                               encoder, 0, boundary=boundary)
        assert pending is None and len(agent.calls) == 4
        assert agent.calls[-1].terminal is terminal and agent.calls[-1].truncated is not terminal


# ----- metrics on hand-built logs -------------------------------------------------------------------------


def test_needed_direction_and_band_boundaries() -> None:
    assert [sr.needed_direction(a) for a in (None, 0.0, 0.5999, 0.6, 0.8999, 0.9, 1.0)] == [-1, -1, -1, 0, 0, 1, 1]
    assert [sr.in_band(a) for a in (None, 0.5999, 0.6, 0.9, 0.9001)] == [False, False, True, True, False]


def _step(state: DifficultyState, action: Action, observation: SetObservation, outcome: RewardOutcome, decision: int = 1) -> StepRecord:
    return StepRecord(0, decision, state, 0, 0.0, action, action, False, (), state, 0, observation, outcome, 0.0,
                      outcome is not RewardOutcome.CONTINUE, False)


def test_session_metrics_count_needed_correct_wrong_and_the_infeasible_exclusion() -> None:
    hardest = DifficultyState(4, 0, 3)
    gate = sr.make_gate(DIFFICULTY, guard=False)
    observations = [_obs(1.0), _obs(0.3), _obs(0.7)]
    log = EpisodeLog(0, False, (
        _step(hardest, Action.KEEP, observations[1], RewardOutcome.CONTINUE, 1),  # harder needed, infeasible
        _step(hardest, Action.INCREASE_ZONE, observations[2], RewardOutcome.CONTINUE, 2),  # easier needed, done
    ))
    counts = sr.new_counts()
    sr.add_session_metrics(counts, log, observations, gate, DIFFICULTY, np.zeros((180, 7)))
    assert (counts["needed"], counts["appropriate"], counts["wrong"]) == (2, 1, 0)
    assert (counts["needed_feasible"], counts["appropriate_feasible"]) == (1, 1)
    assert (counts["sets_after_decision"], counts["sets_in_band"]) == (2, 1)
    assert counts["decisions_unvisited"] == 2 and counts["completed"] == 0
    metrics = sr.metrics_of(counts)
    assert metrics["M3i_appropriate"] == 0.5 and metrics["M3ii_appropriate_feasible"] == 1.0


def test_default_reward_rescoring_equals_reward_for_step() -> None:
    state = DifficultyState(2, 1, 1)
    obs = [_obs(0.7), _obs(0.95)]
    log = EpisodeLog(0, False, (_step(state, Action.KEEP, obs[0], RewardOutcome.CONTINUE, 1),
                                _step(state, Action.INCREASE_ANGLE, obs[1], RewardOutcome.SESSION_COMPLETED, 2)))
    config = simulation_example_reward_config()
    expected = (reward_for_step(obs[0], RewardOutcome.CONTINUE, config, difficulty_changed=False).total
                + 0.9 * reward_for_step(obs[1], RewardOutcome.SESSION_COMPLETED, config, difficulty_changed=True).total)
    assert sr.default_reward_return(log) == pytest.approx(expected, abs=1e-12)


def test_checkpoints_are_independent_copies() -> None:
    short, _ = sr.train_arm("B0", 77, 6, (6,), (1.0, 2.0), planning_steps=2)
    long, _ = sr.train_arm("B0", 77, 12, (6, 12), (1.0, 2.0), planning_steps=2)
    assert np.array_equal(short[0].q_table, long[0].q_table) and not np.array_equal(long[0].q_table, long[1].q_table)


def test_budget_rule() -> None:
    fast = sr.choose_budget(1e-4, 1.0, 1.0, 1.0, 1.0, 5)
    assert fast[0] == 30000
    slow = sr.choose_budget(0.05, 1.0, 1.0, 1.0, 1.0, 5)  # 7 x 5 x B x 0.05 / 2 <= 1080 s -> B < 1234
    assert slow[0] is None
    middle = sr.choose_budget(0.005, 1.0, 1.0, 1.0, 1.0, 5)
    assert middle[0] is not None and middle[0] % 1200 == 0 and middle[0] >= 6000
    assert sr.projection(middle[0], 0.005, 1.0, 1.0, 1.0, 1.0, 5) <= sr.TIME_LIMIT_S


# ----- CLI ------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def quick_runs(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    a, b = tmp_path_factory.mktemp("sr_a"), tmp_path_factory.mktemp("sr_b")
    assert sr.main(["--quick", "--out-dir", str(a)]) == 0
    assert sr.main(["--quick", "--out-dir", str(b)]) == 0
    return a, b


def test_quick_run_writes_every_output(quick_runs: tuple[Path, Path]) -> None:
    out, _ = quick_runs
    for name in ("config.json", "runs.csv", "learning_curves.csv", "summary.csv", "differences.csv", "hypotheses.csv",
                 "timing.csv", "calibration.csv", "summary.md", "coverage.svg", "curve_M1_completion.svg",
                 "bars_M4_in_band.svg"):
        assert (out / name).is_file(), name
    assert len(list((out / "raw").glob("*.json"))) == len(sr.ARMS) + len(sr.REFERENCES)
    for svg in out.glob("*.svg"):
        text = svg.read_text(encoding="utf-8")
        assert text.startswith("<svg") and text.rstrip().endswith("</svg>")
    assert "not deployable" in (out / "runs.csv").read_text(encoding="utf-8")
    hypotheses = (out / "hypotheses.csv").read_text(encoding="utf-8")
    for hid in ("HR-1", "HR-2", "HR-3", "HR-4", "HR-5", "HR-6", "HR-7"):
        assert hid in hypotheses


def test_quick_run_is_reproducible(quick_runs: tuple[Path, Path]) -> None:
    a, b = quick_runs
    for path in a.rglob("*"):
        if path.is_file() and path.name != "timing.csv":
            assert path.read_bytes() == (b / path.relative_to(a)).read_bytes(), path.name
