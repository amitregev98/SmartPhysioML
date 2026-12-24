"""Independent reviewer tests for DEV-008 (experiments and evaluation).

Expected behaviour is derived from workflow/tasks/DEV-008/PLAN.md (sections 4.3-4.8, the
pre-registration), not from the implementation. The oracle below plays the synthetic patient
with its own loop, its own rule-baseline logic, its own greedy policy, its own masks and its own
metric code, and only reuses pre-existing, already reviewed building blocks (the simulator, the
reward function, the agents and `run_training`). SYNTHETIC, SIMULATION-ONLY, NON-CLINICAL;
every number here is a [SIM] test value.
"""

import ast
import csv
import dataclasses
import math
import re
import sys
from pathlib import Path

import numpy as np
import pytest

from backend.core.actions import Action
from backend.core.difficulty import DifficultyState, simulation_example_config
from backend.reward import RewardOutcome, reward_for_step
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind
from backend.rl.q_learning import QLearningAgent, spec_example_config
from backend.rl.spaces import StateSpace
from backend.safety.gate import SafetyGate
from backend.simulation.patient import SyntheticPatient
from backend.simulation.profiles import PROFILE_NAMES, get_profile, profile_at_session
from backend.training import (
    GreedyAgentPolicy,
    MaskMode,
    TrainingConfig,
    evaluate_policy,
    make_streams,
    run_training,
    session_generator,
    training_seed,
)
from experiments.run_experiments import quick_preset, run_experiment
from experiments.train_agent import build_reward
from tests.review import dev008_recompute_results

ROOT = Path(__file__).resolve().parents[2]
SEED = 2026
DIFF = simulation_example_config()
SPACE = StateSpace(DIFF)
COUNTS = (5, 3, 4)  # levels per dimension of the SIM example config (angle, zone, reps)
HARDER = (+1, -1, +1)  # a larger zone is easier
START = (2, 1, 1)
N_SETS = 5
REWARDS = {"default": build_reward("default"), "challenge": build_reward("challenge")}

# Action -> (dimension position, level change), written from the Action docs (PLAN 4.4/4.5).
EFFECT = {
    Action.INCREASE_ANGLE: (0, +1), Action.DECREASE_ANGLE: (0, -1),
    Action.INCREASE_ZONE: (1, +1), Action.DECREASE_ZONE: (1, -1),
    Action.INCREASE_REPS: (2, +1), Action.DECREASE_REPS: (2, -1),
}  # fmt: skip


# --- independent helpers -------------------------------------------------------------------------


def my_seq(*key: int) -> np.random.SeedSequence:
    return np.random.SeedSequence(SEED, spawn_key=key)


def my_training_seed(p: int, i: int) -> int:
    return int(my_seq(0, p, i).generate_state(1)[0])


def apply(state: tuple, action: Action) -> tuple | None:
    """Next levels, or None if the action leaves the level range (invalid)."""
    if action is Action.KEEP:
        return state
    dim, change = EFFECT[action]
    levels = list(state)
    levels[dim] += change
    return tuple(levels) if 0 <= levels[dim] < COUNTS[dim] else None


def my_d(state: tuple) -> float:
    parts = [(lv if h > 0 else (n - 1 - lv)) / (n - 1) for lv, n, h in zip(state, COUNTS, HARDER)]
    return sum(parts) / 3


def my_rule(state: tuple, obs) -> Action:
    """PLAN 4.5 written independently: a_up = 0.9, a_down = 0.6, fixed orders, bounds as the mask."""
    accuracy = obs.target_accuracy
    if accuracy >= 0.9:
        order = (Action.INCREASE_ANGLE, Action.INCREASE_REPS, Action.DECREASE_ZONE)
    elif accuracy < 0.6:
        order = (Action.INCREASE_ZONE, Action.DECREASE_REPS, Action.DECREASE_ANGLE)
    else:
        return Action.KEEP
    for action in order:
        if apply(state, action) is not None:
            return action
    return Action.KEEP


