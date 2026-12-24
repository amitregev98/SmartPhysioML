// =====================================================================
// ALG-003 Dyna-Q checks on the web app's agent (docs/js/rl.js, learner.js). Run from the repository root:
//   node docs/tests/dyna_validation.test.mjs
// PLAN §4.1: C-1 (the (1 − α)^(1+K) identity), C-2 (a, c) masks, C-6 terminal / truncated replay,
// C-8 (planning consumes exactly n draws of the single random source), C-14 (unobserved pairs keep the prior).
// Read-only: nothing is written. Seeded random sources only.
// =====================================================================
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DynaQAgent } from "../js/rl.js";
import { makeAgent, SessionLearner, observationOf, AGENT_SETTINGS } from "../js/learner.js";
import { INITIAL_STATE, SETS_PER_SESSION, repsOf } from "../js/difficulty.js";

const ALPHA = 0.1, GAMMA = 0.9;
const prior = JSON.parse(readFileSync(new URL("../js/model/dyna_q_prior.json", import.meta.url), "utf8"));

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

/** A random source that records every value it hands out. */
function recording(seed) {
  const base = mulberry32(seed);
  const used = [];
  const fn = () => { const u = base(); used.push(u); return u; };
  return { fn, used };
}

const agentOf = (n, random, nStates = 12, nActions = 3, q) =>
  new DynaQAgent({ nStates, nActions, learningRate: ALPHA, discount: GAMMA, planningSteps: n, initialQ: 0, random, q });

const tests = [];
const test = (name, fn) => tests.push([name, fn]);

test("C-1 / C-8: Q_after − y = (1 − α)^(1+K) (Q_before − y) with K replayed; one learn() uses exactly n draws", () => {
  for (const m of [1, 3]) {
    for (const n of [0, 1, 100]) {
      for (let seed = 1; seed <= 20; seed++) {
        const rec = recording(seed * 100 + m * 10 + n);
        const agent = agentOf(n, rec.fn);
        for (let p = 0; p < m - 1; p++) agent.learn(p, 0, p, p, null, { terminal: true, truncated: false });
        const qBefore = 1.5 - seed * 0.25;
        agent.q[11][2] = qBefore;
        const y = 3.25;
        rec.used.length = 0;
        agent.learn(11, 2, y, 11, null, { terminal: true, truncated: false });
        assert.equal(rec.used.length, n, "planning consumes exactly n random() values (C-8)");
        const k = rec.used.filter((u) => Math.floor(u * m) === m - 1).length;
        const expected = (1 - ALPHA) ** (1 + k) * (qBefore - y);
        const got = agent.q[11][2] - y;
        assert.ok(Math.abs(got - expected) <= 1e-12 * Math.max(1, Math.abs(expected)), `m=${m} n=${n} K=${k}: ${got} vs ${expected}`);
      }
    }
  }
});

test("C-1: the app's first step (empty model, n = 100) leaves 0.9^101 of the prior on that pair", () => {
  const agent = makeAgent(null, prior, mulberry32(4));
  const before = agent.q[5][0];
  agent.learn(5, 0, 0, 5, null, { terminal: true, truncated: false });
  assert.ok(Math.abs(agent.q[5][0] - 0.9 ** 101 * before) <= 1e-12 * Math.max(1, Math.abs(before)));
});

test("C-2 (a): the planning target uses the stored mask; (c): the stored mask is a copy", () => {
  const agent = agentOf(0, mulberry32(1), 6, 3);
  agent.q[4] = Float64Array.from([10, 2, 5]);
  const mask = [false, true, true];
  agent.learn(1, 1, 0.5, 4, mask, { terminal: false, truncated: false });
  mask[0] = true; // mutate the caller's array after learn
  assert.deepEqual(agent.model.get(1 * 1000 + 1).mask2, [false, true, true]);
  const before = agent.q[1][1];
  const delta = agent.planPair(1, 1);
  assert.equal(delta, 0.5 + GAMMA * 5 - before);
});

