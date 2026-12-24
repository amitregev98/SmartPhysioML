"""Regression tests of the INT-001 fixes for the AUD-002 findings B-01 to B-06.

B-01 the Model A runner and the frozen evaluation charge the optional change cost (D-050);
B-02 they give the safety gate the accuracy of the set just played (D-048, D-055 guards);
B-04 huge ints raise the documented ValueError, not OverflowError;
B-05 the five web-agent scripts have an argument parser and `--help` runs nothing;
B-06 `analyze_trial.py` writes UTF-8 even when stdout has a legacy code page.
All thresholds and weights are [SIM] examples, not clinical values.
"""

from collections.abc import Callable
from dataclasses import replace
import hashlib
import importlib.util
import io
import math
from pathlib import Path
import sys
from types import ModuleType

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyState, ExerciseSettings
from backend.reward import ChallengeShapingConfig, reward_for_step
from backend.rl.q_learning import EpsilonSchedule
from backend.rl.spaces import NUMBER_OF_ACTIONS, action_at, action_index
from backend.safety.constraints import (
    NoEasierAfterHighAccuracyConstraint,
    NoHarderAfterLowAccuracyConstraint,
    SafetyContext,
)
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SetResult, SyntheticPatient
from backend.simulation.profiles import get_profile
from backend.training.evaluation import greedy_path, run_policy_episode
from backend.training.runner import EpisodeLog, MaskMode, StepRecord, run_episode
from tests.test_training_runner import (
    DIFFICULTY,
    REWARD,
    SPACE,
    FakePatient,
    SpyAgent,
    greedy_config,
    plain_gate,
    training_config,
)

ROOT = Path(__file__).resolve().parents[1]
LOW, HIGH = 0.6, 0.9  # [SIM] guard thresholds of D-048 / D-055 (equal to the Model B levels)
GUARDED = SafetyGate(DIFFICULTY, [NoHarderAfterLowAccuracyConstraint(LOW), NoEasierAfterHighAccuracyConstraint(HIGH)])
COSTLY = replace(REWARD, change_cost=10.0)  # a large [SIM] cost so a missed charge cannot hide


def explorer(seed: int) -> SpyAgent:
    """A fully random agent (epsilon 1) that records its learn calls."""
    return SpyAgent(SPACE.size, NUMBER_OF_ACTIONS, replace(greedy_config(), epsilon=EpsilonSchedule(1.0, 1.0, 0.0)),
                    np.random.default_rng(seed))


class AlwaysPolicy:
    """Proposes the same action whenever the selection mask allows it, KEEP otherwise."""

    def __init__(self, action: Action) -> None:
        self.action = action

    def propose(self, state: DifficultyState, mask: np.ndarray, last_observation: object, context: SafetyContext) -> Action:
        return self.action if mask[action_index(self.action)] else Action.KEEP


class HarderIfAllowedPolicy:
    """Proposes a harder action whenever the selection mask contains one (stress test for the gate)."""

    def propose(self, state: DifficultyState, mask: np.ndarray, last_observation: object, context: SafetyContext) -> Action:
        for index in np.flatnonzero(mask):
            action = action_at(int(index))
            if difficulty_direction(action) > 0:
                return action
        return Action.KEEP


class RecordingPatient:
    """A synthetic patient that records the target accuracy of every set of the current session."""

    def __init__(self, patient: SyntheticPatient) -> None:
        self._patient = patient
        self.accuracies: list[float | None] = []

    def start_session(self) -> None:
        self.accuracies = []
        self._patient.start_session()

    def perform_set(self, settings: ExerciseSettings) -> SetResult:
        result = self._patient.perform_set(settings)
        self.accuracies.append(result.observation.target_accuracy)
        return result


