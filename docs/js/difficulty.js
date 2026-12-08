// =====================================================================
// difficulty.js — Model A ב-JavaScript (גרסה נאמנה ל-backend/core של עמית)
// ---------------------------------------------------------------------
// מצב (State) = שלוש רמות, כל אחת אינדקס שמתחיל מ-0, בדיוק כמו ב-Python:
//   target_angle_level  → זווית יעד         (MODEL_A.targetAnglesDeg)
//   target_zone_level   → סובלנות זוויתית   (MODEL_A.targetZoneTolerancesDeg)
//                          ⚠ רמה גבוהה = אזור גדול = קל יותר (D-024)
//   repetitions_level   → מספר חזרות        (MODEL_A.repetitionCounts)
//
// כל הערכים מגיעים מהקובץ שנוצר מה-Python (model/model_a.js).
// אסור לכתוב כאן מספרים של קושי — כדי שיהיה מודל אחד בכל הפרויקט.
//
// מקבילות ב-Python:
//   backend/core/difficulty.py   (DifficultyState, DIMENSIONS)
//   backend/core/actions.py      (Action, action_effect, difficulty_direction)
//   backend/core/transitions.py  (is_valid_action, valid_actions, apply_action)
//   backend/rl/spaces.py         (StateSpace.index_of)
// =====================================================================

import { MODEL_A } from "./model/model_a.js";

export const ANGLE = "target_angle_level";
export const ZONE = "target_zone_level";
export const REPS = "repetitions_level";
export const DIMENSIONS = MODEL_A.dimensions;

/** כמה רמות יש בכל מימד. */
export const LEVEL_COUNTS = {
  [ANGLE]: MODEL_A.targetAnglesDeg.length,
  [ZONE]: MODEL_A.targetZoneTolerancesDeg.length,
  [REPS]: MODEL_A.repetitionCounts.length,
};

/** מצב ההתחלה של כל סשן ראשון (ב-Python: INITIAL_LEVELS). */
export const INITIAL_STATE = Object.freeze({ ...MODEL_A.initialLevels });
export const SETS_PER_SESSION = MODEL_A.setsPerSession;

// ---------- ערכים פיזיקליים של מצב ----------
export const angleDeg = (s) => MODEL_A.targetAnglesDeg[s[ANGLE]];
export const toleranceDeg = (s) => MODEL_A.targetZoneTolerancesDeg[s[ZONE]];
export const repsOf = (s) => MODEL_A.repetitionCounts[s[REPS]];

/**
 * רדיוס אזור המטרה על המסך, ביחידות של אורך זרוע (פרשנות D1 של עמית,
 * docs/EXERCISE_GEOMETRY.md §5.4): עיגול ברדיוס r_z סביב המטרה שקול
 * לסובלנות זוויתית tau לפי יחס המיתר  r_z = 2·sin(tau/2).
 */
export const zoneRadiusFraction = (s) => 2 * Math.sin((toleranceDeg(s) * Math.PI) / 360);

/** "רמה" למשתמש = רמת הזווית (1..5). */
export const levelOf = (s) => s[ANGLE] + 1;
export const LEVEL_MAX = LEVEL_COUNTS[ANGLE];

/** השעה על השעון לפי זווית (D1: h = (180 − θ) / 30 בצד של היד, במראה). */
export function hourForAngle(angle, side) {
  const h = (180 - angle) / 30;
  return side === "right" ? h : (12 - h) % 12 || 12;
}
export const targetHour = (s, side) => hourForAngle(angleDeg(s), side);

// ---------- תקינות מצב ----------
export function isValidState(s) {
  return !!s && DIMENSIONS.every((d) => Number.isInteger(s[d]) && s[d] >= 0 && s[d] < LEVEL_COUNTS[d]);
}
/** מצב שמור (למשל מ-Firebase). אם הוא חסר או בפורמט ישן → מצב ההתחלה. */
export const normalizeState = (s) => (isValidState(s) ? { [ANGLE]: s[ANGLE], [ZONE]: s[ZONE], [REPS]: s[REPS] } : { ...INITIAL_STATE });

/** אינדקס המצב, זהה ל-StateSpace.index_of ב-Python (זווית הכי איטית, חזרות הכי מהירות). */
export function stateIndex(s) {
  return (s[ANGLE] * LEVEL_COUNTS[ZONE] + s[ZONE]) * LEVEL_COUNTS[REPS] + s[REPS];
}
export const N_STATES = LEVEL_COUNTS[ANGLE] * LEVEL_COUNTS[ZONE] * LEVEL_COUNTS[REPS];

// ---------- פעולות ----------
export const ACTIONS = MODEL_A.actions; // לפי אינדקס 0..6, KEEP ראשון
export const N_ACTIONS = ACTIONS.length;
export const actionByName = (name) => ACTIONS.find((a) => a.name === name);
export const KEEP = actionByName("KEEP");

/** פעולה תקינה = לא יוצאת מטווח הרמות. KEEP תמיד תקינה. */
export function isValidAction(s, action) {
  if (!action.dimension) return true;
  const level = s[action.dimension] + action.delta;
  return level >= 0 && level < LEVEL_COUNTS[action.dimension];
}
export const validActions = (s) => ACTIONS.filter((a) => isValidAction(s, a));

/** המצב הבא אחרי פעולה. פעולה לא תקינה זורקת שגיאה, כמו ב-Python. */
export function applyAction(s, action) {
  if (!isValidAction(s, action)) throw new Error(`invalid action ${action.name} in state ${JSON.stringify(s)}`);
  if (!action.dimension) return { ...s };
  return { ...s, [action.dimension]: s[action.dimension] + action.delta };
}
