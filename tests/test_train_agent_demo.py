"""Tests of the training demo (experiments/train_agent.py)."""

import subprocess
import sys
from pathlib import Path

import pytest

from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.training import TrainingStreams
from experiments import train_agent
from experiments.train_agent import main

REPO_ROOT = Path(__file__).resolve().parent.parent
CAVEAT = "a policy that moves toward easy settings reflects the reward, not a clinical finding"


def run_demo(capsys: pytest.CaptureFixture[str], *args: str) -> str:
    assert main(list(args)) == 0
    return capsys.readouterr().out


def test_demo_prints_header_configuration_summary_policy_and_the_easy_bias_caveat(
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = run_demo(capsys, "--agent", "q-learning", "--profile", "intermediate", "--episodes", "60", "--seed", "2026")
    assert "SIMULATION-ONLY. Not clinically validated. Not a medical device." in out
    for label in ("[REQ, EQ15]", "[REQ, EQ17]", "[EVID, interpreted", "[SIM]"):
        assert label in out
    for section in ("Training progress", "Counters", "Q-table summary", "Greedy policy", "Greedy difficulty path", "Caveats"):
        assert section in out
    assert "planning updates = 0" in out and "real steps (learn calls) = 240" in out
    assert "KEEP" in out and "INCREASE_ZONE" in out
    assert CAVEAT in out and "RESEARCH_NOTES 8.4" in out
    assert out.count("\n  1-50 ") == 1 and "51-60" in out  # blocks of 50 episodes


def test_same_seed_prints_identical_output_and_another_seed_does_not(capsys: pytest.CaptureFixture[str]) -> None:
    first = run_demo(capsys, "--episodes", "40", "--seed", "5")
    assert first == run_demo(capsys, "--episodes", "40", "--seed", "5")
    assert first != run_demo(capsys, "--episodes", "40", "--seed", "6")


def test_demo_writes_no_file(capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    run_demo(capsys, "--episodes", "5")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "extra",
    [
        ("--reward", "challenge"),
        ("--mask", "valid", "--safety", "level-range"),
        ("--mask", "permitted", "--safety", "level-range", "--sets-per-session", "3"),
        ("--profile", "fatigue_sensitive"),
    ],
)
def test_option_combinations_run_and_keep_the_caveat(capsys: pytest.CaptureFixture[str], extra: tuple[str, ...]) -> None:
    out = run_demo(capsys, "--episodes", "20", "--seed", "3", *extra)
    assert CAVEAT in out
    if "challenge" in extra:
        assert "EXPERIMENTAL" in out


def test_valid_mode_with_level_range_reports_overrides(capsys: pytest.CaptureFixture[str]) -> None:
    out = run_demo(capsys, "--episodes", "60", "--seed", "3", "--mask", "valid", "--safety", "level-range")
    line = next(line for line in out.splitlines() if line.startswith("  overrides by the safety gate"))
    assert int(line.split("=")[1].split()[0]) > 0


@pytest.mark.parametrize(
    "bad",
    [
        ["--episodes", "0"],
        ["--episodes", "abc"],
        ["--seed", "-1"],
        ["--sets-per-session", "1"],
        ["--profile", "nobody"],
        ["--agent", "sarsa"],  # not registered ("dyna-q" is available since DEV-007)
        ["--agent", "dyna-q", "--planning-steps", "-1"],
        ["--agent", "dyna-q", "--model", "some"],
        ["--planning-steps", "5"],  # DEV-007 review R-6: Dyna-Q options with the default q-learning agent
        ["--agent", "q-learning", "--planning-steps", "100"],
        ["--agent", "q-learning", "--model", "last"],
        ["--model", "all"],
        ["--reward", "other"],
    ],
)
def test_invalid_options_are_argparse_errors(bad: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        main(bad)
    assert error.value.code == 2


def test_a_new_agent_can_be_registered_without_changing_the_demo(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """DEV-007 adds an entry to AGENT_BUILDERS; nothing else in the demo has to change."""
    calls = []

    def build(n_states: int, n_actions: int, streams: TrainingStreams) -> QLearningAgent:
        calls.append((n_states, n_actions))
        return QLearningAgent(n_states, n_actions, spec_example_config(), streams.exploration)

    monkeypatch.setitem(train_agent.AGENT_BUILDERS, "another-agent", build)
    out = run_demo(capsys, "--agent", "another-agent", "--episodes", "5")
    assert calls == [(60, 7)] and "agent: another-agent" in out


def test_configuration_describes_the_selected_mask_mode(capsys: pytest.CaptureFixture[str]) -> None:
    """DEV-006 review R-1: the update line must follow --mask, not always say 'safety-permitted'."""
    permitted = run_demo(capsys, "--episodes", "3", "--mask", "permitted")
    valid = run_demo(capsys, "--episodes", "3", "--mask", "valid")
    assert "safety-permitted mask" in permitted and "valid-action mask" not in permitted
    assert "valid-action mask" in valid and "safety-permitted mask" not in valid


def test_dyna_q_demo_prints_planning_counters_model_size_and_options(capsys: pytest.CaptureFixture[str]) -> None:
    out = run_demo(
        capsys, "--agent", "dyna-q", "--planning-steps", "5", "--model", "all", "--episodes", "30", "--seed", "4"
    )
    assert "agent: dyna-q" in out and "planning steps n = 5" in out and "all_outcomes" in out
    steps = int(out.split("real steps (learn calls) = ")[1].split()[0])
    assert f"planning updates = {5 * steps}" in out
    assert "model size:" in out and CAVEAT in out


def test_spec_setting_label_only_for_n_100(capsys: pytest.CaptureFixture[str]) -> None:
    """DEV-007 review R-5: only n = 100 is the spec Fig. 4 / Tsiakas setting."""
    five = run_demo(capsys, "--agent", "dyna-q", "--planning-steps", "5", "--episodes", "5")
    zero = run_demo(capsys, "--agent", "dyna-q", "--planning-steps", "0", "--episodes", "5")
    default = run_demo(capsys, "--agent", "dyna-q", "--episodes", "5")
    for out in (five, zero):
        assert "[EXPERIMENTAL]" in out and "Tsiakas 2015 setting" not in out
    assert "planning steps n = 100" in default and "spec Fig. 4 / Tsiakas 2015 setting" in default


def test_dyna_q_demo_is_deterministic_and_writes_no_file(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    args = ("--agent", "dyna-q", "--planning-steps", "10", "--episodes", "20", "--seed", "8")
    assert run_demo(capsys, *args) == run_demo(capsys, *args)
    assert list(tmp_path.iterdir()) == []


def test_dyna_q_with_zero_planning_steps_learns_like_q_learning(capsys: pytest.CaptureFixture[str]) -> None:
    """Everything after the configuration block (progress, counters, Q summary, policy) is identical."""

    def after_configuration(out: str) -> str:
        return out[out.index("Training progress") :]

    q = run_demo(capsys, "--agent", "q-learning", "--episodes", "60", "--seed", "11")
    dyna = run_demo(capsys, "--agent", "dyna-q", "--planning-steps", "0", "--episodes", "60", "--seed", "11")
    # The Dyna-Q run adds only a "model size" line to the counters.
    dyna = "\n".join(line for line in dyna.splitlines() if not line.startswith("  model size:")) + "\n"
    assert after_configuration(q) == after_configuration(dyna)


def test_exact_documented_command_exits_zero_with_warnings_as_errors() -> None:
    command = [
        sys.executable, "-W", "error", "-m", "experiments.train_agent",
        "--agent", "q-learning", "--profile", "intermediate", "--episodes", "300", "--seed", "2026",
    ]
    first = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    second = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    assert first.returncode == 0, first.stderr
    assert first.stderr == ""
    assert first.stdout == second.stdout
    assert CAVEAT in first.stdout
