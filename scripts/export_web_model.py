"""Export the Model A configuration to the web app (single source of truth).

The web app in `docs/` cannot import Python, so this script writes the values the app
needs into a generated JavaScript module, `docs/js/model/model_a.js`. The app must never
hard-code Model A values; it imports them from that file. Re-run this script whenever a
configuration in `backend/` changes:

    python scripts/export_web_model.py

`tests/test_web_model_export.py` fails if the generated file is out of date.

Every value exported here is a [SIM] simulation setting, not a clinical value
(see docs/DECISIONS.md). Nothing in this script changes the backend.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.core.actions import Action, action_effect, difficulty_direction  # noqa: E402
from backend.core.difficulty import DIMENSIONS, simulation_example_config  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from backend.core.transitions import apply_action, valid_actions  # noqa: E402
from backend.rl.spaces import StateSpace, action_mask  # noqa: E402
from backend.safety.constraints import SafetyContext  # noqa: E402
from backend.training.baselines import RuleBasedPolicy, simulation_example_rule_config  # noqa: E402
from experiments.train_agent import DEFAULT_SETS_PER_SESSION, INITIAL_LEVELS  # noqa: E402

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


def build_model() -> dict[str, object]:
    """Collect the Model A values the web app needs, straight from the backend."""
    config = simulation_example_config()
    rule = simulation_example_rule_config()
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
        "ruleBaseline": {
            "accuracyUp": rule.accuracy_up,
            "accuracyDown": rule.accuracy_down,
            "harderOrder": [a.name for a in rule.harder_order],
            "easierOrder": [a.name for a in rule.easier_order],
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
    return {"nStates": space.size, "states": states}


def render_golden(golden: dict[str, object]) -> str:
    """The golden JSON text."""
    return json.dumps(golden, indent=1, ensure_ascii=False) + "\n"


def render(model: dict[str, object]) -> str:
    """The generated JavaScript module text."""
    body = json.dumps(model, indent=2, ensure_ascii=False)
    return f"{HEADER}\nexport const MODEL_A = Object.freeze({body});\n"


def main() -> None:
    """Write the generated module."""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render(build_model()), encoding="utf-8", newline="\n")
    GOLDEN.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN.write_text(render_golden(build_golden()), encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.relative_to(ROOT)} and {GOLDEN.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
