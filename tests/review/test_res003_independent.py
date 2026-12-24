"""Independent review tests for RES-003 (reward research). SIMULATION-ONLY.

Reference formulas are re-derived from docs/REWARD_RESEARCH.md section 2 and 8, not from the
implementation. Candidate rewards C1-C4 are written here as small reference functions only to
check the algebra the document claims.
"""

import math
from pathlib import Path

import numpy as np
import pytest

from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.simulation.patient import SetObservation
from backend.reward import RewardOutcome, reward_for_step, simulation_example_reward_config
from experiments import reward_term_analysis as rta
from experiments.analysis import difficulty_index

CFG = simulation_example_reward_config()


def obs(required: int, done: int, acc: float | None, qual: float | None, seconds: float) -> SetObservation:
    return SetObservation(
        required_repetitions=required,
        completed_repetitions=done,
        completed=done == required,
        early_termination=done != required,
        target_accuracy=acc,
        mean_target_error_deg=None if done == 0 else 0.0,
        movement_quality=qual,
        completion_time_s=seconds,
    )


def ref_time(tau: float) -> float:
    if tau <= 4.0:
        return 1.0
    if tau >= 12.0:
        return 0.0
    return (12.0 - tau) / 8.0


def ref_total(o: SetObservation, outcome: RewardOutcome) -> float:
    m, R = o.completed_repetitions, o.required_repetitions
    acc = o.target_accuracy or 0.0
    qual = o.movement_quality or 0.0
    t = ref_time(o.completion_time_s / m) if m else 0.0
    bonus = 1.0 if outcome is RewardOutcome.SESSION_COMPLETED else 0.0
    pen = 5.0 if outcome is RewardOutcome.PATIENT_QUIT else 0.0
    return acc + qual + t + m / R + bonus - pen


def test_worked_examples_e1_to_e5():
    e1 = obs(5, 5, 0.8, 0.7, 25.0)
    assert reward_for_step(e1, RewardOutcome.CONTINUE, CFG).total == pytest.approx(3.375)
    assert reward_for_step(e1, RewardOutcome.SESSION_COMPLETED, CFG).total == pytest.approx(4.375)
    e3 = obs(5, 2, 0.5, 0.6, 14.0)
    assert reward_for_step(e3, RewardOutcome.PATIENT_QUIT, CFG).total == pytest.approx(-2.875)
    assert reward_for_step(e3, RewardOutcome.SAFETY_STOP, CFG).total == pytest.approx(2.125)
    e4 = obs(5, 0, None, None, 0.0)
    assert reward_for_step(e4, RewardOutcome.PATIENT_QUIT, CFG).total == pytest.approx(-5.0)


def test_equations_match_reference_on_random_observations_and_ranges():
    rng = np.random.default_rng(20261207)
    for _ in range(400):
        R = int(rng.integers(1, 11))
        m = int(rng.integers(0, R + 1))
        acc = None if m == 0 else float(rng.random())
        qual = None if m == 0 else float(rng.random())
        seconds = float(rng.random() * 15 * max(m, 1))
        o = obs(R, m, acc, qual, seconds)
        outcomes = [RewardOutcome.SAFETY_STOP]
        outcomes += [RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED] if m == R else [RewardOutcome.PATIENT_QUIT]
        for outcome in outcomes:
            total = reward_for_step(o, outcome, CFG).total
            assert total == pytest.approx(ref_total(o, outcome))
            if outcome is RewardOutcome.CONTINUE:
                assert 1.0 - 1e-12 <= total <= 4.0 + 1e-12  # doc 2.4: [1, 4]
            if outcome is RewardOutcome.SESSION_COMPLETED:
                assert 2.0 - 1e-12 <= total <= 5.0 + 1e-12
            if outcome is RewardOutcome.PATIENT_QUIT:
                assert -5.0 - 1e-12 <= total <= -1.0 - 1.0 / R + 1e-12  # doc 2.4
            if outcome is RewardOutcome.SAFETY_STOP:
                assert -1e-12 <= total <= 4.0 + 1e-12