def my_greedy(q: np.ndarray):
    def choose(state: tuple, obs) -> Action:
        row = q[SPACE.index_of(DifficultyState(*state))]
        allowed = [a for a in Action if apply(state, a) is not None]
        best = max(row[a.value] for a in allowed)
        return min((a for a in allowed if row[a.value] == best), key=lambda a: a.value)

    return choose


def play_session(profile, generator, choose, start=START):
    """One evaluation session with my own loop. Returns a dict of session metrics (PLAN 4.6)."""
    patient = SyntheticPatient(profile, generator)
    patient.start_session()
    state = start
    obs = patient.perform_set(DIFF.settings_for(DifficultyState(*state))).observation
    first_obs = obs
    out = {"first_set_quit": obs.early_termination, "steps": [], "first_obs": first_obs}
    if obs.early_termination:
        out.update(completed=False, quit=True, final=state)
        return out
    for t in range(1, N_SETS):
        action = choose(state, obs)
        nxt = apply(state, action)
        assert nxt is not None, "an executed action must be valid (safety gate, level bounds)"
        state = nxt
        obs = patient.perform_set(DIFF.settings_for(DifficultyState(*state))).observation
        if obs.early_termination:
            outcome = RewardOutcome.PATIENT_QUIT
        elif t + 1 == N_SETS:
            outcome = RewardOutcome.SESSION_COMPLETED
        else:
            outcome = RewardOutcome.CONTINUE
        out["steps"].append((state, action, obs, outcome))
        if outcome is not RewardOutcome.CONTINUE:
            break
    last = out["steps"][-1][3]
    out.update(completed=last is RewardOutcome.SESSION_COMPLETED, quit=last is RewardOutcome.PATIENT_QUIT, final=state)
    return out


def run_metrics(sessions) -> dict:
    """Aggregate my sessions into the PLAN 4.6 run metrics I compare."""
    k = len(sessions)
    steps = [s for sess in sessions for s in sess["steps"]]
    reps = sum(o.completed_repetitions for _, _, o, _ in steps)
    hits = sum(o.target_accuracy * o.completed_repetitions for _, _, o, _ in steps if o.completed_repetitions)
    qual = sum(o.movement_quality * o.completed_repetitions for _, _, o, _ in steps if o.completed_repetitions)
    required = sum(o.required_repetitions for _, _, o, _ in steps)
    m = {
        "completion_rate": sum(s["completed"] for s in sessions) / k,
        "quit_rate": sum(s["quit"] for s in sessions) / k,
        "first_set_quit_rate": sum(s["first_set_quit"] for s in sessions) / k,
        "mean_sets_played": sum(1 + len(s["steps"]) for s in sessions) / k,
        "accuracy": hits / reps if reps else None,
        "quality": qual / reps if reps else None,
        "rep_completion": reps / required if required else None,
        "mean_difficulty_index": (sum(my_d(st) for st, _, _, _ in steps) / len(steps)) if steps else None,
        "final_difficulty_index_mean": sum(my_d(s["final"]) for s in sessions) / k,
        "adjustments_per_session": sum(a is not Action.KEEP for _, a, _, _ in steps) / k,
        "overrides_total": 0,
    }
    for name, cfg in REWARDS.items():
        ret, disc = 0.0, 0.0
        for sess in sessions:
            rewards = [reward_for_step(o, oc, cfg).total for _, _, o, oc in sess["steps"]]
            ret += math.fsum(rewards)
            disc += math.fsum(0.9**t * r for t, r in enumerate(rewards))
        m[f"return_{name}_mean"] = ret / k
        m[f"disc_return_{name}_mean"] = disc / k
    return m


def evaluate_mine(profile_name: str, replicate: int, family: int, sessions: int, n: int, choose, start=START) -> dict:
    base = get_profile(profile_name)
    profile = dataclasses.replace(base, reach_capacity_deg=base.reach_capacity_deg + base.improvement_per_session_deg * n)
    p = PROFILE_NAMES.index(profile_name)
    logs = [
        play_session(profile, np.random.default_rng(my_seq(family, p, replicate, k)), choose, start)
        for k in range(sessions)
    ]
    return run_metrics(logs)


