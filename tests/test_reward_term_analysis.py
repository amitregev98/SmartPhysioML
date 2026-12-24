"""Tests of the per-term reward analysis script (experiments/reward_term_analysis.py, RES-003).

SIMULATION-ONLY. The script is descriptive; these tests check structure, determinism, the pure
helper functions and that nothing is written to disk.
"""

import math
from dataclasses import replace
from pathlib import Path

import pytest

from backend.core.difficulty import simulation_example_config
from backend.reward import simulation_example_challenge_config, simulation_example_reward_config
from experiments import reward_term_analysis as rta

SOURCE = Path(rta.__file__)


def run(capsys: pytest.CaptureFixture[str], *args: str) -> str:
    assert rta.main(list(args)) == 0
    return capsys.readouterr().out


def test_prints_banner_sections_and_profiles(capsys: pytest.CaptureFixture[str]) -> None:
    out = run(capsys, "--seed", "7", "--samples", "2")
    assert out.startswith("SIMULATION-ONLY. Not clinically validated. Not a medical device.")
    for marker in ("[1]", "[2]", "[3]", "[4]"):
        assert marker in out
    for profile in ("limited", "intermediate", "advanced", "fatigue_sensitive", "gradually_improving", "variable"):
        assert profile in out


def test_output_is_deterministic_for_a_fixed_seed(capsys: pytest.CaptureFixture[str]) -> None:
    first = run(capsys, "--seed", "11", "--samples", "2")
    second = run(capsys, "--seed", "11", "--samples", "2")
    assert first == second


def test_writes_no_file(capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    run(capsys, "--seed", "3", "--samples", "2")
    assert list(tmp_path.iterdir()) == []


def test_rejects_too_few_samples() -> None:
    with pytest.raises(SystemExit):
        rta.main(["--samples", "1"])


def test_all_cells_covers_model_a() -> None:
    cells = rta.all_cells(simulation_example_config())
    assert len(cells) == 60
    assert len(set(cells)) == 60
    assert rta.EASIEST in cells and rta.START in cells and rta.HARDEST in cells


def test_cell_statistics_ranges_and_c1_kappa_zero_equals_default() -> None:
    difficulty = simulation_example_config()
    plain = simulation_example_reward_config()
    shaped = replace(plain, challenge=simulation_example_challenge_config())
    for levels in (rta.EASIEST, rta.START, rta.HARDEST):
        cell = rta.cell_statistics(0, levels, seed=5, samples=4, difficulty=difficulty, plain=plain, shaped=shaped)
        assert 0.0 <= cell.difficulty <= 1.0
        assert 0.0 <= cell.quit_rate <= 1.0
        for name in ("accuracy", "movement_quality", "time", "completion"):
            assert 0.0 <= cell.term(name) <= 1.0
        assert plain.min_total <= cell.total_default <= plain.max_total
        # Without a session bonus, the default total is r_perf minus the quit penalty, so
        # C1 with kappa = 0 reproduces the default expected reward.
        assert rta.c1_one_step_value(cell, 0.0, plain.quit_penalty) == pytest.approx(cell.total_default, abs=1e-12)
        assert len(cell.totals_default) == 4
    easiest = rta.cell_statistics(0, rta.EASIEST, seed=5, samples=4, difficulty=difficulty, plain=plain, shaped=shaped)
    hardest = rta.cell_statistics(0, rta.HARDEST, seed=5, samples=4, difficulty=difficulty, plain=plain, shaped=shaped)
    assert easiest.difficulty == 0.0 and hardest.difficulty == 1.0


def test_spearman_known_values() -> None:
    assert rta.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert rta.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert rta.spearman([1, 2, 2, 3], [1, 2, 2, 3]) == pytest.approx(1.0)  # ties use average ranks
    assert math.isnan(rta.spearman([1, 2, 3], [5, 5, 5]))
    with pytest.raises(ValueError):
        rta.spearman([1], [1])


def test_discounted_value_closed_forms() -> None:
    # No quits: x (1 + gamma + ... + gamma^(K-1)).
    assert rta.discounted_value(4.0, -5.0, 0.0, 0.9, 4) == pytest.approx(4.0 * (1 + 0.9 + 0.81 + 0.729))
    # Certain quit: the first step ends the episode with y.
    assert rta.discounted_value(4.0, -5.0, 1.0, 0.9, 4) == pytest.approx(-5.0)
    with pytest.raises(ValueError):
        rta.discounted_value(4.0, -5.0, 1.5, 0.9, 1)


def test_break_even_hazard_properties() -> None:
    assert rta.break_even_hazard(4.0, 4.0, -5.0, 0.9, 4) == 0.0
    assert rta.break_even_hazard(4.0, 3.0, -5.0, 0.9, 4) == 0.0
    # One step: (1 - h) x + h y = x_easy  ->  h = (x - x_easy) / (x - y).
    assert rta.break_even_hazard(4.0, 5.0, -5.0, 0.9, 1) == pytest.approx(0.1, abs=1e-9)
    hazards = [rta.break_even_hazard(4.0, x, -5.0, 0.9, 4) for x in (4.4, 5.0, 6.0, 8.0)]
    assert hazards == sorted(hazards)
    assert all(0.0 < h < 1.0 for h in hazards)


def test_script_imports_no_forbidden_library() -> None:
    text = SOURCE.read_text(encoding="utf-8")
    for name in ("mediapipe", "cv2", "fastapi", "sqlalchemy", "torch", "gym"):
        assert f"import {name}" not in text
