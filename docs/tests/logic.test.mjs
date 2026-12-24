// =====================================================================
// Logic tests (no camera). Run from the computer:
//   node docs/tests/logic.test.mjs
// =====================================================================
import assert from "node:assert/strict";
import {
  angleBetween, shoulderElevation, clockPosition, hourToElevation, median,
} from "../js/geometry.js";
import { Calibration, ClockExercise, PHASE, RETURN_TIMEOUT_MS } from "../js/exercise.js";
import { readFileSync, readdirSync } from "node:fs";
import {
  N_STATES, N_ACTIONS, INITIAL_STATE, ACTIONS, KEEP, stateIndex, validActions, applyAction, actionByName,
  hourForAngle, targetHour, angleDeg, zoneRadiusFraction, normalizeState, repsOf, repetitionAngles,
} from "../js/difficulty.js";
import { decide, proposeRule, safetyGate } from "../js/adapt.js";
import { lastTrainedText, renderProgressInto } from "../js/progress.js";
import { closeSet, endSessionEarly, isFullUnclosedSet, savedSetCount, RestCountdown, loadSavedAgent, agentToSave } from "../js/session.js";
import { rewardForStep } from "../js/reward.js";
import { MODEL_A } from "../js/model/model_a.js";
import { FrameStats, captureFrom } from "../js/metrics.js";
import { sessionsCsv, measurementsCsv, fileSlug, SESSION_COLUMNS } from "../js/export.js";
import { settle } from "../js/settle.js";
import { sessionRows, decisionSummary, decisionsHtml } from "../js/decisions.js";
import { runDemo, DEMO_PROFILES, difficultyIndex } from "../js/demo.js";
import { placementInstruction, PlacementTracker, PLACEMENT, PLACEMENT_TEXT } from "../js/positioning.js";
import { QualityTracker, QUALITY_CONFIG, trunkTiltDeg, shoulderRise, repQuality, setQuality } from "../js/quality.js";
import { DynaQAgent } from "../js/rl.js";
import { performanceLevel, stateIndexB, N_STATES_B, PERFORMANCE_LEVELS, SessionLearner, makeAgent, observationOf, permittedMask, choiceMask } from "../js/learner.js";

let passed = 0;
const tests = [];
// Tests are collected first and run in order at the end, so async tests are awaited.
function test(name, fn) {
  tests.push([name, fn]);
}
const near = (a, b, eps = 0.5) => assert.ok(Math.abs(a - b) <= eps, `${a} ≉ ${b}`);

// --- Geometry ---
test("angle between vectors", () => {
  near(angleBetween({ x: 1, y: 0 }, { x: 0, y: 1 }), 90);
  near(angleBetween({ x: 1, y: 0 }, { x: -1, y: 0 }), 180);
});

const shoulder = { x: 500, y: 400 };
const hip = { x: 500, y: 800 }; // hip below the shoulder
test("arm down = 0°", () => near(shoulderElevation(shoulder, hip, { x: 500, y: 700 }), 0));
test("arm to the side = 90°", () => near(shoulderElevation(shoulder, hip, { x: 800, y: 400 }), 90));
test("arm up = 180°", () => near(shoulderElevation(shoulder, hip, { x: 500, y: 100 }), 180));

test("clock positions", () => {
  const c = { x: 0, y: 0 };
  const p12 = clockPosition(c, 100, 12); near(p12.x, 0); near(p12.y, -100);
  const p3 = clockPosition(c, 100, 3); near(p3.x, 100); near(p3.y, 0);
  const p9 = clockPosition(c, 100, 9); near(p9.x, -100); near(p9.y, 0);
});

test("hour → required angle", () => {
  assert.equal(hourToElevation(3, "right"), 90);
  assert.equal(hourToElevation(12, "right"), 180);
  assert.equal(hourToElevation(4, "right"), 60);
  assert.equal(hourToElevation(9, "left"), 90);
  assert.equal(hourToElevation(12, "left"), 180);
  assert.equal(hourToElevation(8, "left"), 60);
});

test("the clock hour matches the measured angle", () => {
  // a right arm reaching exactly 2 o'clock must measure 120°
  const wrist = clockPosition(shoulder, 300, 2);
  near(shoulderElevation(shoulder, hip, wrist), hourToElevation(2, "right"));
  const wristL = clockPosition(shoulder, 300, 10);
  near(shoulderElevation(shoulder, hip, wristL), hourToElevation(10, "left"));
});

test("median", () => {
  assert.equal(median([3, 1, 2]), 2);
  assert.equal(median([4, 1, 3, 2]), 2.5);
});

// --- Calibration ---
const armDown = {
  visible: true,
  shoulder: { x: 500, y: 400 },
  elbow: { x: 500, y: 550 },
  wrist: { x: 500, y: 700 },
  hip: { x: 500, y: 800 },
  otherShoulder: { x: 300, y: 400 },
};

test("calibration finishes after the hold time and computes the arm length", () => {
  const cal = new Calibration(1000);
  assert.equal(cal.update(armDown, 0, 0).done, false);
  assert.equal(cal.update(armDown, 0, 500).done, false);
  assert.equal(cal.update(armDown, 0, 1000).done, true);
  assert.equal(cal.result.armLength, 300);
  assert.equal(cal.result.armToShoulderRatio, 1.5);
});

test("calibration resets if the arm is raised midway", () => {
  const cal = new Calibration(1000);
  cal.update(armDown, 0, 0);
  cal.update(armDown, 60, 500); // arm raised
  assert.equal(cal.update(armDown, 0, 1000).done, false);
  assert.equal(cal.update(armDown, 0, 2000).done, true);
});

// --- Exercise ---
test("successful repetition: reach, hold, lower, new target", () => {
  const ex = new ClockExercise("right", { holdMs: 600, random: () => 0 });
  ex.start(0);
  const hour = ex.hour;
  assert.ok([5, 4, 3, 2, 1, 12].includes(hour));
  const center = shoulder, radius = 300;
  const target = clockPosition(center, radius, hour);
  const far = { x: 0, y: 0 };

  assert.equal(ex.update(far, 10, center, radius, 100), null);       // far
  assert.equal(ex.targetView(radius, 100).state, "reach");
  assert.equal(ex.update(target, 150, center, radius, 1000), null);  // entered
  assert.equal(ex.targetView(radius, 1000).state, "hold");
  const rep = ex.update(target, 150, center, radius, 1600);          // 600ms
  assert.equal(rep.hit, true);
  assert.equal(rep.timeToReachMs, 1000);
  assert.equal(rep.requiredAngle, hourToElevation(hour, "right"));
  assert.equal(ex.phase, PHASE.RETURN);
  assert.equal(ex.targetView(radius, 1700).state, "done");

  assert.equal(ex.readyForNext(10, 2000), false);  // still in the success flash
  assert.equal(ex.readyForNext(60, 2400), false);  // arm still up
  assert.equal(ex.readyForNext(10, 2400), true);   // arm lowered
  ex.start(2400);
  assert.notEqual(ex.hour, hour);                   // a new, different target
  assert.equal(ex.reps.length, 1);
});

