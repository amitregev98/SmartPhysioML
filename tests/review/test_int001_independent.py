"""Independent reviewer tests for INT-001 (recovery + AUD-002 B-01..B-06 fixes), Reviewer R1.

Expected behaviour is derived from INT-001 PLAN.md, AUD-002 REVIEW.md and docs/DECISIONS.md
(D-048, D-050, D-055, D-062..D-064), not from the implementation. All numbers are [SIM] test
values, not clinical values.
"""

import ast
import hashlib
import itertools
import math
import os
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import (
    DifficultyConfig,
    DifficultyState,
    ExerciseSettings,
    difficulty_index,
    simulation_example_config,
)
from backend.core.performance import simulation_example_performance_config
from backend.reward import (
    STRATEGY_NAMES,
    ChallengeShapingConfig,
    ObservedSetPerformance,
    RewardContext,
    RewardOutcome,
    make_strategy,
    reward_for_step,
    simulation_example_reward_config,
)
from backend.rl.dyna_q import DynaQAgent, DynaQConfig
from backend.rl.q_learning import EpsilonSchedule, QLearningConfig, spec_example_config
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_at
from backend.safety.constraints import (
    NoEasierAfterHighAccuracyConstraint,
    NoHarderAfterLowAccuracyConstraint,
    SafetyContext,
)
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetResult, SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile
from backend.training import MaskMode, TrainingConfig, run_episode
from backend.training.evaluation import run_policy_episode
from backend.training.model_b_runner import run_episode_model_b
from backend.training.reward_dispatch import step_reward

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable
DIFFICULTY = simulation_example_config()
SPACE = StateSpace(DIFFICULTY)
BASE_REWARD = simulation_example_reward_config()
START = DifficultyState(2, 1, 1)
LOW, HIGH = 0.6, 0.9  # [SIM] D-048 / D-055 example thresholds (equal to the Model B levels on main)
GUARDED = SafetyGate(DIFFICULTY, [NoHarderAfterLowAccuracyConstraint(LOW), NoEasierAfterHighAccuracyConstraint(HIGH)])
COST = 3.0  # [SIM] a change cost large enough that a dropped charge is visible


def config(**overrides: object) -> TrainingConfig:
    values: dict = dict(difficulty=DIFFICULTY, reward=BASE_REWARD, initial_state=START, sets_per_session=5, episodes=5)
    values.update(overrides)
    return TrainingConfig(**values)


def all_states(difficulty: DifficultyConfig) -> list[DifficultyState]:
    return [
        DifficultyState(a, z, r)
        for a, z, r in itertools.product(
            range(len(difficulty.target_angles_deg)),
            range(len(difficulty.target_zone_tolerances_deg)),
            range(len(difficulty.repetition_counts)),
        )
    ]


class Recorder:
    """Wraps a synthetic patient; records every played set's target accuracy (per session)."""

    def __init__(self, patient: SyntheticPatient) -> None:
        self.patient = patient
        self.accuracies: list[float | None] = []
        self.started = 0

    def start_session(self) -> None:
        self.started += 1
        self.accuracies = []
        self.patient.start_session()

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = self.patient.perform_set(settings)
        self.accuracies.append(result.observation.target_accuracy)
        return result


class MaskSpyDynaQ(DynaQAgent):
    """Dyna-Q agent that records the bootstrap mask and reward of every real learn call."""

    def __init__(self, seed: int) -> None:
        q = QLearningConfig(learning_rate=0.5, discount=0.9, epsilon=EpsilonSchedule(1.0, 1.0, 0.0))
        super().__init__(
            SPACE.size, NUMBER_OF_ACTIONS, q, DynaQConfig(planning_steps=3),
            np.random.default_rng([seed, 1]), np.random.default_rng([seed, 2]),
        )
        self.calls: list[tuple[np.ndarray | None, float]] = []

    def learn(
        self,
        state: int,
        action: int,
        reward: float,
        next_state: int,
        next_mask: np.ndarray | None,
        *,
        terminal: bool,
        truncated: bool,
    ) -> None:
        self.calls.append((None if next_mask is None else next_mask.copy(), reward))
        super().learn(state, action, reward, next_state, next_mask, terminal=terminal, truncated=truncated)


