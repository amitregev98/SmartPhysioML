"""Pre-train the web app's Dyna-Q agent (Model B) on the simulated patients (D-047, Proposed).

A Dyna-Q agent that starts from an all-zero Q-table acts almost at random in its first
sessions. Tsiakas et al. (2015, section 6) train their agent on simulated sessions before
any real use. This script does the same with the backend's own components: one Dyna-Q
agent with Model B states (difficulty + last-set performance, `backend.rl.model_b`) is
trained on all six simulated patient profiles (round robin, one session at a time), and
its Q-table is written to `docs/js/model/dyna_q_prior.json`. The script then evaluates the
frozen greedy policy on NEW simulated patients (other seeds) and records the result next
to Model A trained the same way, the rule baseline and a fixed difficulty. The web app copies
that table as the starting point of each patient's arm and keeps learning from there.

    python scripts/pretrain_web_agent.py [--output PATH]

`--output` writes the prior elsewhere (default: the committed file above); `--help` only prints
this text and writes nothing (INT-001, AUD-002 B-05).

SIMULATION-ONLY. Every setting is a [SIM] value. The prior is not a clinical policy, and
a policy learned in simulation carries the simulator's limitations (sim-to-real gap,
docs/EXPERIMENTS.md section 9 and 10). Nothing in `backend/` is changed.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.difficulty import DifficultyConfig, DifficultyState, simulation_example_config  # noqa: E402
from backend.core.performance import simulation_example_performance_config  # noqa: E402
from backend.reward.set_reward import (  # noqa: E402
    ChallengeShapingConfig,
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind  # noqa: E402
from backend.rl.q_learning import spec_example_config  # noqa: E402
from backend.rl.model_b import ModelBStateSpace  # noqa: E402
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace  # noqa: E402
from backend.safety.constraints import (  # noqa: E402
    NoEasierAfterHighAccuracyConstraint,
    NoHarderAfterLowAccuracyConstraint,
)
from backend.safety.gate import SafetyGate  # noqa: E402
from backend.simulation.patient import SyntheticPatient  # noqa: E402
from backend.simulation.profiles import PROFILE_NAMES, get_profile  # noqa: E402
from backend.training import TrainingConfig, make_streams  # noqa: E402
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config  # noqa: E402
from backend.training.evaluation import FixedPolicy, GreedyAgentPolicy, run_policy_episode  # noqa: E402
from backend.training.model_b_runner import run_episode_model_b  # noqa: E402
from backend.training.runner import EpisodeLog, run_episode  # noqa: E402
from experiments.analysis import difficulty_index  # noqa: E402
from experiments.console import use_utf8_output  # noqa: E402
from experiments.train_agent import DEFAULT_SETS_PER_SESSION, INITIAL_LEVELS  # noqa: E402

OUTPUT = ROOT / "docs" / "js" / "model" / "dyna_q_prior.json"

# [SIM] settings of the pre-training run. Fixed before the run, not tuned on its result.
SEED = 2026
SESSIONS_PER_PROFILE = 5000  # 6 x 5000 = 30000 sessions, as in Tsiakas 2015 section 6 (see D-047)
# D-056 (Proposed): the app's prior is the mean Q-table of one Model B agent per seed, each trained for
# 30000 sessions (variance reduction). D-053 (Rejected) was the same ensemble at 60000 sessions.
ENSEMBLE_SEEDS = (2026, 11, 12, 13, 14)
PLANNING_STEPS = 100  # spec Fig. 4 / Tsiakas setting; the strongest variant in docs/EXPERIMENTS.md 8.2
# "spec" (D-050, Proposed): the reward of spec 4.4.3 / 4.4.4 — accuracy rewarded as optimal challenge
# (best inside 0.6–0.9, negative when too hard, near zero when too easy) instead of raw success, plus a
# small cost for every difficulty change. Values fixed before the first run with this reward.
# "challenge" was the D-047 reward (default reward + the original optimal-challenge bump).
REWARD = "spec"
CHALLENGE_WEIGHT = 1.0  # weight of the optimal-challenge term in the "spec" reward [SIM]
# New patients for the frozen evaluation (never seen in training). 77 was used to choose between
# variants; D-053 re-checked the shipped prior on fresh patients (seed 2027) with the same results.
EVALUATION_SEED = 77
EVALUATION_SESSIONS = 300  # per profile and policy
# D-051 (Proposed): a simulated patient does a COURSE of sessions, each starting at the difficulty the
# previous one ended at, as in the web app (the level is saved per arm). After a course a new patient
# starts at the initial level. [SIM], fixed before the first run with courses.
COURSE_SESSIONS = 20
# D-098 (Proposed): the level's angle is the hardest target of a set and alternates with lower angles.
MIXED_TARGETS = True
# D-099 (Proposed): the app's decision layer — after two consecutive very good sets the agent chooses only
# among harder actions (backend/rl/progression.py). Applied at run time, like the guards; not in training.
PROGRESSION = True
# D-052 (Proposed): a completed session is not the end of learning, the next session continues from its
# level, so Model B training bootstraps across sessions (see run_episode_model_b).
CONTINUE_ACROSS_SESSIONS = True
# D-048 (Proposed): after a set below this accuracy the gate forbids harder actions. Equal to the
# Model B LOW threshold, so the action mask is a function of the Model B state. [SIM], not clinical.
# The prior is trained WITHOUT the guard and the guard is enforced at run time (app and evaluation):
# over seeds 2026/11/12 this was never worse than no guard, while training WITH the guard was
# unstable across seeds (scripts/check_low_accuracy_guard.py, D-048).
LOW_ACCURACY_GUARD = simulation_example_performance_config().medium_from


def final_state(log: EpisodeLog, start: DifficultyState) -> DifficultyState:
    """The difficulty the next session of the same patient starts at (the app saves it per arm)."""
    return log.steps[-1].next_state if log.steps else start


# D-055 (Proposed): after a set at or above this accuracy the gate forbids easier actions. Equal to the
# Model B HIGH threshold. [SIM], not clinical. Enforced at run time together with the D-048 guard.
HIGH_ACCURACY_GUARD = simulation_example_performance_config().high_from


def make_gate(difficulty: DifficultyConfig, guard: bool) -> SafetyGate:
    """Level bounds only, plus the run-time direction guards (D-048, D-055) when `guard` is True."""
    constraints = (
        [NoHarderAfterLowAccuracyConstraint(LOW_ACCURACY_GUARD), NoEasierAfterHighAccuracyConstraint(HIGH_ACCURACY_GUARD)]
        if guard
        else []
    )
    return SafetyGate(difficulty, constraints)


def reward_config():
    """The reward used for pre-training (also exported to the app). All values [SIM]."""
    reward = simulation_example_reward_config()
    if REWARD == "challenge":
        reward = replace(reward, challenge=simulation_example_challenge_config())
    elif REWARD == "spec":
        reward = replace(
            reward,
            accuracy_weight=0.0,  # raw success is not rewarded on its own (spec: "too easy → little reward")
            challenge=ChallengeShapingConfig(
                weight=CHALLENGE_WEIGHT, band_low=0.6, band_high=0.9,
                ramp=0.3, floor=-1.0,  # too hard: 1 at 0.6, 0 at 0.3, -1 at 0.0
                ramp_high=0.1,  # too easy: 1 at 0.9, 0 at 1.0
            ),
            change_cost=0.25,  # spec 4.4.4: keep the difficulty when it fits, avoid frequent changes
        )
    return reward


def training_config() -> TrainingConfig:
    """The session settings shared by training and evaluation."""
    return TrainingConfig(
        # D-098: sets mix targets, as in the app (the level's angle is the hardest target of a set)
        difficulty=replace(simulation_example_config(), mixed_targets=MIXED_TARGETS),
        reward=reward_config(),
        initial_state=DifficultyState(*INITIAL_LEVELS),
        sets_per_session=DEFAULT_SETS_PER_SESSION,
        episodes=1,
    )


def pretrain(
    model: str = "B", guard: bool = True, history: list[int] | None = None
) -> tuple[DynaQAgent, dict[str, object]]:
    """Train one Dyna-Q agent (Model "A" or "B") on all profiles in round robin.

    The guard needs the last set's accuracy in the safety context. Both runners provide it
    since INT-001 (AUD-002 B-02), so `guard` now takes effect for Model A too; before INT-001
    it had no effect there. The recorded Model A comparison was produced without the guard, so
    every caller in this repository passes `guard=False` for Model A explicitly. If `history`
    is given, 1/0 (session completed or not) is appended for every training session, for
    learning curves.
    """
    config = training_config()
    n_states = ModelBStateSpace(config.difficulty).size if model == "B" else StateSpace(config.difficulty).size
    gate = make_gate(config.difficulty, guard)
    streams = make_streams(SEED)
    agent = DynaQAgent(
        n_states,
        NUMBER_OF_ACTIONS,
        spec_example_config(),
        DynaQConfig(planning_steps=PLANNING_STEPS, model_kind=ModelKind.LAST_OBSERVATION),
        streams.exploration,
        streams.planning,
    )
    performance = simulation_example_performance_config()
    completed = 0
    episode = 0
    for _ in range(SESSIONS_PER_PROFILE // COURSE_SESSIONS):
        # A new patient per profile for every course, all drawing from the shared patient stream.
        patients = [SyntheticPatient(get_profile(name), streams.patient) for name in PROFILE_NAMES]
        states = [config.initial_state] * len(patients)
        for _ in range(COURSE_SESSIONS):
            for i, patient in enumerate(patients):
                session = replace(config, initial_state=states[i])
                if model == "B":
                    log, _ = run_episode_model_b(
                        agent, patient, gate, session, performance, episode, continue_across_sessions=CONTINUE_ACROSS_SESSIONS
                    )
                else:
                    log = run_episode(agent, patient, gate, session, episode)
                states[i] = final_state(log, states[i])
                done = _completed(log)
                completed += done
                if history is not None:
                    history.append(done)
                episode += 1
    stats = {
        "sessions": episode,
        "completedSessions": completed,
        "realSteps": agent.real_steps,
        "planningUpdates": agent.planning_updates,
        "finalEpsilon": agent.epsilon,
    }
    return agent, stats


def _train_b_with_seed(seed: int) -> tuple[np.ndarray, np.ndarray, dict[str, object]]:
    """Train one Model B agent with `seed` (worker process). Returns its Q-table, update counts, stats."""
    global SEED
    SEED = seed
    agent, stats = pretrain("B", guard=False)
    return agent.q_table, agent.update_counts, stats


def train_ensemble(
    seeds: tuple[int, ...] = ENSEMBLE_SEEDS,
) -> tuple[DynaQAgent, list[dict[str, object]], np.ndarray]:
    """Train one Model B agent per seed (2 processes) and return an agent whose Q-table is their mean (D-053)."""
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_train_b_with_seed, seeds))
    config = training_config()
    space = ModelBStateSpace(config.difficulty)
    agent = DynaQAgent(
        space.size, NUMBER_OF_ACTIONS, spec_example_config(),
        DynaQConfig(planning_steps=PLANNING_STEPS, model_kind=ModelKind.LAST_OBSERVATION),
        np.random.default_rng(0), np.random.default_rng(1),
    )
    agent.load_q_table(np.mean([q for q, _, _ in results], axis=0))
    counts = np.sum([c for _, c, _ in results], axis=0)
    stats = [dict(s, seed=seed) for seed, (_, _, s) in zip(seeds, results)]
    return agent, stats, counts


def _completed(log: EpisodeLog) -> int:
    """1 if the session was completed, else 0."""
    return int(not log.first_set_quit and bool(log.steps) and log.steps[-1].reward_outcome.name == "SESSION_COMPLETED")


def evaluate(agent_b: DynaQAgent, agent_a: DynaQAgent) -> dict[str, dict[str, dict[str, float]]]:
    """Frozen evaluation on new patients: completion rate and mean difficulty index D per profile.

    The Model B prior is evaluated with the run-time guard (as the app runs it) and without it.
    """
    config = training_config()
    gate = make_gate(config.difficulty, guard=False)
    guarded_gate = make_gate(config.difficulty, guard=True)
    performance = simulation_example_performance_config()
    space_a = StateSpace(config.difficulty)
    model_b = {"dyna_q_model_b": (agent_b, guarded_gate), "dyna_q_model_b_no_guard": (agent_b, gate)}
    policies = {
        "dyna_q_model_b": None,
        "dyna_q_model_b_no_guard": None,
        "dyna_q_model_a": GreedyAgentPolicy(agent_a, space_a),
        "rule_baseline": RuleBasedPolicy(simulation_example_rule_config()),
        "fixed_start": FixedPolicy(),
    }
    results: dict[str, dict[str, dict[str, float]]] = {}
    for name, policy in policies.items():
        per_profile: dict[str, dict[str, float]] = {}
        for profile_index, profile in enumerate(PROFILE_NAMES):
            completed, difficulties = 0, []
            for j in range(EVALUATION_SESSIONS // COURSE_SESSIONS):  # new patients, one course each
                rng = np.random.default_rng([EVALUATION_SEED, profile_index, j])
                patient = SyntheticPatient(get_profile(profile), rng)
                state = config.initial_state
                for k in range(COURSE_SESSIONS):
                    session = replace(config, initial_state=state)
                    if policy is None:
                        agent, agent_gate = model_b[name]
                        log, _ = run_episode_model_b(
                            agent, patient, agent_gate, session, performance, k, learn=False,
                            progression=PROGRESSION and name == "dyna_q_model_b",
                        )
                    else:
                        log = run_policy_episode(policy, patient, gate, session, k, space=space_a)
                    state = final_state(log, state)
                    completed += _completed(log)
                    difficulties += [difficulty_index(step.next_state, config.difficulty) for step in log.steps]
            per_profile[profile] = {
                "completion": round(completed / EVALUATION_SESSIONS, 3),
                "meanDifficulty": round(sum(difficulties) / len(difficulties), 3) if difficulties else 0.0,
            }
        results[name] = per_profile
    return results


def build_prior() -> dict[str, object]:
    """The JSON document the web app loads."""
    agent, stats, counts = train_ensemble()
    global SEED
    SEED = ENSEMBLE_SEEDS[0]
    # Single seed, for comparison only. guard=False pins the recorded behaviour (INT-001, B-02).
    agent_a, _ = pretrain("A", guard=False)
    q = agent.q_table
    return {
        "generatedBy": "scripts/pretrain_web_agent.py",
        "simulationOnly": True,
        "settings": {
            "ensembleSeeds": list(ENSEMBLE_SEEDS),
            "ensemble": "mean of the Q-tables of one Model B agent per seed (D-056)",
            "profiles": list(PROFILE_NAMES),
            "sessionsPerProfile": SESSIONS_PER_PROFILE,
            "planningSteps": PLANNING_STEPS,
            "modelKind": ModelKind.LAST_OBSERVATION.value,
            "reward": REWARD,
            "initialLevels": list(INITIAL_LEVELS),
            "setsPerSession": DEFAULT_SETS_PER_SESSION,
            "safety": "trained with level bounds only; the app adds the direction guards at run time (D-048, D-055)",
            "lowAccuracyGuard": LOW_ACCURACY_GUARD,
            "highAccuracyGuard": HIGH_ACCURACY_GUARD,
        },
        "stateModel": "B",
        "performanceThresholds": {
            "mediumFrom": simulation_example_performance_config().medium_from,
            "highFrom": simulation_example_performance_config().high_from,
        },
        "stats": stats,
        "evaluation": {
            "note": "frozen greedy policies on new simulated patients; completion rate and mean difficulty index D (0 easiest, 1 hardest)",
            "seed": EVALUATION_SEED,
            "sessionsPerProfile": EVALUATION_SESSIONS,
            "results": evaluate(agent, agent_a),
        },
        "nStates": int(q.shape[0]),
        "nActions": int(q.shape[1]),
        # Rounded to 6 decimals: enough for the greedy choice, keeps the file small and stable.
        "q": [[round(float(v), 6) for v in row] for row in q],
        "updateCounts": counts.astype(np.int64).tolist(),
    }


def _evaluation_results(prior: dict[str, object]) -> dict[str, dict[str, dict[str, float]]]:
    """The `evaluation.results` table of a prior built by `build_prior`, with its type checked."""
    evaluation = prior["evaluation"]
    if not isinstance(evaluation, dict):
        raise TypeError("prior['evaluation'] must be a dict")
    results: object = evaluation["results"]
    if not isinstance(results, dict):
        raise TypeError("prior['evaluation']['results'] must be a dict")
    return {str(name): per_profile for name, per_profile in results.items()}


def _display_path(path: Path) -> str:
    """The path relative to the repository root when it lies inside it, else as given."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Command-line options. `--help` prints the module docstring and exits without side effects."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--output", type=Path, default=OUTPUT, help="where to write the prior JSON (default: the committed app file)"
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    """Pre-train and write the prior."""
    use_utf8_output()
    args = parse_args(argv)
    output: Path = args.output
    prior = build_prior()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(prior, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {_display_path(output)}: {prior['stats']}")
    results = _evaluation_results(prior)
    print(f"{'profile':20s}" + "".join(f"{name:>26s}" for name in results))
    for profile in PROFILE_NAMES:
        cells = "".join(
            "{:>26s}".format(f"{r[profile]['completion']:.2f} / D {r[profile]['meanDifficulty']:.2f}") for r in results.values()
        )
        print(f"{profile:20s}{cells}")


if __name__ == "__main__":
    main()