test("miss after the time limit", () => {
  const ex = new ClockExercise("right", { timeoutMs: 5000, pickHour: () => 3 });
  ex.start(0);
  assert.equal(ex.update({ x: 0, y: 0 }, 40, shoulder, 300, 4000), null);
  const rep = ex.update({ x: 0, y: 0 }, 70, shoulder, 300, 5000);
  assert.equal(rep.hit, false);
  assert.equal(rep.timeToReachMs, null);
  assert.equal(rep.maxElevation, 70);
  assert.equal(ex.targetView(300, 5100).state, "miss");
});

test("safety net: after a repetition, if the arm is not detected as lowered within 5 seconds — move on", () => {
  assert.equal(RETURN_TIMEOUT_MS, 5000);
  const ex = new ClockExercise("right", { timeoutMs: 8000, pickHour: () => 3 });
  ex.start(0);
  ex.update({ x: 0, y: 0 }, 70, shoulder, 300, 8000);       // miss at 8 seconds
  assert.equal(ex.readyForNext(70, 9000), false);            // arm still up
  assert.equal(ex.readyForNext(70, 12999), false);           // not 5 seconds yet
  assert.equal(ex.readyForNext(70, 13000), true);            // 5 seconds → move on
  assert.equal(ex.returnTimedOut(13000), true);
  assert.equal(ex.readyForNext(Infinity, 13000), true);      // also when the arm is not detected at all
});

test("safety net leaves normal behaviour unchanged: arm lowered → continue at once", () => {
  const ex = new ClockExercise("right", { timeoutMs: 8000, pickHour: () => 3 });
  ex.start(0);
  ex.update({ x: 0, y: 0 }, 70, shoulder, 300, 8000);
  assert.equal(ex.readyForNext(10, 8800), true);
  assert.equal(ex.returnTimedOut(8800), false);
});

test("leaving the target resets the hold", () => {
  const ex = new ClockExercise("left", { holdMs: 600, random: () => 0.5 });
  ex.start(0);
  const radius = 300;
  const target = clockPosition(shoulder, radius, ex.hour);
  ex.update(target, 120, shoulder, radius, 100);
  ex.update({ x: 0, y: 0 }, 120, shoulder, radius, 400); // left
  assert.equal(ex.update(target, 120, shoulder, radius, 800), null);
  assert.equal(ex.update(target, 120, shoulder, radius, 1300), null);
  assert.ok(ex.update(target, 120, shoulder, radius, 1400).hit);
});

// --- Model A: full comparison with the backend's Python (golden) ---
// The golden file is generated from the real backend/ code (scripts/export_web_model.py).
const golden = JSON.parse(readFileSync(new URL("./golden/model_a_golden.json", import.meta.url), "utf8"));

test("number of states matches Python", () => {
  assert.equal(N_STATES, golden.nStates);
  assert.equal(N_ACTIONS, 7);
});

test("all 60 states: index, valid actions and next state — identical to Python", () => {
  for (const g of golden.states) {
    const s = g.levels;
    assert.equal(stateIndex(s), g.index);
    assert.deepEqual(validActions(s).map((a) => a.name), g.validActions);
    for (const [name, next] of Object.entries(g.next)) assert.deepEqual(applyAction(s, actionByName(name)), next);
  }
});

test("rule baseline proposes exactly what Python proposes", () => {
  for (const g of golden.states) {
    for (const [acc, expected] of Object.entries(g.ruleProposal)) {
      assert.equal(proposeRule(g.levels, Number(acc)).name, expected, `${JSON.stringify(g.levels)} @ ${acc}`);
    }
  }
});

test("an invalid action throws, and the safety gate replaces it with KEEP", () => {
  const corner = { target_angle_level: 0, target_zone_level: 0, repetitions_level: 0 };
  assert.throws(() => applyAction(corner, actionByName("DECREASE_ANGLE")));
  const g = safetyGate(corner, actionByName("DECREASE_ANGLE"));
  assert.equal(g.executed.name, "KEEP");
  assert.equal(g.overridden, true);
});

test("decision: proposal → safety → next state", () => {
  const r = decide(INITIAL_STATE, { accuracy: 1 });
  assert.equal(r.executed.name, "INCREASE_ANGLE");
  assert.equal(r.next.target_angle_level, INITIAL_STATE.target_angle_level + 1);
  assert.equal(decide(INITIAL_STATE, { accuracy: 0.75 }).executed.name, "KEEP");
  assert.equal(decide(INITIAL_STATE, { accuracy: 0.2 }).executed.name, "INCREASE_ZONE"); // larger zone = easier
});

test("D1 geometry: hour from angle, zone radius from the chord relation", () => {
  assert.equal(hourForAngle(90, "right"), 3);
  assert.equal(hourForAngle(30, "right"), 5);
  assert.equal(hourForAngle(150, "right"), 1);
  assert.equal(hourForAngle(90, "left"), 9);
  assert.equal(hourForAngle(30, "left"), 7);
  assert.equal(hourForAngle(150, "left"), 11);
  for (const side of ["right", "left"])
    for (let a = 0; a < 5; a++) {
      const s = { ...INITIAL_STATE, target_angle_level: a };
      assert.equal(hourToElevation(targetHour(s, side), side), angleDeg(s));
    }
  // values from EXERCISE_GEOMETRY.md §5.4: tau = 5, 10, 15 → r_z = 0.0872, 0.1743, 0.2611
  const rz = [0, 1, 2].map((z) => zoneRadiusFraction({ ...INITIAL_STATE, target_zone_level: z }).toFixed(4));
  assert.deepEqual(rz, ["0.0872", "0.1743", "0.2611"]);
});

test("saved state in an old format or missing → the starting state", () => {
  assert.deepEqual(normalizeState({ angleLevel: 3, zoneLevel: 1, repsLevel: 2 }), INITIAL_STATE);
  assert.deepEqual(normalizeState(undefined), INITIAL_STATE);
  assert.deepEqual(normalizeState({ target_angle_level: 4, target_zone_level: 0, repetitions_level: 3 }),
    { target_angle_level: 4, target_zone_level: 0, repetitions_level: 3 });
});

// --- Reward, Model B and Dyna-Q: comparison with Python (golden) ---
const close = (a, b, eps = 1e-12) => assert.ok(Math.abs(a - b) <= eps, `${a} ≉ ${b}`);

