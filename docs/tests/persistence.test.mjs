// =====================================================================
// ALG-003 persistence and isolation tests P-1..P-13 (PLAN §4.4). Run from the repository root:
//   node docs/tests/persistence.test.mjs
// The REAL docs/js/data.js, session.js, learner.js and rl.js run against an in-memory fake of the three
// Firebase modules (docs/tests/fakes/, D-085 Proposed). The Firebase Emulator is NOT available, so the
// Firestore SDK, its offline cache and firestore.rules are NOT tested here (only a static text check, P-13).
// No network: the resolver fails closed on any remote module and fetch is replaced by a throwing stub.
// =====================================================================
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { resolverLog } from "./fakes/register.mjs";
import { fake } from "./fakes/firebase-firestore.mjs";
import { fakeAuth } from "./fakes/firebase-auth.mjs";

let fetchCalls = 0;
globalThis.fetch = async () => { fetchCalls += 1; throw new Error("network is disabled in tests"); };

const data = await import("../js/data.js");
const { loadSavedAgent, agentToSave, closeSet } = await import("../js/session.js");
const { makeAgent, SessionLearner, N_STATES_B, AGENT_SETTINGS, permittedMask, stateIndexB } = await import("../js/learner.js");
const { DynaQAgent } = await import("../js/rl.js");
const { INITIAL_STATE, SETS_PER_SESSION, ACTIONS, N_ACTIONS, repsOf, validActions, N_STATES, applyAction, LEVEL_COUNTS, ANGLE, ZONE, REPS } =
  await import("../js/difficulty.js");
const { runDemo } = await import("../js/demo.js");

const PRIOR_URL = new URL("../js/model/dyna_q_prior.json", import.meta.url);
const freshPrior = () => JSON.parse(readFileSync(PRIOR_URL, "utf8"));
const prior = freshPrior(); // what main.js caches in state.prior (fetched once)
const SETS = SETS_PER_SESSION;

// Seeded PRNG (mulberry32) so that every session is reproducible (the app itself uses Math.random).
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

// ----- a faithful mirror of the agent path of main.js (prepareLearner + finishSession) -------------------
// main.js cannot be imported in node (DOM, camera). Test "mirror" below checks that main.js still contains
// exactly these calls. The only difference: a seeded `random` is passed to makeAgent (main.js: Math.random).
async function prepareLearner(side, random) {
  try {
    const { saved, loadFailed } = await loadSavedAgent(() => data.loadAgent(side));
    const agent = makeAgent(saved, prior, random);
    return { learner: new SessionLearner(agent, INITIAL_STATE, SETS), agentLoadFailed: loadFailed, error: null };
  } catch (err) {
    return { learner: null, agentLoadFailed: false, error: err }; // main.js: "Dyna-Q unavailable, using the rule baseline"
  }
}

/** One app session on `side` for the signed-in user. Returns what happened, including a crash of closeSet. */
async function appSession(side, seed, { hitRates = [0.8, 0.95, 0.5, 0.7, 1.0] } = {}) {
  const random = mulberry32(seed);
  const { learner, agentLoadFailed, error } = await prepareLearner(side, random);
  const startPairs = learner ? learner.agent.observedPairs.length : null;
  const startQPrior = learner ? sameAsPrior(learner.agent) : null; // Q at the start equals the prior exactly
  const startReal = learner ? learner.agent.realSteps : null;
  const session = { learner, agentLoadFailed, side, difficulty: { ...INITIAL_STATE }, sets: [], decisions: [] };
  let threw = null;
  for (let i = 0; i < SETS; i++) {
    const reps = repsOf(session.difficulty);
    const stats = { done: reps, hits: Math.round(hitRates[i % hitRates.length] * reps), totalMs: reps * 3000, times: [2000],
      qualities: [], maxAngle: 100, target: reps, ended: false };
    try {
      const { decision } = closeSet(session, stats, SETS);
      if (!decision) break;
    } catch (err) {
      threw = err; // main.js endSet has no try/catch: in the app this error escapes the end-of-set handler
      break;
    }
  }
  const agentJson = agentToSave(session);
  if (agentJson) await data.saveAgent(side, agentJson);
  return { learner, agentLoadFailed, prepareError: error, threw, saved: !!agentJson, startPairs, startQPrior, startReal, session };
}

