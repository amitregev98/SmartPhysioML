// =====================================================================
// learner.js — Dyna-Q with Model B inside a real session
// (JavaScript port of backend/training/model_b_runner.py, run_episode_model_b)
// ---------------------------------------------------------------------
// Each arm of each patient has its own Dyna-Q agent (a personal Q-table). It starts from the table
// pre-trained in simulation (model/dyna_q_prior.json) and keeps learning from the patient.
//
// State (Model B) = difficulty level (Model A) + performance level of the last set:
//   p = LOW / MEDIUM / HIGH by hit rate (thresholds from Python: 0.6, 0.9)
//   index_B = index_A · 3 + p          (180 states)
//
// Timing (D-023, as in Python):
//   Set 1 is played at the starting level, with no decision.
//   After set t (t = 1..N−1): the agent proposes an action → safety gate → level of set t+1.
//   The result of set t+1 gives both this decision's reward and the next p → learning.
//   After the last set: learning (SESSION_COMPLETED), no decision. The next session starts at the level
//   this one ended at, so learning bootstraps from the state after the last set (D-052) instead of
//   treating the session end as terminal.
//   Quitting midway: learning with PATIENT_QUIT (terminal, quit penalty).
// =====================================================================

import { MODEL_A } from "./model/model_a.js";
import { ACTIONS, N_ACTIONS, KEEP, stateIndex, isValidAction, applyAction, repsOf } from "./difficulty.js";
import { DynaQAgent } from "./rl.js";
import { rewardForStep, OUTCOME } from "./reward.js";

const PERF = MODEL_A.performance;
const LEARN = MODEL_A.learning;
export const PERFORMANCE_LEVELS = PERF.levels; // ["LOW", "MEDIUM", "HIGH"]
export const N_STATES_B = PERF.nStatesModelB;

/** Performance level from the hit rate (null = no repetition performed → LOW). */
export function performanceLevel(accuracy) {
  if (accuracy === null || accuracy === undefined) return 0;
  if (accuracy >= PERF.highFrom) return 2;
  if (accuracy >= PERF.mediumFrom) return 1;
  return 0;
}

export const stateIndexB = (difficulty, level) => stateIndex(difficulty) * PERFORMANCE_LEVELS.length + level;

/**
 * The app's safety gate (like SafetyGate in Python with NoHarderAfterLowAccuracyConstraint, D-048,
 * and NoEasierAfterHighAccuracyConstraint, D-055):
 *   permitted = valid within the level range,
 *               minus every harder action if the last set's accuracy was below the low threshold,
 *               minus every easier action if it was at or above the high threshold.
 * KEEP is always permitted. The gate is independent of the agent and always has the final say.
 */
export const LOW_ACCURACY_GUARD = MODEL_A.safety.noHarderBelowAccuracy;
export const HIGH_ACCURACY_GUARD = MODEL_A.safety.noEasierFromAccuracy;
const known = (accuracy) => accuracy !== null && accuracy !== undefined;
export const guardActive = (accuracy) => known(accuracy) && accuracy < LOW_ACCURACY_GUARD;
export const highGuardActive = (accuracy) => known(accuracy) && accuracy >= HIGH_ACCURACY_GUARD;
export const permittedMask = (difficulty, accuracy = null) =>
  ACTIONS.map((a) =>
    isValidAction(difficulty, a)
    && !(guardActive(accuracy) && a.difficultyDirection > 0)
    && !(highGuardActive(accuracy) && a.difficultyDirection < 0));

/**
 * The agent's choice set (D-099, like backend/rl/progression.py): the safety gate's permitted actions,
 * narrowed to the harder ones after `MIN_HIGH_STREAK` consecutive very good sets — when at least one
 * harder action is permitted. A decision-layer rule, not safety: the gate still allows KEEP.
 */
export const MIN_HIGH_STREAK = LEARN.progressionMinHighStreak; // null = rule off
export function choiceMask(difficulty, accuracy, highStreak) {
  const permitted = permittedMask(difficulty, accuracy);
  if (MIN_HIGH_STREAK === null || MIN_HIGH_STREAK === undefined || highStreak < MIN_HIGH_STREAK) return permitted;
  const harder = permitted.map((m, i) => m && ACTIONS[i].difficultyDirection > 0);
  return harder.some(Boolean) ? harder : permitted;
}

export const AGENT_SETTINGS = Object.freeze({
  nStates: N_STATES_B,
  nActions: N_ACTIONS,
  learningRate: LEARN.learningRate,
  discount: LEARN.discount,
  planningSteps: LEARN.planningSteps,
  initialQ: LEARN.initialQ,
});