test("Reward: every golden case — identical to backend/reward/set_reward.py", () => {
  for (const c of golden.reward) {
    const r = rewardForStep(c.observation, c.outcome, undefined, { difficultyChanged: c.difficultyChanged });
    close(r.total, c.total);
    assert.deepEqual(r.missing, c.missing);
  }
});

test("Reward: an inconsistent observation throws (like InvalidObservationError)", () => {
  const ok = { requiredRepetitions: 5, completedRepetitions: 5, completed: true, earlyTermination: false, targetAccuracy: 1, movementQuality: null, completionTimeS: 10 };
  assert.throws(() => rewardForStep({ ...ok, completed: false }, "CONTINUE"));
  assert.throws(() => rewardForStep({ ...ok, targetAccuracy: 1.2 }, "CONTINUE"));
  assert.throws(() => rewardForStep(ok, "PATIENT_QUIT"));
});

test("Model B: performance level and state index — identical to Python", () => {
  for (const c of golden.performance) assert.equal(PERFORMANCE_LEVELS[performanceLevel(c.accuracy)], c.level);
  for (const c of golden.modelB) assert.equal(stateIndexB(c.levels, PERFORMANCE_LEVELS.indexOf(c.performance)), c.index);
  assert.equal(N_STATES_B, 180);
});

test("Dyna-Q: learning and planning trace — every Q value identical to backend/rl/dyna_q.py", () => {
  const g = golden.learning;
  const agent = new DynaQAgent({ nStates: g.nStates, nActions: g.nActions, learningRate: 0.1, discount: 0.9, planningSteps: 0, initialQ: 0 });
  for (const step of g.trace) {
    if (step.kind === "learn") agent.learn(step.s, step.a, step.r, step.s2, step.mask, { terminal: step.terminal, truncated: step.truncated });
    else agent.planPair(step.s, step.a);
    step.q.forEach((row, s) => row.forEach((v, a) => close(agent.q[s][a], v)));
  }
  assert.deepEqual(Array.from({ length: g.nStates }, (_, s) => agent.greedyAction(s, g.partMask)), g.greedyPartMask);
});

test("Dyna-Q: saving and loading (Firebase) restore the table and the model", () => {
  const agent = new DynaQAgent({ nStates: 4, nActions: 7, learningRate: 0.1, discount: 0.9, planningSteps: 3, random: () => 0.3 });
  agent.learn(0, 1, 2, 1, [true, true, false, true, false, true, false], { terminal: false, truncated: false });
  agent.learn(1, 0, -1, 2, null, { terminal: true, truncated: false });
  const back = DynaQAgent.fromJSON(JSON.parse(JSON.stringify(agent.toJSON())), { nStates: 4, nActions: 7, learningRate: 0.1, discount: 0.9, planningSteps: 3 });
  agent.q.forEach((row, s) => row.forEach((v, a) => close(back.q[s][a], v, 1e-6)));
  assert.deepEqual(back.observedPairs, agent.observedPairs);
  assert.equal(back.realSteps, 2);
});

test("Dyna-Q: never picks an action the mask forbids", () => {
  const agent = new DynaQAgent({ nStates: 1, nActions: 7, learningRate: 0.1, discount: 0.9, planningSteps: 0, random: Math.random });
  agent.q[0][2] = 100; // the most "valuable" action — but forbidden
  const mask = [true, true, false, true, false, true, false];
  for (let i = 0; i < 500; i++) assert.ok(mask[agent.selectAction(0, mask, 0.5).action]);
  assert.notEqual(agent.greedyAction(0, mask), 2);
});

const prior = JSON.parse(readFileSync(new URL("../js/model/dyna_q_prior.json", import.meta.url), "utf8"));
const obsFull = (d, hits) => observationOf({ difficulty: d, done: repsOf(d), hits, totalTimeMs: repsOf(d) * 3000 });

test("full session: 4 decisions, 4 learning steps; the last one continues into the next session (D-052)", () => {
  const agent = makeAgent(null, prior, () => 0.5);
  const s = new SessionLearner(agent, INITIAL_STATE, 5, 0);
  let d = { ...INITIAL_STATE };
  const decisions = [];
  for (let set = 1; set <= 5; set++) {
    const dec = s.afterSet(obsFull(d, repsOf(d)));
    if (set < 5) { assert.ok(dec); assert.ok(dec.next); d = dec.next; decisions.push(dec); } else assert.equal(dec, null);
  }
  assert.equal(decisions.length, 4);
  assert.equal(agent.realSteps, 4);
  assert.equal(s.log.at(-1).outcome, "SESSION_COMPLETED");
  const lastPair = agent.observedPairs.find(([st, a]) => st === s.log.at(-1).stateIndex && a === ACTIONS.findIndex((x) => x.name === s.log.at(-1).executed));
  const stored = agent.model.get(lastPair[0] * 1000 + lastPair[1]);
  assert.equal(stored.terminal, false);
  assert.equal(stored.truncated, true);
  assert.ok(stored.mask2 && stored.mask2.length === 7);
  assert.ok(agent.planningUpdates >= 4 * 100);
});

test("Model B reacts to performance: different state after a good set and after a failed set", () => {
  const agent = makeAgent(null, prior, () => 0.5);
  const good = new SessionLearner(agent, INITIAL_STATE, 5, 0).afterSet(obsFull(INITIAL_STATE, repsOf(INITIAL_STATE)));
  const bad = new SessionLearner(agent, INITIAL_STATE, 5, 0).afterSet(obsFull(INITIAL_STATE, 0));
  assert.equal(good.performance, "HIGH");
  assert.equal(bad.performance, "LOW");
  assert.notEqual(good.stateIndex, bad.stateIndex);
});

test("quitting midway: a terminal step with the quit penalty", () => {
  const agent = makeAgent(null, prior, () => 0.5);
  const s = new SessionLearner(agent, INITIAL_STATE, 5, 0);
  const dec = s.afterSet(obsFull(INITIAL_STATE, 4));
  s.quit(observationOf({ difficulty: dec.next, done: 1, hits: 0, totalTimeMs: 8000, quit: true }));
  assert.equal(s.log.at(-1).outcome, "PATIENT_QUIT");
  assert.ok(s.log.at(-1).reward < 0);
  assert.equal(agent.realSteps, 1);
});

// --- Safety guard (D-048): no harder action after a low-accuracy set ---
test("safety gate: permitted actions identical to Python's SafetyGate (360 cases)", () => {
  for (const c of golden.guard) {
    const mask = permittedMask(c.levels, c.accuracy);
    assert.deepEqual(mask.flatMap((m, i) => (m ? [i] : [])), c.permitted, JSON.stringify(c));
  }
});