const agentPath = (uid, side) => `users/${uid}/agents/${side}`;
const writesTo = (path) => fake.log.filter(([op, p]) => op === "setDoc" && p === path).length;
const stored = (path) => structuredClone(fake.store.get(path));
const sameAsPrior = (agent) => agent.q.every((row, s) => row.every((v, a) => v === prior.q[s][a]));

const tests = [];
const test = (name, fn) => tests.push([name, fn]);
function fresh(uid = "u1") { fake.reset(); fakeAuth.signInAs(uid); }

// ----- P-1 ------------------------------------------------------------------------------------------------
test("P-1 round trip through the real data.saveAgent / data.loadAgent / makeAgent", async () => {
  fresh("u1");
  const s1 = await appSession("right", 1);
  assert.equal(s1.saved, true);
  const doc = fake.store.get(agentPath("u1", "right"));
  assert.ok(doc, "stored at users/{uid}/agents/{side}");
  assert.equal(doc.side, "right");
  assert.equal(typeof doc.updatedAt, "string");
  const loaded = await data.loadAgent("right");
  const viaFirestore = makeAgent(loaded, prior, mulberry32(9));
  const direct = DynaQAgent.fromJSON(JSON.parse(JSON.stringify(s1.learner.agent.toJSON())), { ...AGENT_SETTINGS, random: mulberry32(9) });
  assert.deepEqual(viaFirestore.toJSON(), direct.toJSON()); // side / updatedAt are ignored on load
});

// ----- P-2 ------------------------------------------------------------------------------------------------
test("P-2 continuation after save/restore stays within 1e-6 of the in-memory agent (non-expansive update)", async () => {
  fresh("u1");
  const s1 = await appSession("right", 2);
  const memory = s1.learner.agent;
  const restored = makeAgent(await data.loadAgent("right"), prior, null);
  memory.random = mulberry32(77);
  restored.random = mulberry32(77);
  const env = mulberry32(5);
  let maxStart = 0;
  memory.q.forEach((row, s) => row.forEach((v, a) => { maxStart = Math.max(maxStart, Math.abs(v - restored.q[s][a])); }));
  assert.ok(maxStart <= 5e-7 + 1e-15, `start difference ${maxStart}`);
  let difficulty = { ...INITIAL_STATE };
  for (let i = 0; i < 50; i++) {
    const level = Math.floor(env() * 3);
    const s = stateIndexB(difficulty, level);
    const valid = validActions(difficulty);
    const action = valid[Math.floor(env() * valid.length)];
    const next = applyAction(difficulty, action);
    const nextLevel = Math.floor(env() * 3);
    const r = env() * 2 - 1;
    const mask = permittedMask(next, null);
    for (const agent of [memory, restored]) agent.learn(s, action.index, r, stateIndexB(next, nextLevel), mask, { terminal: false, truncated: false });
    difficulty = next;
  }
  let maxEnd = 0;
  memory.q.forEach((row, s) => row.forEach((v, a) => { maxEnd = Math.max(maxEnd, Math.abs(v - restored.q[s][a])); }));
  assert.ok(maxEnd <= 1e-6, `difference after 50 steps with n = 100: ${maxEnd}`);
  assert.ok(maxEnd <= maxStart + 1e-12, `the update is non-expansive: ${maxEnd} > ${maxStart}`);
});

// ----- P-3 ------------------------------------------------------------------------------------------------
test("P-3 isolation between patients", async () => {
  fresh("A");
  await appSession("right", 3);
  const docA = stored(agentPath("A", "right"));
  fakeAuth.signInAs("B");
  const sB = await appSession("right", 4);
  assert.equal(sB.startPairs, 0, "B starts with an empty model");
  assert.equal(sB.startReal, 0);
  assert.deepEqual(stored(agentPath("A", "right")), docA, "A's document is unchanged by B's session");
  assert.ok(fake.store.has(agentPath("B", "right")));
  assert.equal(fake.log.filter(([op, p]) => op === "setDoc" && p.startsWith("users/A/")).length, 1, "B wrote nothing under A");
  const fromB = makeAgent(null, prior); // what B got: the prior
  assert.ok(sameAsPrior(fromB));
});

// ----- P-4 ------------------------------------------------------------------------------------------------
test("P-4 isolation between arms", async () => {
  fresh("u1");
  await appSession("right", 5);
  const right = stored(agentPath("u1", "right"));
  const left = await appSession("left", 6);
  assert.equal(left.startPairs, 0, "left starts from the prior with an empty model");
  assert.deepEqual(stored(agentPath("u1", "right")), right, "the left session does not change the right document");
  const leftDoc = stored(agentPath("u1", "left"));
  await appSession("right", 7);
  assert.deepEqual(stored(agentPath("u1", "left")), leftDoc, "the right session does not change the left document");
});

