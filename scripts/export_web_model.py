"""Export the Model A configuration to the web app (single source of truth).

The web app in `docs/` cannot import Python, so this script writes the values the app
needs into a generated JavaScript module, `docs/js/model/model_a.js`. The app must never
hard-code Model A values; it imports them from that file. Re-run this script whenever a
configuration in `backend/` changes:

    python scripts/export_web_model.py            (writes both generated files)
    python scripts/export_web_model.py --check    (writes nothing; exit 1 if a file is stale)

`tests/test_web_model_export.py` fails if the generated file is out of date. `--help` only
prints this text (INT-001, AUD-002 B-05).

Every value exported here is a [SIM] simulation setting, not a clinical value
(see docs/DECISIONS.md). Nothing in this script changes the backend.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.actions import Action, action_effect, difficulty_direction  # noqa: E402
from backend.core.difficulty import DIMENSIONS, simulation_example_config  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from backend.core.transitions import apply_action, valid_actions  # noqa: E402
from backend.rl.spaces import StateSpace, action_index, action_mask  # noqa: E402
from backend.safety.constraints import SafetyContext  # noqa: E402
from backend.core.difficulty import repetition_target_angles  # noqa: E402
from backend.core.performance import (  # noqa: E402
    PerformanceLevel,
    performance_level,
    simulation_example_performance_config,
)
from backend.reward.set_reward import RewardOutcome, reward_for_step  # noqa: E402
from backend.rl.dyna_q import DynaQAgent, DynaQConfig, ModelKind  # noqa: E402
from backend.rl.model_b import ModelBStateSpace  # noqa: E402
from backend.rl.progression import MIN_HIGH_STREAK, progression_mask  # noqa: E402
from backend.rl.q_learning import EpsilonSchedule, QLearningConfig, spec_example_config  # noqa: E402
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config  # noqa: E402
from experiments.console import use_utf8_output  # noqa: E402
from experiments.train_agent import DEFAULT_SETS_PER_SESSION, INITIAL_LEVELS  # noqa: E402

import numpy as np  # noqa: E402

PRETRAIN = ROOT / "scripts" / "pretrain_web_agent.py"

# [SIM] exploration rate of the web app's ONLINE learning (D-047, Proposed): the agent starts
# from the pre-trained prior, so real patients get mostly greedy decisions; about one random
# decision in twenty keeps learning possible. Not a clinical value.
ONLINE_EPSILON = 0.05

OUTPUT = ROOT / "docs" / "js" / "model" / "model_a.js"
GOLDEN = ROOT / "docs" / "tests" / "golden" / "model_a_golden.json"

# Accuracies at which the rule baseline is sampled for the golden file (around the
# [SIM] thresholds 0.6 and 0.9, plus both ends).
GOLDEN_ACCURACIES = (0.0, 0.4, 0.59, 0.6, 0.75, 0.89, 0.9, 1.0)

HEADER = """// =====================================================================
// model_a.js — GENERATED FILE, DO NOT EDIT BY HAND.
// Source: backend/ (Python). Regenerate with: python scripts/export_web_model.py
// ---------------------------------------------------------------------
// The Model A configuration of the Python backend, for the web app.
// All values are [SIM] simulation settings, not clinical values.
// =====================================================================
"""


def _pretrain_module():
    """The pre-training script, loaded as a module (its reward and settings are the app's)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("pretrain_web_agent", PRETRAIN)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_model() -> dict[str, object]:
    """Collect the Model A values the web app needs, straight from the backend."""
    config = simulation_example_config()
    rule = simulation_example_rule_config()
    pretrain = _pretrain_module()
    reward = pretrain.reward_config()
    q_config = spec_example_config()
    performance = simulation_example_performance_config()
    actions = []
    for action in Action:
        effect = action_effect(action)
        actions.append(
            {
                "index": action.value,
                "name": action.name,
                "dimension": None if effect is None else effect[0].value,
                "delta": 0 if effect is None else effect[1],
                "difficultyDirection": difficulty_direction(action),
            }
        )
    return {
        "dimensions": [d.value for d in DIMENSIONS],
        "targetAnglesDeg": list(config.target_angles_deg),
        "targetZoneTolerancesDeg": list(config.target_zone_tolerances_deg),
        "repetitionCounts": list(config.repetition_counts),
        "actions": actions,
        "initialLevels": {d.value: level for d, level in zip(DIMENSIONS, INITIAL_LEVELS)},
        "setsPerSession": DEFAULT_SETS_PER_SESSION,
        "mixedTargets": pretrain.MIXED_TARGETS,  # D-098
        "ruleBaseline": {
            "accuracyUp": rule.accuracy_up,
            "accuracyDown": rule.accuracy_down,
            "harderOrder": [a.name for a in rule.harder_order],
            "easierOrder": [a.name for a in rule.easier_order],
        },
        "performance": {
            "levels": [level.name for level in PerformanceLevel],
            "mediumFrom": performance.medium_from,
            "highFrom": performance.high_from,
            "nStatesModelB": ModelBStateSpace(config).size,
        },
        "safety": {
            # D-048 (Proposed): no harder action after a set below this accuracy. [SIM]
            "noHarderBelowAccuracy": pretrain.LOW_ACCURACY_GUARD,
            # D-055 (Proposed): no easier action after a set at or above this accuracy. [SIM]
            "noEasierFromAccuracy": pretrain.HIGH_ACCURACY_GUARD,
        },
        "learning": {
            "learningRate": q_config.learning_rate,
            "discount": q_config.discount,
            "initialQ": q_config.initial_q,
            "planningSteps": pretrain.PLANNING_STEPS,
            "modelKind": ModelKind.LAST_OBSERVATION.value,
            "onlineEpsilon": ONLINE_EPSILON,
            "continueAcrossSessions": pretrain.CONTINUE_ACROSS_SESSIONS,  # D-052
            # D-099: after this many consecutive very good sets the agent chooses only harder actions
            "progressionMinHighStreak": MIN_HIGH_STREAK if pretrain.PROGRESSION else None,
        },
        "reward": {
            "name": pretrain.REWARD,
            "accuracyWeight": reward.accuracy_weight,
            "movementQualityWeight": reward.movement_quality_weight,
            "timeWeight": reward.time_weight,
            "completionWeight": reward.completion_weight,
            "sessionCompletionBonus": reward.session_completion_bonus,
            "quitPenalty": reward.quit_penalty,
            "changeCost": reward.change_cost,  # D-050
            "timeScore": {
                "fullScoreSecondsPerRep": reward.time_score.full_score_seconds_per_rep,
                "zeroScoreSecondsPerRep": reward.time_score.zero_score_seconds_per_rep,
            },
            "challenge": None
            if reward.challenge is None
            else {
                "weight": reward.challenge.weight,
                "bandLow": reward.challenge.band_low,
                "bandHigh": reward.challenge.band_high,
                "ramp": reward.challenge.ramp,
                "floor": reward.challenge.floor,  # D-050
                "rampHigh": reward.challenge.ramp_high,
            },
        },
    }


def build_golden() -> dict[str, object]:
    """Reference cases computed by the real backend, for the JavaScript tests.

    For every state: its index, valid actions, the next state of every valid action and
    the rule baseline's proposal at several accuracies. The JavaScript port must
    reproduce all of them exactly (docs/tests/logic.test.mjs).
    """
    config = simulation_example_config()
    space = StateSpace(config)
    rule = RuleBasedPolicy(simulation_example_rule_config())
    states = []
    for state in space.states():
        valid = valid_actions(state, config)
        mask = action_mask(valid)
        context = SafetyContext(completed_sets=1)
        proposals = {}
        for accuracy in GOLDEN_ACCURACIES:
            observation = SimpleNamespace(completed=True, target_accuracy=accuracy)
            proposals[str(accuracy)] = rule.propose(state, mask, observation, context).name
        states.append(
            {
                "levels": {d.value: state.level(d) for d in DIMENSIONS},
                "index": space.index_of(state),
                "validActions": [a.name for a in valid],
                "next": {a.name: {d.value: apply_action(state, a, config).level(d) for d in DIMENSIONS} for a in valid},
                "ruleProposal": proposals,
            }
        )
    return {
        "nStates": space.size,
        "states": states,
        "reward": _golden_reward(),
        "performance": _golden_performance(),
        "modelB": _golden_model_b(config),
        "learning": _golden_learning(),
        "guard": _golden_guard(config),
        "progression": _golden_progression(config),
        "repetitionAngles": [
            {"angleLevel": level, "repetitions": reps,
             "angles": list(repetition_target_angles(config.target_angles_deg, level, reps))}
            for level in range(len(config.target_angles_deg)) for reps in config.repetition_counts
        ],
    }


def _golden_progression(config) -> list[dict[str, object]]:
    """The agent's choice set after the guards and the progression rule (D-099), from Python."""
    pretrain = _pretrain_module()
    gate = pretrain.make_gate(config, guard=True)
    space = StateSpace(config)
    cases = []
    for index in range(space.size):
        state = space.state_at(index)
        for accuracy, streak in ((1.0, 1), (1.0, 2), (0.95, 3), (0.75, 0), (0.3, 0)):
            context = SafetyContext(completed_sets=2, last_target_accuracy=accuracy, high_streak=streak)
            mask = progression_mask(action_mask(gate.permitted_actions(state, context)), streak)
            cases.append({
                "levels": {d.value: state.level(d) for d in DIMENSIONS},
                "accuracy": accuracy, "streak": streak,
                "allowed": [i for i, m in enumerate(mask) if m],
            })
    return cases


def _golden_guard(config) -> list[dict[str, object]]:
    """Permitted actions of the app's safety gate (level bounds + low-accuracy guard, D-048)
    for every state and several last-set accuracies, computed by the real SafetyGate."""
    pretrain = _pretrain_module()
    gate = pretrain.make_gate(config, guard=True)
    space = StateSpace(config)
    cases = []
    for index in range(space.size):
        state = space.state_at(index)
        for accuracy in (0.0, 0.3, 0.5999, 0.6, 0.85, 0.8999, 0.9, 1.0):
            permitted = gate.permitted_actions(state, SafetyContext(completed_sets=1, last_target_accuracy=accuracy))
            cases.append({
                "levels": {d.value: state.level(d) for d in DIMENSIONS},
                "accuracy": accuracy,
                "permitted": sorted(action_index(a) for a in permitted),
            })
    return cases


def _golden_reward() -> list[dict[str, object]]:
    """Reward of many observations under the app's reward configuration."""
    reward = _pretrain_module().reward_config()
    cases = []
    grid = [
        # required, done, accuracy, quality, seconds, early_termination
        (5, 5, 1.0, None, 10.0, False), (5, 5, 0.8, None, 25.0, False), (5, 5, 0.4, 0.7, 40.0, False),
        (5, 5, 0.0, None, 60.0, False), (3, 3, 0.6667, 0.9, 13.5, False), (7, 7, 0.857, None, 70.0, False),
        (10, 10, 0.95, 0.5, 120.0, False), (5, 2, 0.5, None, 9.0, True), (5, 0, None, None, 0.0, True),
        (7, 3, 1.0, None, 8.0, True), (5, 5, 0.7, None, 20.0, False), (5, 5, 0.9, None, 100.0, False),
        (10, 10, 0.1, 0.3, 90.0, False), (3, 3, 0.3333, None, 30.0, False), (5, 5, 0.95, 1.0, 12.0, False),
        (7, 7, 0.0, 0.2, 84.0, False), (5, 1, 0.0, None, 8.0, True),
    ]
    for required, done, accuracy, quality, seconds, early in grid:
        observation = SimpleNamespace(
            required_repetitions=required, completed_repetitions=done, completed=done == required,
            early_termination=early, target_accuracy=accuracy, movement_quality=quality, completion_time_s=seconds,
        )
        outcomes = (RewardOutcome.PATIENT_QUIT,) if early else (RewardOutcome.CONTINUE, RewardOutcome.SESSION_COMPLETED)
        for outcome in outcomes:
            for changed in (False, True):
                result = reward_for_step(observation, outcome, reward, difficulty_changed=changed)
                cases.append({
                    "observation": {
                        "requiredRepetitions": required, "completedRepetitions": done, "completed": done == required,
                        "earlyTermination": early, "targetAccuracy": accuracy, "movementQuality": quality,
                        "completionTimeS": seconds,
                    },
                    "outcome": outcome.name,
                    "difficultyChanged": changed,
                    "total": result.total,
                    "missing": list(result.missing),
                })
    return cases


def _golden_performance() -> list[dict[str, object]]:
    """Performance level of several accuracies."""
    config = simulation_example_performance_config()
    return [
        {"accuracy": a, "level": performance_level(a, config).name}
        for a in (None, 0.0, 0.2, 0.59, 0.6, 0.75, 0.8999, 0.9, 1.0)
    ]


def _golden_model_b(config) -> list[dict[str, object]]:
    """Model B index of a sample of (difficulty, performance) pairs."""
    space = ModelBStateSpace(config)
    out = []
    for index in range(0, space.size, 7):
        state, level = space.state_at(index)
        out.append({"levels": {d.value: state.level(d) for d in DIMENSIONS}, "performance": level.name, "index": index})
    return out


def _golden_learning() -> dict[str, object]:
    """A deterministic Dyna-Q trace: real learning steps (no planning, so no random draw),
    then explicit planning updates of chosen pairs. The JavaScript agent must reproduce
    every Q value. Masks are lists of booleans; next_mask None marks a terminal step."""
    n_states, n_actions = 6, 7
    config = QLearningConfig(
        learning_rate=spec_example_config().learning_rate,
        discount=spec_example_config().discount,
        epsilon=EpsilonSchedule(initial=0.0),
        initial_q=spec_example_config().initial_q,
    )
    agent = DynaQAgent(
        n_states, n_actions, config, DynaQConfig(planning_steps=0),
        np.random.default_rng(1), np.random.default_rng(2),
    )
    all_mask = [True] * n_actions
    part_mask = [True, True, False, True, False, True, False]
    steps = [
        (0, 1, 2.5, 1, all_mask, False, False), (1, 3, 1.0, 2, part_mask, False, False),
        (2, 5, -4.0, 2, None, True, False), (0, 1, 3.1, 1, all_mask, False, False),
        (1, 0, 0.5, 4, all_mask, False, True), (4, 2, 4.2, 5, None, True, False),
        (0, 4, 1.7, 3, part_mask, False, False), (3, 3, 2.2, 0, all_mask, False, False),
    ]
    trace = []
    for s, a, r, s2, mask, terminal, truncated in steps:
        np_mask = None if mask is None else np.array(mask, dtype=bool)
        agent.learn(s, a, r, s2, np_mask, terminal=terminal, truncated=truncated)
        trace.append({"kind": "learn", "s": s, "a": a, "r": r, "s2": s2, "mask": mask,
                      "terminal": terminal, "truncated": truncated, "q": agent.q_table.tolist()})
    for s, a in [(0, 1), (1, 3), (2, 5), (0, 4), (3, 3), (1, 0)]:
        agent.plan_pair(s, a)
        trace.append({"kind": "plan", "s": s, "a": a, "q": agent.q_table.tolist()})
    greedy = [agent.greedy_action(s, np.array(part_mask, dtype=bool)) for s in range(n_states)]
    return {"nStates": n_states, "nActions": n_actions, "trace": trace, "greedyPartMask": greedy, "partMask": part_mask}


def render_golden(golden: dict[str, object]) -> str:
    """The golden JSON text."""
    return json.dumps(golden, indent=1, ensure_ascii=False) + "\n"


def render(model: dict[str, object]) -> str:
    """The generated JavaScript module text."""
    body = json.dumps(model, indent=2, ensure_ascii=False)
    return f"{HEADER}\nexport const MODEL_A = Object.freeze({body});\n"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Command-line options. `--help` prints the module docstring and exits without side effects."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--check",
        action="store_true",
        help="write nothing; exit 1 if a committed generated file differs from the backend (dry run)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Write the generated module and the golden file (or only compare them with `--check`)."""
    use_utf8_output()
    args = parse_args(argv)
    outputs = ((OUTPUT, render(build_model())), (GOLDEN, render_golden(build_golden())))
    if args.check:
        stale = [path for path, text in outputs if not path.is_file() or path.read_text(encoding="utf-8") != text]
        for path in stale:
            print(f"stale: {path.relative_to(ROOT)}")
        if not stale:
            print(f"up to date: {OUTPUT.relative_to(ROOT)} and {GOLDEN.relative_to(ROOT)}")
        return 1 if stale else 0
    for path, text in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.relative_to(ROOT)} and {GOLDEN.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