test("spec test 3: after missed targets the trained agent never makes it harder (all 60 states, greedy and random)", () => {
  for (const epsilon of [0, 1]) {
    const agent = makeAgent(null, prior, Math.random);
    for (let s = 0; s < 60; s++) {
      const d = { target_angle_level: Math.floor(s / 12), target_zone_level: Math.floor(s / 4) % 3, repetitions_level: s % 4 };
      for (const hits of [0, 1, Math.floor(repsOf(d) * 0.59)]) {
        const dec = new SessionLearner(agent, d, 5, epsilon).afterSet(obsFull(d, hits));
        assert.ok(dec.executed.difficultyDirection <= 0, `${JSON.stringify(d)} hits ${hits}: ${dec.executed.name}`);
        assert.equal(dec.guardActive, true);
      }
    }
  }
});

test("D-055: after a very good set the trained agent never makes it easier (all 60 states, greedy and random)", () => {
  for (const epsilon of [0, 1]) {
    const agent = makeAgent(null, prior, Math.random);
    for (let s = 0; s < 60; s++) {
      const d = { target_angle_level: Math.floor(s / 12), target_zone_level: Math.floor(s / 4) % 3, repetitions_level: s % 4 };
      const n = repsOf(d);
      for (const hits of [n, Math.ceil(n * 0.9)]) {
        const dec = new SessionLearner(agent, d, 5, epsilon).afterSet(obsFull(d, hits));
        assert.ok(dec.executed.difficultyDirection >= 0, `${JSON.stringify(d)} hits ${hits}: ${dec.executed.name}`);
      }
    }
  }
});

test("high guard boundary: 0.8999 still allows easier actions, 0.9 does not", () => {
  const d = { ...INITIAL_STATE };
  assert.ok(permittedMask(d, 0.8999).some((m, i) => m && ACTIONS[i].difficultyDirection < 0));
  assert.ok(!permittedMask(d, 0.9).some((m, i) => m && ACTIONS[i].difficultyDirection < 0));
  assert.ok(permittedMask(d, 1)[KEEP.index]);
});

test("safety guard boundary: 60% accuracy is not low, so harder actions stay permitted", () => {
  const d = { ...INITIAL_STATE };
  assert.ok(permittedMask(d, 0.6).some((m, i) => m && ACTIONS[i].difficultyDirection > 0));
  assert.ok(!permittedMask(d, 0.5999).some((m, i) => m && ACTIONS[i].difficultyDirection > 0));
  assert.ok(permittedMask(d, 0)[KEEP.index]);
});

// --- Movement quality (compensation) ---
// An upright patient facing the camera: shoulders at y=400, hips at y=800, 200 px apart.
const upright = (o = {}) => ({
  visible: true,
  shoulder: { x: 600, y: 400 }, otherShoulder: { x: 400, y: 400 },
  hip: { x: 590, y: 800 }, otherHip: { x: 410, y: 800 }, ...o,
});
const leanBy = (deg) => { // rotate the upper body sideways around the mid-hips
  const r = (deg * Math.PI) / 180, base = upright(), c = { x: 500, y: 800 };
  const rot = (p) => ({ x: c.x + (p.x - c.x) * Math.cos(r) + (c.y - p.y) * Math.sin(r), y: c.y - ((c.y - p.y) * Math.cos(r) - (p.x - c.x) * Math.sin(r)) });
  return { ...base, shoulder: rot(base.shoulder), otherShoulder: rot(base.otherShoulder) };
};

test("trunk tilt: upright = 0°, a rotated upper body gives its angle", () => {
  const u = upright();
  near(trunkTiltDeg(u.shoulder, u.otherShoulder, u.hip, u.otherHip), 0, 1e-9);
  const l = leanBy(12);
  near(Math.abs(trunkTiltDeg(l.shoulder, l.otherShoulder, l.hip, l.otherHip)), 12, 1e-6);
});

test("shoulder rise is measured in shoulder widths", () => {
  near(shoulderRise({ x: 600, y: 360 }, { x: 400, y: 400 }), 40 / Math.hypot(200, 40), 1e-9);
  near(shoulderRise({ x: 600, y: 400 }, { x: 400, y: 400 }), 0, 1e-12);
});

test("repetition score: 1 within the ok band, 0 beyond, linear in between, the worst compensation decides", () => {
  assert.equal(repQuality(0, 0), 1);
  assert.equal(repQuality(QUALITY_CONFIG.leanOkDeg, QUALITY_CONFIG.hikeOk), 1);
  assert.equal(repQuality(QUALITY_CONFIG.leanZeroDeg, 0), 0);
  near(repQuality(12.5, 0), 0.5, 1e-12); // halfway between 5° and 20°
  near(repQuality(12.5, 0.25), Math.min(0.5, 0.25), 1e-12);
});

test("tracker: compares with the calibration posture, so a tilted phone is not compensation", () => {
  const t = new QualityTracker();
  for (let i = 0; i < 10; i++) t.addBaseline(leanBy(8)); // the phone is tilted 8°
  t.finishBaseline();
  t.update(leanBy(8), 1, 0);
  assert.equal(t.endRep(1), 1);
  t.update(leanBy(8 + 12.5), 2, 0);
  near(t.endRep(2), 0.5, 1e-6);
});

test("tracker: one spoken reminder per repetition, only for a lasting compensation", () => {
  const t = new QualityTracker();
  t.addBaseline(upright()); t.finishBaseline();
  assert.equal(t.update(leanBy(15), 1, 0).remind, null);   // just started
  assert.equal(t.update(leanBy(15), 1, 399).remind, null); // not yet 400 ms
  assert.equal(t.update(leanBy(15), 1, 400).remind, "Keep your body straight.");
  assert.equal(t.update(leanBy(15), 1, 900).remind, null); // already reminded
  const hike = upright({ shoulder: { x: 600, y: 330 } });
  t.update(hike, 2, 1000);
  assert.equal(t.update(hike, 2, 1400).remind, "Keep your shoulder down.");
});

test("tracker: nothing measured (no baseline or other side hidden) → null, and the set mean skips nulls", () => {
  const t = new QualityTracker();
  t.addBaseline(upright({ otherHip: { x: 410, y: 800, visibility: 0.1 } })); t.finishBaseline();
  t.update(upright(), 1, 0);
  assert.equal(t.endRep(1), null);
  assert.equal(setQuality([null, null]), null);
  near(setQuality([1, null, 0.5]), 0.75, 1e-12);
});

test("reward uses the measured movement quality", () => {
  const d = INITIAL_STATE, n = repsOf(d);
  const without = rewardForStep(observationOf({ difficulty: d, done: n, hits: n, totalTimeMs: n * 3000 }), "CONTINUE");
  const withQ = rewardForStep(observationOf({ difficulty: d, done: n, hits: n, totalTimeMs: n * 3000, quality: 0.8 }), "CONTINUE");
  near(withQ.total - without.total, 0.8, 1e-12);
  assert.ok(!withQ.missing.includes("movement_quality"));
});

