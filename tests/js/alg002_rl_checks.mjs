// ALG-002 helper: runs checks on the web app's Q-Learning code (docs/js/rl.js, docs/js/learner.js) and
// prints the results as JSON for tests/test_alg002_js_q_learning.py. Read-only: nothing is written.
// Usage: node tests/js/alg002_rl_checks.mjs <mode>   (the input JSON is read from stdin)
// Planning is always off (planningSteps 0), so only the Q-Learning part of DynaQAgent is exercised.
import { readFileSync } from "node:fs";
import { DynaQAgent } from "../../docs/js/rl.js";
import { AGENT_SETTINGS, makeAgent, permittedMask } from "../../docs/js/learner.js";

const mode = process.argv[2];
const input = JSON.parse(readFileSync(0, "utf8") || "{}");

// Seeded PRNG (mulberry32), so the JS statistics are reproducible.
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

const throws = (f) => { try { f(); return false; } catch { return true; } };
const plain = (o) => ({ nStates: o.nS, nActions: o.nA, learningRate: o.alpha, discount: o.gamma, planningSteps: 0, initialQ: o.q0, random: mulberry32(1) });
const qOf = (agent) => agent.q.map((row) => Array.from(row));
// `input.priorPath` (optional) selects another prior file, e.g. the version-1 prior of the historical research
// (experiments/historical/v1_dyna_q_prior.json); the default is the deployed prior.
const prior = () => JSON.parse(readFileSync(input.priorPath ?? new URL("../../docs/js/model/dyna_q_prior.json", import.meta.url), "utf8"));

