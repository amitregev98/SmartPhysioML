// =====================================================================
// INT-001W independent review tests (Reviewer). Run:
//   node tests/review/int001w_web.test.mjs
// Optional environment variables (used once during the review, not by the pytest wrapper):
//   INT001W_JS_DIR    directory of the web modules to test (default: docs/js of this checkout)
//   INT001W_MAIN_DIR  directory holding the audited baseline's docs/js; when set, valid-data rendering of
//                     progress.js / decisions.js / export.js is compared byte for byte with the baseline.
// Expected behaviour is derived from AUD-001/REVIEW.md, D-047.4, D-059, D-060.3 and from main's endSet /
// finishSession code (copied below as reference oracles), not from the new implementation.
// =====================================================================
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { dirname, join, relative, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "..", "..");
const JS = resolve(process.env.INT001W_JS_DIR || join(ROOT, "docs", "js"));
const MAIN = process.env.INT001W_MAIN_DIR ? resolve(process.env.INT001W_MAIN_DIR) : null;
const mod = (dir, name) => import(pathToFileURL(join(dir, name)).href);

const { observationOf, SessionLearner, makeAgent } = await mod(JS, "learner.js");
const { decide } = await mod(JS, "adapt.js");
const { setQuality } = await mod(JS, "quality.js");
const { INITIAL_STATE, repsOf } = await mod(JS, "difficulty.js");
const progress = await mod(JS, "progress.js");
const decisions = await mod(JS, "decisions.js");
const exporter = await mod(JS, "export.js");
let session = null;
try { session = await mod(JS, "session.js"); } catch (err) { session = null; }
const prior = JSON.parse(readFileSync(join(JS, "model", "dyna_q_prior.json"), "utf8"));

const tests = [];
const test = (name, fn) => tests.push([name, fn]);
const needSession = () => assert.ok(session, "docs/js/session.js is missing (pre-fix code)");

// Seeded PRNG (mulberry32) so every run is reproducible.
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const SETS = 5;
const ZERO = { done: 0, hits: 0, totalMs: 0, qualities: [] };
const newLearner = (seed) => new SessionLearner(makeAgent(null, prior, rng(seed)), INITIAL_STATE, SETS);
const newSession = (learner) => ({ learner, difficulty: { ...INITIAL_STATE }, sets: [], decisions: [] });
function randomStats(d, r, { full = true } = {}) {
  const target = repsOf(d);
  const done = full ? target : Math.floor(r() * target); // not full: 0..target-1
  const hits = Math.floor(r() * (done + 1));
  return {
    target, done, hits,
    times: Array.from({ length: hits }, () => 500 + Math.round(r() * 7000)),
    maxAngle: 60 + Math.round(r() * 120),
    totalMs: Math.round(r() * 60000),
    qualities: Array.from({ length: done }, () => (r() < 0.2 ? null : r())),
  };
}

// ---- Reference oracles: main's code (0f1b6f4) with `state.` replaced by parameters ----
function mainEndSet(ses, s) { // docs/js/main.js endSet() on main
  const d = ses.difficulty;
  const result = {
    difficulty: { ...d }, reps: s.done, hits: s.hits,
    successRate: s.done ? s.hits / s.done : 0,
    avgTimeMs: s.times.length ? s.times.reduce((a, b) => a + b, 0) / s.times.length : null,
    maxAngle: s.maxAngle, totalTimeMs: s.totalMs, quality: setQuality(s.qualities),
  };
  ses.sets.push(result);
  s.ended = true;
  const learner = ses.learner;
  let decision;
  if (learner) decision = learner.afterSet(observationOf({ difficulty: d, done: s.done, hits: s.hits, totalTimeMs: s.totalMs, quality: result.quality }));
  else if (ses.sets.length < SETS) decision = decide(d, { accuracy: result.successRate });
  if (!decision) return { result, before: d, decision: null };
  ses.decisions.push(decision);
  ses.difficulty = decision.next;
  return { result, before: d, decision };
}
function mainQuitLearning(ses, stats) { // the learning part of finishSession({quit:true}) on main
  const partial = stats && !stats.ended ? stats : null;
  if (ses.sets.length === 0) return;
  const finishedAll = ses.sets.length >= SETS;
  if (!finishedAll && ses.learner) {
    const p = partial || ZERO;
    ses.learner.quit(observationOf({ difficulty: ses.difficulty, done: p.done, hits: p.hits, totalTimeMs: p.totalMs, quality: setQuality(p.qualities), quit: true }));
  }
}
const snapshot = (ses) => JSON.parse(JSON.stringify({
  sets: ses.sets, decisions: ses.decisions, difficulty: ses.difficulty,
  log: ses.learner ? ses.learner.log : null, agent: ses.learner ? ses.learner.agent.toJSON() : null,
}));

