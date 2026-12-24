"""ALG-003E (PLAN §10): metric, propositions M1-M5, replicated training loop and CLI of experiments/root_causes.py.

SIMULATION-ONLY. Fixed seeds; properties and exact equivalences, not fragile values.
"""

from __future__ import annotations

import filecmp
import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from backend.core.actions import Action, difficulty_direction
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.core.performance import simulation_example_performance_config
from backend.core.transitions import valid_actions
from backend.rl.spaces import StateSpace, action_index
from backend.safety.constraints import SafetyContext
from backend.simulation.profiles import PROFILE_NAMES
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config
from backend.training.evaluation import FixedPolicy
from experiments import root_causes as rc

CONFIG = simulation_example_config()


def _record(accuracy: float | None, state: tuple[int, int, int], executed: Action, *, profile: str = "p", course: int = 0) -> rc.DecisionRecord:
    return rc.DecisionRecord(profile, course, 0, 1, DifficultyState(*state), None, accuracy, executed, executed, False, True)


# ---------------------------------------------------------------- classify ------------------------------------------------


def test_thresholds_are_read_from_the_performance_config() -> None:
    perf = simulation_example_performance_config()
    assert rc.default_thresholds() == (perf.medium_from, perf.high_from)


@pytest.mark.parametrize(("accuracy", "expected"), [
    (None, -1), (0.0, -1), (math.nextafter(0.6, 0.0), -1), (0.6, 0), (math.nextafter(0.9, 0.0), 0), (0.9, +1), (1.0, +1),
])
def test_needed_direction_boundaries(accuracy: float | None, expected: int) -> None:
    assert rc.needed_direction(accuracy) == expected


def test_monkeypatched_config_changes_the_classification(monkeypatch: pytest.MonkeyPatch) -> None:
    assert rc.needed_direction(0.55) == -1
    monkeypatch.setattr(rc, "simulation_example_performance_config", lambda: replace(simulation_example_performance_config(), medium_from=0.5))
    assert rc.needed_direction(0.55) == 0


def test_infeasible_corners_are_derived_from_valid_actions() -> None:
    space = StateSpace(CONFIG)
    no_harder, no_easier = [], []
    for i in range(space.size):
        d = space.state_at(i)
        dirs = {difficulty_direction(a) for a in valid_actions(d, CONFIG)}
        if +1 not in dirs:
            no_harder.append(d.as_tuple())
        if -1 not in dirs:
            no_easier.append(d.as_tuple())
        assert rc.feasible_directions(d, CONFIG) == frozenset(dirs)
    assert no_harder == [(4, 0, 3)] and no_easier == [(0, 2, 0)]


@pytest.mark.parametrize(("accuracy", "state", "action", "needed", "feasible", "appropriate", "wrong"), [
    (1.0, (4, 0, 3), Action.KEEP, +1, False, False, False),
    (1.0, (3, 0, 3), Action.INCREASE_ANGLE, +1, True, True, False),
    (1.0, (3, 0, 3), Action.DECREASE_ANGLE, +1, True, False, True),
    (0.2, (0, 2, 0), Action.KEEP, -1, False, False, False),
    (0.2, (1, 2, 0), Action.DECREASE_ANGLE, -1, True, True, False),
    (0.2, (1, 2, 0), Action.INCREASE_ANGLE, -1, True, False, True),
    (0.7, (2, 1, 1), Action.INCREASE_ANGLE, 0, True, False, False),
    (None, (2, 1, 1), Action.INCREASE_ZONE, -1, True, True, False),
])
def test_classify_combinations(accuracy, state, action, needed, feasible, appropriate, wrong) -> None:  # noqa: ANN001
    k = rc.classify(_record(accuracy, state, action), CONFIG)
    assert (k.needed, k.feasible, k.appropriate, k.wrong) == (needed, feasible, appropriate, wrong)
    assert not (k.appropriate and k.wrong)


# ---------------------------------------------------------------- metric equivalence (AC-4) ---------------------------------


@pytest.fixture(scope="module")
def evaluate_module():  # noqa: ANN201
    module = rc.load_script("evaluate_web_agent")
    setattr(module, "EVALUATION_SESSIONS", 40)  # two courses per profile
    return module