/** Loads the pre-trained Q-table (a JSON file generated from Python). */
export async function loadPrior(url = new URL("./model/dyna_q_prior.json", import.meta.url)) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`could not load the pre-trained agent (${res.status})`);
  return res.json();
}

const isIndex = (x, n) => Number.isInteger(x) && x >= 0 && x < n;

/**
 * Why a stored agent (with a Q table of the right length) cannot be used, or null if it can
 * (ALG-003 C-9, D-087 Proposed). Rejected: a Q value that is not a finite number after the numeric
 * conversion the agent applies (NaN, ±Infinity, non-numeric text), and a model row with an index out of
 * range, a reward that is not a finite number (including null or a numeric string, which would not
 * always throw but are not valid stored rewards), flags other than 0/1/2, or a continuing outcome
 * without a non-empty mask. All the other rejected values would make a session throw.
 * Everything else is loaded exactly as before (null → 0, extra trailing values ignored, duplicate rows kept).
 */
export function storedAgentProblem(saved, nStates = N_STATES_B, nActions = N_ACTIONS) {
  for (let i = 0; i < saved.q.length; i++) if (!Number.isFinite(Number(saved.q[i]))) return `Q value ${i} is not a finite number`;
  const flat = saved.model ?? [];
  if (!Array.isArray(flat)) return "the model is not an array";
  const all = (1 << nActions) - 1;
  for (let i = 0; i + 6 <= flat.length; i += 6) {
    const [s, a, r, s2, bits, flags] = flat.slice(i, i + 6);
    const row = `model row ${i / 6}`;
    if (!isIndex(s, nStates) || !isIndex(a, nActions) || !isIndex(s2, nStates)) return `${row}: state or action out of range`;
    if (typeof r !== "number" || !Number.isFinite(r)) return `${row}: the reward is not a finite number`;
    if (flags !== 0 && flags !== 1 && flags !== 2) return `${row}: invalid flags`;
    if (!Number.isInteger(bits) || bits < -1) return `${row}: invalid mask`;
    if (!(flags & 1) && (bits < 1 || (bits & all) === 0)) return `${row}: a continuing outcome needs a non-empty mask`;
  }
  return null;
}

/**
 * Agent for one arm: from Firebase if saved, otherwise a copy of the pre-trained table.
 * A stored agent that would make the session throw (storedAgentProblem) is rejected with an error, so the
 * caller falls back to the rule baseline and the stored document is not overwritten (ALG-003 C-9, D-087 Proposed).
 */
export function makeAgent(saved, prior, random) {
  if (saved && Array.isArray(saved.q) && saved.q.length === N_STATES_B * N_ACTIONS) {
    const problem = storedAgentProblem(saved);
    if (problem) throw new Error(`stored agent is invalid (${problem}); it is kept unchanged`);
    return DynaQAgent.fromJSON(saved, { ...AGENT_SETTINGS, random });
  }
  if (!prior || prior.nStates !== N_STATES_B || prior.nActions !== N_ACTIONS) throw new Error("pre-trained agent does not match Model B");
  return new DynaQAgent({ ...AGENT_SETTINGS, q: prior.q, random });
}

const NAMES = { target_angle_level: "target angle", target_zone_level: "target zone", repetitions_level: "repetitions" };

function reasonText(executed, level, accuracy, explored, guarded, progressed = false) {
  const pct = accuracy === null ? 0 : Math.round(accuracy * 100);
  const perf = PERFORMANCE_LEVELS[level].toLowerCase();
  if (progressed && executed.difficultyDirection > 0)
    return `You reached ${pct}% of targets, and this was your second very good set in a row, so the agent made the ${NAMES[executed.dimension]} a little harder.`;
  if (guarded && executed.difficultyDirection === 0)
    return `You reached ${pct}% of targets. For safety, the exercise never gets harder after a difficult set, so it stays the same.`;
  if (highGuardActive(accuracy) && executed.difficultyDirection === 0)
    return `You reached ${pct}% of targets (${perf}). The agent keeps this level for now; after a set this good the exercise never gets easier.`;
  if (explored) return `You reached ${pct}% of targets. The agent is trying a different setting to learn what suits you best.`;
  if (executed.difficultyDirection > 0) return `You reached ${pct}% of targets (${perf}), so the agent made the ${NAMES[executed.dimension]} a little harder.`;
  if (executed.difficultyDirection < 0) return `You reached ${pct}% of targets (${perf}), so the agent made the ${NAMES[executed.dimension]} a little easier.`;
  return `You reached ${pct}% of targets (${perf}). The agent learned that this level suits you, so it stays the same.`;
}

