// =====================================================================
// demo.js — demo mode: a simulated patient trains, and the real agent adapts (no camera)
// ---------------------------------------------------------------------
// For presentations. A simple, clearly-labelled DEMO patient performs sets; the app's real
// Dyna-Q agent (learner.js, the pre-trained prior + the safety gate) decides after every set and
// keeps learning from session to session, exactly as in a real session. Nothing is saved.
//
// The demo patient is NOT the backend's simulator and NOT a clinical model. For each repetition:
//   demand  = mean of the three difficulty parts (the same difficulty index D as experiments/analysis.py)
//   ability = profile ability − fatigue · repetitions already done in this session
//   P(hit)  = 1 / (1 + exp(−slope · (ability − demand)))
// All values are illustrative [DEMO].
// =====================================================================

import { MODEL_A } from "./model/model_a.js";
import { ANGLE, ZONE, REPS, repsOf, angleDeg, toleranceDeg, INITIAL_STATE, SETS_PER_SESSION } from "./difficulty.js";
import { makeAgent, SessionLearner, observationOf } from "./learner.js";

export const DEMO_PROFILES = Object.freeze({
  limited: { label: "Limited", ability: 0.3, fatigue: 0.002 },
  average: { label: "Average", ability: 0.55, fatigue: 0.003 },
  advanced: { label: "Advanced", ability: 0.85, fatigue: 0.001 },
  tiring: { label: "Tires quickly", ability: 0.65, fatigue: 0.02 },
});
const SLOPE = 9; // [DEMO] how sharply the hit chance falls when the demand exceeds the ability

/** Difficulty index D in [0, 1] (0 easiest), as experiments/analysis.py: a larger zone is easier. */
export function difficultyIndex(d) {
  const [na, nz, nr] = [MODEL_A.targetAnglesDeg.length, MODEL_A.targetZoneTolerancesDeg.length, MODEL_A.repetitionCounts.length];
  return (d[ANGLE] / (na - 1) + (nz - 1 - d[ZONE]) / (nz - 1) + d[REPS] / (nr - 1)) / 3;
}

/** Small seeded random generator (mulberry32), so a demo run can be repeated exactly. */
export function seededRandom(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** One set of the demo patient. Returns hits, repetitions, time (ms). */
export function demoSet(profile, difficulty, repsDoneBefore, random) {
  const reps = repsOf(difficulty);
  const demand = difficultyIndex(difficulty);
  let hits = 0, timeMs = 0;
  for (let i = 0; i < reps; i++) {
    const ability = profile.ability - profile.fatigue * (repsDoneBefore + i);
    const pHit = 1 / (1 + Math.exp(-SLOPE * (ability - demand)));
    const hit = random() < pHit;
    hits += hit ? 1 : 0;
    timeMs += hit ? 2000 + 3000 * (1 - pHit) + 500 * random() : 8000; // a miss takes the full 8 s
  }
  return { reps, hits, timeMs };
}

/**
 * Run a demo: `sessions` sessions of the app's set count, difficulty carried over between sessions.
 * Returns one event per set: { session, set, difficulty, hits, reps, accuracy, decision }.
 */
export function runDemo(prior, profileKey, { sessions = 3, seed = 1 } = {}) {
  const profile = DEMO_PROFILES[profileKey];
  if (!profile) throw new Error(`unknown demo profile ${profileKey}`);
  const random = seededRandom(seed);
  const agent = makeAgent(null, prior, random); // a fresh copy of the pre-trained agent; nothing is saved
  let difficulty = { ...INITIAL_STATE };
  const events = [];
  for (let session = 1; session <= sessions; session++) {
    const learner = new SessionLearner(agent, difficulty, SETS_PER_SESSION, 0); // greedy: show what it learned
    let repsDone = 0;
    for (let set = 1; set <= SETS_PER_SESSION; set++) {
      const played = { ...difficulty };
      const r = demoSet(profile, played, repsDone, random);
      repsDone += r.reps;
      const obs = observationOf({ difficulty: played, done: r.reps, hits: r.hits, totalTimeMs: r.timeMs, quality: null });
      const decision = learner.afterSet(obs);
      if (decision) difficulty = decision.next;
      events.push({
        session, set, difficulty: played, d: difficultyIndex(played), hits: r.hits, reps: r.reps,
        accuracy: r.hits / r.reps, decision,
        label: `up to ${angleDeg(played)}° · ±${toleranceDeg(played)}° · ${repsOf(played)} reps`,
      });
    }
  }
  return events;
}