// --- Positioning before calibration ---
// A portrait camera image 720×1280, fully visible; the bottom panel starts at y = 1000.
const VIS = { x: 0, y: 0, w: 720, h: 1280 };
const place = (cx, cy, r) => placementInstruction({ x: cx, y: cy }, r, 20, VIS, 1000);

test("positioning: a clock that fits → OK", () => {
  assert.equal(place(360, 500, 220), PLACEMENT.OK);
});

test("positioning: too big → step back, too small → step closer", () => {
  assert.equal(place(360, 500, 360), PLACEMENT.STEP_BACK);
  assert.equal(place(360, 500, 120), PLACEMENT.STEP_CLOSER);
});

test("positioning: the screen is a mirror — cut on the screen's right → move to YOUR left", () => {
  assert.equal(place(560, 500, 220), PLACEMENT.MOVE_LEFT);
  assert.equal(place(160, 500, 220), PLACEMENT.MOVE_RIGHT);
});

test("positioning: the lowest target must stay above the bottom panel", () => {
  // bottom = cy + 0.866·r + pad; with r = 220 and cy = 850 it reaches 1060 > 1000
  assert.equal(place(360, 850, 220), PLACEMENT.STEP_BACK);
  assert.equal(place(360, 850, 160), PLACEMENT.CENTER); // already small: the phone must be adjusted
  assert.equal(place(360, 150, 160), PLACEMENT.CENTER);  // top of the clock cut off
});

test("positioning: every instruction has a spoken text", () => {
  for (const p of Object.values(PLACEMENT)) assert.ok(PLACEMENT_TEXT[p]);
});

test("positioning: calibration may start only after the spot holds for 500 ms", () => {
  const t = new PlacementTracker();
  assert.equal(t.update(PLACEMENT.STEP_BACK, 0).ready, false);
  assert.equal(t.update(PLACEMENT.OK, 100).changed, true);
  assert.equal(t.update(PLACEMENT.OK, 599).ready, false);
  assert.equal(t.update(PLACEMENT.OK, 600).ready, true);
  assert.equal(t.update(PLACEMENT.MOVE_LEFT, 700).ready, false); // moved away → start over
  t.update(PLACEMENT.OK, 800);
  assert.equal(t.update(PLACEMENT.OK, 1200).ready, false);
});

// --- Demo mode ---
test("demo: 3 sessions × 5 sets, reproducible with the same seed, difficulty carried over", () => {
  const a = runDemo(prior, "advanced", { sessions: 3, seed: 42 });
  const b = runDemo(prior, "advanced", { sessions: 3, seed: 42 });
  assert.equal(a.length, 15);
  assert.deepEqual(a.map((e) => [e.hits, e.label]), b.map((e) => [e.hits, e.label]));
  for (let i = 1; i < a.length; i++) {
    const prev = a[i - 1];
    const expected = prev.decision ? prev.decision.next : prev.difficulty; // last set of a session → next session starts there
    assert.deepEqual(a[i].difficulty, expected);
  }
});

test("demo: the agent's choices respect both direction guards for every demo patient", () => {
  for (const key of Object.keys(DEMO_PROFILES)) {
    for (const e of runDemo(prior, key, { sessions: 3, seed: 3 })) {
      if (!e.decision) continue;
      const dir = e.decision.executed.difficultyDirection;
      if (e.accuracy < 0.6) assert.ok(dir <= 0, `${key}: harder after ${e.accuracy}`);
      if (e.accuracy >= 0.9) assert.ok(dir >= 0, `${key}: easier after ${e.accuracy}`);
    }
  }
});

test("demo: difficulty index matches the backend's definition (0 easiest, 1 hardest)", () => {
  assert.equal(difficultyIndex({ target_angle_level: 0, target_zone_level: 2, repetitions_level: 0 }), 0);
  assert.equal(difficultyIndex({ target_angle_level: 4, target_zone_level: 0, repetitions_level: 3 }), 1);
  near(difficultyIndex(INITIAL_STATE), (2 / 4 + 1 / 2 + 1 / 3) / 3, 1e-12);
});

// --- Agent decisions view (physiotherapist) ---
const D0 = { target_angle_level: 2, target_zone_level: 1, repetitions_level: 1 };
const sampleSession = (o = {}) => ({
  date: "2026-12-10T10:00:00Z", completed: true,
  setResults: [{ difficulty: D0, reps: 5, hits: 5, quality: 0.9 }, { difficulty: { ...D0, target_zone_level: 0 }, reps: 5, hits: 2, quality: null }],
  decisions: [{ policy: "dyna-q (model B)", executed: "DECREASE_ZONE", reason: "You reached 100%…", overridden: false, guardActive: false, highGuardActive: true, explored: false }],
  ...o,
});

test("decisions: one row per set, with the decision taken after it", () => {
  const rows = sessionRows(sampleSession());
  assert.equal(rows.length, 2);
  assert.equal(rows[0].label, "up to 90° · ±10° · 5 reps");
  assert.equal(rows[0].pct, 100);
  assert.equal(rows[0].quality, 90);
  assert.equal(rows[0].decision.text, "Smaller target zone");
  assert.equal(rows[0].decision.direction, 1);
  assert.equal(rows[0].decision.safety, true); // the high-accuracy guard was active
  assert.deepEqual(rows[0].decision.rules, ["No-easier rule"]);
  assert.equal(rows[0].decision.overridden, false);
  assert.equal(rows[1].decision, null);
});

test("decisions: summary counts directions and safety-rule cases", () => {
  const t = decisionSummary([sampleSession(), sampleSession()]);
  assert.deepEqual(t, { decisions: 2, harder: 2, easier: 0, same: 0, safety: 2, explored: 0 });
});

test("decisions: saved text is escaped, and old sessions without decisions still render", () => {
  const html = decisionsHtml([sampleSession({ decisions: [{ executed: "KEEP", reason: "<img src=x onerror=alert(1)>" }] })]);
  assert.ok(!html.includes("<img"));
  assert.ok(html.includes("&lt;img"));
  const old = decisionsHtml([{ date: "2026-12-01T10:00:00Z", setResults: [{ difficulty: { level: 2 }, reps: 5, hits: 3 }] }]);
  assert.ok(old.includes("Set 1"));
  assert.equal(decisionsHtml([]).includes("No sessions"), true);
});

// --- Robustness ---
test("offline save: settle reports 'saved', 'pending' after the time limit, and passes a failure on", async () => {
  assert.equal(await settle(Promise.resolve(1), 50), "saved");
  assert.equal(await settle(new Promise(() => {}), 20), "pending"); // offline: never confirmed
  await assert.rejects(settle(Promise.reject(new Error("denied")), 50), /denied/);
});