@pytest.mark.parametrize("name", ["rule_baseline", "fixed_start", "dyna_q_model_b"])
def test_original_metric_reproduces_evaluate_web_agent(evaluate_module, name: str) -> None:  # noqa: ANN001
    pw = evaluate_module._pretrain_module()
    agent = rc.load_committed_prior() if name == "dyna_q_model_b" else None
    policies = {"rule_baseline": RuleBasedPolicy(simulation_example_rule_config()), "fixed_start": FixedPolicy()}
    expected = evaluate_module._evaluate(pw, name, agent, policies)
    player = rc.Player(name, agent=agent, policy=policies.get(name))
    gate = rc.make_gate_variant(pw, CONFIG, "both" if agent is not None else "none")
    decisions, sessions = rc.evaluate_policy(player, gate=gate, evaluation_seed=pw.EVALUATION_SEED, courses=2, pw=pw)
    got = rc.original_metric(rc.profile_totals(rc.aggregate(decisions, sessions, CONFIG, pw.training_config().initial_state)))
    for profile in PROFILE_NAMES:
        for metric in ("appropriate", "wrong_direction", "completion"):
            assert got[profile][metric] == expected[profile][metric], (profile, metric)
        assert got[profile]["difficulty"] == pytest.approx(expected[profile]["difficulty"], abs=1e-12)


# ---------------------------------------------------------------- propositions --------------------------------------------


class _RandomProposal:
    """Seeded random proposals among the VALID actions (ignores the guards; the gate must enforce them)."""

    def __init__(self, seed: int) -> None:
        self._rng = np.random.default_rng(seed)

    def propose(self, state, mask, last_observation, context):  # noqa: ANN001, ANN201
        actions = valid_actions(state, CONFIG)
        return actions[int(self._rng.integers(len(actions)))]


def _run(player: rc.Player, gate: str, courses: int = 1) -> rc.EvalResult:
    pw = rc.pretrain_module()
    decisions, sessions = rc.evaluate_policy(player, gate=rc.make_gate_variant(pw, CONFIG, gate), evaluation_seed=5, courses=courses, pw=pw)
    return rc.aggregate(decisions, sessions, CONFIG, pw.training_config().initial_state, detail=True)


@pytest.mark.parametrize("gate", ["none", "both"])
def test_m1_rule_identity_is_exact(gate: str) -> None:
    result = _run(rc.Player("rule", policy=RuleBasedPolicy(simulation_example_rule_config())), gate)
    for totals in rc.profile_totals(result).values():
        assert totals["appropriate"] == totals["needed"] - totals["infeasible"]
        assert totals["wrong"] == 0


def test_m2_guarded_wrong_is_zero_for_a_random_proposal_policy() -> None:
    guarded = rc.profile_totals(_run(rc.Player("random", policy=_RandomProposal(3)), "both"))
    plain = rc.profile_totals(_run(rc.Player("random", policy=_RandomProposal(3)), "none"))
    assert all(t["wrong"] == 0 for t in guarded.values())
    assert any(t["wrong"] > 0 for t in plain.values())  # the identity is not vacuous
    assert sum(t["needed"] for t in guarded.values()) > 0


def test_m3_fixed_policy_scores_zero() -> None:
    for totals in rc.profile_totals(_run(rc.Player("fixed", policy=FixedPolicy()), "none")).values():
        assert totals["appropriate"] == 0 and totals["wrong"] == 0 and totals["needed"] > 0


def test_m5_room_bound_holds_on_real_courses() -> None:
    for player in (rc.Player("rule", policy=RuleBasedPolicy(simulation_example_rule_config())), rc.Player("random", policy=_RandomProposal(4))):
        for counts in _run(player, "none").courses.values():
            bound = rc.course_room_bound(counts)
            if counts["needed"]:
                assert bound is not None
                assert counts["appropriate"] / counts["needed"] <= bound + 1e-12
                assert counts["harder_moves"] <= counts["room_start"] + counts["easier_moves"]


