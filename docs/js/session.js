// =====================================================================
// session.js — session bookkeeping without the DOM (pure logic, tested in node)
// ---------------------------------------------------------------------
// main.js calls these functions; they hold the parts of the session flow that must never go wrong:
//   • closeSet        — a set is over: store its result, let the agent learn and decide the next set
//   • endSessionEarly — the patient ends the session (End / Finish). A set whose last repetition is
//                       done but which was not closed yet (the app waits for the arm to be lowered)
//                       is closed as a completed set first; the quit is recorded only if sets remain.
//                       A learning error never prevents saving the session (AUD-001 F-01).
//   • RestCountdown   — the rest between sets does not count down while the app is hidden, so the
//                       next set never starts while the patient is away (AUD-001 F-02, D-060.3).
//   • loadSavedAgent / agentToSave — an agent that could not be read is never overwritten by one
//                       built from the pre-trained table (AUD-001 S-01).
// =====================================================================

import { observationOf } from "./learner.js";
import { decide } from "./adapt.js";
import { setQuality } from "./quality.js";

/** The stored result of a set (the same fields main.js has always saved). */
export function setResultOf(stats, difficulty) {
  return {
    difficulty: { ...difficulty },
    reps: stats.done,
    hits: stats.hits,
    successRate: stats.done ? stats.hits / stats.done : 0, // = target accuracy in the backend's reward
    avgTimeMs: stats.times.length ? stats.times.reduce((a, b) => a + b, 0) / stats.times.length : null,
    maxAngle: stats.maxAngle,
    totalTimeMs: stats.totalMs,
    quality: setQuality(stats.qualities), // movement quality of the set (0–1, null = not measured)
  };
}

/** A set whose repetitions are all done but which has not been closed yet (closing waits for the arm to be lowered). */
export const isFullUnclosedSet = (stats) => !!stats && !stats.ended && stats.done >= stats.target;

/** Number of sets that are (or will be, on ending now) saved: the closed sets plus a full set not closed yet. */
export const savedSetCount = (session, stats) => (session ? session.sets.length : 0) + (isFullUnclosedSet(stats) ? 1 : 0);

/**
 * Closes the current set: stores its result, lets the agent learn from it and decide the next set
 * (rule baseline if there is no agent). Returns { result, before, decision }; decision is null after
 * the last set. The result is stored before learning, so a learning error cannot lose the set.
 */
export function closeSet(session, stats, setsPerSession) {
  const before = session.difficulty;
  const result = setResultOf(stats, before);
  session.sets.push(result);
  stats.ended = true; // the set is closed — it won't count as a "partial set" on exit
  let decision = null;
  if (session.learner) {
    // Dyna-Q: learns from this set (reward of the previous decision) and decides the next set. After the last set → null.
    decision = session.learner.afterSet(observationOf({ difficulty: before, done: stats.done, hits: stats.hits, totalTimeMs: stats.totalMs, quality: result.quality }));
  } else if (session.sets.length < setsPerSession) {
    decision = decide(before, { accuracy: result.successRate }); // fallback: the rule baseline
  }
  if (decision) {
    session.decisions.push(decision);
    session.difficulty = decision.next;
  }
  return { result, before, decision: decision || null };
}

/**
 * The patient ends the session before it finished on its own (End → End session, or Finish on the rest screen).
 *   1. A full set that was not closed yet is closed exactly like a normal end of set (AUD-001 F-01).
 *   2. If sets remain, the agent learns that the last decision led to quitting (PATIENT_QUIT): the
 *      observation is the unfinished set (or 0 repetitions of the next set if none started).
 *   3. If that was the last set, the session simply completed: no quit.
 * Learning errors are caught and returned, so the caller always saves the session.
 * Returns { finishedAll, closedFullSet, learningError }.
 */
export function endSessionEarly(session, stats, setsPerSession) {
  let learningError = null;
  let closedFullSet = false;
  try {
    if (isFullUnclosedSet(stats)) {
      closedFullSet = true;
      closeSet(session, stats, setsPerSession);
    }
    if (session.sets.length < setsPerSession && session.learner) {
      const p = stats && !stats.ended ? stats : { done: 0, hits: 0, totalMs: 0, qualities: [] };
      session.learner.quit(observationOf({
        difficulty: session.difficulty, done: p.done, hits: p.hits, totalTimeMs: p.totalMs,
        quality: setQuality(p.qualities), quit: true,
      }));
    }
  } catch (err) {
    learningError = err;
  }
  return { finishedAll: session.sets.length >= setsPerSession, closedFullSet, learningError };
}

/**
 * The rest countdown between sets, one tick per second. While the page is hidden (another app, a
 * call, the screen off) the countdown does not move, so the next set can only start while the
 * patient is looking at the app.
 */
export class RestCountdown {
  constructor(seconds) {
    this.total = seconds;
    this.left = seconds;
  }

  /** One second passed. Returns true when the rest is over (never while hidden). */
  tick(hidden) {
    if (hidden) return false;
    if (this.left > 0) this.left -= 1;
    return this.left <= 0;
  }
}

/**
 * Reads the patient's saved agent. "No agent yet" (null) and "could not be read" (an error: offline
 * without a cached copy, permissions, network) are different: after a failed read the stored agent must
 * not be overwritten at the end of the session.
 */
export async function loadSavedAgent(load) {
  try {
    return { saved: await load(), loadFailed: false, error: null };
  } catch (err) {
    return { saved: null, loadFailed: true, error: err };
  }
}

/** The agent to save at the end of a session, or null (no agent, or its stored copy could not be read). */
export const agentToSave = (session) =>
  session && session.learner && !session.agentLoadFailed ? session.learner.agent.toJSON() : null;
