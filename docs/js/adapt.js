// =====================================================================
// adapt.js — ההחלטה על רמת הקושי של הסט הבא
// ---------------------------------------------------------------------
// ⚠ זמני: זו גרסת JavaScript של בסיס ההשוואה מבוסס-הכללים של עמית
//   (backend/training/baselines.py, RuleBasedPolicy, D-041 Proposed).
//   בשלב הבא היא תוחלף ב-Dyna-Q (backend/rl/dyna_q.py), עם אותו ממשק:
//   decide(state, setResult) → { proposed, executed, overridden, next, reason }
//
// הכלל (ערכי [SIM], לא קליניים), לפי הדיוק בסט האחרון A:
//   A ≥ accuracyUp   → קשה יותר: הפעולה הראשונה התקינה ב-harderOrder
//   A < accuracyDown → קל יותר:  הפעולה הראשונה התקינה ב-easierOrder
//   אחרת             → KEEP
// אחרי ההצעה, "שער הבטיחות" מקבל את המילה האחרונה. כרגע הוא בודק רק את
// גבולות הרמות, כמו SafetyGate של עמית בלי אילוצים נוספים.
// =====================================================================

import { MODEL_A } from "./model/model_a.js";
import { KEEP, actionByName, isValidAction, applyAction } from "./difficulty.js";

const RULE = MODEL_A.ruleBaseline;

/** הצעת הכלל (בלי בטיחות). */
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

/** שער הבטיחות: פעולה לא מותרת מוחלפת ב-KEEP (FALLBACK_ACTION ב-Python). */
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
 * @param state  המצב של הסט שהסתיים
 * @param result { accuracy (0–1) }
 */
export function decide(state, result) {
  const decision = safetyGate(state, proposeRule(state, result.accuracy));
  return { ...decision, next: applyAction(state, decision.executed), reason: reasonFor(decision.executed, result.accuracy), policy: "rule-baseline" };
}