def train_mine(method: str, profile_name: str, replicate: int, episodes: int, reward: str = "default") -> QLearningAgent:
    """Train like PLAN 4.3 step 1 but in ONE run_training call (the plan says chunks are equivalent)."""
    seed = my_training_seed(PROFILE_NAMES.index(profile_name), replicate)
    patient_ss, exploration_ss, planning_ss = np.random.SeedSequence(seed).spawn(3)
    exploration, planning = np.random.default_rng(exploration_ss), np.random.default_rng(planning_ss)
    if method == "q_learning":
        agent = QLearningAgent(SPACE.size, 7, spec_example_config(), exploration)
    else:
        n = int(method.removeprefix("dyna_q_n"))
        agent = DynaQAgent(SPACE.size, 7, spec_example_config(), DynaQConfig(n, ModelKind.LAST_OBSERVATION), exploration, planning)
    patient = SyntheticPatient(get_profile(profile_name), np.random.default_rng(patient_ss))
    cfg = TrainingConfig(DIFF, REWARDS[reward], DifficultyState(*START), N_SETS, episodes)
    run_training(agent, patient, SafetyGate(DIFF), cfg)
    return agent


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def assert_matches(row: dict, mine: dict) -> None:
    for name, value in mine.items():
        cell = row[name]
        if value is None:
            assert cell == "", name
        else:
            assert math.isclose(float(cell), float(value), rel_tol=1e-9, abs_tol=1e-12), (name, cell, value)


@pytest.fixture(scope="module")
def quick(tmp_path_factory) -> Path:
    return run_experiment(quick_preset(), tmp_path_factory.mktemp("dev008_review_quick"))


def row_of(rows, **keys) -> dict:
    found = [r for r in rows if all(r[k] == str(v) for k, v in keys.items())]
    assert len(found) == 1, keys
    return found[0]


# --- 1. key scheme -------------------------------------------------------------------------------


def test_key_scheme_is_the_documented_seed_sequence():
    for p in range(len(PROFILE_NAMES)):
        for i in (0, 1, 9):
            assert training_seed(SEED, p, i) == my_training_seed(p, i)
            for family in (1, 2):
                ours = np.random.default_rng(my_seq(family, p, i, 3)).random(4)
                assert np.array_equal(session_generator(SEED, family, p, i, 3).random(4), ours)
    # every key component matters
    base = session_generator(SEED, 1, 0, 0, 0).random(3)
    for args in ((SEED + 1, 1, 0, 0, 0), (SEED, 2, 0, 0, 0), (SEED, 1, 1, 0, 0), (SEED, 1, 0, 1, 0), (SEED, 1, 0, 0, 1)):
        assert not np.array_equal(session_generator(*args).random(3), base)


def test_eval_runs_training_seed_column_matches_the_key_scheme(quick):
    for r in read_csv(quick / "eval_runs.csv"):
        assert int(r["training_seed"]) == my_training_seed(PROFILE_NAMES.index(r["profile"]), int(r["replicate"]))


# --- 2. independent oracle against eval_runs.csv / checkpoints.csv -------------------------------


@pytest.mark.parametrize("profile", ["limited", "intermediate"])
@pytest.mark.parametrize("method", ["fixed_start", "rule_based"])
def test_baseline_final_evaluation_matches_my_own_loop(quick, method, profile):
    cfg = quick_preset()
    rows = read_csv(quick / "eval_runs.csv")
    choose = (lambda s, o: Action.KEEP) if method == "fixed_start" else my_rule
    for replicate in range(cfg.replicates):
        mine = evaluate_mine(profile, replicate, 1, cfg.final_sessions, cfg.episodes, choose)
        for reward in ("default", "challenge"):
            assert_matches(row_of(rows, method=method, profile=profile, reward_condition=reward, replicate=replicate), mine)


def test_fixed_reference_states_match_my_own_loop(quick):
    cfg = quick_preset()
    rows = read_csv(quick / "eval_runs.csv")
    for method, start in (("fixed_easiest", (0, 2, 0)), ("fixed_hardest", (4, 0, 3))):
        for profile in cfg.profiles:
            mine = evaluate_mine(profile, 0, 1, cfg.final_sessions, cfg.episodes, lambda s, o: Action.KEEP, start)
            assert_matches(row_of(rows, method=method, profile=profile, reward_condition="default", replicate=0), mine)
    assert my_d((0, 2, 0)) == 0.0 and my_d((4, 0, 3)) == 1.0 and math.isclose(my_d(START), 4 / 9)