test("C-6: a terminal outcome is stored without a mask even when the caller passes one; truncated keeps it", () => {
  const agent = agentOf(0, mulberry32(2), 5, 3);
  agent.learn(0, 0, 2, 3, [true, true, true], { terminal: true, truncated: false });
  agent.learn(1, 0, 2, 3, [true, true, true], { terminal: false, truncated: true });
  assert.equal(agent.model.get(0).mask2, null);
  assert.deepEqual(agent.model.get(1000).mask2, [true, true, true]);
  assert.equal(agent.model.get(1000).truncated, true);
});

test("C-6: terminal and truncated targets, explicitly", () => {
  const agent = agentOf(0, mulberry32(3), 5, 3);
  agent.q[3] = Float64Array.from([1, 4, 2]);
  agent.learn(0, 0, 2, 3, null, { terminal: true, truncated: false });
  agent.learn(1, 0, 2, 3, [true, true, true], { terminal: false, truncated: true });
  const b0 = agent.q[0][0];
  assert.equal(agent.planPair(0, 0), 2 - b0);
  const b1 = agent.q[1][0];
  assert.equal(agent.planPair(1, 0), 2 + GAMMA * 4 - b1);
  // one pair: first terminal, later continuing — the last observation replaces the first
  agent.learn(2, 1, 1, 3, null, { terminal: true, truncated: false });
  agent.learn(2, 1, 1, 3, [true, true, true], { terminal: false, truncated: false });
  assert.equal(agent.model.get(2001).terminal, false);
  assert.equal(agent.observedPairs.filter(([s, a]) => s === 2 && a === 1).length, 1);
});

test("C-8: exploration and planning share one random source, so n shifts the exploration sequence", () => {
  const draws = (n) => {
    const rec = recording(42);
    const agent = agentOf(n, rec.fn);
    agent.learn(0, 0, 1, 1, [true, true, true], { terminal: false, truncated: false });
    return rec.used.length;
  };
  assert.equal(draws(0), 0);
  assert.equal(draws(7), 7);
});

test("C-14: after one app session (prior, n = 100, ε = 0.05) every unobserved pair keeps the prior exactly", () => {
  const agent = makeAgent(null, prior, mulberry32(8));
  const learner = new SessionLearner(agent, INITIAL_STATE, SETS_PER_SESSION);
  let difficulty = { ...INITIAL_STATE };
  const rates = [0.8, 0.95, 0.4, 0.7, 1.0];
  for (let i = 0; i < SETS_PER_SESSION; i++) {
    const reps = repsOf(difficulty);
    const decision = learner.afterSet(observationOf({ difficulty, done: reps, hits: Math.round(rates[i] * reps), totalTimeMs: reps * 3000 }));
    if (!decision) break;
    difficulty = decision.next;
  }
  const observed = new Set(agent.observedPairs.map(([s, a]) => `${s},${a}`));
  assert.ok(observed.size > 0);
  let changed = 0;
  for (let s = 0; s < AGENT_SETTINGS.nStates; s++) for (let a = 0; a < AGENT_SETTINGS.nActions; a++) {
    if (!observed.has(`${s},${a}`)) assert.equal(agent.q[s][a], prior.q[s][a], `pair ${s},${a}`);
    else if (agent.q[s][a] !== prior.q[s][a]) changed += 1;
  }
  assert.ok(changed > 0);
  assert.equal(agent.planningUpdates, 100 * agent.realSteps);
});

let failed = 0;
for (const [name, fn] of tests) {
  try { await fn(); console.log("✓", name); } catch (err) { failed += 1; console.log("✗", name, "\n   ", err && err.message); }
}
console.log(failed ? `\n${failed} of ${tests.length} tests FAILED` : `\nAll ${tests.length} Dyna-Q validation tests passed`);
process.exitCode = failed ? 1 : 0;