def harder_mask_entries(mask: np.ndarray) -> list[Action]:
    return [action_at(int(i)) for i in np.flatnonzero(mask) if difficulty_direction(action_at(int(i))) > 0]


def easier_mask_entries(mask: np.ndarray) -> list[Action]:
    return [action_at(int(i)) for i in np.flatnonzero(mask) if difficulty_direction(action_at(int(i))) < 0]


# --- B-02: guards are enforced in the Model A runner (decision AND bootstrap mask) ----------------


@pytest.mark.parametrize("mode", [MaskMode.PERMITTED, MaskMode.VALID])
def test_dyna_q_model_a_with_guarded_gate_never_executes_or_bootstraps_a_forbidden_direction(mode: MaskMode) -> None:
    low_seen = high_seen = 0
    for profile in PROFILE_NAMES:
        for seed in range(12):
            patient = Recorder(SyntheticPatient(get_profile(profile), np.random.default_rng([31, seed])))
            agent = MaskSpyDynaQ(seed)
            log = run_episode(agent, patient, GUARDED, config(mask_mode=mode), seed)
            acc = patient.accuracies
            for step, (next_mask, _) in zip(log.steps, agent.calls):
                before = acc[step.decision - 1]  # accuracy of set t, before decision t
                direction = difficulty_direction(step.executed_action)
                if before is not None and before < LOW:
                    low_seen += 1
                    assert direction <= 0, (profile, seed, step.decision, before, step.executed_action)
                if before is not None and before >= HIGH:
                    high_seen += 1
                    assert direction >= 0, (profile, seed, step.decision, before, step.executed_action)
                after = acc[step.decision]  # accuracy of set t+1 = context of the next decision
                # Only the PERMITTED selection mask is the gate's permitted set; the VALID mask
                # deliberately lists every valid action and the gate overrides afterwards.
                if mode is MaskMode.PERMITTED and next_mask is not None and after is not None:
                    if after < LOW:
                        assert not harder_mask_entries(next_mask), (profile, seed, after)
                    if after >= HIGH:
                        assert not easier_mask_entries(next_mask), (profile, seed, after)
    assert low_seen > 0 and high_seen > 0  # both guards were actually exercised


def test_unguarded_gate_does_violate_so_the_guard_test_is_meaningful() -> None:
    violations = 0
    for seed in range(30):
        patient = Recorder(SyntheticPatient(get_profile("limited"), np.random.default_rng([32, seed])))
        log = run_episode(MaskSpyDynaQ(seed), patient, SafetyGate(DIFFICULTY), config(), seed)
        for step in log.steps:
            before = patient.accuracies[step.decision - 1]
            if before is not None and before < LOW and difficulty_direction(step.executed_action) > 0:
                violations += 1
    assert violations > 0