@pytest.mark.parametrize(
    ("method", "reward"), [("q_learning", "default"), ("q_learning", "challenge"), ("dyna_q_n20", "default"), ("dyna_q_n100", "challenge")]
)
def test_learner_final_evaluation_matches_my_retrained_greedy_policy(quick, method, reward):
    cfg = quick_preset()
    rows = read_csv(quick / "eval_runs.csv")
    for profile in cfg.profiles:
        for replicate in range(cfg.replicates):
            agent = train_mine(method, profile, replicate, cfg.episodes, reward)
            row = row_of(rows, method=method, profile=profile, reward_condition=reward, replicate=replicate)
            assert int(row["real_steps"]) == agent.real_steps
            assert int(row["planning_updates"]) == agent.planning_updates
            assert float(row["final_epsilon"]) == agent.epsilon
            mine = evaluate_mine(profile, replicate, 1, cfg.final_sessions, cfg.episodes, my_greedy(agent.q_table))
            assert_matches(row, mine)
            # the final greedy path, own derivation (masks = level bounds, lowest index on ties)
            state: tuple[int, ...] = START
            path: list[tuple[int, ...]] = [START]
            for _ in range(N_SETS - 1):
                next_state = apply(state, my_greedy(agent.q_table)(state, None))
                assert next_state is not None  # greedy policy only proposes allowed actions
                state = next_state
                path.append(state)
            assert row["greedy_path"] == ">".join(".".join(map(str, s)) for s in path)


def test_checkpoint_rows_use_family_2_and_the_patient_session_index(quick):
    """Checkpoint c: K_c sessions keyed (2, p, i, k), patient at session index n = c (PLAN 4.3, E-1)."""
    cfg = quick_preset()
    rows = read_csv(quick / "checkpoints.csv")
    for profile in cfg.profiles:
        agent = train_mine("q_learning", profile, 1, cfg.checkpoint_interval)
        mine = evaluate_mine(profile, 1, 2, cfg.checkpoint_sessions, cfg.checkpoint_interval, my_greedy(agent.q_table))
        row = row_of(rows, method="q_learning", profile=profile, reward_condition="default", replicate=1,
                     checkpoint_episode=cfg.checkpoint_interval)  # fmt: skip
        for name in ("completion_rate", "quit_rate", "accuracy", "quality", "mean_difficulty_index",
                     "return_default_mean", "return_challenge_mean", "disc_return_default_mean", "disc_return_challenge_mean"):  # fmt: skip
            value = mine[name]
            assert (row[name] == "") if value is None else math.isclose(float(row[name]), value, rel_tol=1e-9, abs_tol=1e-12)


def test_auc_is_the_mean_of_the_training_reward_curve_without_checkpoint_0(quick):
    cks = read_csv(quick / "checkpoints.csv")
    for r in read_csv(quick / "eval_runs.csv"):
        points = [c for c in cks if all(c[k] == r[k] for k in ("method", "profile", "reward_condition", "replicate"))]
        if r["method"] in ("fixed_easiest", "fixed_hardest"):
            assert not points and r["auc_disc_return"] == ""
            continue
        values = [float(c[f"disc_return_{r['reward_condition']}_mean"]) for c in points if c["checkpoint_episode"] != "0"]
        assert len(values) == quick_preset().episodes // quick_preset().checkpoint_interval
        assert math.isclose(float(r["auc_disc_return"]), math.fsum(values) / len(values), rel_tol=1e-12)


# --- 3. frozen evaluation -------------------------------------------------------------------------