def test_one_step_break_even_closed_form_and_monotone():
    for x in (4.4, 5.0, 6.0, 8.0):
        h = rta.break_even_hazard(4.0, x, -5.0, 0.9, 1)
        assert h == pytest.approx((x - 4.0) / (x + 5.0), abs=1e-9)
        assert (1 - h) * x + h * -5.0 == pytest.approx(4.0, abs=1e-9)
    # more steps: lower tolerated hazard than one step (doc table), and monotone in x
    hs = [rta.break_even_hazard(4.0, x, -5.0, 0.9, 4) for x in (4.4, 5.0, 6.0, 8.0)]
    assert hs == sorted(hs)
    assert rta.break_even_hazard(4.0, 4.0, -5.0, 0.9, 4) == 0.0
    assert rta.break_even_hazard(4.0, 3.0, -5.0, 0.9, 4) == 0.0


def test_spearman_known_values():
    assert rta.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert rta.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert math.isnan(rta.spearman([1, 2, 3], [5, 5, 5]))
    with pytest.raises(ValueError):
        rta.spearman([1], [1])
    # ties: average ranks, compare with direct Pearson of average ranks
    assert rta.spearman([1, 1, 2, 3], [1, 2, 2, 5]) == pytest.approx(
        np.corrcoef([1.5, 1.5, 3, 4], [1, 2.5, 2.5, 4])[0, 1]
    )


def test_c1_kappa_zero_equals_default_and_scaling_algebra():
    """C1: r = M r_perf + b - P; with kappa = 0 it equals r_base (no challenge)."""
    rng = np.random.default_rng(5)
    diff = simulation_example_config()
    for _ in range(100):
        R = int(rng.integers(1, 11))
        m = R
        o = obs(R, m, float(rng.random()), float(rng.random()), float(rng.random() * 40))
        for outcome in (RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED):
            b = reward_for_step(o, outcome, CFG)
            r_perf = b.accuracy + b.movement_quality + b.time + b.completion
            level = DifficultyState(int(rng.integers(0, 5)), int(rng.integers(0, 3)), int(rng.integers(0, 4)))
            d = difficulty_index(level, diff)
            c1_k0 = (1 + 0.0 * d) * r_perf + b.session_completion_bonus - b.quit_penalty
            assert c1_k0 == pytest.approx(b.total)
            c1_k1 = (1 + 1.0 * d) * r_perf + b.session_completion_bonus - b.quit_penalty
            assert c1_k1 >= b.total - 1e-12


def test_c4_shaping_telescopes_to_minus_phi_s0():
    """With Phi(terminal) = 0, sum_t gamma^t F_t = -Phi(s_0) for any trajectory (Ng-style identity)."""
    rng = np.random.default_rng(9)
    gamma = 0.9
    diff = simulation_example_config()
    for _ in range(50):
        T = int(rng.integers(1, 8))
        states = [
            DifficultyState(int(rng.integers(0, 5)), int(rng.integers(0, 3)), int(rng.integers(0, 4)))
            for _ in range(T)
        ]
        phi = [difficulty_index(s, diff) for s in states] + [0.0]  # terminal after the last step
        total = sum(gamma**t * (gamma * phi[t + 1] - phi[t]) for t in range(T))
        assert total == pytest.approx(-phi[0])


def test_difficulty_step_sizes_match_doc_c3():
    diff = simulation_example_config()
    base = DifficultyState(2, 1, 1)
    d0 = difficulty_index(base, diff)
    assert difficulty_index(DifficultyState(3, 1, 1), diff) - d0 == pytest.approx(1 / 12)
    assert d0 - difficulty_index(DifficultyState(2, 2, 1), diff) == pytest.approx(1 / 6)
    assert difficulty_index(DifficultyState(2, 1, 2), diff) - d0 == pytest.approx(1 / 9)


def test_analysis_script_cell_count_easiest_best_and_no_repo_write(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = simulation_example_config()
    plain = simulation_example_reward_config()
    cells = rta.analyse_profile(0, seed=2026, samples=30, difficulty=cfg, plain=plain, shaped=plain)
    assert len(cells) == 60
    best = max(cells, key=lambda c: c.total_default)
    assert best.levels == rta.EASIEST
    assert all(c.completion <= 1.0 + 1e-12 and 0 <= c.quit_rate <= 1 for c in cells)
    assert rta.main(["--seed", "1", "--samples", "2"]) == 0
    capsys.readouterr()
    assert list(tmp_path.iterdir()) == []


def test_default_reward_source_has_no_research_import():
    src = Path(rta.__file__).read_text(encoding="utf-8")
    for forbidden in ("cv2", "mediapipe", "fastapi", "sqlite3", "open("):
        assert forbidden not in src
