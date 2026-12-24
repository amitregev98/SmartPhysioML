"""ALG-002: the reference environments E1-E3, value iteration, the oracle and the quick mode (PLAN 6).

The full experiment is opt-in (`python -m experiments.q_learning_validation`); pytest runs only `--quick`
into tmp_path.
"""

import math
from pathlib import Path

import numpy as np
import pytest

from experiments import q_learning_validation as qv

HAND_V = {(2, 1): 10.0, (1, 1): 9.9, (2, 0): 9.9, (1, 0): 9.56, (0, 1): 9.56, (1, 2): 9.56, (2, 2): 9.004, (0, 0): 9.004, (0, 2): 9.004}


def test_e1_value_iteration_matches_the_hand_derived_optimum() -> None:
    env = qv.make_e1()
    q = qv.value_iteration(env, 0.9)
    for (x, y), v in HAND_V.items():
        s = x * qv.NY + y
        assert abs(q[s][env.masks[s]].max() - v) <= 1e-9
    opt = qv.optimal_sets(q, env.masks, env.decision_states)
    assert opt[1 * 3 + 0] == {qv.X_PLUS, qv.Y_PLUS} and opt[0] == {qv.X_PLUS, qv.Y_PLUS} and opt[2] == {qv.X_PLUS, qv.Y_MINUS}
    assert opt[2 * 3 + 2] == {qv.X_MINUS} and abs(q[8, qv.X_MINUS] - 9.004) <= 1e-9
    assert abs(q[8, qv.KEEP] - 8.8536) <= 1e-9  # smallest gap 0.1504
    assert len(env.decision_pairs()) == 35
    assert not env.masks[8, qv.Y_MINUS]  # the extra guard at (2, 2)


def test_e2_outcome_probabilities_sum_to_one_and_quit_rules() -> None:
    env = qv.make_e2()
    for (s, a), outs in env.outcomes.items():
        assert math.isclose(sum(o.probability for o in outs), 1.0, abs_tol=1e-12)
        for o in outs:
            if qv._xy(o.next_state)[0] == 3:  # noqa: SLF001
                assert o.ends_episode and o.reward == -2.0
    keep_at_2 = env.outcomes[(2 * 3 + 1, qv.KEEP)]
    assert sorted(o.probability for o in keep_at_2) == [0.05, 0.95]


def test_e3_pre_registration_rule() -> None:
    """The original E3 fails g >= 2B (so it was redesigned before any learning run); the redesign passes it."""
    original = qv.make_e3_original()
    q0 = qv.value_iteration(original, 0.9)
    gaps0 = [g for g in qv.action_gaps(q0, original).values() if math.isfinite(g)]
    assert min(gaps0) < 2 * qv.neighbourhood_bound(original, q0, 0.1, 0.9)
    env = qv.make_e3()
    q = qv.value_iteration(env, 0.9)
    g = min(qv.action_gaps(q, env).values())
    b = qv.neighbourhood_bound(env, q, 0.1, 0.9)
    assert g >= 2 * b
    assert abs(g - 3.5) <= 1e-9 and abs(max(qv.target_sd(env, q, 0.9).values()) - 0.5) <= 1e-9


def test_oracle_update_by_hand() -> None:
    q = [[1.0, 1.0], [1.0, 3.0]]
    assert qv.oracle_update(q, 0, 0, -2.0, 1, [True, False], False, False, 0.5, 0.5) == -2.5
    assert q[0][0] == -0.25
    assert qv.oracle_update(q, 0, 1, 4.0, 1, None, True, False, 0.5, 0.5) == 3.0 and q[0][1] == 2.5
    with pytest.raises(ValueError):
        qv.oracle_update(q, 0, 0, 0.0, 1, None, False, True, 0.5, 0.5)
    with pytest.raises(ValueError):
        qv.oracle_update(q, 0, 0, 0.0, 1, [True], True, True, 0.5, 0.5)


def test_conv_step_definition() -> None:
    curve = [{"step": 0.0, "e": 1.0}, {"step": 1.0, "e": 0.0}, {"step": 2.0, "e": 1.0}, {"step": 3.0, "e": 0.0}, {"step": 4.0, "e": 0.0}]
    assert qv.conv_step(curve, "e", lambda v: v == 0.0) == 3.0
    assert qv.conv_step(curve[:3], "e", lambda v: v == 0.0) is None


def test_job_count_and_seed_keys() -> None:
    jobs = qv.make_jobs(2026, 10, 5, 10)
    assert len(jobs) == 220
    a = qv._streams(qv.Job("E1", "GEN-0", 0, 2026, 10, 5, False))[0].random()  # noqa: SLF001
    b = qv._streams(qv.Job("E1", "GEN-opt", 0, 2026, 10, 5, False))[0].random()  # noqa: SLF001
    assert a != b


def _files(out: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(out.iterdir()) if p.name != "timing.csv"}


def test_quick_mode_is_reproducible_worker_independent_and_seed_sensitive(tmp_path: Path) -> None:
    runs = {}
    for name, seed, workers in (("a", 2026, 1), ("b", 2026, 2), ("c", 7, 1)):
        out = tmp_path / name
        qv.run(out, seed, quick=True, workers=workers, svg=True)
        runs[name] = _files(out)
    assert runs["a"] == runs["b"]
    assert runs["a"]["curves.csv"] != runs["c"]["curves.csv"]
    assert {"config.json", "curves.csv", "final.csv", "acceptance.csv", "summary.md", "signed_err_at_T.svg"} <= set(runs["a"])
    rules = runs["a"]["acceptance.csv"].decode()
    for rule in ("RA-1", "RA-2", "RA-3", "RA-4", "RA-5"):
        assert rule in rules
    assert "RA-4,all,seed 0 of every production condition,20,20,True" in rules


def test_production_agent_replays_bit_equal_with_the_oracle() -> None:
    result = qv.run_job(qv.Job("E2", "EPS0.1-0", 0, 2026, 2000, 500, keep_log=True))
    assert result.replay_equal is True
    assert np.isfinite(np.array(result.final_q)).all()