def test_m5_room_of_the_start_and_corners() -> None:
    assert rc.room(DifficultyState(2, 1, 1), CONFIG) == 5
    assert rc.room(DifficultyState(4, 0, 3), CONFIG) == 0
    assert rc.room(DifficultyState(0, 2, 0), CONFIG) == 4 + 2 + 3


def test_m5_bound_on_a_hand_built_course() -> None:
    counts: dict[str, float] = {name: 0.0 for name in rc.COUNT_FIELDS}
    counts.update(needed=20.0, appropriate=6.0, appropriate_easier=1.0, easier_moves=1.0, room_start=5.0)
    bound = rc.course_room_bound(counts)
    assert bound == pytest.approx(7 / 20)
    assert bound is not None and counts["appropriate"] / counts["needed"] <= bound


# ---------------------------------------------------------------- sensitivity variants ------------------------------------


def test_sensitivity_variants() -> None:
    result = _run(rc.Player("rule", policy=RuleBasedPolicy(simulation_example_rule_config())), "none", courses=2)
    totals = rc.profile_totals(result)
    for t in totals.values():
        s0, s1 = rc.ratio(t, "appropriate"), rc.sensitivity_s1(t)
        if s0 is not None:
            assert s1 is not None and s1 >= s0
            if t["infeasible"] == 0:
                assert s1 == s0
        early, late = rc.sensitivity_s3(t)
        assert t["needed_t123"] + t["needed_t4"] == t["needed"]
        assert t["appropriate_t123"] + t["appropriate_t4"] == t["appropriate"]
    a: dict[str, float] = {name: 0.0 for name in rc.COUNT_FIELDS} | {"needed": 10.0, "appropriate": 5.0}
    b: dict[str, float] = {name: 0.0 for name in rc.COUNT_FIELDS} | {"needed": 10.0, "appropriate": 9.0}
    assert rc.sensitivity_s2({"a": a, "b": b}) == rc.original_metric({"a": a, "b": b}, ["a", "b"])["all"]["appropriate"] == 0.7


# ---------------------------------------------------------------- training loop equivalence (AC-5) --------------------------


@pytest.mark.parametrize("seed", [2026, 11])
@pytest.mark.parametrize(("planning", "guard"), [(100, False), (100, True), (0, False)])
def test_training_loop_is_bitwise_equal_to_pretrain(seed: int, planning: int, guard: bool) -> None:
    pw = rc.pretrain_module()
    for name, value in (("SESSIONS_PER_PROFILE", 20), ("SEED", seed), ("PLANNING_STEPS", planning)):
        setattr(pw, name, value)
    agent, _ = pw.pretrain("B", guard=guard)
    run = rc.train_model_b(seed, planning_steps=planning, guard_in_training=guard, sessions_per_profile=20, checkpoints=(120,), pw=rc.pretrain_module())
    q, counts = run.checkpoints[120]
    assert np.array_equal(q, agent.q_table) and np.array_equal(counts, agent.update_counts)


def test_checkpoints_are_independent_copies_and_visits_change_nothing() -> None:
    run = rc.train_model_b(2026, planning_steps=100, guard_in_training=False, sessions_per_profile=40, checkpoints=(120, 240), record_visits=True)
    short = rc.train_model_b(2026, planning_steps=100, guard_in_training=False, sessions_per_profile=20, checkpoints=(120,))
    plain = rc.train_model_b(2026, planning_steps=100, guard_in_training=False, sessions_per_profile=40, checkpoints=(240,))
    assert np.array_equal(run.checkpoints[120][0], short.checkpoints[120][0])  # not overwritten by later training
    assert not np.array_equal(run.checkpoints[120][0], run.checkpoints[240][0])
    assert np.array_equal(run.checkpoints[240][0], plain.checkpoints[240][0])  # visit recording is side-effect free
    assert run.visits is not None
    assert np.array_equal(run.visits.sum(axis=0), run.checkpoints[240][1])  # visits = real updates
    assert run.visits.shape[0] == len(PROFILE_NAMES)


# ---------------------------------------------------------------- prior is read-only ---------------------------------------