def assert_guards_hold(log: EpisodeLog, accuracies: list[float | None]) -> tuple[int, int]:
    """Every executed action obeys D-048 / D-055 given the accuracy of set t; returns (low, high) counts."""
    low = high = 0
    for step in log.steps:
        accuracy = accuracies[step.decision - 1]  # set t, before decision t
        direction = difficulty_direction(step.executed_action)
        if accuracy is not None and accuracy < LOW:
            low += 1
            assert direction <= 0, (step, accuracy)
        if accuracy is not None and accuracy >= HIGH:
            high += 1
            assert direction >= 0, (step, accuracy)
    return low, high


# --- B-01 change cost --------------------------------------------------------------------------------


def expected_reward(step: StepRecord) -> float:
    base = reward_for_step(step.observation, step.reward_outcome, COSTLY).total
    return base - (COSTLY.change_cost if step.executed_action is not Action.KEEP else 0.0)


def test_run_policy_episode_charges_the_change_cost_on_executed_changes() -> None:
    config = training_config(reward=COSTLY)
    log = run_policy_episode(AlwaysPolicy(Action.INCREASE_REPS), FakePatient(), plain_gate(), config, 0)
    changed = [s for s in log.steps if s.executed_action is not Action.KEEP]
    assert changed, "the policy must change the difficulty at least once"
    for step in log.steps:
        assert step.reward == pytest.approx(expected_reward(step), abs=1e-12)


def test_run_policy_episode_with_keep_pays_no_change_cost() -> None:
    config = training_config(reward=COSTLY)
    log = run_policy_episode(AlwaysPolicy(Action.KEEP), FakePatient(), plain_gate(), config, 0)
    for step in log.steps:
        assert step.reward == reward_for_step(step.observation, step.reward_outcome, COSTLY).total


def test_run_episode_charges_the_change_cost_and_the_agent_learns_that_reward() -> None:
    config = training_config(reward=COSTLY)
    seen_change = False
    for seed in range(10):
        agent = explorer(seed)
        log = run_episode(agent, FakePatient(), plain_gate(), config, 0)
        for step, call in zip(log.steps, agent.calls, strict=True):
            assert step.reward == pytest.approx(expected_reward(step), abs=1e-12)
            assert call["reward"] == step.reward
            seen_change |= step.executed_action is not Action.KEEP
    assert seen_change


def test_default_change_cost_keeps_rewards_unchanged() -> None:
    config = training_config()
    log = run_policy_episode(AlwaysPolicy(Action.INCREASE_REPS), FakePatient(), plain_gate(), config, 0)
    for step in log.steps:
        assert step.reward == reward_for_step(step.observation, step.reward_outcome, REWARD).total


# --- B-02 accuracy reaches the safety gate --------------------------------------------------------------


@pytest.mark.parametrize("mode", [MaskMode.PERMITTED, MaskMode.VALID])
@pytest.mark.parametrize("profile", ["limited", "advanced"])
def test_run_episode_with_a_guarded_gate_never_violates_the_guards(mode: MaskMode, profile: str) -> None:
    config = training_config(mask_mode=mode)
    low = high = 0
    for seed in range(40):
        rng = np.random.default_rng([2026, seed])
        patient = RecordingPatient(SyntheticPatient(get_profile(profile), rng))
        agent = explorer(seed)
        log = run_episode(agent, patient, GUARDED, config, seed)
        counts = assert_guards_hold(log, patient.accuracies)
        low, high = low + counts[0], high + counts[1]
        # The bootstrap mask of a non-terminal step follows the accuracy of the set it came from.
        if mode is MaskMode.PERMITTED:
            for step, call in zip(log.steps, agent.calls, strict=True):
                accuracy = step.observation.target_accuracy
                if call["next_mask"] is not None and accuracy is not None and accuracy < LOW:
                    assert not any(call["next_mask"][action_index(a)] for a in Action if difficulty_direction(a) > 0)
    assert low + high > 0, "the check must see at least one guarded decision"