const modes = {
  // Replays transitions through `learn` (counters) and `update` (deltas); returns both tables and the deltas.
  replay() {
    const learner = new DynaQAgent(plain(input));
    const updater = new DynaQAgent(plain(input));
    const deltas = [];
    for (const [s, a, r, s2, mask, terminal, truncated] of input.transitions) {
      learner.learn(s, a, r, s2, mask, { terminal, truncated });
      deltas.push(updater.update(s, a, r, s2, mask, terminal, truncated));
    }
    return { q: qOf(updater), qLearn: qOf(learner), deltas, realSteps: learner.realSteps };
  },
  // Kinds and error paths (PLAN 5.3, 5.4, 5.10).
  kinds() {
    const agent = new DynaQAgent({ ...plain({ nS: 2, nA: 3, alpha: 0.5, gamma: 0.5, q0: 1 }) });
    agent.q[1][2] = 3;
    const mask = [true, false, true];
    const out = {
      continue: agent.tdTarget(1, 1, mask, false, false),
      truncated: agent.tdTarget(1, 1, mask, false, true),
      terminal: agent.tdTarget(1, 1, mask, true, false),
      terminalIgnoresMask: agent.tdTarget(1, 1, [false, false, false], true, false),
      bothFlagsThrow: throws(() => agent.tdTarget(1, 1, mask, true, true)),
      nullMaskThrows: throws(() => agent.tdTarget(1, 1, null, false, false)),
      emptyMaskThrows: throws(() => agent.tdTarget(1, 1, [false, false, false], false, false)),
      emptySelectThrows: throws(() => agent.selectAction(0, [false, false, false], 0.1)),
    };
    agent.q[1][1] = 1e6; // forbidden entry with the largest value
    out.forbiddenIgnored = agent.tdTarget(0, 1, mask, false, false);
    let forbiddenSelected = 0;
    for (let i = 0; i < 2000; i++) if (agent.selectAction(1, mask, i % 2 ? 0.3 : 1).action === 1) forbiddenSelected++;
    out.forbiddenSelected = forbiddenSelected;
    out.greedyWithForbiddenMax = agent.greedyAction(1, mask);
    const big = new DynaQAgent(plain({ nS: 1, nA: 1, alpha: 0.1, gamma: 0.9, q0: 0 }));
    big.update(0, 0, 1.7e308, 0, [true], false, false);
    out.afterFirst = big.q[0][0];
    out.overflowThrows = throws(() => big.update(0, 0, 1.7e308, 0, [true], false, false));
    out.afterOverflow = big.q[0][0];
    return out;
  },
  // epsilon-greedy frequencies (PLAN 5.5) and tie-break distribution (PLAN 5.6).
  explore() {
    const res = {};
    for (const eps of input.epsilons) {
      const agent = new DynaQAgent({ ...plain({ nS: 1, nA: 5, alpha: 0.1, gamma: 0.9, q0: 0 }), random: mulberry32(Math.round(eps * 1000) + 7) });
      agent.q[0] = Float64Array.from([0, 2, 1, 1, 5]); // action 4 forbidden; 1 is the unique greedy action
      const mask = [true, true, true, true, false];
      const counts = [0, 0, 0, 0, 0];
      let explored = 0;
      for (let i = 0; i < input.n; i++) { const r = agent.selectAction(0, mask, eps); counts[r.action]++; explored += r.explored; }
      res[String(eps)] = { counts, explored };
    }
    const tie = new DynaQAgent({ ...plain({ nS: 1, nA: 5, alpha: 0.1, gamma: 0.9, q0: 0 }), random: mulberry32(99) });
    tie.q[0] = Float64Array.from([1, 3, 3, 0, 3]); // allowed maximisers 1, 2 and forbidden 4 equal to the maximum
    const tmask = [true, true, true, true, false];
    tie.q[0][0] = 3; // three allowed maximisers: 0, 1, 2
    const tcounts = [0, 0, 0, 0, 0];
    for (let i = 0; i < input.n; i++) tcounts[tie.selectAction(0, tmask, 0).action]++;
    res.ties = { counts: tcounts, greedy: tie.greedyAction(0, tmask) };
    return res;
  },
  // State 27 = ((0,2,1), LOW) of the prior (C-3; the test passes the version-1 prior).
  state27() {
    const p = prior();
    const agent = makeAgent(null, p, mulberry32(27));
    const mask = permittedMask({ target_angle_level: 0, target_zone_level: 2, repetitions_level: 1 }, 0.3);
    const counts = new Array(mask.length).fill(0);
    for (let i = 0; i < input.n; i++) counts[agent.selectAction(27, mask, 0).action]++;
    return { mask, greedy: agent.greedyAction(27, mask), counts, row: Array.from(agent.q[27]) };
  },
  // Persistence (PLAN 5.8, 5.9; C-9, C-10).
  persistence() {
    const p = prior();
    const agent = makeAgent(null, p, mulberry32(5));
    agent.planningSteps = 0; // Q-Learning part only
    for (const [s, a, r, s2, mask, terminal, truncated] of input.transitions) agent.learn(s, a, r, s2, mask, { terminal, truncated });
    const saved = JSON.parse(JSON.stringify(agent.toJSON()));
    const restored = DynaQAgent.fromJSON(saved, { ...AGENT_SETTINGS, planningSteps: 0 });
    let maxDiff = 0;
    agent.q.forEach((row, s) => row.forEach((v, a) => { maxDiff = Math.max(maxDiff, Math.abs(v - restored.q[s][a])); }));
    const again = JSON.parse(JSON.stringify(restored.toJSON()));
    const viaMake = makeAgent(saved, p, mulberry32(6));
    const wrong = makeAgent({ ...saved, q: saved.q.slice(1) }, p, mulberry32(7));
    let wrongEqualsPrior = true;
    wrong.q.forEach((row, s) => row.forEach((v, a) => { if (v !== p.q[s][a]) wrongEqualsPrior = false; }));
    const odd = { ...saved, q: saved.q.slice() };
    odd.q[0] = null;
    odd.q[1] = NaN;
    const oddAgent = DynaQAgent.fromJSON(odd, { ...AGENT_SETTINGS, planningSteps: 0 });
    return {
      maxDiff,
      idempotent: JSON.stringify(again) === JSON.stringify(saved),
      modelEqual: JSON.stringify(restored.observedPairs) === JSON.stringify(agent.observedPairs)
        && JSON.stringify([...restored.model.entries()]) === JSON.stringify([...agent.model.entries()]),
      counters: [restored.realSteps, restored.planningUpdates, agent.realSteps, agent.planningUpdates],
      makeRestoresSaved: JSON.stringify(viaMake.toJSON()) === JSON.stringify(saved),
      wrongLengthGivesPrior: wrongEqualsPrior,
      nullBecomes: oddAgent.q[0][0],
      nanStaysNaN: Number.isNaN(oddAgent.q[0][1]),
    };
  },
};

if (!modes[mode]) throw new Error(`unknown mode ${mode}`);
process.stdout.write(JSON.stringify(modes[mode]()));
