// ALG-002 reviewer helper (independent of tests/js/alg002_rl_checks.mjs). Read-only: writes nothing.
// Usage: node tests/review/alg002_js_oracle_check.mjs <mode>   (input JSON on stdin)
//   replay:  runs the transitions through DynaQAgent (planning 0) with `update` (deltas) and `learn`
//            (counters) and prints both tables, the deltas and realSteps. JSON.stringify prints the
//            shortest round-trip form of every double, so Python can compare bit for bit.
//   persist: learn the transitions, toJSON -> stringify -> parse -> fromJSON twice; report the max
//            |Q - Q_restored|, idempotency of the second round trip and the restored counters.
//   select:  selectAction statistics with a seeded xorshift32 PRNG (not the developer's mulberry32).
import { readFileSync } from "node:fs";
import { DynaQAgent } from "../../docs/js/rl.js";

const mode = process.argv[2];
const input = JSON.parse(readFileSync(0, "utf8") || "{}");

function xorshift32(seed) {
  let x = seed >>> 0 || 1;
  return () => {
    x ^= x << 13; x >>>= 0;
    x ^= x >>> 17;
    x ^= x << 5; x >>>= 0;
    return x / 4294967296;
  };
}

const settings = (o) => ({ nStates: o.nS, nActions: o.nA, learningRate: o.alpha, discount: o.gamma, planningSteps: 0,
  initialQ: o.q0, random: xorshift32(o.seed ?? 7) });
const table = (agent) => agent.q.map((row) => Array.from(row));

const modes = {
  replay() {
    const updater = new DynaQAgent(settings(input));
    const learner = new DynaQAgent(settings(input));
    const deltas = [];
    for (const [s, a, r, s2, mask, terminal, truncated] of input.transitions) {
      deltas.push(updater.update(s, a, r, s2, mask, terminal, truncated));
      learner.learn(s, a, r, s2, mask, { terminal, truncated });
    }
    return { q: table(updater), qLearn: table(learner), deltas, realSteps: learner.realSteps };
  },
  persist() {
    const agent = new DynaQAgent(settings(input));
    for (const [s, a, r, s2, mask, terminal, truncated] of input.transitions) agent.learn(s, a, r, s2, mask, { terminal, truncated });
    const once = DynaQAgent.fromJSON(JSON.parse(JSON.stringify(agent.toJSON())), settings(input));
    const twice = DynaQAgent.fromJSON(JSON.parse(JSON.stringify(once.toJSON())), settings(input));
    let maxDiff = 0;
    agent.q.forEach((row, s) => row.forEach((v, a) => { maxDiff = Math.max(maxDiff, Math.abs(v - once.q[s][a])); }));
    const idempotent = JSON.stringify(once.toJSON()) === JSON.stringify(twice.toJSON());
    return { maxDiff, idempotent, realSteps: once.realSteps, pairs: once.observedPairs.length, original: agent.realSteps };
  },
  select() {
    const agent = new DynaQAgent({ ...settings({ nS: 1, nA: input.row.length, alpha: 0.1, gamma: 0.9, q0: 0, seed: input.seed }) });
    agent.q[0] = Float64Array.from(input.row);
    const counts = new Array(input.row.length).fill(0);
    for (let i = 0; i < input.n; i++) counts[agent.selectAction(0, input.mask, input.epsilon).action] += 1;
    return { counts, greedy: agent.greedyAction(0, input.mask) };
  },
};

process.stdout.write(JSON.stringify(modes[mode]()));
