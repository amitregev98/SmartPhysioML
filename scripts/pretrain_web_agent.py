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

    python scripts/pretrain_web_agent.py

SIMULATION-ONLY. Every setting is a [SIM] value. The prior is not a clinical policy, and
a policy learned in simulation carries the simulator's limitations (sim-to-real gap,
docs/EXPERIMENTS.md section 9 and 10). Nothing in `backend/` is changed.
"""

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.difficulty import DifficultyState, simulation_example_config  # noqa: E402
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
from backend.safety.constraints import NoHarderAfterLowAccuracyConstraint  # noqa: E402
from backend.safety.gate import SafetyGate  # noqa: E402
from backend.simulation.patient import SyntheticPatient  # noqa: E402
from backend.simulation.profiles import PROFILE_NAMES, get_profile  # noqa: E402
from backend.training import TrainingConfig, make_streams  # noqa: E402
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config  # noqa: E402
from backend.training.evaluation import FixedPolicy, GreedyAgentPolicy, run_policy_episode  # noqa: E402
from backend.training.model_b_runner import run_episode_model_b  # noqa: E402
from backend.training.runner import EpisodeLog, run_episode  # noqa: E402
from experiments.analysis import difficulty_index  # noqa: E402
from experiments.train_agent import DEFAULT_SETS_PER_SESSION, INITIAL_LEVELS  # noqa: E402

OUTPUT = ROOT / "docs" / "js" / "model" / "dyna_q_prior.json"

# [SIM] settings of the pre-training run. Fixed before the run, not tuned on its result.
SEED = 2026
SESSIONS_PER_PROFILE = 5000  # 6 x 5000 = 30000 sessions, as in Tsiakas 2015 section 6 (first run used 1000; see D-047)
PLANNING_STEPS = 100  # spec Fig. 4 / Tsiakas setting; the strongest variant in docs/EXPERIMENTS.md 8.2
# "spec" (D-050, Proposed): the reward of spec 4.4.3 / 4.4.4 — accuracy rewarded as optimal challenge
# (best inside 0.6–0.9, negative when too hard, near zero when too easy) instead of raw success, plus a
# small cost for every difficulty change. Values fixed before the first run with this reward.
# "challenge" was the D-047 reward (default reward + the original optimal-challenge bump).
REWARD = "spec"
EVALUATION_SEED = 77  # new patients for the frozen evaluation (never seen in training)
EVALUATION_SESSIONS = 300  # per profile and policy
# D-051 (Proposed): a simulated patient does a COURSE of sessions, each starting at the difficulty the
# previous one ended at, as in the web app (the level is saved per arm). After a course a new patient
# starts at the initial level. [SIM], fixed before the first run with courses.
COURSE_SESSIONS = 20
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


def make_gate(difficulty, guard: bool) -> SafetyGate:
    """Level bounds only, plus the low-accuracy guard when `guard` is True."""
    constraints = [NoHarderAfterLowAccuracyConstraint(LOW_ACCURACY_GUARD)] if guard else []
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
                weight=1.0, band_low=0.6, band_high=0.9,
                ramp=0.3, floor=-1.0,  # too hard: 1 at 0.6, 0 at 0.3, -1 at 0.0
                ramp_high=0.1,  # too easy: 1 at 0.9, 0 at 1.0
            ),
            change_cost=0.25,  # spec 4.4.4: keep the difficulty when it fits, avoid frequent changes
        )
    return reward


def training_config() -> TrainingConfig:
    """The session settings shared by training and evaluation."""
    return TrainingConfig(
        difficulty=simulation_example_config(),
        reward=reward_config(),
        initial_state=DifficultyState(*INITIAL_LEVELS),
        sets_per_session=DEFAULT_SETS_PER_SESSION,
        episodes=1,
    )


def pretrain(
    model: str = "B", guard: bool = True, history: list[int] | None = None
) -> tuple[DynaQAgent, dict[str, object]]:
    """Train one Dyna-Q agent (Model "A" or "B") on all profiles in round robin.

    The guard needs the last set's accuracy in the safety context, which only the Model B
    runner provides; for Model A it has no effect. If `history` is given, 1/0 (session
    completed or not) is appended for every training session, for learning curves.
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
                        log, _ = run_episode_model_b(agent, patient, agent_gate, session, performance, k, learn=False)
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
    agent, stats = pretrain("B", guard=False)
    agent_a, _ = pretrain("A")
    q = agent.q_table
    return {
        "generatedBy": "scripts/pretrain_web_agent.py",
        "simulationOnly": True,
        "settings": {
            "seed": SEED,
            "profiles": list(PROFILE_NAMES),
            "sessionsPerProfile": SESSIONS_PER_PROFILE,
            "planningSteps": PLANNING_STEPS,
            "modelKind": ModelKind.LAST_OBSERVATION.value,
            "reward": REWARD,
            "initialLevels": list(INITIAL_LEVELS),
            "setsPerSession": DEFAULT_SETS_PER_SESSION,
            "safety": "trained with level bounds only; the app adds the low-accuracy guard at run time (D-048)",
            "lowAccuracyGuard": LOW_ACCURACY_GUARD,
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
        "updateCounts": agent.update_counts.astype(np.int64).tolist(),
    }


def main() -> None:
    """Pre-train and write the prior."""
    prior = build_prior()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(prior, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.relative_to(ROOT)}: {prior['stats']}")
    results = prior["evaluation"]["results"]  # type: ignore[index]
    print(f"{'profile':20s}" + "".join(f"{name:>26s}" for name in results))
    for profile in PROFILE_NAMES:
        cells = "".join(
            "{:>26s}".format(f"{r[profile]['completion']:.2f} / D {r[profile]['meanDifficulty']:.2f}") for r in results.values()
        )
        print(f"{profile:20s}{cells}")


if __name__ == "__main__":
    main()