@pytest.mark.parametrize("profile", ["limited", "advanced", "fatigue_sensitive"])
def test_run_policy_episode_with_a_guarded_gate_never_violates_the_guards(profile: str) -> None:
    config = training_config(mask_mode=MaskMode.VALID)  # the policy may propose a forbidden action
    low = 0
    for seed in range(40):
        rng = np.random.default_rng([77, seed])
        patient = RecordingPatient(SyntheticPatient(get_profile(profile), rng))
        log = run_policy_episode(HarderIfAllowedPolicy(), patient, GUARDED, config, seed)
        low += assert_guards_hold(log, patient.accuracies)[0]
    if profile == "limited":
        assert low > 0


def test_without_the_guard_the_same_policy_does_get_harder_after_a_low_set() -> None:
    """Negative control: the guard test above can fail."""
    config = training_config(mask_mode=MaskMode.VALID)
    violations = 0
    for seed in range(40):
        patient = RecordingPatient(SyntheticPatient(get_profile("limited"), np.random.default_rng([77, seed])))
        log = run_policy_episode(HarderIfAllowedPolicy(), patient, plain_gate(), config, seed)
        for step in log.steps:
            accuracy = patient.accuracies[step.decision - 1]
            violations += accuracy is not None and accuracy < LOW and difficulty_direction(step.executed_action) > 0
    assert violations > 0


def harder_loving_agent() -> SpyAgent:
    agent = explorer(0)
    table = np.zeros((SPACE.size, NUMBER_OF_ACTIONS))
    for action in Action:
        table[:, action_index(action)] = float(difficulty_direction(action))  # harder = +1, easier = -1
    agent.load_q_table(table)
    return agent


def test_greedy_path_applies_the_guard_when_accuracies_are_given() -> None:
    agent, config = harder_loving_agent(), training_config()
    free = greedy_path(agent, config, GUARDED, SPACE)
    assert any(free[i + 1] != free[i] for i in range(len(free) - 1))  # without accuracies it gets harder
    low = greedy_path(agent, config, GUARDED, SPACE, last_target_accuracies=[0.1] * 4)
    assert all(state == config.initial_state for state in low)  # KEEP is the best permitted action


def test_greedy_path_rejects_too_few_accuracies() -> None:
    with pytest.raises(ValueError, match="at least 4"):
        greedy_path(harder_loving_agent(), training_config(), GUARDED, SPACE, last_target_accuracies=[0.1])


# --- B-04 OverflowError -> ValueError -----------------------------------------------------------------


HUGE = 10**400


@pytest.mark.parametrize(
    "build",
    [
        lambda: ChallengeShapingConfig(1.0, 0.6, 0.9, 0.3, floor=HUGE),
        lambda: ChallengeShapingConfig(1.0, 0.6, 0.9, 0.3, floor=-HUGE),
        lambda: SafetyContext(1, HUGE),
        lambda: NoHarderAfterLowAccuracyConstraint(HUGE),
        lambda: NoEasierAfterHighAccuracyConstraint(HUGE),
    ],
)
def test_huge_ints_raise_value_error_not_overflow_error(build: Callable[[], object]) -> None:
    with pytest.raises(ValueError):
        build()


def test_ordinary_values_are_still_accepted_after_the_overflow_fix() -> None:
    assert ChallengeShapingConfig(1.0, 0.6, 0.9, 0.3, floor=-1).floor == -1.0
    assert SafetyContext(1, 1).last_target_accuracy == 1
    assert NoHarderAfterLowAccuracyConstraint(1).threshold == 1.0
    with pytest.raises(ValueError):
        SafetyContext(1, math.nan)


# --- B-05 side-effect-free --help -----------------------------------------------------------------------