// ----- P-5 ------------------------------------------------------------------------------------------------
test("P-5 the cached prior is never modified", async () => {
  fresh("u1");
  await appSession("right", 8);
  await appSession("left", 9);
  fakeAuth.signInAs("u2");
  await appSession("right", 10);
  await appSession("right", 11);
  runDemo(prior, "average", { sessions: 3, seed: 12 });
  assert.deepEqual(prior, freshPrior());
});

// ----- P-6 ------------------------------------------------------------------------------------------------
test("P-6 the model persists across sessions; no reset between sessions", async () => {
  fresh("u1");
  const s1 = await appSession("right", 13);
  assert.equal(s1.startPairs, 0);
  const doc = stored(agentPath("u1", "right"));
  assert.ok(doc.model.length > 0 && doc.model.length % 6 === 0, "session 1 saved a non-empty model");
  const s2 = await appSession("right", 14);
  assert.equal(s2.startPairs, doc.model.length / 6, "session 2 restored every stored pair");
  assert.equal(s2.startReal, doc.realSteps, "counters continue");
  assert.ok(s2.learner.agent.realSteps > doc.realSteps);
  const first = [doc.model[0], doc.model[1]];
  assert.deepEqual(s2.learner.agent.observedPairs[0], first, "first-observation order is kept, session-1 pairs can be planned");
  const doc2 = stored(agentPath("u1", "right"));
  assert.ok(doc2.planningUpdates >= doc.planningUpdates + 100);
});

// ----- P-7 ------------------------------------------------------------------------------------------------
test("P-7 read failure (S-01): prior in memory, the stored agent is not overwritten", async () => {
  fresh("u1");
  await appSession("right", 15);
  const before = stored(agentPath("u1", "right"));
  const writes = writesTo(agentPath("u1", "right"));
  fake.failGetDoc = (p) => p === agentPath("u1", "right");
  const s = await appSession("right", 16);
  assert.equal(s.agentLoadFailed, true);
  assert.ok(s.learner && s.startQPrior, "the session learns from the prior");
  assert.equal(s.startPairs, 0);
  assert.equal(s.saved, false);
  assert.equal(writesTo(agentPath("u1", "right")), writes, "no write to the agents path");
  assert.deepEqual(stored(agentPath("u1", "right")), before);
});

// ----- P-8 ------------------------------------------------------------------------------------------------
// A valid base document, then one corruption at a time. Expected (D-087 Proposed, DR-3): a stored agent
// whose values would make the session throw is REJECTED by makeAgent -> the rule baseline runs (main.js
// fallback) and the stored document is NOT overwritten. Other oddities are characterised as they are.
async function corruptCase(mutate, seed) {
  fresh("u1");
  await appSession("right", 100);
  const base = stored(agentPath("u1", "right"));
  const corrupt = structuredClone(base);
  mutate(corrupt);
  fake.store.set(agentPath("u1", "right"), structuredClone(corrupt));
  const s = await appSession("right", seed);
  const after = fake.store.get(agentPath("u1", "right"));
  return {
    learner: s.learner ? (s.startPairs === 0 && s.startQPrior ? "prior" : "saved") : "rule-baseline",
    threw: s.threw ? String(s.threw.message || s.threw) : null,
    overwritten: JSON.stringify(after) !== JSON.stringify(corrupt),
    startPairs: s.startPairs,
    prepareError: s.prepareError ? String(s.prepareError.message) : null,
  };
}