def test_pretrain_model_a_calls_pin_guard_false() -> None:
    """B-02 approval: every Model A pretraining call in scripts passes guard=False explicitly."""
    found = 0
    for path in sorted((ROOT / "scripts").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name != "pretrain" or not node.args:
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and first.value == "A":
                found += 1
                guard = [k for k in node.keywords if k.arg == "guard"]
                assert guard and isinstance(guard[0].value, ast.Constant) and guard[0].value.value is False, (
                    path.name,
                    node.lineno,
                )
    assert found >= 2


# --- B-01: change cost (D-050) charged iff the EXECUTED action is not KEEP ---------------------


class AlternatePolicy:
    """INCREASE_REPS on odd decisions when allowed, KEEP otherwise."""

    def __init__(self) -> None:
        self.calls = 0

    def propose(
        self, state: DifficultyState, mask: np.ndarray, last_observation: object, context: SafetyContext
    ) -> Action:
        self.calls += 1
        if self.calls % 2 == 1 and mask[list(Action).index(Action.INCREASE_REPS)]:
            return Action.INCREASE_REPS
        return Action.KEEP


def test_frozen_evaluation_charges_the_change_cost_only_on_executed_changes() -> None:
    costly = TrainingConfig(
        difficulty=DIFFICULTY, reward=_with_cost(COST), initial_state=START, sets_per_session=5, episodes=1
    )
    changed = kept = 0
    for seed in range(10):
        patient = SyntheticPatient(get_profile("advanced"), np.random.default_rng([33, seed]))
        log = run_policy_episode(AlternatePolicy(), patient, SafetyGate(DIFFICULTY), costly, seed)
        for step in log.steps:
            eq9 = reward_for_step(step.observation, step.reward_outcome, BASE_REWARD).total
            is_change = step.executed_action is not Action.KEEP
            changed += is_change
            kept += not is_change
            assert step.reward == pytest.approx(eq9 - (COST if is_change else 0.0), abs=1e-12)
    assert changed and kept


def test_learning_runner_feeds_the_agent_the_charged_reward() -> None:
    costly = config(reward=_with_cost(COST))
    charged = 0
    for seed in range(10):
        agent = MaskSpyDynaQ(seed)
        patient = SyntheticPatient(get_profile("intermediate"), np.random.default_rng([34, seed]))
        log = run_episode(agent, patient, SafetyGate(DIFFICULTY), costly, seed)
        for step, (_, learned) in zip(log.steps, agent.calls):
            eq9 = reward_for_step(step.observation, step.reward_outcome, BASE_REWARD).total
            expected = eq9 - (COST if step.executed_action is not Action.KEEP else 0.0)
            assert learned == step.reward == pytest.approx(expected, abs=1e-12)
            charged += step.executed_action is not Action.KEEP
    assert charged > 0


def _with_cost(cost: float):  # noqa: ANN202
    from dataclasses import replace

    return replace(BASE_REWARD, change_cost=cost)


def _observations(n: int, seed: int) -> list:
    rng = np.random.default_rng(seed)
    out = []
    states = all_states(DIFFICULTY)
    for profile in PROFILE_NAMES:
        patient = SyntheticPatient(get_profile(profile), np.random.default_rng([seed, len(out)]))
        for _ in range(max(1, n // len(PROFILE_NAMES))):
            patient.start_session()  # a fresh session per set (a quit ends the session)
            state = states[int(rng.integers(len(states)))]
            out.append(patient.perform_set(DIFFICULTY.settings_for(state)).observation)
    return out


def _outcome_for(observation: ObservedSetPerformance, rng: np.random.Generator) -> RewardOutcome:
    if observation.early_termination:
        return RewardOutcome.PATIENT_QUIT
    return [RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED, RewardOutcome.SAFETY_STOP][int(rng.integers(3))]


def test_default_dispatch_is_bitwise_the_default_reward_when_no_cost_is_configured() -> None:
    """AC-6 / DEV-009 AC-2: default path unchanged (cost 0) whatever the change flag."""
    rng = np.random.default_rng(35)
    cfg = config()
    for observation in _observations(120, 35):
        outcome = _outcome_for(observation, rng)
        expected = reward_for_step(observation, outcome, BASE_REWARD).total
        for changed in (False, True):
            got = step_reward(cfg, observation=observation, outcome=outcome, state=START, next_state=START,
                              reference=None, difficulty_changed=changed)
            assert got == expected  # bit for bit


# --- strategies (D-064): decomposition with change cost and a negative challenge floor ----------


def _strategy_bases():
    from dataclasses import replace

    floor = ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3, floor=-1.0, ramp_high=0.1)
    return [BASE_REWARD, replace(BASE_REWARD, change_cost=0.25, challenge=floor, accuracy_weight=0.0)]


@pytest.mark.parametrize("name", [n for n in STRATEGY_NAMES if n != "default"])
def test_strategy_total_is_exact_fsum_and_carries_the_change_cost_component(name: str) -> None:
    rng = np.random.default_rng(36)
    gamma = spec_example_config().discount
    for base in _strategy_bases():
        strategy = make_strategy(name, base, discount=gamma if name == "potential_shaping" else None)
        assert strategy is not None
        for observation in _observations(60, 36):
            outcome = _outcome_for(observation, rng)
            changed = bool(rng.integers(2))
            context = RewardContext(
                observation=observation,
                outcome=outcome,
                difficulty_before=float(rng.random()),
                difficulty_after=float(rng.random()),
                reference=float(rng.random()) if strategy.uses_history else None,
                difficulty_changed=changed,
            )
            out = strategy.reward(context)
            assert out.total == math.fsum(v for _, v in out.components)
            terms = dict(out.components)
            assert terms["change_cost"] == (-base.change_cost if changed else 0.0)
            default = reward_for_step(observation, outcome, base, difficulty_changed=changed)
            assert out.base.total == default.total


def test_kappa_zero_full_dyna_q_run_equals_the_default_run() -> None:
    """DEV-009 AC-14 first bullet (INT-001 subset): kappa=0 gives identical StepRecords."""
    for seed in (3, 2026):
        logs = []
        for strategy in (None, make_strategy("difficulty_weighted", BASE_REWARD, kappa=0.0)):
            cfg = config(reward_strategy=strategy, episodes=20)
            agent = MaskSpyDynaQ(seed)
            patient = SyntheticPatient(get_profile("intermediate"), np.random.default_rng([37, seed]))
            logs.append([run_episode(agent, patient, SafetyGate(DIFFICULTY), cfg, k).steps for k in range(20)])
        assert logs[0] == logs[1]


# --- C-5: Model B rejects strategies before touching the patient ----------------------------------


def test_model_b_runner_rejects_a_strategy_before_the_session_starts() -> None:
    patient = Recorder(SyntheticPatient(get_profile("limited"), np.random.default_rng(38)))
    cfg = config(reward_strategy=make_strategy("safe_progression", BASE_REWARD))
    with pytest.raises(ValueError):
        run_episode_model_b(MaskSpyDynaQ(0), patient, SafetyGate(DIFFICULTY), cfg,
                            simulation_example_performance_config(), 0)
    assert patient.started == 0


# --- B-04: overflow-safe validation -----------------------------------------------------------------


@pytest.mark.parametrize("huge", [10**400, -(10**400)])
def test_huge_ints_raise_value_error_everywhere(huge: int) -> None:
    with pytest.raises(ValueError):
        SafetyContext(completed_sets=1, last_target_accuracy=huge)
    with pytest.raises(ValueError):
        NoHarderAfterLowAccuracyConstraint(huge)
    with pytest.raises(ValueError):
        NoEasierAfterHighAccuracyConstraint(huge)
    with pytest.raises(ValueError):
        ChallengeShapingConfig(weight=1.0, band_low=0.6, band_high=0.9, ramp=0.3, floor=huge)


def test_ordinary_and_nan_values_keep_their_behaviour() -> None:
    assert SafetyContext(completed_sets=1, last_target_accuracy=1).last_target_accuracy == 1
    assert NoHarderAfterLowAccuracyConstraint(1).threshold == 1.0
    for bad in (math.nan, math.inf):
        with pytest.raises(ValueError):
            SafetyContext(completed_sets=1, last_target_accuracy=bad)
        with pytest.raises(ValueError):
            NoEasierAfterHighAccuracyConstraint(bad)


# --- B-05 / B-06: real subprocesses ----------------------------------------------------------------

GENERATED = ("docs/js/model/dyna_q_prior.json", "docs/js/model/model_a.js", "docs/tests/golden/model_a_golden.json")
SCRIPTS = (
    "pretrain_web_agent.py",
    "export_web_model.py",
    "evaluate_web_agent.py",
    "check_low_accuracy_guard.py",
    "experiment_challenge_weight.py",
)


def _digests() -> dict[str, str]:
    return {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in GENERATED}


@pytest.mark.parametrize("script", SCRIPTS)
def test_help_and_unknown_flags_exit_quickly_without_touching_generated_files(script: str) -> None:
    before = _digests()
    # stdout is a pipe with a legacy Windows code page, as in AUD-002 B-06 (deterministic on every OS)
    env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
    ok = subprocess.run([PY, str(ROOT / "scripts" / script), "--help"], cwd=ROOT, capture_output=True, timeout=60,
                        env=env)
    assert ok.returncode == 0, ok.stderr
    assert b"usage" in ok.stdout.lower()
    bad = subprocess.run([PY, str(ROOT / "scripts" / script), "--no-such-flag"], cwd=ROOT, capture_output=True,
                         timeout=60)
    assert bad.returncode == 2
    assert _digests() == before


def test_export_check_is_a_dry_run_that_reports_up_to_date() -> None:
    before = _digests()
    run = subprocess.run([PY, str(ROOT / "scripts" / "export_web_model.py"), "--check"], cwd=ROOT,
                         capture_output=True, timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    assert _digests() == before


def test_analyze_trial_help_through_a_legacy_code_page_pipe_is_utf8() -> None:
    env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
    run = subprocess.run([PY, str(ROOT / "scripts" / "analyze_trial.py"), "--help"], cwd=ROOT, capture_output=True,
                         timeout=60, env=env)
    assert run.returncode == 0, run.stderr
    assert "→" in run.stdout.decode("utf-8")


# --- C-7: difficulty_index moved, same function, independent formula -------------------------------


def test_difficulty_index_reexport_and_independent_formula_on_every_state() -> None:
    import experiments.analysis as analysis

    assert analysis.difficulty_index is difficulty_index
    d = DIFFICULTY
    # harder direction derived from the physical meaning: larger angle / more reps harder, wider zone easier
    columns = (
        (d.target_angles_deg, +1),
        (d.target_zone_tolerances_deg, -1),
        (d.repetition_counts, +1),
    )
    states = all_states(d)
    assert len(states) == 60
    for state in states:
        parts = []
        for (values, harder), level in zip(columns, state.as_tuple()):
            n = len(values)
            h = 0.0 if n == 1 else (level / (n - 1) if harder > 0 else (n - 1 - level) / (n - 1))
            parts.append(h)
        assert difficulty_index(state, d) == pytest.approx(sum(parts) / 3, abs=1e-15)
        assert 0.0 <= difficulty_index(state, d) <= 1.0


# --- recovery / renumbering ---------------------------------------------------------------------


def test_strategies_module_imports_only_stdlib_and_set_reward() -> None:
    tree = ast.parse((ROOT / "backend" / "reward" / "strategies.py").read_text(encoding="utf-8"))
    own = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            own.add(node.module)
        elif isinstance(node, ast.Import):
            own.update(a.name for a in node.names)
    project = {m for m in own if m.split(".")[0] in {"backend", "experiments", "scripts", "tests"}}
    assert project == {"backend.reward.set_reward"}


def test_decisions_log_has_renumbered_rows_with_unchanged_statuses_and_unique_headings() -> None:
    text = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    rows = {m.group(1): m.group(0) for m in re.finditer(r"^\| (D-0\d\d) \|.*$", text, re.MULTILINE)}
    assert "**Preliminary**" in rows["D-062"] and "QA-002" in rows["D-062"]
    assert "**Proposed**" in rows["D-063"] and "RES-003" in rows["D-063"]
    assert "**Proposed**" in rows["D-064"] and "DEV-009" in rows["D-064"]
    for row in ("D-062", "D-063", "D-064"):
        assert "Approved" not in rows[row]
    headings = re.findall(r"^### (D-0\d\d):", text, re.MULTILINE)
    for number in range(46, 65):
        assert headings.count(f"D-0{number}") == 1, f"D-0{number}"
    for letter in "abcdef":
        assert f"D-063{letter}:" in text
    # sub-items renumbered; an old sub-item ID may appear only in a line that explains the renumbering
    for line in text.splitlines():
        if re.search(r"D-047[a-f]\b", line):
            assert "INT-001" in line or "numbered" in line, line


RECOVERED_LOCAL_FILES = (
    "backend/reward/strategies.py",
    "backend/training/reward_dispatch.py",
    "backend/reward/__init__.py",
    "backend/core/difficulty.py",
    "experiments/train_agent.py",
    "experiments/run_experiments.py",
    "experiments/analysis.py",
    "tests/test_type_suppression_policy.py",
    "docs/REWARD_RESEARCH.md",
)


@pytest.mark.parametrize("path", RECOVERED_LOCAL_FILES)
def test_recovered_files_do_not_use_the_old_local_ids(path: str) -> None:
    text = (ROOT / path).read_text(encoding="utf-8")
    assert not re.search(r"D-04[678]\b", text), path


def test_learning_current_state_names_local_decisions_by_their_new_ids() -> None:
    """A line about QA-002 / RES-003 that cites D-046 / D-047 must also give D-062 / D-063 (AC-4)."""
    text = (ROOT / "learning" / "CURRENT_STATE.md").read_text(encoding="utf-8")
    stale = []
    for number, line in enumerate(text.splitlines(), 1):
        if "D-046" in line and "QA-002" in line and "D-062" not in line:
            stale.append(number)
        if "D-047" in line and "RES-003" in line and "D-063" not in line:
            stale.append(number)
    assert not stale, f"learning/CURRENT_STATE.md lines with an unrenumbered local ID: {stale}"