def load_script(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"int001_{name}", ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses with postponed annotations look the module up
    spec.loader.exec_module(module)
    return module


def fail(*args: object, **kwargs: object) -> object:
    raise AssertionError("the job must not start")


# Per script: the attributes whose call would start the job (patched to fail).
JOB_ENTRY_POINTS = {
    "pretrain_web_agent": ("build_prior",),
    "export_web_model": ("build_model", "build_golden"),
    "evaluate_web_agent": ("ProcessPoolExecutor", "_evaluate_ensemble"),
    "check_low_accuracy_guard": ("_load_pretrain",),
    "experiment_challenge_weight": ("ProcessPoolExecutor",),
}
COMMITTED = (
    ROOT / "docs" / "js" / "model" / "dyna_q_prior.json",
    ROOT / "docs" / "js" / "model" / "model_a.js",
    ROOT / "docs" / "tests" / "golden" / "model_a_golden.json",
)


def digests() -> list[str]:
    return [hashlib.sha256(path.read_bytes()).hexdigest() for path in COMMITTED]


@pytest.mark.parametrize("name", sorted(JOB_ENTRY_POINTS))
@pytest.mark.parametrize("argv", [["--help"], ["--no-such-flag"]])
def test_scripts_parse_arguments_before_any_work(
    name: str, argv: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = load_script(name)
    for attribute in JOB_ENTRY_POINTS[name]:
        monkeypatch.setattr(module, attribute, fail)
    before = digests()
    with pytest.raises(SystemExit) as raised:
        module.main(argv)
    assert raised.value.code == (0 if argv == ["--help"] else 2)
    captured = capsys.readouterr()
    if argv == ["--help"]:
        assert "usage:" in captured.out
    assert digests() == before


def test_pretrain_output_option_defaults_to_the_committed_file() -> None:
    module = load_script("pretrain_web_agent")
    assert module.parse_args([]).output == module.OUTPUT
    assert module.parse_args(["--output", "elsewhere.json"]).output == Path("elsewhere.json")


def test_export_check_writes_nothing_and_reports_up_to_date(capsys: pytest.CaptureFixture[str]) -> None:
    module = load_script("export_web_model")
    before = digests()
    assert module.main(["--check"]) == 0
    assert "up to date" in capsys.readouterr().out
    assert digests() == before


def test_export_check_reports_a_stale_file_without_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = load_script("export_web_model")
    stale = tmp_path / "docs" / "js" / "model" / "model_a.js"
    stale.parent.mkdir(parents=True)
    stale.write_text("old\n", encoding="utf-8")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "OUTPUT", stale)
    monkeypatch.setattr(module, "GOLDEN", tmp_path / "docs" / "tests" / "golden" / "model_a_golden.json")
    assert module.main(["--check"]) == 1
    out = capsys.readouterr().out
    assert "stale" in out
    assert stale.read_text(encoding="utf-8") == "old\n"
    assert not (tmp_path / "docs" / "tests").exists()


# --- B-06 UTF-8 stdout ---------------------------------------------------------------------------------


def legacy_stdout() -> tuple[io.TextIOWrapper, io.BytesIO]:
    raw = io.BytesIO()
    return io.TextIOWrapper(raw, encoding="cp1252", newline="\n"), raw


def test_analyze_trial_help_works_with_a_legacy_code_page(monkeypatch: pytest.MonkeyPatch) -> None:
    module = load_script("analyze_trial")
    stream, raw = legacy_stdout()
    monkeypatch.setattr(sys, "stdout", stream)
    with pytest.raises(SystemExit) as raised:
        module.main(["--help"])
    assert raised.value.code == 0
    stream.flush()
    text = raw.getvalue().decode("utf-8")
    assert "→" in text and "I–III" in text


def test_analyze_trial_report_is_utf8_with_a_legacy_code_page(monkeypatch: pytest.MonkeyPatch) -> None:
    module = load_script("analyze_trial")
    stream, raw = legacy_stdout()
    monkeypatch.setattr(sys, "stdout", stream)
    report = module.main([])
    stream.flush()
    printed = raw.getvalue().decode("utf-8")
    assert printed == report + "\n"
    assert "–" in printed and "°" in printed  # before the fix these became '?' (B-06)