// ---------------------------------------------------------------- closeSet == main endSet
test("closeSet is behaviour-identical to main's endSet (Dyna-Q, 60 seeded sessions, every field, log and Q-table)", () => {
  needSession();
  for (let seed = 1; seed <= 60; seed++) {
    const a = newSession(newLearner(seed)), b = newSession(newLearner(seed));
    const ra = rng(1000 + seed), rb = rng(1000 + seed);
    for (let k = 1; k <= SETS; k++) {
      const sa = randomStats(a.difficulty, ra), sb = randomStats(b.difficulty, rb);
      const oa = mainEndSet(a, sa);
      const ob = session.closeSet(b, sb, SETS);
      assert.deepEqual(JSON.parse(JSON.stringify(ob)), JSON.parse(JSON.stringify(oa)), `seed ${seed} set ${k}`);
      assert.equal(sb.ended, true);
      assert.equal(ob.decision === null, k === SETS, "decision is null exactly after the last set");
    }
    assert.deepEqual(snapshot(b), snapshot(a), `seed ${seed}`);
  }
});

test("closeSet is behaviour-identical to main's endSet (rule baseline, no learner)", () => {
  needSession();
  for (let seed = 1; seed <= 40; seed++) {
    const a = newSession(null), b = newSession(null);
    const ra = rng(seed), rb = rng(seed);
    for (let k = 1; k <= SETS; k++) {
      const oa = mainEndSet(a, randomStats(a.difficulty, ra));
      const ob = session.closeSet(b, randomStats(b.difficulty, rb), SETS);
      assert.deepEqual(ob, oa);
    }
    assert.deepEqual(snapshot(b), snapshot(a));
    assert.equal(b.decisions.length, SETS - 1);
  }
});

// ---------------------------------------------------------------- F-01
test("F-01 AUD-001 reproduction: main's finishSession throws on a full unclosed set; endSessionEarly does not", () => {
  needSession();
  // AUD-001 reproduction: set 1 closed with 4 of 5, then the next set full (done === target) but not closed.
  const mk = () => {
    const ses = newSession(newLearner(7));
    session.closeSet(ses, { target: 5, done: 5, hits: 4, times: [1, 1, 1, 1], maxAngle: 90, totalMs: 20000, qualities: [] }, SETS);
    const n = repsOf(ses.difficulty);
    return { ses, full: { target: n, done: n, hits: n, times: Array(n).fill(2000), maxAngle: 95, totalMs: 12000, qualities: Array(n).fill(0.9) } };
  };
  const old = mk();
  assert.throws(() => mainQuitLearning(old.ses, old.full), /earlyTermination/, "the pre-fix path must throw (root cause)");
  const fresh = mk();
  const r = session.endSessionEarly(fresh.ses, fresh.full, SETS);
  assert.equal(r.learningError, null);
  assert.equal(r.closedFullSet, true);
  assert.equal(r.finishedAll, false);
  assert.equal(fresh.ses.sets.length, 2);
  assert.deepEqual(fresh.ses.learner.log.map((x) => x.outcome), ["CONTINUE", "PATIENT_QUIT"]);
});

