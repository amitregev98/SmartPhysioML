"""QA-001 characterization tests (static type checking task).

T-1 pins a latent bug found by the type checker: `scripts/extract_docx_text.py` crashed under
`python -OO` because `__doc__` is None there. T-2 and T-3 pin the exception class of two
invariant-backed None checks that were added to satisfy the type checker (the paths are
unreachable for valid data; a malformed input must still raise `TypeError`, never be dropped silently).
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import RewardOutcome, simulation_example_reward_config
from backend.simulation.patient import SetObservation
from backend.training import make_streams
from backend.training.runner import EpisodeLog, StepRecord, TrainingConfig
from experiments.analysis import session_metrics
from experiments.run_experiments import MethodSpec, build_agent, make_setup, quick_preset

REPO_ROOT = Path(__file__).resolve().parents[1]
EXTRACT_SCRIPT = REPO_ROOT / "scripts" / "extract_docx_text.py"


def _load_extractor() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_qa001_extract_docx_text", EXTRACT_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_t1_extract_script_help_works_without_a_docstring(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Under `python -OO` the module docstring is None; `--help` must still work (exit code 0)."""
    module = _load_extractor()
    monkeypatch.setattr(module, "__doc__", None)
    with pytest.raises(SystemExit) as exit_info:
        module.main(["--help"])
    assert exit_info.value.code == 0
    assert "usage" in capsys.readouterr().out.lower()


def test_t2_dyna_q_method_without_planning_steps_raises_type_error() -> None:
    """A malformed `MethodSpec` (no planning_steps / model_kind) is rejected with TypeError."""
    setup = make_setup(quick_preset())
    streams = make_streams(1)
    with pytest.raises(TypeError):
        build_agent(MethodSpec("malformed", "dyna_q"), setup, streams)


def test_t3_session_metrics_rejects_repetitions_without_accuracy_with_type_error() -> None:
    """A set with completed repetitions but no accuracy/quality is malformed: TypeError, not a silent default."""
    difficulty = simulation_example_config()
    reward = simulation_example_reward_config()
    config = TrainingConfig(
        difficulty=difficulty, reward=reward, initial_state=DifficultyState(2, 1, 1), sets_per_session=5, episodes=1
    )
    malformed = SetObservation(
        required_repetitions=5,
        completed_repetitions=3,
        completed=False,
        early_termination=True,
        target_accuracy=None,
        mean_target_error_deg=None,
        movement_quality=None,
        completion_time_s=5.0,
    )
    record = StepRecord(
        episode=0, decision=1, state=DifficultyState(2, 1, 1), state_index=0, epsilon=0.5,
        proposed_action=Action.KEEP, executed_action=Action.KEEP, overridden=False, override_reasons=(),
        next_state=DifficultyState(2, 1, 1), next_state_index=0, observation=malformed,
        reward_outcome=RewardOutcome.PATIENT_QUIT, reward=0.0, terminal=True, truncated=False,
    )  # fmt: skip
    with pytest.raises(TypeError):
        session_metrics(EpisodeLog(0, False, (record,)), config, {"default": reward})
