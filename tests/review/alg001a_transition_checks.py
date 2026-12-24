"""Reviewer tool (ALG-001A): transition-model, prior and train/inference consistency checks.

Not a pytest module (no `test_` prefix). Read-only: it writes nothing. Usage, from the root:

    .venv/Scripts/python.exe -I tests/review/alg001a_transition_checks.py

Sections (all seeds are written below; SIMULATION-ONLY, no clinical meaning):
  T1  the app mask is a function of the Model B state (and where it is not)
  T2  reachability of difficulties and Model B states
  T3  the committed prior: coverage (update counts), value range, horizon implied by D-052
  T4  online learning in the app setting: prior Q-values after one session (planning 100 vs 0)
  T5  end-to-end Python run_episode_model_b vs JavaScript SessionLearner on scripted sessions
"""

import json
import math
import subprocess
import sys
from collections import deque
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional, Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.actions import Action, difficulty_direction  # noqa: E402
from backend.core.difficulty import DifficultyState, ExerciseSettings, simulation_example_config  # noqa: E402
from backend.core.performance import PerformanceLevel, performance_level, simulation_example_performance_config  # noqa: E402
from backend.core.transitions import apply_action, valid_actions  # noqa: E402
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind  # noqa: E402
from backend.rl.model_b import ModelBStateSpace  # noqa: E402
from backend.rl.q_learning import EpsilonSchedule, QLearningConfig  # noqa: E402
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace, action_mask  # noqa: E402
from backend.safety.constraints import SafetyContext  # noqa: E402
from backend.simulation.patient import SetObservation, SyntheticPatient  # noqa: E402
from backend.simulation.profiles import PROFILE_NAMES, get_profile  # noqa: E402
from backend.training.model_b_runner import run_episode_model_b  # noqa: E402
import scripts.pretrain_web_agent as pre  # noqa: E402

CFG = simulation_example_config()
PERF = simulation_example_performance_config()
SPACE_A = StateSpace(CFG)
SPACE_B = ModelBStateSpace(CFG)
INIT = DifficultyState(2, 1, 1)
PRIOR = json.loads((ROOT / "docs" / "js" / "model" / "dyna_q_prior.json").read_text(encoding="utf-8"))
Q_PRIOR = np.array(PRIOR["q"], dtype=float)
COUNTS = np.array(PRIOR["updateCounts"], dtype=np.int64)
GUARDED = pre.make_gate(CFG, guard=True)
UNGUARDED = pre.make_gate(CFG, guard=False)


def app_mask_of_level(d: DifficultyState, level: int) -> np.ndarray:
    """The run-time mask written as a function of the Model B state (D-048 / D-055 equal the p thresholds)."""
    allowed = []
    for a in valid_actions(d, CFG):
        direction = difficulty_direction(a)
        if level == 0 and direction > 0:
            continue
        if level == 2 and direction < 0:
            continue
        allowed.append(a)
    return action_mask(allowed)


def gate_mask(gate, d: DifficultyState, accuracy) -> np.ndarray:
    return action_mask(gate.permitted_actions(d, SafetyContext(completed_sets=1, last_target_accuracy=accuracy)))


def t1_mask_is_state_function() -> None:
    print("== T1 mask of the guarded gate vs a function of the Model B state")
    grid = [i / 1000 for i in range(1001)] + [3 / 5, 9 / 10, 6 / 10, 2 / 3, 1 / 3, 6 / 7, 9 / 10 - 1e-12]
    mismatches, none_mismatch = 0, 0
    for d in SPACE_A:
        for acc in grid:
            level = performance_level(acc, PERF).value
            if not np.array_equal(gate_mask(GUARDED, d, acc), app_mask_of_level(d, level)):
                mismatches += 1
        if not np.array_equal(gate_mask(GUARDED, d, None), app_mask_of_level(d, PerformanceLevel.LOW.value)):
            none_mismatch += 1
    print(f"  accuracies checked per difficulty: {len(grid)}; mismatches (accuracy not None): {mismatches}")
    print(f"  accuracy None (p = LOW, guard inactive): difficulties whose mask differs from the LOW mask: {none_mismatch}/60")
    print("  (None only arises after a set with 0 repetitions, i.e. a quit, whose step is terminal and has no mask)")
    # Model A: the same Model A state gets different masks depending on the hidden last accuracy
    differing = sum(
        len({tuple(gate_mask(GUARDED, d, acc)) for acc in (0.3, 0.75, 0.95)}) > 1 for d in SPACE_A
    )
    print(f"  Model A with guards: difficulties whose mask depends on the (unobserved) last accuracy: {differing}/60")