test("F-01: full unclosed set at every position k=1..5 (Dyna-Q and rule baseline): saved, quit only if sets remain", () => {
  needSession();
  for (const withAgent of [true, false]) {
    for (let k = 1; k <= SETS; k++) {
      for (let seed = 1; seed <= 10; seed++) {
        const r = rng(seed * 31 + k);
        const ses = newSession(withAgent ? newLearner(seed) : null);
        for (let i = 1; i < k; i++) session.closeSet(ses, randomStats(ses.difficulty, r), SETS);
        const full = randomStats(ses.difficulty, r);
        assert.equal(session.savedSetCount(ses, full), k);
        const res = session.endSessionEarly(ses, full, SETS);
        assert.equal(res.learningError, null, `k=${k}`);
        assert.equal(ses.sets.length, k);
        assert.equal(full.ended, true);
        assert.equal(res.finishedAll, k === SETS);
        assert.equal(ses.decisions.length, Math.min(k, SETS - 1));
        if (withAgent) {
          const outcomes = ses.learner.log.map((x) => x.outcome);
          if (k === SETS) {
            assert.ok(!outcomes.includes("PATIENT_QUIT"));
            assert.equal(outcomes.at(-1), "SESSION_COMPLETED");
          } else {
            assert.equal(outcomes.at(-1), "PATIENT_QUIT");
            assert.equal(outcomes.filter((o) => o === "PATIENT_QUIT").length, 1);
            assert.ok(ses.learner.log.at(-1).reward < 0, "quit penalty");
          }
        }
        // once closed, the same stats are not counted twice
        assert.equal(session.savedSetCount(ses, full), k);
      }
    }
  }
});

test("F-01: for a partial (not full) set or the rest screen, endSessionEarly learns exactly what main did", () => {
  needSession();
  for (let seed = 1; seed <= 40; seed++) {
    const r0 = rng(seed);
    const k = 1 + Math.floor(r0() * (SETS - 1)); // 1..4 closed sets
    const onRest = r0() < 0.5;
    const build = () => {
      const r = rng(500 + seed);
      const ses = newSession(newLearner(seed));
      let last = null;
      for (let i = 0; i < k; i++) { last = randomStats(ses.difficulty, r); session.closeSet(ses, last, SETS); }
      const stats = onRest ? last : randomStats(ses.difficulty, r, { full: false });
      return { ses, stats };
    };
    const a = build(), b = build();
    mainQuitLearning(a.ses, a.stats);
    const res = session.endSessionEarly(b.ses, b.stats, SETS);
    assert.equal(res.learningError, null);
    assert.equal(res.closedFullSet, false);
    assert.deepEqual(snapshot(b.ses), snapshot(a.ses), `seed ${seed} k ${k} rest ${onRest}`);
  }
});

test("F-01: a learner that throws in afterSet or quit never escapes; the full set is still stored", () => {
  needSession();
  const boom = { afterSet: () => { throw new Error("afterSet boom"); }, quit: () => { throw new Error("quit boom"); } };
  const ses = newSession(boom);
  const full = randomStats(ses.difficulty, rng(3));
  const res = session.endSessionEarly(ses, full, SETS);
  assert.match(String(res.learningError), /afterSet boom/);
  assert.equal(ses.sets.length, 1, "the result is stored before learning");
  const ses2 = newSession(boom);
  ses2.sets.push({}); // one closed set
  assert.doesNotThrow(() => session.endSessionEarly(ses2, null, SETS));
});

test("F-01: savedSetCount edge cases", () => {
  needSession();
  const ses = newSession(null);
  assert.equal(session.savedSetCount(null, null), 0);
  assert.equal(session.savedSetCount(ses, null), 0);
  assert.equal(session.savedSetCount(ses, { target: 5, done: 4 }), 0);
  assert.equal(session.savedSetCount(ses, { target: 5, done: 5 }), 1);
  assert.equal(session.savedSetCount(ses, { target: 5, done: 5, ended: true }), 0);
  assert.equal(session.isFullUnclosedSet(undefined), false);
});

// ---------------------------------------------------------------- F-02
test("F-02: the rest countdown never ends while hidden and needs exactly REST visible seconds", () => {
  needSession();
  for (let seed = 1; seed <= 200; seed++) {
    const r = rng(seed);
    const total = 1 + Math.floor(r() * 40);
    const c = new session.RestCountdown(total);
    let visible = 0;
    for (;;) {
      const hidden = r() < 0.6;
      const over = c.tick(hidden);
      if (hidden) { assert.equal(over, false); continue; }
      visible += 1;
      assert.ok(c.left >= 0);
      if (over) break;
      assert.ok(visible < total);
    }
    assert.equal(visible, total, "same visible duration as the old `left--` timer");
    assert.equal(c.tick(true), false);
  }
});

