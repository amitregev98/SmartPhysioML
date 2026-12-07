// =====================================================================
// adapt.js — מחליט על רמת הקושי של הסט הבא
// ---------------------------------------------------------------------
// ⚠ זו גרסה זמנית מבוססת-כללים. בשלב הבא היא תוחלף ב-Dyna-Q,
//   עם אותו ממשק בדיוק: decide(difficulty, setResult) → החלטה.
//
// הכללים נשמרים לפי עקרונות ה-MDP מהמסמך:
//   • כל פעולה משנה מימד אחד בלבד, בצעד אחד (בטיחות + פרשנות ברורה)
//   • 7 פעולות אפשריות: הגדלה/הקטנה של כל אחד מ-3 המימדים, או "להשאיר"
// =====================================================================

import { LIMITS } from "./difficulty.js";

export const ACTIONS = [
  { id: "keep", dim: null, delta: 0 },
  { id: "angle+", dim: "angleLevel", delta: +1 },
  { id: "angle-", dim: "angleLevel", delta: -1 },
  { id: "zone+", dim: "zoneLevel", delta: +1 },   // אזור קטן יותר = קשה יותר
  { id: "zone-", dim: "zoneLevel", delta: -1 },
  { id: "reps+", dim: "repsLevel", delta: +1 },
  { id: "reps-", dim: "repsLevel", delta: -1 },
];

/** מפעיל פעולה על רמת קושי ומחזיר רמה חדשה (בלי לחרוג מהגבולות). */
export function applyAction(d, action) {
  if (!action.dim) return { ...d };
  const v = Math.min(LIMITS[action.dim], Math.max(1, d[action.dim] + action.delta));
  return { ...d, [action.dim]: v };
}

const can = (d, a) => a.dim && applyAction(d, a)[a.dim] !== d[a.dim];
const byId = (id) => ACTIONS.find((a) => a.id === id);

/**
 * @param d          רמת הקושי של הסט שהסתיים
 * @param result     { successRate (0–1), avgTimeMs }
 * @returns { action, next, reason }
 */
export function decide(d, result) {
  const { successRate, avgTimeMs } = result;
  const fast = avgTimeMs !== null && avgTimeMs < 2500;

  // קל מדי: כמעט הכול הצליח ומהר → מקשים (קודם זווית, אחר כך אזור, אחר כך חזרות)
  if (successRate >= 0.9 && fast) {
    for (const id of ["angle+", "zone+", "reps+"]) {
      const a = byId(id);
      if (can(d, a)) return { action: a, next: applyAction(d, a), reason: "You reached almost every target quickly, so the next set asks for a little more." };
    }
    return { action: byId("keep"), next: { ...d }, reason: "You are at the hardest level. Keep it up." };
  }

  // קשה מדי: פחות מחצי הצלחות → מקלים (קודם אזור גדול יותר, אחר כך זווית, אחר כך חזרות)
  if (successRate < 0.5) {
    for (const id of ["zone-", "angle-", "reps-"]) {
      const a = byId(id);
      if (can(d, a)) return { action: a, next: applyAction(d, a), reason: "Some targets were out of reach, so the next set is a little easier." };
    }
    return { action: byId("keep"), next: { ...d }, reason: "This is the easiest level. Take your time." };
  }

  // באמצע = "אזור האתגר" → משאירים
  return { action: byId("keep"), next: { ...d }, reason: "You are in the challenge zone, so the next set stays the same." };
}