const firstStates = [0, 1, 2].map((level) => stateIndexB(INITIAL_STATE, level));
const MATRIX = {
  // rejected (would throw in the session) -------------------------------------------------------------
  qNaN: [(d) => { for (const s of firstStates) d.q[s * N_ACTIONS] = NaN; }, "reject"],
  qText: [(d) => { d.q[firstStates[1] * N_ACTIONS] = "abc"; }, "reject"],
  qInfinity: [(d) => { d.q[firstStates[1] * N_ACTIONS] = Infinity; }, "reject"],
  modelStateOutOfRange: [(d) => { d.model[0] = 999; }, "reject"],
  modelActionOutOfRange: [(d) => { d.model[1] = 9; }, "reject"],
  modelNextStateOutOfRange: [(d) => { d.model.push(0, 0, 0.5, 999, 1, 0); }, "reject"],
  modelRewardNaN: [(d) => { d.model[2] = NaN; }, "reject"],
  modelBothFlags: [(d) => { d.model.push(0, 0, 0.5, 1, 1, 3); }, "reject"],
  modelEmptyMaskContinuing: [(d) => { d.model.push(0, 0, 0.5, 1, 0, 0); }, "reject"],
  // characterised (current behaviour kept, reported) ----------------------------------------------------
  qNumericString: [(d) => { for (const s of firstStates) for (let a = 0; a < N_ACTIONS; a++) d.q[s * N_ACTIONS + a] = String(d.q[s * N_ACTIONS + a]); }, "accepted"],
  qNull: [(d) => { d.q[firstStates[2] * N_ACTIONS] = null; }, "accepted"], // Float64Array.from: null -> 0 (ALG-002 C-10)
  wrongQLength: [(d) => { d.q = d.q.slice(1); }, "prior-overwritten"],
  modelTrailingElements: [(d) => { d.model.push(1, 2); }, "accepted"],
  duplicatePairs: [(d) => { d.model.push(...d.model.slice(0, 6)); }, "accepted"],
  missingModel: [(d) => { delete d.model; }, "accepted-empty-model"],
  unknownVersion: [(d) => { d.v = 99; }, "accepted"],
};

test("P-8 corrupt stored agents: session-level behaviour (C-9 fixed by validation, C-10 characterised)", async () => {
  const results = {};
  let seed = 200;
  for (const [name, [mutate]] of Object.entries(MATRIX)) results[name] = await corruptCase(mutate, seed++);
  console.log("  P-8 matrix:", JSON.stringify(results));
  for (const [name, [, expected]] of Object.entries(MATRIX)) {
    const r = results[name];
    assert.equal(r.threw, null, `${name}: the session must not throw (${r.threw})`);
    if (expected === "reject") {
      assert.equal(r.learner, "rule-baseline", `${name}: rejected -> rule baseline`);
      assert.match(r.prepareError ?? "", /stored agent is invalid/, name);
      assert.equal(r.overwritten, false, `${name}: the stored document is kept`);
    } else if (expected === "prior-overwritten") {
      assert.equal(r.learner, "prior", name); // ALG-002 C-10 / D-080: silent fallback, characterised
      assert.equal(r.overwritten, true, `${name}: the corrupt document is overwritten at the end (characterised)`);
    } else if (expected === "accepted-empty-model") {
      assert.equal(r.learner, "saved", name);
      assert.equal(r.startPairs, 0, name);
    } else {
      assert.equal(r.learner, "saved", name);
    }
  }
  assert.equal(results.duplicatePairs.startPairs, results.unknownVersion.startPairs + 1, "a duplicated row duplicates the pair in observedPairs");
});

// ----- P-9 ------------------------------------------------------------------------------------------------
test("P-9 no live Firebase and no network", async () => {
  assert.deepEqual([...new Set(resolverLog.mapped)].sort(), [
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js",
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js",
    "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js",
  ]);
  await assert.rejects(import("https://example.com/remote.js"), /fail-closed resolver/);
  assert.ok(resolverLog.rejected.includes("https://example.com/remote.js"));
  assert.equal(fetchCalls, 0, "fetch was never called");
  fresh("u1");
  await appSession("right", 17);
  assert.ok(fake.log.length > 0, "the fake was really used");
});

// ----- P-10 -----------------------------------------------------------------------------------------------
test("P-10 Firestore format: no nested arrays, no undefined; a full model stays below 1 MiB", async () => {
  fresh("u1");
  await appSession("right", 18);
  const doc = fake.store.get(agentPath("u1", "right"));
  const flatOk = (v) => (Array.isArray(v) ? v.every((x) => !Array.isArray(x) && x !== undefined) : v !== undefined);
  for (const v of Object.values(doc)) assert.ok(flatOk(v));
  const agent = makeAgent(null, prior, mulberry32(1));
  agent.planningSteps = 0;
  let pairs = 0;
  const levels = [];
  for (let ang = 0; ang < LEVEL_COUNTS[ANGLE]; ang++) for (let zone = 0; zone < LEVEL_COUNTS[ZONE]; zone++)
    for (let reps = 0; reps < LEVEL_COUNTS[REPS]; reps++) levels.push({ [ANGLE]: ang, [ZONE]: zone, [REPS]: reps });
  assert.equal(levels.length, N_STATES);
  for (const d of levels) {
    for (let p = 0; p < 3; p++) {
      for (const action of validActions(d)) {
        const next = applyAction(d, action);
        agent.learn(stateIndexB(d, p), action.index, -0.123456789, stateIndexB(next, 1), permittedMask(next, null), { terminal: false, truncated: false });
        pairs += 1;
      }
    }
  }
  const json = agent.toJSON();
  assert.equal(json.model.length, pairs * 6);
  await data.saveAgent("right", json); // the fake rejects nested arrays / undefined like Firestore
  const size = Buffer.byteLength(JSON.stringify(fake.store.get(agentPath("u1", "right"))));
  assert.ok(size < 1024 * 1024, `full model document is ${size} bytes`);
  console.log(`  P-10 full model: ${pairs} pairs, ${size} bytes of JSON (Firestore limit 1 MiB)`);
});