test("F-02 wiring: main.js drives the rest interval with RestCountdown.tick(document.hidden)", () => {
  const src = readFileSync(join(JS, "main.js"), "utf8");
  assert.match(src, /new RestCountdown\(REST_SEC\)/);
  assert.match(src, /\.tick\(document\.hidden\)/);
  assert.doesNotMatch(src, /left--/);
});

// ---------------------------------------------------------------- F-03
const TAG = "<x-evil onerror=alert(1)>";
const ATTR = '" x-evil-attr="1';
const payloads = [TAG, ATTR, { toString: () => TAG }, [TAG], `90${TAG}`, `${ATTR}`, NaN, Infinity, "90", null, undefined, true];
const clean = (html, where) => {
  assert.ok(!html.includes("<x-evil"), `${where}: raw tag`);
  assert.ok(!html.includes('" x-evil-attr'), `${where}: raw attribute break-out`);
};
test("F-03: every stored session field (top level, setResults, decisions) is inert in both physiotherapist views", () => {
  const fields = ["date", "durationSec", "sets", "successRate", "maxAngle", "level", "completed", "sample", "side"];
  const setFields = ["hits", "reps", "quality", "difficulty", "successRate", "maxAngle"];
  const decFields = ["executed", "reason", "policy", "guardActive", "highGuardActive", "overridden", "explored", "proposed"];
  const base = () => ({
    date: "2026-12-01T10:00:00.000Z", side: "right", durationSec: 100, sets: 1, successRate: 0.8, maxAngle: 100, level: 3,
    completed: true, setResults: [{ hits: 4, reps: 5, quality: 0.9, difficulty: { ...INITIAL_STATE } }],
    decisions: [{ executed: "KEEP", reason: "ok", policy: "dyna-q" }],
  });
  let cases = 0;
  for (const p of payloads) {
    const variants = [];
    for (const f of fields) { const s = base(); s[f] = p; variants.push([f, s]); }
    for (const f of setFields) { const s = base(); s.setResults[0][f] = p; variants.push(["setResults." + f, s]); }
    for (const f of decFields) { const s = base(); s.decisions[0][f] = p; variants.push(["decisions." + f, s]); }
    variants.push(["setResults", Object.assign(base(), { setResults: p })]);
    variants.push(["decisions", Object.assign(base(), { decisions: p })]);
    variants.push(["setResults[0]", Object.assign(base(), { setResults: [p] })]);
    variants.push(["decisions[0]", Object.assign(base(), { decisions: [p] })]);
    for (const [where, s] of variants) {
      const el = { innerHTML: "" };
      progress.renderProgressInto(el, [s, { ...s }, base()], new Date(2026, 11, 20));
      clean(el.innerHTML, "progress " + where);
      clean(decisions.decisionsHtml([s, base()]), "decisions " + where);
      cases += 1;
    }
  }
  assert.ok(cases > 200);
});

test("F-03: no innerHTML sink in docs/js is fed by an unescaped stored session/profile field (static scan)", () => {
  // Every `innerHTML =` assignment in the web modules must be one of the reviewed sinks.
  const reviewed = new Map([
    ["main.js", 14], ["progress.js", 2],
  ]);
  for (const f of readdirSync(JS).filter((x) => x.endsWith(".js"))) {
    const n = (readFileSync(join(JS, f), "utf8").match(/\.innerHTML\s*=/g) || []).length;
    assert.equal(n, reviewed.get(f) || 0, `${f}: innerHTML sinks changed (${n}); re-review them`);
  }
});

// ---------------------------------------------------------------- S-01
test("S-01: read failure (async reject or sync throw) is told apart from 'no agent'; only the latter is saved", async () => {
  needSession();
  const rej = await session.loadSavedAgent(() => Promise.reject(new Error("permission-denied")));
  assert.deepEqual([rej.loadFailed, rej.saved], [true, null]);
  assert.match(String(rej.error), /permission-denied/);
  const sync = await session.loadSavedAgent(() => { throw new Error("sync"); });
  assert.equal(sync.loadFailed, true);
  const none = await session.loadSavedAgent(async () => null);
  assert.deepEqual([none.loadFailed, none.saved, none.error], [false, null, null]);
  const stored = { v: 1, q: [1] };
  const ok = await session.loadSavedAgent(async () => stored);
  assert.equal(ok.saved, stored);
  const learner = newLearner(1);
  assert.equal(session.agentToSave({ learner, agentLoadFailed: true }), null);
  assert.equal(session.agentToSave({ learner, agentLoadFailed: undefined }).v, 1, "new patient: saved");
  assert.equal(session.agentToSave(null), null);
  assert.equal(session.agentToSave({ learner: null }), null);
});