def t2_reachability() -> None:
    print("\n== T2 reachability")
    seen, queue = {INIT}, deque([INIT])
    while queue:
        d = queue.popleft()
        for a in valid_actions(d, CFG):
            nxt = apply_action(d, a, CFG)
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    far = max(sum(abs(x - y) for x, y in zip(d.as_tuple(), INIT.as_tuple())) for d in seen)
    print(f"  difficulties reachable from {INIT.as_tuple()} over valid actions: {len(seen)}/60; max L1 distance {far}"
          f" -> at least {far} decisions, i.e. {math.ceil(far / 4)} sessions of 4 decisions")
    sizes = [len(valid_actions(d, CFG)) for d in SPACE_A]
    print(f"  valid actions per difficulty: min {min(sizes)}, max {max(sizes)}, sum {sum(sizes)}")
    # Model B: every (d, p) with p in {LOW, MEDIUM, HIGH} is representable, but whether p occurs at d
    # depends on the patient; see the frozen-policy visit counts in T3.
    impossible = 0
    for d in SPACE_A:
        for a in valid_actions(d, CFG):
            nxt = apply_action(d, a, CFG)
            changed = sum(x != y for x, y in zip(d.as_tuple(), nxt.as_tuple()))
            if (a is Action.KEEP and changed != 0) or (a is not Action.KEEP and changed != 1):
                impossible += 1
    print(f"  transitions violating 'one dimension by one level or KEEP': {impossible}")


def frozen_visits(seed: int = 2027, patients: int = 15, course: int = 20):
    """Greedy prior with the guarded gate, courses as in pre.evaluate; returns visit counts per state."""
    config = pre.training_config()
    agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, QLearningConfig(0.1, 0.9, EpsilonSchedule(0.0)),
                       DynaQConfig(planning_steps=0), np.random.default_rng(0), np.random.default_rng(1))
    agent.load_q_table(Q_PRIOR)
    visits = np.zeros(SPACE_B.size, dtype=np.int64)
    chosen = np.zeros((SPACE_B.size, NUMBER_OF_ACTIONS), dtype=np.int64)
    for pi, name in enumerate(PROFILE_NAMES):
        for j in range(patients):
            patient = SyntheticPatient(get_profile(name), np.random.default_rng([seed, pi, j]))
            state = config.initial_state
            for k in range(course):
                session = replace(config, initial_state=state)
                log, _ = run_episode_model_b(agent, patient, GUARDED, session, PERF, k, learn=False)
                for step in log.steps:
                    visits[step.state_index] += 1
                    chosen[step.state_index, step.executed_action.value] += 1
                state = pre.final_state(log, state)
    return visits, chosen