/**
 * One session of one arm. Usage:
 *   const s = new SessionLearner(agent, startDifficulty, setsPerSession)
 *   after each completed set: s.afterSet(observation)  → decision for the next set (or null after the last)
 *   if the patient quits:     s.quit(partialObservation)
 */
export class SessionLearner {
  constructor(agent, difficulty, setsPerSession, epsilon = LEARN.onlineEpsilon) {
    this.agent = agent;
    this.difficulty = { ...difficulty };
    this.sets = setsPerSession;
    this.epsilon = epsilon;
    this.completedSets = 0;
    this.pending = null; // the latest decision, waiting for the next set's result to learn from it
    this.highStreak = 0; // consecutive very good sets in this session (D-099)
    this.log = [];       // what the agent decided and learned (saved with the session for later analysis)
  }

  _learnPending(obs, outcome) {
    const p = this.pending;
    const reward = rewardForStep(obs, outcome, undefined, { difficultyChanged: p.action !== KEEP.index });
    const continues = outcome === OUTCOME.SESSION_COMPLETED && LEARN.continueAcrossSessions; // D-052
    const terminal = (outcome === OUTCOME.SESSION_COMPLETED || outcome === OUTCOME.PATIENT_QUIT) && !continues;
    const nextLevel = performanceLevel(obs.targetAccuracy);
    const nextIndex = stateIndexB(p.nextDifficulty, nextLevel);
    const nextMask = terminal ? null : choiceMask(p.nextDifficulty, obs.targetAccuracy, this.highStreak);
    this.agent.learn(p.stateIndex, p.action, reward.total, nextIndex, nextMask, { terminal, truncated: continues });
    Object.assign(this.log[this.log.length - 1], { reward: reward.total, rewardParts: reward, outcome, nextStateIndex: nextIndex });
    this.pending = null;
  }

  /** Called after each completed set. Returns the decision for the next set, or null if it was the last set. */
  afterSet(obs) {
    this.completedSets += 1;
    this.highStreak = highGuardActive(obs.targetAccuracy) ? this.highStreak + 1 : 0; // ≥ the HIGH threshold
    const final = this.completedSets >= this.sets;
    if (this.pending) this._learnPending(obs, final ? OUTCOME.SESSION_COMPLETED : OUTCOME.CONTINUE);
    if (final) return null;

    const level = performanceLevel(obs.targetAccuracy);
    const s = stateIndexB(this.difficulty, level);
    const gateMask = permittedMask(this.difficulty, obs.targetAccuracy);
    const mask = choiceMask(this.difficulty, obs.targetAccuracy, this.highStreak);
    const progressed = mask.some((m, i) => gateMask[i] !== m); // the progression rule narrowed the choice
    const guarded = guardActive(obs.targetAccuracy);
    const { action, explored } = this.agent.selectAction(s, mask, this.epsilon);
    const proposed = ACTIONS[action];
    // Safety gate (final say). The mask already holds only permitted actions, so no override — but check anyway.
    const permitted = gateMask[proposed.index];
    const executed = permitted ? proposed : KEEP;
    const next = applyAction(this.difficulty, executed);
    this.pending = { stateIndex: s, action: executed.index, nextDifficulty: next };
    const decision = {
      policy: "dyna-q (model B)", proposed, executed, overridden: !permitted, explored, guardActive: guarded,
      highGuardActive: highGuardActive(obs.targetAccuracy), progression: progressed,
      performance: PERFORMANCE_LEVELS[level], stateIndex: s, before: { ...this.difficulty }, next,
      qValues: Array.from(this.agent.q[s]), reason: reasonText(executed, level, obs.targetAccuracy, explored, guarded, progressed),
    };
    this.log.push({ set: this.completedSets, stateIndex: s, performance: decision.performance, proposed: proposed.name, executed: executed.name, explored });
    this.difficulty = next;
    return decision;
  }

  /** The patient quit. obs = what was performed in the unfinished set (may be 0 repetitions). */
  quit(obs) {
    if (this.pending) this._learnPending(obs, OUTCOME.PATIENT_QUIT);
  }
}

/** Observation of a set, in the format the reward expects (the backend's ObservedSetPerformance). */
export function observationOf({ difficulty, done, hits, totalTimeMs, quality = null, quit = false }) {
  const required = repsOf(difficulty);
  return {
    requiredRepetitions: required,
    completedRepetitions: done,
    completed: done === required,
    earlyTermination: quit && done < required,
    targetAccuracy: done > 0 ? hits / done : null,
    movementQuality: done > 0 ? quality : null,
    completionTimeS: totalTimeMs / 1000,
  };
}