test("S-01 wiring: main.js saves the agent only through agentToSave and keeps agentLoadFailed on the session", () => {
  const src = readFileSync(join(JS, "main.js"), "utf8");
  assert.match(src, /loadSavedAgent\(\(\) => data\.loadAgent\(side\)\)/);
  assert.match(src, /agentLoadFailed,/);
  const saves = src.match(/data\.saveAgent\(/g) || [];
  assert.equal(saves.length, 1);
  assert.match(src, /const agentJson = agentToSave\(ses\)/);
  assert.match(src, /data\.saveAgent\(ses\.side, agentJson\)/);
});

// ---------------------------------------------------------------- S-04
const parseCsvLine = (line) => { // RFC 4180, one line without embedded newlines
  const out = []; let cur = "", q = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (q) { if (c === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (c === '"') q = false; else cur += c; }
    else if (c === '"') q = true; else if (c === ",") { out.push(cur); cur = ""; } else cur += c;
  }
  out.push(cur);
  return out;
};
test("S-04: formula-like text cells get a leading quote; numbers (incl. negatives) and other text are unchanged", () => {
  const D = { ...INITIAL_STATE };
  for (const start of ["=", "+", "-", "@", "\t", "\r"]) {
    const name = `${start}1+2,"x"`;
    const csv = exporter.sessionsCsv([{ date: "2026-12-12T10:00:00Z", side: "right", setResults: [{ difficulty: D, reps: 5, hits: 4, maxAngle: -5.26 }], decisions: [{ executed: "KEEP", reason: `${start}cmd` }] }], name);
    const row = csv.split("\r\n")[1];
    const cells = start === "\r" ? null : parseCsvLine(row);
    if (cells) {
      assert.equal(cells[0], "'" + name, JSON.stringify(start));
      assert.equal(cells[14], "'" + start + "cmd");
      assert.equal(cells[11], "-5.3", "negative number stays a number");
      assert.equal(cells.length, exporter.SESSION_COLUMNS.length);
    } else {
      assert.ok(row.startsWith(`"'\r1+2`), "CR start is prefixed and quoted");
    }
  }
  const m = exporter.measurementsCsv([{ participant: "P1", time: "2026-12-12T10:00:00Z", arm: "left", lighting: "dim", position: "-90°", appAngle: 86.4, goniometer: 90, frames: 10, detectionRate: 1, meanMs: -0.5 }]);
  const cells = parseCsvLine(m.split("\r\n")[1]);
  assert.deepEqual(cells, ["P1", "2026-12-12T10:00:00Z", "left", "dim", "'-90°", "86.4", "90", "-3.6", "10", "1", "-0.5"]);
  // ordinary text is untouched
  const plain = exporter.sessionsCsv([{ date: "2026-12-12T10:00:00Z", side: "right", setResults: [{ difficulty: D, reps: 5, hits: 5 }], decisions: [{ executed: "KEEP", reason: "a = b" }] }], "Dana Levi");
  const pc = parseCsvLine(plain.split("\r\n")[1]);
  assert.equal(pc[0], "Dana Levi");
  assert.equal(pc[14], "a = b");
});

// ---------------------------------------------------------------- service worker and wiring
test("SW: APP_FILES lists every app file under docs/js (recursive), each exists, and the cache name changed from v2", () => {
  const swSrc = readFileSync(join(JS, "..", "sw.js"), "utf8");
  const listed = new Set([...swSrc.matchAll(/"(\.\/[^"]+)"/g)].map((m) => m[1]));
  const walk = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? walk(join(d, f)) : [join(d, f)]));
  for (const f of walk(JS)) {
    const rel = "./" + relative(join(JS, ".."), f).split("\\").join("/");
    assert.ok(listed.has(rel), `${rel} not cached by sw.js`);
  }
  for (const rel of listed) assert.ok(statSync(join(JS, "..", rel)).isFile(), `${rel} listed but missing`);
  const name = swSrc.match(/APP_CACHE = "([^"]+)"/)[1];
  assert.notEqual(name, "smartphysio-app-v2");
});

