// ALG-003 PY-3 helper (TEST-ONLY): restores a Python-built Dyna-Q model given in the app's saved-agent format
// ({ q, model: flat 6-tuples, realSteps, planningUpdates }) with the app's DynaQAgent.fromJSON, applies an
// explicit planPair sequence and prints the resulting Q table as JSON. Input JSON on stdin:
//   { nStates, nActions, alpha, gamma, agent: {...}, sequence: [[s, a], ...] }
// Run by tests/test_alg003_web.py. Read-only: nothing is written.
import { readFileSync } from "node:fs";
import { DynaQAgent } from "../js/rl.js";

const input = JSON.parse(readFileSync(0, "utf8"));
const agent = DynaQAgent.fromJSON(input.agent, {
  nStates: input.nStates, nActions: input.nActions, learningRate: input.alpha, discount: input.gamma, planningSteps: 0,
});
const deltas = input.sequence.map(([s, a]) => agent.planPair(s, a));
process.stdout.write(JSON.stringify({ q: agent.q.map((row) => Array.from(row)), deltas, pairs: agent.observedPairs }));