def test_evaluation_is_frozen_spy_agent_and_generator_states():
    agent = train_mine("dyna_q_n5", "fatigue_sensitive", 0, 15)
    assert isinstance(agent, DynaQAgent)  # narrows for the Dyna-Q-only attributes read below
    def generator_states():
        # private attributes read only to prove the exploration and planning streams are untouched
        return (agent._rng.bit_generator.state, agent._planning_rng.bit_generator.state)

    before = (agent.q_table.copy(), agent.update_counts.copy(), agent.epsilon, agent.real_steps, agent.planning_updates,
              agent.observed_pairs, agent.decay_count, generator_states())  # fmt: skip

    def boom(*args, **kwargs):
        raise AssertionError("evaluation must not learn, explore, decay or plan")

    for name in ("learn", "select_action", "decay_epsilon", "plan", "plan_pair", "update"):
        setattr(agent, name, boom)
    cfg = TrainingConfig(DIFF, REWARDS["default"], DifficultyState(*START), N_SETS, 1)
    logs = evaluate_policy(GreedyAgentPolicy(agent, SPACE), get_profile("fatigue_sensitive"), SafetyGate(DIFF), cfg,
                           master_seed=SEED, family=1, profile_index=3, replicate=0, sessions=30, session_index=15)  # fmt: skip
    assert len(logs) == 30 and all(step.epsilon == 0.0 for log in logs for step in log.steps)
    after = (agent.q_table, agent.update_counts, agent.epsilon, agent.real_steps, agent.planning_updates,
             agent.observed_pairs, agent.decay_count, generator_states())  # fmt: skip
    assert np.array_equal(before[0], after[0]) and np.array_equal(before[1], after[1])
    assert before[2:] == after[2:]


def test_greedy_policy_never_reads_the_observation():
    """Model A greedy policy depends on the state only: propose() works with last_observation=None."""
    agent = train_mine("q_learning", "limited", 0, 10)
    policy = GreedyAgentPolicy(agent, SPACE)
    gate = SafetyGate(DIFF)
    from backend.safety.constraints import SafetyContext
    from backend.training import selection_mask

    cfg = TrainingConfig(DIFF, REWARDS["default"], DifficultyState(*START), N_SETS, 1)
    for state in SPACE:
        ctx = SafetyContext(completed_sets=1)
        mask = selection_mask(state, ctx, gate, cfg, MaskMode.PERMITTED)
        assert policy.propose(state, mask, None, ctx) is my_greedy(agent.q_table)(state.as_tuple(), None)


# --- 4. profile_at_session (E-1) --------------------------------------------------------------------


@pytest.mark.parametrize("n", [0, 1, 25, 300])
def test_profile_at_session_reproduces_the_capacity_formula(n):
    base = get_profile("gradually_improving")
    patient = SyntheticPatient(profile_at_session(base, n), np.random.default_rng(77))
    patient.start_session()
    latent = patient.perform_set(DIFF.settings_for(DifficultyState(*START))).latent
    delta = np.random.default_rng(77).standard_normal()
    expected = (base.reach_capacity_deg + base.improvement_per_session_deg * n) * math.exp(base.session_variability_sd * delta)
    assert math.isclose(latent.session_capacity_deg, expected, rel_tol=1e-12)
    for name in PROFILE_NAMES:
        p = get_profile(name)
        if p.improvement_per_session_deg == 0:
            assert profile_at_session(p, n) == p
    for bad in (-1, True, 1.0):
        with pytest.raises((TypeError, ValueError)):
            # S-2: negative test; True and 1.0 are deliberately not ints and the call must raise.
            profile_at_session(base, bad)  # pyright: ignore[reportArgumentType]  # invalid-input: True and 1.0 are not ints (S-2 above) and the call must raise


# --- 5. invariants and statistics on the quick run ----------------------------------------------------