test("service worker keeps a copy of every app file", () => {
  const sw = readFileSync(new URL("../sw.js", import.meta.url), "utf8");
  const dir = new URL("../js/", import.meta.url);
  const files = [...readdirSync(dir).filter((f) => f.endsWith(".js")).map((f) => `./js/${f}`),
    ...readdirSync(new URL("model/", dir)).map((f) => `./js/model/${f}`)];
  for (const f of files) assert.ok(sw.includes(`"${f}"`), `${f} is missing from sw.js APP_FILES`);
});

// --- Trial measurements and export ---
test("frame stats: mean, 95th percentile and detection rate", () => {
  const f = new FrameStats();
  for (let i = 1; i <= 100; i++) f.add(i, i % 10 !== 0); // 1..100 ms, every tenth frame without the arm
  const s = f.summary();
  assert.equal(s.frames, 100);
  assert.equal(s.detectionRate, 0.9);
  assert.equal(s.meanMs, 50.5);
  assert.equal(s.p95Ms, 95);
  assert.equal(new FrameStats().summary().meanMs, null);
});

test("accuracy capture: median angle of the last second of detected frames", () => {
  const samples = [
    { t: -1, angle: 10, visible: true, tookMs: 20 },     // older than 3 s → in neither window
    { t: 2100, angle: 88, visible: true, tookMs: 30 },
    { t: 2400, angle: null, visible: false, tookMs: 30 },
    { t: 2700, angle: 90, visible: true, tookMs: 30 },
    { t: 2900, angle: 200, visible: true, tookMs: 30 },  // an outlier: the median ignores it
  ];
  const c = captureFrom(samples, 3000);
  assert.equal(c.appAngle, 90);
  assert.equal(c.frames, 4);            // frames in the last 3 s
  assert.equal(c.detectionRate, 0.75);
  assert.equal(c.meanMs, 30);
  assert.equal(captureFrom([], 0).appAngle, null);
});

test("sessions CSV: one row per set, quoted text, decisions and performance", () => {
  const csv = sessionsCsv([{
    date: "2026-12-12T10:00:00Z", side: "right", completed: true, perf: { frames: 900, detectionRate: 0.97, meanMs: 31.2, p95Ms: 48 },
    setResults: [{ difficulty: D0, reps: 5, hits: 4, avgTimeMs: 2500, maxAngle: 92.34, quality: 0.8 }, { difficulty: D0, reps: 5, hits: 5 }],
    decisions: [{ executed: "KEEP", reason: 'You reached 80%, "medium"', guardActive: false, highGuardActive: false, explored: false }],
  }], "P1");
  const lines = csv.trim().split("\r\n");
  assert.equal(lines.length, 3);
  assert.equal(lines[0].split(",").length, SESSION_COLUMNS.length);
  assert.ok(lines[1].startsWith("P1,2026-12-12T10:00:00Z,right,yes,1,90,10,5,4,0.8,2.5,92.3,0.8,KEEP,"));
  assert.ok(lines[1].includes('"You reached 80%, ""medium"""'));
  assert.ok(lines[1].endsWith(",900,0.97,31.2,48"));
  assert.ok(lines[2].includes(",2,90,10,5,5,1,"));
});

test("measurements CSV: the error is app minus goniometer", () => {
  const csv = measurementsCsv([{ participant: "P2", time: "t", arm: "left", lighting: "Dim", position: "120°", appAngle: 116.4, goniometer: 120, frames: 80, detectionRate: 1, meanMs: 25 }]);
  assert.ok(csv.split("\r\n")[1].startsWith("P2,t,left,Dim,120°,116.4,120,-3.6,80,1,25"));
  assert.equal(fileSlug("Dana Levi"), "Dana-Levi");
});

// --- Mixed targets (D-098) ---
test("mixed targets: the angle of every repetition is identical to Python (all levels and repetition counts)", () => {
  for (const c of golden.repetitionAngles) {
    const st = { target_angle_level: c.angleLevel, target_zone_level: 1, repetitions_level: MODEL_A.repetitionCounts.indexOf(c.repetitions) };
    assert.deepEqual(repetitionAngles(st), c.angles);
  }
});

test("mixed targets: the level's angle is the hardest target and appears in at least half the repetitions", () => {
  for (let a = 0; a < 5; a++) for (let r = 0; r < 4; r++) {
    const st = { target_angle_level: a, target_zone_level: 1, repetitions_level: r };
    const angles = repetitionAngles(st), top = angleDeg(st);
    assert.ok(angles.every((x) => x <= top));
    assert.ok(angles.filter((x) => x === top).length >= Math.ceil(angles.length / 2));
    if (a > 0) assert.ok(new Set(angles).size > 1, "a mix when lower angles exist");
  }
});

test("mixed targets: the exercise asks each repetition's own target, in order", () => {
  const st = { target_angle_level: 3, target_zone_level: 1, repetitions_level: 1 }; // up to 120°, 5 reps
  const angles = repetitionAngles(st);
  const ex = new ClockExercise("right", { pickHour: (prev, done) => hourForAngle(angles[Math.min(done, angles.length - 1)], "right") });
  const hours = [];
  for (let k = 0; k < angles.length; k++) { ex.start(k * 1000); hours.push(ex.hour); ex.reps.push({}); }
  assert.deepEqual(hours, [2, 3, 2, 4, 2]); // 120°, 90°, 120°, 60°, 120° on the right side
});

// --- Progression rule (D-099) ---
test("progression: the agent's choice set is identical to Python (300 cases)", () => {
  for (const c of golden.progression) {
    const m = choiceMask(c.levels, c.accuracy, c.streak);
    assert.deepEqual(m.flatMap((x, i) => (x ? [i] : [])), c.allowed, JSON.stringify(c));
  }
});

test("progression: after two very good sets in a row the next set is harder; one good set is not enough", () => {
  const agent = makeAgent(null, prior, () => 0.5);
  const s = new SessionLearner(agent, INITIAL_STATE, 5, 0);
  let d = { ...INITIAL_STATE };
  const first = s.afterSet(obsFull(d, repsOf(d)));       // streak 1
  assert.equal(first.progression, false);
  d = first.next;
  const second = s.afterSet(obsFull(d, repsOf(d)));      // streak 2 → must be harder
  assert.equal(second.progression || second.executed.difficultyDirection > 0, true);
  assert.ok(second.executed.difficultyDirection > 0);
  d = second.next;
  const third = s.afterSet(obsFull(d, Math.floor(repsOf(d) * 0.7))); // a medium set resets the streak
  assert.equal(s.highStreak, 0);
  assert.equal(third.progression, false);
});

