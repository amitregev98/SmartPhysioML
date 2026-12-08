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
    simulation_example_challenge_config,
    simulation_example_reward_config,
)
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind  # noqa: E402
from backend.rl.q_learning import spec_example_config  # noqa: E402
from backend.rl.model_b import ModelBStateSpace  # noqa: E402
from backend.rl.spaces import NUMBER_OF_ACTIONS, StateSpace  # noqa: E402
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
REWARD = "challenge"  # default reward + optimal-challenge term (spec 4.4.3 intent; counters the easy-bias, EXPERIMENTS 8.2)
EVALUATION_SEED = 77  # new patients for the frozen evaluation (never seen in training)
EVALUATION_SESSIONS = 300  # per profile and policy


def reward_config():
    """The reward used for pre-training (also exported to the app)."""
    reward = simulation_example_reward_config()
    if REWARD == "challenge":
        reward = replace(reward, challenge=simulation_example_challenge_config())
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


def pretrain(model: str = "B") -> tuple[DynaQAgent, dict[str, object]]:
    """Train one Dyna-Q agent (Model "A" or "B") on all profiles in round robin."""
    config = training_config()
    n_states = ModelBStateSpace(config.difficulty).size if model == "B" else StateSpace(config.difficulty).size
    gate = SafetyGate(config.difficulty)  # level bounds only, as in the experiments' default
    streams = make_streams(SEED)
    agent = DynaQAgent(
        n_states,
        NUMBER_OF_ACTIONS,
        spec_example_config(),
        DynaQConfig(planning_steps=PLANNING_STEPS, model_kind=ModelKind.LAST_OBSERVATION),
        streams.exploration,
        streams.planning,
    )
    # One patient object per profile, all drawing from the shared patient stream.
    patients = [SyntheticPatient(get_profile(name), streams.patient) for name in PROFILE_NAMES]
    performance = simulation_example_performance_config()
    completed = 0
    episode = 0
    for _ in range(SESSIONS_PER_PROFILE):
        for patient in patients:
            if model == "B":
                log, _ = run_episode_model_b(agent, patient, gate, config, performance, episode)
            else:
                log = run_episode(agent, patient, gate, config, episode)
            completed += _completed(log)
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
    """Frozen evaluation on new patients: completion rate and mean difficulty index D per profile."""
    config = training_config()
    gate = SafetyGate(config.difficulty)
    performance = simulation_example_performance_config()
    space_a = StateSpace(config.difficulty)
    policies = {
        "dyna_q_model_b": None,
        "dyna_q_model_a": GreedyAgentPolicy(agent_a, space_a),
        "rule_baseline": RuleBasedPolicy(simulation_example_rule_config()),
        "fixed_start": FixedPolicy(),
    }
    results: dict[str, dict[str, dict[str, float]]] = {}
    for name, policy in policies.items():
        per_profile: dict[str, dict[str, float]] = {}
        for profile_index, profile in enumerate(PROFILE_NAMES):
            completed, difficulties = 0, []
            for k in range(EVALUATION_SESSIONS):
                rng = np.random.default_rng([EVALUATION_SEED, profile_index, k])
                patient = SyntheticPatient(get_profile(profile), rng)
                if policy is None:
                    log, _ = run_episode_model_b(agent_b, patient, gate, config, performance, k, learn=False)
                else:
                    log = run_policy_episode(policy, patient, gate, config, k, space=space_a)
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
    agent, stats = pretrain("B")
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
            "safety": "level bounds only",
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
    print(f"{'profile':20s}" + "".join(f"{name:>24s}" for name in results))
    for profile in PROFILE_NAMES:
        cells = "".join(
            "{:>24s}".format(f"{r[profile]['completion']:.2f} / D {r[profile]['meanDifficulty']:.2f}") for r in results.values()
        )
        print(f"{profile:20s}{cells}")


if __name__ == "__main__":
    main()