def test_quick_run_sanity_invariants(quick):
    rows = read_csv(quick / "eval_runs.csv")
    key = ("profile", "reward_condition", "replicate")
    q = {tuple(r[k] for k in key): r for r in rows if r["method"] == "q_learning"}
    for r in (r for r in rows if r["method"] == "dyna_q_n0"):
        other = q[tuple(r[k] for k in key)]
        assert all(r[c] == other[c] for c in r if c not in ("method", "planning_steps", "model_kind"))
    fsq = {tuple(r[k] for k in key): r["first_set_quit_rate"] for r in rows if r["method"] == "fixed_start"}
    for r in rows:
        assert r["label"] == "SYNTHETIC_NON_CLINICAL"
        assert int(r["overrides_total"]) == 0
        if r["method"] not in ("fixed_easiest", "fixed_hardest"):
            assert r["first_set_quit_rate"] == fsq[tuple(r[k] for k in key)]
        if r["method"].startswith("dyna_q"):
            assert int(r["planning_updates"]) == int(r["planning_steps"]) * int(r["real_steps"])
    cks = read_csv(quick / "checkpoints.csv")
    start = {tuple(c[k] for k in key): c for c in cks if c["method"] == "fixed_start" and c["checkpoint_episode"] == "0"}
    for c in cks:
        if c["checkpoint_episode"] == "0" and c["method"] not in ("fixed_start", "rule_based"):
            ref = start[tuple(c[k] for k in key)]
            assert all(c[m] == ref[m] for m in ("completion_rate", "accuracy", "mean_difficulty_index", "disc_return_default_mean"))
            assert c["greedy_path"] == "2.1.1>2.1.1>2.1.1>2.1.1>2.1.1"


def test_summary_and_hypotheses_recomputed_independently(quick, capsys):
    assert dev008_recompute_results.main(str(quick), SEED) == 0
    text = capsys.readouterr().out
    assert ", 0 mismatches" in text and "MISMATCH" not in text


def test_majority_rule_on_six_profiles_needs_four_and_no_opposite():
    from experiments.analysis import overall_verdict

    assert overall_verdict(["p"] * 4 + ["i"] * 2, "p", "n") == "favourable"
    assert overall_verdict(["p"] * 3 + ["i"] * 3, "p", "n") == "inconclusive"
    assert overall_verdict(["p"] * 5 + ["n"], "p", "n") == "inconclusive"
    assert overall_verdict(["n"] * 4 + ["i"] * 2, "p", "n") == "unfavourable"


# --- 6. pre-registration, architecture, charts ----------------------------------------------------


def test_experiments_doc_reproduces_plan_section_4_8_verbatim():
    plan = (ROOT / "workflow/tasks/DEV-008/PLAN.md").read_text(encoding="utf-8")
    doc = (ROOT / "docs/EXPERIMENTS.md").read_text(encoding="utf-8")
    section = plan[plan.index("### 4.8 Hypotheses") : plan.index("### 4.9")].rstrip()
    assert section in doc


def test_presets_and_rule_are_the_pre_registered_values():
    from experiments.run_experiments import default_preset
    from backend.training import simulation_example_rule_config

    d = default_preset()
    assert (len(d.profiles), d.replicates, d.episodes, d.checkpoint_interval, d.checkpoint_sessions, d.final_sessions,
            d.bootstrap_resamples, d.master_seed, d.safety, d.include_all_model) == (6, 10, 300, 25, 20, 100, 2000, 2026, "none", False)  # fmt: skip
    rule = simulation_example_rule_config()
    assert (rule.accuracy_up, rule.accuracy_down) == (0.9, 0.6)


def _imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_architecture_boundaries():
    for path in (ROOT / "backend").rglob("*.py"):
        for name in _imports(path):
            assert not name.startswith("experiments"), (path, name)
            if "rl" in path.relative_to(ROOT / "backend").parts[:1]:
                assert not name.startswith(("backend.training", "backend.simulation", "backend.safety")), (path, name)
    svg = _imports(ROOT / "experiments/svg_plot.py")
    assert all(name.split(".")[0] in sys.stdlib_module_names for name in svg), svg
    for module in ("analysis.py", "run_experiments.py", "svg_plot.py"):
        assert not {n.split(".")[0] for n in _imports(ROOT / "experiments" / module)} & {"matplotlib", "pandas", "scipy", "seaborn"}


def test_every_quick_svg_parses_and_is_labelled(quick):
    import xml.etree.ElementTree as ET

    files = sorted((quick / "svg").glob("*.svg"))
    cfg = quick_preset()
    assert len(files) == 2 * 2 * len(cfg.profiles) + 8
    for f in files:
        text = f.read_text(encoding="utf-8")
        root = ET.fromstring(text)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"
        assert "SYNTHETIC" in text
        assert not re.search(r"(?i)\b-?(nan|inf|infinity)\b", text), f.name
