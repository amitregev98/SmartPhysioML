// =====================================================================
// adapt.js — rule-based choice of the next set's difficulty (fallback)
// ---------------------------------------------------------------------
// JavaScript port of the partner's rule-based baseline
//   (backend/training/baselines.py, RuleBasedPolicy, D-041 Proposed).
//   The app uses Dyna-Q (learner.js); this rule is the fallback when the agent cannot load.
//   decide(state, setResult) → { proposed, executed, overridden, next, reason }
//
// The rule ([SIM] values, not clinical), based on the last set's accuracy A:
//   A ≥ accuracyUp   → harder: the first valid action in harderOrder
//   A < accuracyDown → easier: the first valid action in easierOrder
//   otherwise        → KEEP
// After the proposal, the safety gate has the final say. For now it only checks
// the level bounds, like the backend's SafetyGate with no extra constraints.
// =====================================================================

import { MODEL_A } from "./model/model_a.js";
import { KEEP, actionByName, isValidAction, applyAction } from "./difficulty.js";

const RULE = MODEL_A.ruleBaseline;

/** The rule's proposal (no safety). */
export function proposeRule(state, accuracy) {
  let order = null;
  if (accuracy >= RULE.accuracyUp) order = RULE.harderOrder;
  else if (accuracy < RULE.accuracyDown) order = RULE.easierOrder;
  if (!order) return KEEP;
  for (const name of order) {
    const action = actionByName(name);
    if (isValidAction(state, action)) return action;
  }
  return KEEP;
}

/** Safety gate: a non-permitted action is replaced by KEEP (FALLBACK_ACTION in Python). */
export function safetyGate(state, proposed) {
  const permitted = isValidAction(state, proposed);
  return { proposed, executed: permitted ? proposed : KEEP, overridden: !permitted, reasons: permitted ? [] : ["level_range"] };
}

function reasonFor(action, accuracy) {
  const pct = Math.round(accuracy * 100);
  if (action.difficultyDirection > 0) return `You reached ${pct}% of targets, so the next set asks for a little more.`;
  if (action.difficultyDirection < 0) return `You reached ${pct}% of targets, so the next set is a little easier.`;
  return accuracy >= RULE.accuracyUp
    ? "You are at the hardest settings. Keep it up."
    : accuracy < RULE.accuracyDown
      ? "This is already the easiest setting. Take your time."
      : `You reached ${pct}% of targets: right in the challenge zone, so the next set stays the same.`;
}

/**
 * @param state  the state of the set that just ended
 * @param result { accuracy (0–1) }
 */
export function decide(state, result) {
  const decision = safetyGate(state, proposeRule(state, result.accuracy));
  return { ...decision, next: applyAction(state, decision.executed), reason: reasonFor(decision.executed, result.accuracy), policy: "rule-baseline" };
}