def t3_prior() -> None:
    print("\n== T3 committed prior docs/js/model/dyna_q_prior.json")
    print(f"  shape {Q_PRIOR.shape}; Q min {Q_PRIOR.min():.3f}, max {Q_PRIOR.max():.3f}")
    reward = pre.reward_config()
    gamma = 0.9
    print(f"  per-step reward bounds of the 'spec' reward: [{reward.min_total}, {reward.max_total}];"
          f" infinite-horizon bounds r/(1-gamma): [{reward.min_total / (1 - gamma):.1f}, {reward.max_total / (1 - gamma):.1f}]")
    finite = reward.max_total * sum(gamma**k for k in range(4))
    print(f"  upper bound if a session (4 decisions) were terminal: {finite:.2f}  -> Q max above it means D-052 bootstraps across sessions")
    state_counts = COUNTS.sum(axis=1)
    print(f"  Model B states with 0 training updates (5 seeds summed): {(state_counts == 0).sum()}/180")
    masks = np.array([app_mask_of_level(*_b(i)) for i in range(SPACE_B.size)])
    valid_masks = np.array([action_mask(valid_actions(_b(i)[0], CFG)) for i in range(SPACE_B.size)])
    untrained_valid = int(((COUNTS == 0) & valid_masks).sum())
    print(f"  valid (s, a) pairs: {int(valid_masks.sum())}; with 0 updates: {untrained_valid}")
    untrained_nonzero_q = int(((COUNTS == 0) & (Q_PRIOR != 0.0)).sum())
    print(f"  pairs with 0 updates but Q != 0 (should be 0): {untrained_nonzero_q}")
    greedy = np.where(masks, Q_PRIOR, -np.inf).argmax(axis=1)
    trained_states = state_counts > 0
    greedy_untrained = [(i, int(greedy[i])) for i in range(SPACE_B.size) if trained_states[i] and COUNTS[i, greedy[i]] == 0]
    print(f"  trained states whose greedy app action was never updated in training: {len(greedy_untrained)}")
    for i, a in greedy_untrained:
        d, p = _b(i)
        print(f"    state {i} = (d={d.as_tuple()}, p={PerformanceLevel(p).name}): greedy {Action(a).name} (Q {Q_PRIOR[i, a]:.3f},"
              f" 0 updates); row Q {np.round(Q_PRIOR[i], 3).tolist()}; counts {COUNTS[i].tolist()}; app mask {masks[i].astype(int).tolist()}")
    untrained_list = [(int(i), Action(int(a)).name) for i, a in zip(*np.nonzero((COUNTS == 0) & valid_masks))]
    print(f"    valid pairs with 0 updates: {[(i, _b(i)[0].as_tuple(), PerformanceLevel(_b(i)[1]).name, a) for i, a in untrained_list]}")
    neg_states = sum(1 for i in range(SPACE_B.size) if trained_states[i] and (Q_PRIOR[i][masks[i] & (COUNTS[i] > 0)] < 0).all())
    print(f"  trained states whose every trained permitted action has Q < 0 (an untrained Q = 0 would then win): {neg_states}")
    visits, chosen = frozen_visits()
    visited = visits > 0
    print(f"  frozen greedy prior + guarded gate, 6 profiles x 15 patients x 20 sessions (seed [2027, profile, j]):"
          f" {int(visits.sum())} decisions, {int(visited.sum())} distinct Model B states visited")
    bad = [(i, int(visits[i])) for i in range(SPACE_B.size) if visited[i] and COUNTS[i].sum() == 0]
    print(f"  visited states that had 0 training updates: {len(bad)} {bad[:10]}")
    low_support = [(i, int(COUNTS[i, greedy[i]])) for i in range(SPACE_B.size) if visited[i] and COUNTS[i, greedy[i]] < 20]
    print(f"  visited states whose greedy action has < 20 training updates (sum of 5 seeds): {len(low_support)} {low_support[:10]}")
    dec_states = np.flatnonzero(visited)
    print(f"  mean prior Q of the greedy action over visited states: {np.mean([Q_PRIOR[i, greedy[i]] for i in dec_states]):.2f}")


def _b(index: int):
    d, p = SPACE_B.state_at(index)
    return d, p.value


def t4_online_dilution(seeds: int = 30) -> None:
    print("\n== T4 online learning from the prior (app setting: epsilon 0.05, guarded gate, D-052 on)")
    # Arithmetic check: one real step with an empty model and n planning steps on that single pair.
    for n in (0, 100):
        agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, QLearningConfig(0.1, 0.9, EpsilonSchedule(0.05)),
                           DynaQConfig(planning_steps=n), np.random.default_rng(0), np.random.default_rng(1))
        agent.load_q_table(Q_PRIOR)
        s = SPACE_B.index_of(INIT, PerformanceLevel.HIGH)
        s2 = SPACE_B.index_of(INIT, PerformanceLevel.MEDIUM)
        mask = app_mask_of_level(INIT, 1)
        q0 = Q_PRIOR[s, 0]
        y = 3.0 + 0.9 * Q_PRIOR[s2][mask].max()
        agent.learn(s, 0, 3.0, s2, mask, terminal=False, truncated=False)
        q1 = agent.q_table[s, 0]
        print(f"  n={n:3d}: Q_prior={q0:.4f}, target y={y:.4f}, Q after one real step={q1:.4f},"
              f" remaining weight of the prior (Q1-y)/(Q0-y)={(q1 - y) / (q0 - y):.3e}  (0.9^{n + 1} = {0.9 ** (n + 1):.3e})")
    config = pre.training_config()
    for n in (100, 0):
        changed_sessions, total, deltas, flips = 0, 0, [], 0
        for pi, name in enumerate(PROFILE_NAMES):
            for j in range(seeds):
                agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, QLearningConfig(0.1, 0.9, EpsilonSchedule(0.05)),
                                   DynaQConfig(planning_steps=n), np.random.default_rng([31, pi, j, 1]),
                                   np.random.default_rng([31, pi, j, 2]))
                agent.load_q_table(Q_PRIOR)
                patient = SyntheticPatient(get_profile(name), np.random.default_rng([31, pi, j, 0]))
                log, _ = run_episode_model_b(agent, patient, GUARDED, config, PERF, 0, continue_across_sessions=True)
                q = agent.q_table
                pairs = {(st.state_index, st.executed_action.value) for st in log.steps}
                total += 1
                if not pairs:
                    continue  # quit in set 1: nothing learned
                deltas += [abs(q[s, a] - Q_PRIOR[s, a]) for s, a in pairs]
                states = sorted({s for s, _ in pairs})
                masks = np.array([app_mask_of_level(*_b(i)) for i in states])
                before = np.where(masks, Q_PRIOR[states], -np.inf).argmax(axis=1)
                after = np.where(masks, q[states], -np.inf).argmax(axis=1)
                k = int((before != after).sum())
                flips += k
                changed_sessions += k > 0
        print(f"  planning n={n:3d}: {total} single sessions (6 profiles x {seeds}, seed [31, profile, j, *]):"
              f" mean |dQ| on executed pairs {np.mean(deltas):.3f} (median {np.median(deltas):.3f}, max {np.max(deltas):.3f});"
              f" sessions in which the greedy action of a visited state changed: {changed_sessions}/{total}; flips {flips}")