test("progression: at the hardest level KEEP stays possible (the safety fallback)", () => {
  const top = { target_angle_level: 4, target_zone_level: 0, repetitions_level: 3 };
  const m = choiceMask(top, 1, 5);
  assert.ok(m[KEEP.index]);
});

test("physiotherapist code: normalisation", () => {
  // the function doesn't depend on Firebase, so a copy of it is tested
  const normalizeCode = (raw) => {
    const s = String(raw || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    return s.length === 6 ? s.slice(0, 3) + "-" + s.slice(3) : null;
  };
  assert.equal(normalizeCode("k7p2qx"), "K7P-2QX");
  assert.equal(normalizeCode(" K7P-2QX "), "K7P-2QX");
  assert.equal(normalizeCode("K7P"), null);
});

test("'last trained' text", () => {
  const today = new Date(2026, 11, 5, 20);
  assert.equal(lastTrainedText([], today), "Not trained yet");
  assert.equal(lastTrainedText([{ date: new Date(2026, 11, 5, 9).toISOString() }], today), "Trained today");
  assert.equal(lastTrainedText([{ date: new Date(2026, 11, 4, 9).toISOString() }], today), "Last: yesterday");
  assert.equal(lastTrainedText([{ date: new Date(2026, 11, 1, 9).toISOString() }], today), "Last: 4 days ago");
});

// --- AUD-001 regressions (INT-001W) ---
// A session as main.js builds it, with the real agent (seeded random) and the real set bookkeeping.
const newSession = (learner = new SessionLearner(makeAgent(null, prior, () => 0.5), INITIAL_STATE, 5, 0)) =>
  ({ learner, difficulty: { ...INITIAL_STATE }, sets: [], decisions: [] });
// Statistics of a set as main.js collects them (all repetitions done when done === target).
const statsOf = (d, done, hits) => ({
  target: repsOf(d), done, hits, times: Array(hits).fill(2000), maxAngle: 95,
  totalMs: hits * 2000 + (done - hits) * 8000, qualities: Array(done).fill(0.9),
});

test("F-01 root cause: a quit observation of a full set is rejected by the reward (why the full set must be closed first)", () => {
  const s = new SessionLearner(makeAgent(null, prior, () => 0.5), INITIAL_STATE, 5, 0);
  const dec = s.afterSet(obsFull(INITIAL_STATE, repsOf(INITIAL_STATE)));
  const n = repsOf(dec.next);
  assert.throws(() => s.quit(observationOf({ difficulty: dec.next, done: n, hits: n, totalTimeMs: 12000, quality: 0.9, quit: true })), /earlyTermination/);
});

test("F-01: ending right after the last repetition of a set closes it as completed, then records the quit", () => {
  const ses = newSession();
  closeSet(ses, statsOf(ses.difficulty, repsOf(ses.difficulty), repsOf(ses.difficulty)), 5); // set 1, closed normally
  const full = statsOf(ses.difficulty, repsOf(ses.difficulty), repsOf(ses.difficulty));       // set 2: full, arm not lowered yet
  assert.equal(isFullUnclosedSet(full), true);
  assert.equal(savedSetCount(ses, full), 2);
  const r = endSessionEarly(ses, full, 5);
  assert.equal(r.learningError, null);
  assert.equal(r.closedFullSet, true);
  assert.equal(r.finishedAll, false);
  assert.equal(ses.sets.length, 2);                 // the full set is saved
  assert.equal(ses.sets[1].reps, full.target);
  assert.equal(full.ended, true);
  assert.deepEqual(ses.learner.log.map((x) => x.outcome), ["CONTINUE", "PATIENT_QUIT"]);
  assert.ok(ses.learner.log.at(-1).reward < 0);
  assert.equal(ses.learner.agent.realSteps, 2);
  assert.equal(ses.decisions.length, 2);
});

test("F-01: ending after the last repetition of the LAST set completes the session (no quit)", () => {
  const ses = newSession();
  for (let set = 1; set <= 4; set++) closeSet(ses, statsOf(ses.difficulty, repsOf(ses.difficulty), repsOf(ses.difficulty)), 5);
  const full = statsOf(ses.difficulty, repsOf(ses.difficulty), repsOf(ses.difficulty));
  const r = endSessionEarly(ses, full, 5);
  assert.equal(r.learningError, null);
  assert.equal(r.finishedAll, true);
  assert.equal(ses.sets.length, 5);
  assert.equal(ses.decisions.length, 4);
  assert.equal(ses.learner.log.at(-1).outcome, "SESSION_COMPLETED");
  assert.ok(!ses.learner.log.some((x) => x.outcome === "PATIENT_QUIT"));
});

test("F-01: a set that is not full still ends as before (partial observation, PATIENT_QUIT, not saved as a set)", () => {
  const ses = newSession();
  closeSet(ses, statsOf(ses.difficulty, repsOf(ses.difficulty), repsOf(ses.difficulty)), 5);
  const partial = statsOf(ses.difficulty, 1, 0);
  assert.equal(isFullUnclosedSet(partial), false);
  const r = endSessionEarly(ses, partial, 5);
  assert.equal(r.learningError, null);
  assert.equal(r.closedFullSet, false);
  assert.equal(ses.sets.length, 1);
  assert.equal(ses.learner.log.at(-1).outcome, "PATIENT_QUIT");
  // quitting on the rest screen (the set already closed) uses a 0-repetition observation
  const rest = newSession();
  const closed = statsOf(rest.difficulty, repsOf(rest.difficulty), 4);
  closeSet(rest, closed, 5);
  assert.equal(endSessionEarly(rest, closed, 5).learningError, null);
  assert.equal(rest.learner.log.at(-1).outcome, "PATIENT_QUIT");
});

test("F-01: a learning error never escapes, so the session is still saved", () => {
  const throwing = { afterSet: () => null, quit: () => { throw new Error("boom"); } };
  const ses = { learner: throwing, difficulty: { ...INITIAL_STATE }, sets: [{ reps: 5, hits: 5 }], decisions: [] };
  const r = endSessionEarly(ses, statsOf(INITIAL_STATE, 1, 1), 5);
  assert.match(String(r.learningError), /boom/);
  assert.equal(ses.sets.length, 1);
});

test("F-01: the first set full but not closed counts as a saved set; the rule baseline also closes it", () => {
  const ses = { learner: null, difficulty: { ...INITIAL_STATE }, sets: [], decisions: [] };
  const full = statsOf(INITIAL_STATE, repsOf(INITIAL_STATE), repsOf(INITIAL_STATE));
  assert.equal(savedSetCount(ses, full), 1);
  assert.equal(savedSetCount(ses, statsOf(INITIAL_STATE, 2, 2)), 0);
  assert.equal(savedSetCount(ses, null), 0);
  const r = endSessionEarly(ses, full, 5);
  assert.equal(r.learningError, null);
  assert.equal(ses.sets.length, 1);
  assert.equal(ses.decisions[0].executed.name, "INCREASE_ANGLE"); // rule baseline after 100%
});

test("closeSet stores the same set result main.js always saved", () => {
  const ses = newSession();
  const st = statsOf(INITIAL_STATE, 5, 4);
  const { result, before, decision } = closeSet(ses, st, 5);
  assert.deepEqual(before, INITIAL_STATE);
  assert.deepEqual(result, {
    difficulty: { ...INITIAL_STATE }, reps: 5, hits: 4, successRate: 0.8, avgTimeMs: 2000, maxAngle: 95,
    totalTimeMs: 4 * 2000 + 8000, quality: 0.9,
  });
  assert.ok(decision);
  assert.deepEqual(ses.difficulty, decision.next);
});

test("F-02: the rest countdown does not move while the app is hidden, so no set starts while the patient is away", () => {
  const c = new RestCountdown(30);
  for (let i = 0; i < 29; i++) assert.equal(c.tick(false), false);
  assert.equal(c.left, 1);
  for (let i = 0; i < 1000; i++) assert.equal(c.tick(true), false); // away for a long time
  assert.equal(c.left, 1);
  assert.equal(c.tick(false), true); // back: the last second runs out only now
  assert.equal(c.left, 0);
});

const EVIL = "<img src=x onerror=alert(document.domain)>";
test("F-03: patient-controlled session fields never reach the progress or decisions HTML as markup", () => {
  const evil = {
    date: EVIL, side: "right", durationSec: EVIL, sets: EVIL, successRate: EVIL, maxAngle: EVIL, level: EVIL,
    setResults: [{ hits: EVIL, reps: EVIL, quality: EVIL, difficulty: EVIL }], decisions: [{ executed: EVIL, reason: EVIL, policy: EVIL }],
  };
  const el = { innerHTML: "" };
  renderProgressInto(el, [evil, { ...evil }]);
  assert.ok(!el.innerHTML.includes("<img"), "progress view contains raw markup");
  const html = decisionsHtml([evil]);
  assert.ok(!html.includes("<img"), "decisions view contains raw markup");
  // malformed lists do not break the view
  assert.ok(decisionsHtml([{ date: "2026-12-01T10:00:00Z", setResults: EVIL, decisions: EVIL }]).includes("0 sets"));
});

test("F-03: valid sessions render the same values as before", () => {
  const today = new Date(2026, 11, 20, 12);
  const s1 = { date: new Date(2026, 11, 18, 10).toISOString(), durationSec: 125, sets: 5, successRate: 0.8, maxAngle: 90, level: 3 };
  const s2 = { date: new Date(2026, 11, 20, 10).toISOString(), durationSec: 61, sets: 4, successRate: 0.6, maxAngle: 102, level: 4 };
  const el = { innerHTML: "" };
  renderProgressInto(el, [s1, s2], today);
  for (const text of ["2:05 · 5 sets · Level 3", "1:01 · 4 sets · Level 4", ">102°<", "+12° since first session", ">70%<", "3 → 4", "80% success"])
    assert.ok(el.innerHTML.includes(text), `missing ${text}`);
  const rows = sessionRows(sampleSession());
  assert.equal(rows[0].hits, 5);
  assert.ok(decisionsHtml([sampleSession()]).includes("5 of 5 targets · 100% · quality 90%"));
});

test("S-01: an agent that could not be read is not overwritten at the end of the session", async () => {
  const failed = await loadSavedAgent(async () => { throw new Error("offline"); });
  assert.equal(failed.loadFailed, true);
  assert.equal(failed.saved, null);
  const none = await loadSavedAgent(async () => null); // a new patient: no agent yet
  assert.equal(none.loadFailed, false);
  const learner = new SessionLearner(makeAgent(null, prior, () => 0.5), INITIAL_STATE, 5, 0);
  assert.equal(agentToSave({ learner, agentLoadFailed: true }), null);
  const json = agentToSave({ learner, agentLoadFailed: false });
  assert.equal(json.q.length, N_STATES_B * N_ACTIONS);
  assert.equal(agentToSave({ learner: null, agentLoadFailed: false }), null);
});

test("S-04: CSV text cells that start like a formula stay text; numbers stay numbers", () => {
  const csv = sessionsCsv([{
    date: "2026-12-12T10:00:00Z", side: "right", completed: true,
    setResults: [{ difficulty: D0, reps: 5, hits: 4 }],
    decisions: [{ executed: "@SUM(A1)", reason: "+1, -1" }],
  }], "=HYPERLINK(\"http://x\")");
  const line = csv.split("\r\n")[1];
  assert.ok(line.startsWith(`"'=HYPERLINK(""http://x"")",`), line);
  assert.ok(line.includes(",'@SUM(A1),\"'+1, -1\","), line);
  const m = measurementsCsv([{ participant: "-P3", time: "\tt", arm: "left", lighting: "Dim", position: "90°", appAngle: 85, goniometer: 90, frames: 10, detectionRate: 1, meanMs: -0 }]);
  assert.ok(m.split("\r\n")[1].startsWith("'-P3,'\tt,left,Dim,90°,85,90,-5,10,1,0"), m);
});

test("INT-001W R-2: a stored session whose setResults or decisions is not an array adds no rows and does not throw", () => {
  const valid = {
    date: "2026-12-12T10:00:00Z", side: "right", completed: true,
    setResults: [{ difficulty: D0, reps: 5, hits: 4 }], decisions: [{ executed: "keep", reason: "ok" }],
  };
  const damaged = [{}, "abc", 5, true].map((setResults, k) => ({ date: `2026-12-1${k}T09:00:00Z`, side: "left", setResults }));
  const noDecisions = { date: "2026-12-13T10:00:00Z", side: "left", setResults: [{ difficulty: D0, reps: 5, hits: 5 }], decisions: { 0: { executed: "x" } } };
  const csv = sessionsCsv([...damaged, valid, noDecisions], "P1");
  const lines = csv.split("\r\n").filter((l) => l);
  assert.equal(lines.length, 3, csv); // header + the valid session's set + the set of the session with damaged decisions
  assert.ok(lines[1].includes(",keep,ok,"), lines[1]);
  const cols = lines[2].split(",");
  assert.equal(cols[SESSION_COLUMNS.indexOf("decision")], "", lines[2]);
  assert.equal(cols[SESSION_COLUMNS.indexOf("hits")], "5", lines[2]);
});

for (const [name, fn] of tests) {
  await fn();
  passed++;
  console.log("✓", name);
}
console.log(`\nAll ${passed} tests passed ✔`);
