"""Tests of the command-line demonstration (experiments/demo_simulation.py)."""

import pytest

from experiments.demo_simulation import main


def run_demo(capsys: pytest.CaptureFixture[str], *args: str) -> str:
    assert main(list(args)) == 0
    return capsys.readouterr().out


def test_demo_prints_every_section_and_the_key_lines(capsys: pytest.CaptureFixture[str]) -> None:
    out = run_demo(capsys, "--seed", "7", "--sets", "20")
    assert "SIMULATION-ONLY. Not clinically validated. Not a medical device." in out
    for marker in ("[1]", "[2]", "[3]", "[4]", "[5]", "[6]", "[7]"):
        assert marker in out
    assert "|S| = 60 states, |A| = 7 actions" in out
    assert "rejected: InvalidActionError" in out
    assert "overridden: level_range" in out
    for outcome in ("continue", "session completed (terminal)", "patient quit (terminal)",
                    "safety stop (truncated)"):
        assert outcome in out
    for name in ("limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"):
        assert name in out
    assert "identical results = yes" in out
    assert "identical results = no" in out


def test_same_seed_prints_identical_output(capsys: pytest.CaptureFixture[str]) -> None:
    assert run_demo(capsys, "--seed", "7", "--sets", "20") == run_demo(capsys, "--seed", "7", "--sets", "20")


def test_different_seeds_change_the_simulation_tables(capsys: pytest.CaptureFixture[str]) -> None:
    def section_6(text: str) -> str:
        return text.split("[6]")[1].split("[7]")[0]

    first = section_6(run_demo(capsys, "--seed", "7", "--sets", "20"))
    second = section_6(run_demo(capsys, "--seed", "8", "--sets", "20"))
    assert first != second


@pytest.mark.parametrize("bad", ["0", "-3", "abc"])
def test_invalid_sets_option_is_an_argparse_error(bad: str) -> None:
    with pytest.raises(SystemExit) as error:
        main(["--sets", bad])
    assert error.value.code == 2