def test_load_committed_prior_writes_nothing_and_checks_the_shape(tmp_path: Path) -> None:
    before = (hashlib.sha256(rc.PRIOR_PATH.read_bytes()).hexdigest(), rc.PRIOR_PATH.stat().st_mtime_ns)
    agent = rc.load_committed_prior()
    assert agent.q_table.shape == (180, 7)
    assert (hashlib.sha256(rc.PRIOR_PATH.read_bytes()).hexdigest(), rc.PRIOR_PATH.stat().st_mtime_ns) == before
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"q": [[0.0] * 7] * 10}), encoding="utf-8")
    with pytest.raises(ValueError):
        rc.load_committed_prior(bad)


def test_counterfactual_patients_only_swap_existing_values() -> None:
    from backend.simulation.profiles import get_profile

    adv, inter = get_profile("advanced"), get_profile("intermediate")
    differing = [f for f in rc.SWAP_FIELDS if getattr(adv, f) != getattr(inter, f)]
    assert differing == list(rc.SWAP_FIELDS)
    full = rc.counterfactual_advanced(rc.SWAP_FIELDS)
    assert replace(full, name="intermediate") == inter
    assert len(rc.all_swaps()) == 16
    with pytest.raises(ValueError):
        rc.counterfactual_advanced(("quit_rate",))


def test_reference_policy_takes_an_easier_action_at_medium() -> None:
    class Obs:
        completed = True
        target_accuracy = 0.7

    context = SafetyContext(completed_sets=1, last_target_accuracy=0.7)
    mask = np.ones(7, dtype=bool)
    assert difficulty_direction(rc.ReferencePolicy().propose(DifficultyState(2, 1, 1), mask, Obs(), context)) == -1
    keep_only = np.zeros(7, dtype=bool)
    keep_only[action_index(Action.KEEP)] = True
    assert rc.ReferencePolicy().propose(DifficultyState(2, 1, 1), keep_only, Obs(), context) is Action.KEEP


# ---------------------------------------------------------------- CLI ------------------------------------------------------


def test_help_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exit_info:
        rc.parse_args(["--help"])
    assert exit_info.value.code == 0
    assert list(tmp_path.iterdir()) == []


EXPECTED_FILES = (
    "preregistration.json", "runs.csv", "summary.csv", "differences.csv", "hypotheses.csv", "attribution.csv", "timing.csv", "e0.json",
    "e0a_reproduction.csv", "e1_identities.csv", "e1_breakdown.csv", "e1_m5_courses.csv", "e1_advanced_states.csv", "e3_reward.csv",
    "e3_crosscheck.csv", "e3_zone_mixture.csv", "e4_band_map.csv", "e5_visits_advanced_states.csv", "e6_ensembles.csv", "e7_untrained.csv",
    "e8_state_representation.csv", "e1_appropriate.svg", "e1_completion_vs_difficulty.svg", "e5_budget.svg",
)


def test_quick_run_writes_every_file_and_is_deterministic(tmp_path: Path) -> None:
    first, second = tmp_path / "a", tmp_path / "b"
    status = rc.main_pipeline(first, quick=True, workers=1)
    rc.main_pipeline(second, quick=True, workers=1)
    for name in EXPECTED_FILES:
        assert (first / name).is_file(), name
    hypotheses = (first / "hypotheses.csv").read_text(encoding="utf-8")
    for hid in ("HE-1", "HE-2", "HE-3", "HE-4", "HR-a", "HR-b", "HR-c", "HS-1", "HS-2", "HS-3", "HG-1", "HG-2", "HN-1", "HN-2", "HQ-1", "HB-1", "HT-1"):
        assert hid in hypotheses
    verdicts = status["hypotheses"]
    assert isinstance(verdicts, dict) and verdicts["HE-1"] == "holds"
    for path in sorted(first.glob("*.csv")):
        if path.name != "timing.csv":
            assert filecmp.cmp(path, second / path.name, shallow=False), path.name
    e0 = json.loads((first / "e0.json").read_text(encoding="utf-8"))
    assert e0["prior_unchanged"] is True
    assert "SENSITIVITY_S1_feasible_only" in (first / "summary.csv").read_text(encoding="utf-8").splitlines()[0]
