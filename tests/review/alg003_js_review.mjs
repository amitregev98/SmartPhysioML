// =====================================================================
// ALG-003 Cycle 1 reviewer checks of the web app's Dyna-Q (run by tests/review/test_alg003_independent.py).
//   node tests/review/alg003_js_review.mjs parity   < trace.json   → JS Q after the trace with scripted uniforms
//   node tests/review/alg003_js_review.mjs sessions                → C-9 validation never rejects a real agent
// Imports only local modules (rl.js, learner.js, difficulty.js); no Firebase, no network. Writes nothing.
// Values are [SIM]; nothing here is clinical.
// =====================================================================
import { readFileSync } from "node:fs";

const { DynaQAgent } = await import("../../docs/js/rl.js");
const { makeAgent, storedAgentProblem, SessionLearner, AGENT_SETTINGS, observationOf } = await import("../../docs/js/learner.js");
const { agentToSave } = await import("../../docs/js/session.js");
const { INITIAL_STATE, SETS_PER_SESSION, repsOf } = await import("../../docs/js/difficulty.js");

const mode = process.argv[2];

if (mode === "parity") {
  const t = JSON.parse(readFileSync(0, "utf8"));
  let used = 0;
  const random = () => { if (used >= t.draws.length) throw new Error("ran out of draws"); return t.draws[used++]; };
  const agent = new DynaQAgent({ nStates: t.nStates, nActions: t.nActions, learningRate: t.alpha, discount: t.gamma,
    planningSteps: t.n, q: t.q0, random });
  for (const [s, a, r, s2, mask, terminal, truncated] of t.steps) agent.learn(s, a, r, s2, mask, { terminal, truncated });
  process.stdout.write(JSON.stringify({ q: agent.q.map((row) => Array.from(row)), planningUpdates: agent.planningUpdates, drawsUsed: used }));
} else if (mode === "sessions") {
  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  const prior = JSON.parse(readFileSync(new URL("../../docs/js/model/dyna_q_prior.json", import.meta.url), "utf8"));
  const sameAgent = (x, y) =>
    x.q.every((row, s) => row.every((v, a) => Object.is(v, y.q[s][a])))
    && JSON.stringify(x.observedPairs) === JSON.stringify(y.observedPairs)
    && JSON.stringify([...x.model.entries()]) === JSON.stringify([...y.model.entries()])
    && x.realSteps === y.realSteps && x.planningUpdates === y.planningUpdates;
  const report = { documents: 0, rejected: 0, sameAsFromJSON: 0, terminalRows: 0, truncatedRows: 0, continuingRows: 0 };
  for (let patient = 0; patient < 40; patient++) {
    const rnd = mulberry32(1000 + patient);
    const skill = rnd(); // [SIM] per-patient hit probability scale
    let saved = null;
    let difficulty = { ...INITIAL_STATE };
    for (let session = 0; session < 12; session++) {
      const agent = makeAgent(saved, prior, rnd);
      const learner = new SessionLearner(agent, difficulty, SETS_PER_SESSION);
      for (let set = 0; set < SETS_PER_SESSION; set++) {
        const reps = repsOf(learner.difficulty);
        const quit = rnd() < 0.07;
        const done = quit ? Math.floor(rnd() * reps) : reps; // includes 0 repetitions (accuracy null)
        let hits = 0;
        for (let i = 0; i < done; i++) if (rnd() < skill) hits += 1;
        const obs = observationOf({ difficulty: learner.difficulty, done, hits, totalTimeMs: 1000 * (done + 1), quality: 0.8, quit });
        if (quit) { learner.quit(obs); break; }
        learner.afterSet(obs);
      }
      difficulty = learner.difficulty;
      const json = JSON.parse(JSON.stringify(agentToSave({ learner, agentLoadFailed: false }))); // as stored and read back
      report.documents += 1;
      for (let i = 0; i + 6 <= json.model.length; i += 6) {
        const flags = json.model[i + 5];
        if (flags & 1) report.terminalRows += 1; else if (flags & 2) report.truncatedRows += 1; else report.continuingRows += 1;
      }
      if (storedAgentProblem(json) !== null) { report.rejected += 1; report.firstProblem ??= storedAgentProblem(json); }
      const viaMake = makeAgent(json, prior, rnd);
      const direct = DynaQAgent.fromJSON(json, { ...AGENT_SETTINGS, random: rnd });
      if (sameAgent(viaMake, direct)) report.sameAsFromJSON += 1;
      saved = json;
    }
  }
  // corrupt document: rejected; the main.js fallback (learner null) saves nothing
  const bad = JSON.parse(JSON.stringify(makeAgent(null, prior).toJSON()));
  bad.q[5] = "not a number";
  let threw = false;
  try { makeAgent(bad, prior); } catch { threw = true; }
  report.corruptRejected = threw;
  report.fallbackNotSaved = agentToSave({ learner: null, agentLoadFailed: false }) === null;
  const withNull = JSON.parse(JSON.stringify(makeAgent(null, prior).toJSON()));
  withNull.q[3] = null; // documented as accepted (null → 0), unchanged by the fix
  report.nullStillLoads = makeAgent(withNull, prior).q[0][3] === 0;
  process.stdout.write(JSON.stringify(report) + "\n");
} else {
  console.error("usage: alg003_js_review.mjs parity|sessions");
  process.exit(2);
}
