// Reviewer tool (ALG-001A): play scripted sessions through the web app's SessionLearner and print
// the executed actions, the stored model flags and the final Q-table as JSON, so that
// tests/review/alg001a_transition_checks.py can compare them with backend run_episode_model_b.
// Read-only. Usage: node tests/review/alg001a_session_crosscheck.mjs '<scenarios JSON>'
//   scenario = { fractions: [f1..f5], quitAtSet: null | k }   (k = set in which the patient quits)
// Planning is off (planningSteps 0) and epsilon is 0, so no random draw changes the result
// except a tie-break, which the Python side reports.
import { readFileSync } from "node:fs";
import { DynaQAgent } from "../../docs/js/rl.js";
import { AGENT_SETTINGS, SessionLearner, observationOf } from "../../docs/js/learner.js";
import { INITIAL_STATE, repsOf } from "../../docs/js/difficulty.js";

const prior = JSON.parse(readFileSync(new URL("../../docs/js/model/dyna_q_prior.json", import.meta.url), "utf8"));
const scenarios = JSON.parse(process.argv[2]);
const out = [];
for (const sc of scenarios) {
  const agent = new DynaQAgent({ ...AGENT_SETTINGS, planningSteps: 0, q: prior.q, random: () => 0.5 });
  const learner = new SessionLearner(agent, INITIAL_STATE, 5, 0);
  let d = { ...INITIAL_STATE };
  const actions = [];
  for (let set = 1; set <= 5; set++) {
    const reps = repsOf(d);
    if (sc.quitAtSet === set) {
      learner.quit(observationOf({ difficulty: d, done: 1, hits: 0, totalTimeMs: 3000, quality: 0.8, quit: true }));
      break;
    }
    const hits = Math.floor(sc.fractions[set - 1] * reps);
    const dec = learner.afterSet(observationOf({ difficulty: d, done: reps, hits, totalTimeMs: reps * 3000, quality: 0.8 }));
    if (!dec) break;
    actions.push(dec.executed.name);
    d = dec.next;
  }
  const flags = agent.observedPairs.map(([s, a]) => {
    const o = agent.model.get(s * 1000 + a);
    return [s, a, o.terminal, o.truncated, o.r];
  });
  out.push({ actions, flags, q: agent.q.map((row) => Array.from(row)) });
}
process.stdout.write(JSON.stringify(out));