// ----- P-11 -----------------------------------------------------------------------------------------------
test("P-11 mask bits and flags round-trip for all 127 non-empty masks and null", () => {
  const n = N_ACTIONS;
  const agent = new DynaQAgent({ ...AGENT_SETTINGS, planningSteps: 0, q: prior.q });
  let s = 0;
  for (let bits = 1; bits < 1 << n; bits++) {
    const mask = Array.from({ length: n }, (_, i) => !!(bits & (1 << i)));
    agent.learn(s % N_STATES_B, Math.floor(s / N_STATES_B), 0.25, 3, mask, { terminal: false, truncated: bits % 2 === 0 });
    s += 1;
  }
  agent.learn(150, 6, 1, 4, null, { terminal: true, truncated: false });
  const back = DynaQAgent.fromJSON(JSON.parse(JSON.stringify(agent.toJSON())), { ...AGENT_SETTINGS, planningSteps: 0 });
  assert.deepEqual([...back.model.entries()], [...agent.model.entries()]);
  assert.equal(s, 127);
});

// ----- P-12 -----------------------------------------------------------------------------------------------
test("P-12 (characterisation, C-12) saveAgent writes under the uid signed in AT SAVE TIME", async () => {
  fresh("A");
  const loaded = await data.loadAgent("right"); // A's agent (none)
  const agent = makeAgent(loaded, prior, mulberry32(3));
  fakeAuth.signInAs("B"); // a user switch between load and save (no known UI path, see IMPLEMENTATION.md)
  await data.saveAgent("right", agent.toJSON());
  assert.ok(fake.store.has(agentPath("B", "right")));
  assert.ok(!fake.store.has(agentPath("A", "right")));
});

// ----- P-13 -----------------------------------------------------------------------------------------------
test("P-13 (static text check, NOT an emulator test) firestore.rules limits agent writes to the owner and two sides", () => {
  const rules = readFileSync(new URL("../../firestore.rules", import.meta.url), "utf8");
  const block = rules.slice(rules.indexOf("match /agents/{side}"), rules.indexOf("match /codes/{code}"));
  assert.match(block, /allow write: if isMe\(uid\) && side in \['left', 'right'\];/);
  assert.match(block, /allow read: if isMe\(uid\) \|\| isPhysioOf\(uid\);/);
});

// ----- the mirror of main.js is faithful -----------------------------------------------------------------
test("mirror: main.js still builds, loads and saves the agent exactly as this test does", () => {
  const main = readFileSync(new URL("../js/main.js", import.meta.url), "utf8");
  for (const line of [
    "const { saved, loadFailed, error } = await loadSavedAgent(() => data.loadAgent(side));",
    "const agent = makeAgent(saved, state.prior);",
    "return { learner: new SessionLearner(agent, diffOf(state.user, side), SETS), agentLoadFailed: loadFailed };",
    "return { learner: null, agentLoadFailed: false };",
    "const agentJson = agentToSave(ses);",
    "data.saveAgent(ses.side, agentJson)",
    "const { result, before, decision } = closeSet(state.session, state.setStats, SETS);",
  ]) assert.ok(main.includes(line), `main.js changed: ${line}`);
  void ACTIONS;
});

let failed = 0;
for (const [name, fn] of tests) {
  try {
    await fn();
    console.log("✓", name);
  } catch (err) {
    failed += 1;
    console.log("✗", name, "\n   ", err && err.message);
  }
}
console.log(failed ? `\n${failed} of ${tests.length} tests FAILED` : `\nAll ${tests.length} persistence tests passed`);
process.exitCode = failed ? 1 : 0;