test("main.js: every named import from a local module is exported by it; removed imports are unused", () => {
  const src = readFileSync(join(JS, "main.js"), "utf8");
  for (const m of src.matchAll(/import\s*\{([^}]+)\}\s*from\s*"\.\/([^"]+)"/g)) {
    const target = readFileSync(join(JS, m[2]), "utf8");
    for (const raw of m[1].split(",").map((x) => x.trim()).filter(Boolean)) {
      const name = raw.split(/\s+as\s+/)[0].trim();
      const re = new RegExp(`export\\s+(?:async\\s+)?(?:const|let|function|class)\\s+${name}\\b|export\\s*\\{[^}]*\\b${name}\\b`);
      assert.ok(re.test(target), `${m[2]} does not export ${name}`);
    }
  }
  const body = src.replace(/^import[^;]+;$/gm, "");
  for (const gone of ["decide(", "observationOf(", "setQuality("]) assert.ok(!body.includes(gone), `${gone} used but not imported`);
  // state reset at the start of a session (savedSetCount reads setStats during calibration)
  const begin = src.slice(src.indexOf("async function beginSession"), src.indexOf("async function prepareLearner"));
  assert.match(begin, /state\.setStats = null/);
  assert.ok(begin.indexOf("state.setStats = null") < begin.indexOf("state.session = {"));
});

// ---------------------------------------------------------------- valid-data rendering vs the audited baseline
test("baseline equality (only with INT001W_MAIN_DIR): valid sessions render byte-identically to main", async () => {
  if (!MAIN) return "skipped";
  const oldP = await mod(MAIN, "progress.js"), oldD = await mod(MAIN, "decisions.js"), oldE = await mod(MAIN, "export.js");
  const today = new Date(2026, 11, 20, 12);
  const r = rng(99);
  for (let n = 1; n <= 30; n++) {
    const sessions = Array.from({ length: 1 + Math.floor(r() * 25) }, (_, i) => {
      const sets = 1 + Math.floor(r() * 5);
      return {
        date: new Date(2026, 10, 1 + i, 9).toISOString(), side: "right", durationSec: Math.round(r() * 900),
        sets, successRate: Math.round(r() * 100) / 100, maxAngle: 70 + Math.round(r() * 110), level: 1 + Math.floor(r() * 9),
        completed: r() < 0.7, sample: r() < 0.1,
        perf: { frames: 100, detectionRate: 0.95, meanMs: 12.5, p95Ms: 30 },
        setResults: Array.from({ length: sets }, () => ({ difficulty: { ...INITIAL_STATE }, reps: 5, hits: Math.floor(r() * 6), quality: r() < 0.3 ? null : r(), maxAngle: 90.25, avgTimeMs: 2100 })),
        decisions: Array.from({ length: sets - 1 }, () => ({ executed: "KEEP", reason: "why", guardActive: r() < 0.3, highGuardActive: false, overridden: false, explored: r() < 0.2, policy: "dyna-q" })),
      };
    });
    const a = { innerHTML: "" }, b = { innerHTML: "" };
    oldP.renderProgressInto(a, sessions, today);
    progress.renderProgressInto(b, sessions, today);
    assert.equal(b.innerHTML, a.innerHTML, `progress ${n}`);
    assert.equal(decisions.decisionsHtml(sessions), oldD.decisionsHtml(sessions), `decisions ${n}`);
    assert.equal(exporter.sessionsCsv(sessions, "P 1"), oldE.sessionsCsv(sessions, "P 1"), `csv ${n}`);
  }
});

let passed = 0, skipped = 0;
for (const [name, fn] of tests) {
  try {
    const out = await fn();
    if (out === "skipped") { skipped++; console.log(`- ${name} (skipped)`); } else { passed++; console.log(`ok ${name}`); }
  } catch (err) {
    console.log(`FAIL ${name}\n  ${String(err && err.message).split("\n")[0]}`);
    process.exitCode = 1;
  }
}
console.log(`\n${passed} passed, ${skipped} skipped, ${tests.length - passed - skipped} failed`);
