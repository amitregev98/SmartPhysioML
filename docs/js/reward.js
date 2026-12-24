// =====================================================================
// reward.js — reward of one set (JavaScript port of backend/reward/set_reward.py)
// ---------------------------------------------------------------------
// Following the specification (EQ9): Reward = Accuracy + Movement Quality + Time + Completion − Quit Penalty
// with the backend's settings (D-034), plus the "challenge" (optimal challenge) term chosen for the app (D-047):
//
//   s_acc  = A (0 if missing)       s_q = Q (0 if missing)
//   s_time = 0 if m = 0, otherwise with tau = T / m:
//            1 if tau ≤ tau_ok;  0 if tau ≥ tau_max;  linear in between
//   s_comp = m / R
//   total  = w_a·s_acc + w_q·s_q + w_t·s_time + w_c·s_comp
//            + b (if the session was completed) + challenge(A) − P (if the patient quit)
//            − c (if the decision changed the difficulty; D-050)
//
// The app's reward is the "spec" variant (D-050): accuracy is rewarded as optimal challenge —
// w_a = 0, and challenge(A) is 1 inside the band, falls to a negative floor when too hard and to
// 0 when too easy — plus a small cost c for every difficulty change (spec 4.4.4).
//
// R = required repetitions, m = performed repetitions, A = hit rate, Q = movement quality, T = set time.
// All weights come from Python (model/model_a.js). [SIM] values, not clinical.
// Tests: tests/logic.test.mjs compares against Python on every golden case.
// =====================================================================

import { MODEL_A } from "./model/model_a.js";

export const REWARD_CONFIG = MODEL_A.reward;
export const OUTCOME = Object.freeze({
  CONTINUE: "CONTINUE",
  SESSION_COMPLETED: "SESSION_COMPLETED",
  PATIENT_QUIT: "PATIENT_QUIT",
  SAFETY_STOP: "SAFETY_STOP",
});

const isNum = (v) => typeof v === "number" && Number.isFinite(v);

/** Time score in [0,1]: 1 up to tau_ok, 0 from tau_max, linear in between. */
export function timeScore(secondsPerRep, cfg = REWARD_CONFIG.timeScore) {
  if (!isNum(secondsPerRep) || secondsPerRep < 0) throw new Error(`seconds per repetition must be >= 0, got ${secondsPerRep}`);
  const ok = cfg.fullScoreSecondsPerRep, max = cfg.zeroScoreSecondsPerRep;
  if (secondsPerRep <= ok) return 1;
  if (secondsPerRep >= max) return 0;
  return Math.min(1, Math.max(0, (max - secondsPerRep) / (max - ok)));
}

/**
 * "Optimal challenge" score in [floor, 1]: 1 inside the band. Below it (too hard) it falls over
 * `ramp` down to `floor` (may be negative); above it (too easy) it falls over `rampHigh` down to 0.
 */
export function challengeScore(accuracy, cfg) {
  if (!isNum(accuracy) || accuracy < 0 || accuracy > 1) throw new Error(`accuracy must be in [0, 1], got ${accuracy}`);
  const floor = cfg.floor ?? 0, rampHigh = cfg.rampHigh ?? cfg.ramp;
  if (accuracy < cfg.bandLow) return Math.max(floor, 1 - (cfg.bandLow - accuracy) / cfg.ramp);
  if (accuracy > cfg.bandHigh) return Math.max(0, 1 - (accuracy - cfg.bandHigh) / rampHigh);
  return 1;
}

/**
 * Compensated (Neumaier) summation, to match Python's math.fsum on the reward's terms. It is NOT
 * correctly rounded in general (e.g. [1, 2^-53, 2^-106] gives 1, math.fsum gives 1 + 2^-52), but on
 * the reward's realistic inputs (a few terms between -6 and 6) no difference was found
 * (tests/test_mdp_python_js_consistency.py, ALG-001 F-11). The golden cases check the actual values.
 */
function fsum(values) {
  let sum = 0, c = 0;
  for (const v of values) {
    const t = sum + v;
    c += Math.abs(sum) >= Math.abs(v) ? (sum - t) + v : (v - t) + sum;
    sum = t;
  }
  return sum + c;
}

/**
 * Reward of one decision step, from the observation of the set that follows it.
 * @param obs { requiredRepetitions, completedRepetitions, completed, earlyTermination,
 *              targetAccuracy (0–1 or null), movementQuality (0–1 or null), completionTimeS }
 * @param outcome one of OUTCOME
 * @param opts.difficultyChanged true when the decision did not KEEP (for the change cost, D-050)
 */
export function rewardForStep(obs, outcome, cfg = REWARD_CONFIG, { difficultyChanged = false } = {}) {
  const R = obs.requiredRepetitions, m = obs.completedRepetitions;
  const A = obs.targetAccuracy, Q = obs.movementQuality, T = obs.completionTimeS;
  if (!Number.isInteger(R) || R < 1) throw new Error(`requiredRepetitions must be >= 1, got ${R}`);
  if (!Number.isInteger(m) || m < 0 || m > R) throw new Error(`completedRepetitions must be in [0, ${R}], got ${m}`);
  if (obs.completed !== (m === R)) throw new Error("completed must be true exactly when every repetition was performed");
  if (obs.completed && obs.earlyTermination) throw new Error("a completed set cannot have earlyTermination");
  if (m === 0 && (A !== null || Q !== null)) throw new Error("accuracy and quality must be null when no repetition was performed");
  for (const [name, v] of [["targetAccuracy", A], ["movementQuality", Q]])
    if (v !== null && (!isNum(v) || v < 0 || v > 1)) throw new Error(`${name} must be in [0, 1], got ${v}`);
  if (!isNum(T) || T < 0) throw new Error(`completionTimeS must be >= 0, got ${T}`);
  if ((outcome === OUTCOME.CONTINUE || outcome === OUTCOME.SESSION_COMPLETED) && (!obs.completed || obs.earlyTermination))
    throw new Error(`${outcome} needs a completed set without early termination`);
  if (outcome === OUTCOME.PATIENT_QUIT && !obs.earlyTermination) throw new Error("PATIENT_QUIT needs earlyTermination");

  const accuracy = cfg.accuracyWeight * (A === null ? 0 : A);
  const quality = cfg.movementQualityWeight * (Q === null ? 0 : Q);
  const time = cfg.timeWeight * (m > 0 ? timeScore(T / m, cfg.timeScore) : 0);
  const completion = cfg.completionWeight * (m / R);
  const bonus = outcome === OUTCOME.SESSION_COMPLETED ? cfg.sessionCompletionBonus : 0;
  const challenge = cfg.challenge && A !== null ? cfg.challenge.weight * challengeScore(A, cfg.challenge) : 0;
  const penalty = outcome === OUTCOME.PATIENT_QUIT ? cfg.quitPenalty : 0; // never on SAFETY_STOP
  const change = difficultyChanged ? (cfg.changeCost ?? 0) : 0;
  const missing = [["accuracy", A === null], ["movement_quality", Q === null], ["time", m === 0]]
    .filter(([, miss]) => miss).map(([n]) => n);
  return {
    accuracy, movementQuality: quality, time, completion, sessionCompletionBonus: bonus, challenge,
    quitPenalty: penalty, changeCost: change,
    total: change ? fsum([fsum([accuracy, quality, time, completion, bonus, challenge, -penalty]), -change])
      : fsum([accuracy, quality, time, completion, bonus, challenge, -penalty]),
    outcome, missing,
  };
}
