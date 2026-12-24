"""ALG-002: metric functions, protocol identity and the quick mode of experiments/q_learning_usefulness.py (PLAN 7, 8).

The full runs are opt-in; pytest runs only `--quick` into tmp_path.
"""

import json
from pathlib import Path

import numpy as np

from experiments import q_learning_usefulness as qu

ROOT = Path(__file__).resolve().parents[1]


def test_tie_untrained_flags_on_a_hand_made_table() -> None:
    """PLAN 5.11: a tie, an untrained chosen pair, and a trained unique maximum."""
    q = np.array([2.0, 2.0, 1.0, 5.0])
    counts = np.array([3, 0, 4, 9])
    mask = np.array([True, True, True, False])  # the forbidden 5.0 does not count
    assert qu.tie_untrained_flags(q, counts, mask, 0) == (True, False)
    assert qu.tie_untrained_flags(q, counts, mask, 1) == (True, True)
    assert qu.tie_untrained_flags(np.array([1.0, 3.0, 2.0, 0.0]), counts, mask, 1) == (False, True)
    assert qu.tie_untrained_flags(np.array([3.0, 1.0, 2.0, 0.0]), counts, mask, 0) == (False, False)


def test_needed_direction_keeps_the_existing_metric_iv_definition() -> None:
    """Same thresholds and None rule as scripts/evaluate_web_agent.py (accuracy None or < 0.6 -> easier)."""
    assert qu.needed_direction(None) == -1 and qu.needed_direction(0.59) == -1
    assert qu.needed_direction(0.6) == 0 and qu.needed_direction(0.899) == 0
    assert qu.needed_direction(0.9) == 1 and qu.needed_direction(1.0) == 1


def test_metrics_of_counts() -> None:
    c = qu.new_counts()
    c.update(sessions=4, completed=3, needed=2, appropriate=1, wrong=1, needed_feasible=1, appropriate_feasible=1, adapted_sets=10,
             band_sets=4, d_sum=5.0, above90_sets=2, ql_decisions=8, ties=2, untrained=1, tie_or_untrained=3)
    m = qu.metrics_of(c)
    assert m["completion"] == 0.75 and m["appropriate_all"] == 0.5 and m["appropriate_feasible"] == 1.0
    assert m["band_time"] == 0.4 and m["D_mean"] == 0.5 and m["above90"] == 0.2 and m["tied_untrained"] == 0.375


def test_protocol_and_reward_come_from_the_pretraining_script() -> None:
    pw = qu.pretrain_module()
    assert qu.training_config() == pw.training_config()
    assert qu.training_config().reward == pw.reward_config()
    assert pw.CONTINUE_ACROSS_SESSIONS is True and pw.COURSE_SESSIONS == 20


def test_budget_zero_q_learning_equals_fixed_start() -> None:
    """SC-1 in miniature: all-zero Q + lowest-index ties -> KEEP, so the frozen sessions equal fixed_start's."""
    q = np.zeros((180, 7))
    for guarded in (True, False):
        _, sig_ql = qu.evaluate(qu.Player("QL-B", q, np.zeros((180, 7), dtype=np.int64)), guarded, ("limited",), 1, 5, 2026, 1)
        _, sig_a = qu.evaluate(qu.Player("QL-A", np.zeros((60, 7)), np.zeros((60, 7), dtype=np.int64)), guarded, ("limited",), 1, 5, 2026, 1)
        _, sig_fixed = qu.evaluate(qu.Player("fixed_start"), guarded, ("limited",), 1, 5, 2026, 1)
        assert sig_ql == sig_fixed == sig_a


def _files(out: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(out.iterdir()) if p.name != "timing.csv"}


def test_quick_curve_is_reproducible_worker_independent_and_seed_sensitive(tmp_path: Path) -> None:
    runs = {}
    for name, seed, workers in (("a", 2026, 1), ("b", 2026, 2), ("c", 5, 1)):
        qu.run_curve(tmp_path / name, seed, qu.QUICK, workers, svg=False)
        runs[name] = _files(tmp_path / name)
    assert runs["a"] == runs["b"]
    assert runs["a"]["cells.csv"] != runs["c"]["cells.csv"]
    results = json.loads(runs["a"]["results.json"])
    assert results["sanity"]["SC-1"] is True and results["sanity"]["SC-2"] is True and results["sanity"]["SC-3"] is True
    assert set(results["criteria"]) == {"QL-B guarded (primary)", "QL-B unguarded", "QL-A unguarded", "QL-A guarded (secondary)"}
    header = runs["a"]["cells.csv"].decode().splitlines()[0]
    assert "tied_untrained" in header and "appropriate_all" in header and "appropriate_feasible" in header


def test_quick_r12_and_sweep(tmp_path: Path) -> None:
    qu.run_curve(tmp_path / "curve", 2026, qu.QUICK, 1, svg=False)
    out = qu.run_r12(tmp_path / "r12", tmp_path / "curve", 2026, qu.QUICK, 1)
    assert out["classification"].startswith(("(i)", "(ii)", "(iii)", "undetermined"))
    assert out["r12d"]["decisions"] > 0 and out["r12d"]["above90_decisions"] == 0  # ALG-001A T3: never above 90 deg
    sweep = qu.run_sweep(tmp_path / "sweep", 2026, qu.QUICK, 1)
    assert len(sweep["rows"]) == 11
