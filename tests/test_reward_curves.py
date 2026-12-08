"""Tests of the reward curves script (experiments/reward_curves.py). SIMULATION-ONLY output."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from experiments.reward_curves import main

EXPECTED_SVGS = {
    "time_score.svg", "challenge_score.svg", "total_vs_accuracy.svg",
    "total_vs_quality.svg", "total_vs_completion.svg",
}


def run(capsys: pytest.CaptureFixture[str], *args: str) -> str:
    assert main(list(args)) == 0
    return capsys.readouterr().out


def test_prints_every_section_and_the_banner(capsys: pytest.CaptureFixture[str]) -> None:
    out = run(capsys, "--seed", "7")
    assert "SIMULATION-ONLY. Not clinically validated. Not a medical device." in out
    for marker in ("[1]", "[2]", "[3]", "[4]", "[5]"):
        assert marker in out
    for profile in ("limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"):
        assert profile in out
    assert "EXPERIMENTAL" in out


def test_worked_examples_e1_to_e8_are_printed_with_the_plan_values(capsys: pytest.CaptureFixture[str]) -> None:
    section = run(capsys, "--seed", "7").split("[4]")[1].split("[5]")[0]
    rows = {line.split()[0]: line for line in section.splitlines() if line.strip().startswith("E")}
    expected = {"E1": "3.3750", "E2": "4.3750", "E3": "-2.8750", "E4": "-5.0000",
                "E5": "2.1250", "E6": "3.9500", "E7": "4.6167", "E8": "4.3750"}
    assert set(rows) == set(expected)
    for name, total in expected.items():
        assert total in rows[name]


def test_same_seed_gives_identical_output_and_a_different_seed_changes_the_diagnostic(
    capsys: pytest.CaptureFixture[str],
) -> None:
    first = run(capsys, "--seed", "7")
    assert first == run(capsys, "--seed", "7")
    other = run(capsys, "--seed", "8")
    assert first.split("[5]")[0] == other.split("[5]")[0].replace("Seed: 8", "Seed: 7")  # [1]-[4] seed-free
    assert first.split("[5]")[1] != other.split("[5]")[1]


def test_nothing_is_written_without_svg_dir(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    run(capsys, "--seed", "7")
    assert list(tmp_path.iterdir()) == []


def test_svg_files_are_written_and_well_formed(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    target = tmp_path / "charts" / "nested"
    out = run(capsys, "--seed", "7", "--svg-dir", str(target))
    assert {p.name for p in target.iterdir()} == EXPECTED_SVGS
    for path in target.iterdir():
        root = ET.parse(path).getroot()
        assert root.tag.endswith("svg")
        text = path.read_text(encoding="utf-8")
        assert "SIMULATION-ONLY" in text and "<polyline" in text
        assert path.name in out


@pytest.mark.parametrize("bad", ["abc", ""])
def test_invalid_seed_is_an_argparse_error(bad: str) -> None:
    with pytest.raises(SystemExit) as error:
        main(["--seed", bad])
    assert error.value.code == 2