@dataclass(frozen=True)
class ScriptedSet:
    """A played set as the runner sees it: only `observation` (satisfies `HasObservation`)."""

    observation: SetObservation


class ScriptedPatient:
    """Returns fixed observations: hits = floor(fraction * R); optionally quits (1 rep, 0 hits) in set k.

    Typed to satisfy the `SessionPatient` protocol of `backend.training.runner` (ALG-001 review
    cycle 1: replaces an untyped `SimpleNamespace` return; behaviour unchanged).
    """

    def __init__(self, fractions: Sequence[float], quit_at: Optional[int]) -> None:
        self.fractions, self.quit_at, self.k = fractions, quit_at, 0

    def start_session(self) -> None:
        self.k = 0

    def perform_set(self, settings: ExerciseSettings) -> ScriptedSet:
        self.k += 1
        reps = settings.required_repetitions
        if self.quit_at == self.k:
            obs = SetObservation(reps, 1, False, True, 0.0, 1.0, 0.8, 3.0)
        else:
            hits = math.floor(self.fractions[self.k - 1] * reps)
            obs = SetObservation(reps, reps, True, False, hits / reps, 1.0, 0.8, reps * 3.0)
        return ScriptedSet(observation=obs)


def t5_python_vs_js() -> None:
    print("\n== T5 Python run_episode_model_b vs JavaScript SessionLearner (planning 0, epsilon 0, prior Q, guarded gate, D-052 on)")
    scenarios = [
        {"fractions": [1, 1, 1, 1, 1], "quitAtSet": None},
        {"fractions": [0, 0, 0, 0, 0], "quitAtSet": None},
        {"fractions": [0.7, 0.5, 0.95, 0.8, 0.6], "quitAtSet": None},
        {"fractions": [0.6, 0.9, 0.59, 0.89, 1.0], "quitAtSet": None},
        {"fractions": [0.4, 0.4, 1, 1, 1], "quitAtSet": 3},
        {"fractions": [1, 1, 1, 1, 1], "quitAtSet": 5},
    ]
    try:
        raw = subprocess.run(["node", str(ROOT / "tests" / "review" / "alg001a_session_crosscheck.mjs"), json.dumps(scenarios)],
                             capture_output=True, text=True, check=True, cwd=ROOT).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"  node run failed: {error}")
        return
    js = json.loads(raw)
    config = pre.training_config()
    for sc, jres in zip(scenarios, js):
        agent = DynaQAgent(SPACE_B.size, NUMBER_OF_ACTIONS, QLearningConfig(0.1, 0.9, EpsilonSchedule(0.0)),
                           DynaQConfig(planning_steps=0, model_kind=ModelKind.LAST_OBSERVATION),
                           np.random.default_rng(5), np.random.default_rng(6))
        agent.load_q_table(Q_PRIOR)
        log, _ = run_episode_model_b(agent, ScriptedPatient(sc["fractions"], sc["quitAtSet"]), GUARDED, config, PERF, 0,
                                     continue_across_sessions=True)
        py_actions = [st.executed_action.name for st in log.steps]
        py_flags = sorted((s, a, o.terminal, o.truncated) for s, a in agent.observed_pairs for o in agent.model_outcomes(s, a))
        js_flags = sorted((s, a, t, tr) for s, a, t, tr, _ in jres["flags"])
        diff = float(np.abs(agent.q_table - np.array(jres["q"])).max())
        print(f"  {sc}: actions equal={py_actions == jres['actions']} {py_actions};"
              f" model flags equal={py_flags == js_flags}; max |Q_py - Q_js| = {diff:.2e}")


def main() -> None:
    t1_mask_is_state_function()
    t2_reachability()
    t3_prior()
    t4_online_dilution()
    t5_python_vs_js()


if __name__ == "__main__":
    main()
