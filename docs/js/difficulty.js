// =====================================================================
// difficulty.js — Model A in JavaScript (a faithful port of the backend's backend/core)
// ---------------------------------------------------------------------
// State = three levels, each a 0-based index, exactly as in Python:
//   target_angle_level  → target angle          (MODEL_A.targetAnglesDeg)
//   target_zone_level   → angular tolerance     (MODEL_A.targetZoneTolerancesDeg)
//                          ⚠ higher level = larger zone = easier (D-024)
//   repetitions_level   → number of repetitions (MODEL_A.repetitionCounts)
//
// All values come from the file generated from Python (model/model_a.js).
// Never hard-code difficulty numbers here — the project has a single model.
//
// Python counterparts:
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

/** Number of levels in each dimension. */
export const LEVEL_COUNTS = {
  [ANGLE]: MODEL_A.targetAnglesDeg.length,
  [ZONE]: MODEL_A.targetZoneTolerancesDeg.length,
  [REPS]: MODEL_A.repetitionCounts.length,
};

/** Starting state of every first session (INITIAL_LEVELS in Python). */
export const INITIAL_STATE = Object.freeze({ ...MODEL_A.initialLevels });
export const SETS_PER_SESSION = MODEL_A.setsPerSession;

// ---------- Physical values of a state ----------
export const angleDeg = (s) => MODEL_A.targetAnglesDeg[s[ANGLE]];
export const toleranceDeg = (s) => MODEL_A.targetZoneTolerancesDeg[s[ZONE]];
export const repsOf = (s) => MODEL_A.repetitionCounts[s[REPS]];

/**
 * Target zone radius on screen, in arm lengths (interpretation D1,
 * docs/EXERCISE_GEOMETRY.md §5.4): a disc of radius r_z around the target is equivalent
 * to the angular tolerance tau through the chord relation  r_z = 2·sin(tau/2).
 */
export const zoneRadiusFraction = (s) => 2 * Math.sin((toleranceDeg(s) * Math.PI) / 360);

/**
 * Target angle of every repetition of a set (D-062, like repetition_target_angles in Python).
 * With mixed targets the level's angle is the hardest target: odd repetitions go to it, even ones
 * cycle through the lower angles from the highest down (120°: 120, 90, 120, 60, 120).
 */
export function repetitionAngles(state) {
  const angles = MODEL_A.targetAnglesDeg, top = angles[state[ANGLE]], n = repsOf(state);
  if (!MODEL_A.mixedTargets) return Array(n).fill(top);
  const lower = angles.slice(0, state[ANGLE]).reverse();
  let j = 0;
  return Array.from({ length: n }, (_, k) => (k % 2 === 0 || !lower.length ? top : lower[j++ % lower.length]));
}

/** User-facing "level" = the angle level (1..5). */
export const levelOf = (s) => s[ANGLE] + 1;
export const LEVEL_MAX = LEVEL_COUNTS[ANGLE];

/** Clock hour for an angle (D1: h = (180 − θ) / 30 on the arm's side, mirrored). */
export function hourForAngle(angle, side) {
  const h = (180 - angle) / 30;
  return side === "right" ? h : (12 - h) % 12 || 12;
}
export const targetHour = (s, side) => hourForAngle(angleDeg(s), side);

// ---------- State validity ----------
export function isValidState(s) {
  return !!s && DIMENSIONS.every((d) => Number.isInteger(s[d]) && s[d] >= 0 && s[d] < LEVEL_COUNTS[d]);
}
/** A saved state (e.g. from Firebase). Missing or in the old format → the starting state. */
export const normalizeState = (s) => (isValidState(s) ? { [ANGLE]: s[ANGLE], [ZONE]: s[ZONE], [REPS]: s[REPS] } : { ...INITIAL_STATE });

/** State index, identical to StateSpace.index_of in Python (angle slowest, repetitions fastest). */
export function stateIndex(s) {
  return (s[ANGLE] * LEVEL_COUNTS[ZONE] + s[ZONE]) * LEVEL_COUNTS[REPS] + s[REPS];
}
export const N_STATES = LEVEL_COUNTS[ANGLE] * LEVEL_COUNTS[ZONE] * LEVEL_COUNTS[REPS];

// ---------- Actions ----------
export const ACTIONS = MODEL_A.actions; // by index 0..6, KEEP first
export const N_ACTIONS = ACTIONS.length;
export const actionByName = (name) => ACTIONS.find((a) => a.name === name);
export const KEEP = actionByName("KEEP");

/** A valid action does not leave the level range. KEEP is always valid. */
export function isValidAction(s, action) {
  if (!action.dimension) return true;
  const level = s[action.dimension] + action.delta;
  return level >= 0 && level < LEVEL_COUNTS[action.dimension];
}
export const validActions = (s) => ACTIONS.filter((a) => isValidAction(s, a));

/** The next state after an action. An invalid action throws, as in Python. */
export function applyAction(s, action) {
  if (!isValidAction(s, action)) throw new Error(`invalid action ${action.name} in state ${JSON.stringify(s)}`);
  if (!action.dimension) return { ...s };
  return { ...s, [action.dimension]: s[action.dimension] + action.delta };
}
