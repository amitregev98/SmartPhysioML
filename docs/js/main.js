// =====================================================================
// main.js — "המנצח": מנהל את המסכים, החשבונות ומהלך הסשן
// ---------------------------------------------------------------------
// כניסה:
//   Log in / Create account → (מטופל חדש) Setup → Home
//   פיזיותרפיסטית → Patients → Patient detail
//
// סשן (של יד אחת):
//   Home → כיול → ספירה 3-2-1 → סט 1 → מנוחה (+ החלטת התאמה) → … → סט 5 → סיכום → נשמר ב-Firebase
//
// בכל פריים במצלמה (כ-30 פעמים בשנייה):
//   1. MediaPipe מזהה את השלד              (pose.js)
//   2. מחלצים את היד המתאמנת ומחליקים רעש  (pose.js, geometry.js)
//   3. מחשבים זווית כתף                    (geometry.js)
//   4. מעדכנים כיול / תרגיל                (exercise.js)
//   5. מציירים                              (draw.js)
// =====================================================================

import { createPoseDetector, detectPose, extractArm } from "./pose.js";
import { shoulderElevation, PointSmoother, dist, hourToElevation } from "./geometry.js";
import { drawMirroredVideo, drawArm, drawClock } from "./draw.js";
import { Calibration, ClockExercise } from "./exercise.js";
import { ANGLE, ZONE, REPS, angleDeg, toleranceDeg, repsOf, levelOf, LEVEL_MAX, zoneRadiusFraction, targetHour, normalizeState, SETS_PER_SESSION } from "./difficulty.js";
import { decide } from "./adapt.js";
import * as data from "./data.js";
import { say, unlock, onSay, NUMBER_WORDS, isMuted, setMuted } from "./voice.js";
import { renderProgressInto, shareText, lastTrainedText, dayKey } from "./progress.js";

const SETS = SETS_PER_SESSION; // מגיע מ-Model A (Python)
const REST_SEC = 30;
const SIDES = ["right", "left"];
const SIDE_NAME = { right: "Right arm", left: "Left arm" };

const $ = (id) => document.getElementById(id);
const ctx = $("canvas").getContext("2d");

// ---------- מצב האפליקציה ----------
const state = {
  user: null,          // הפרופיל של המשתמש המחובר (מ-Firestore)
  signingUp: false,
  signupRole: "patient",
  setupArm: "both",
  sessions: { right: [], left: [] }, // הסשנים שלי, לפי יד
  progArm: "right",
  patients: [],        // (פיזיותרפיסטית) המטופלים שלי + הסשנים שלהם
  pd: null,            // (פיזיותרפיסטית) המטופל שפתוח עכשיו
  pdArm: "right",

  side: "right",
  mode: "idle",        // idle | calibrating | countdown | exercise | rest
  detector: null,
  calibration: null,
  exercise: null,
  countdownStart: 0,
  lastTimestamp: 0,
  latencyMs: 0,
  radius: null,
  session: null,
  setStats: null,
  restTimer: null,
  smooth: {
    shoulder: new PointSmoother(0.5),
    elbow: new PointSmoother(0.5),
    wrist: new PointSmoother(0.6),
    hip: new PointSmoother(0.5),
    otherShoulder: new PointSmoother(0.5),
  },
};

// =====================================================================
// כלים קטנים
// =====================================================================
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const initials = (name) => String(name || "?").trim().split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
const rehabSides = (u) => SIDES.filter((s) => u && u.arms && u.arms[s]);
const diffOf = (u, side) => normalizeState(u && u.difficulty && u.difficulty[side]);

function toast(text) {
  const t = $("toast");
  t.textContent = text;
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => (t.hidden = true), 2400);
}
function busy(on, text = "Loading…") {
  $("loading-text").textContent = text;
  $("loading").hidden = !on;
}
function authMessage(err) {
  const code = (err && err.code) || "";
  if (code.includes("invalid-credential") || code.includes("wrong-password") || code.includes("user-not-found")) return "Email or password is incorrect.";
  if (code.includes("email-already-in-use")) return "An account with this email already exists. Try logging in.";
  if (code.includes("invalid-email")) return "Enter a valid email address.";
  if (code.includes("weak-password")) return "Choose a password with at least 8 characters.";
  if (code.includes("too-many-requests")) return "Too many attempts. Wait a minute and try again.";
  if (code.includes("network")) return "No internet connection. Check it and try again.";
  return (err && err.message) || "Something went wrong. Try again.";
}

// כל משפט שנאמר בקול מוצג גם ככיתוב
onSay((text) => document.querySelectorAll(".voice-text").forEach((el) => (el.textContent = `“${text}”`)));
try { if (localStorage.getItem("smartphysio.voice") === "off") setMuted(true); } catch { /* אין אחסון */ }

// =====================================================================
// ניווט בין מסכים
// =====================================================================
const SCREENS = ["login", "signup", "setup", "home", "camera", "rest", "summary", "progress", "settings", "patients", "patient"];
function show(name) {
  for (const s of SCREENS) $("screen-" + s).hidden = s !== name;
  if (name === "home") renderHome();
  if (name === "progress") renderProgressScreen();
  if (name === "settings") renderSettings();
  if (name === "patients") loadPatients();
}
document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
document.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => show(b.dataset.go)));

// =====================================================================
// כניסה / הרשמה
// =====================================================================
data.onAuth(async (fbUser) => {
  if (state.signingUp) return; // ההרשמה מטפלת בניווט בעצמה
  if (!fbUser) { state.user = null; show("login"); return; }
  busy(true);
  try {
    state.user = await data.loadProfile(fbUser.uid);
    if (!state.user) { busy(false); show("signup"); return; }
    await afterLogin();
  } catch (err) {
    console.error(err);
    toast("Couldn't load your account. Check your connection.");
    show("login");
  } finally { busy(false); }
});

async function afterLogin() {
  const u = state.user;
  if (u.role === "physio") { show("patients"); return; }
  if (!u.setupDone) { show("setup"); return; }
  await refreshMySessions();
  show("home");
}

async function refreshMySessions() {
  const all = await data.loadSessions();
  state.sessions = { right: all.filter((s) => s.side === "right"), left: all.filter((s) => s.side === "left") };
}

$("login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("login-error").textContent = "";
  const email = $("login-email").value.trim(), password = $("login-password").value;
  if (!email || !password) { $("login-error").textContent = "Enter your email and password."; return; }
  busy(true, "Logging in…");
  try { await data.logIn(email, password); }
  catch (err) { $("login-error").textContent = authMessage(err); busy(false); }
});
$("btn-forgot").addEventListener("click", async () => {
  const email = $("login-email").value.trim();
  if (!email) { $("login-error").textContent = "Enter your email first, then tap Forgot password."; return; }
  try { await data.resetPassword(email); toast("Password reset link sent"); }
  catch (err) { $("login-error").textContent = authMessage(err); }
});

document.querySelectorAll("[data-role]").forEach((b) => b.addEventListener("click", () => {
  state.signupRole = b.dataset.role;
  document.querySelectorAll("[data-role]").forEach((x) => {
    x.classList.toggle("on", x === b);
    x.setAttribute("aria-checked", String(x === b));
  });
}));

$("signup-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const err = $("signup-error");
  err.textContent = "";
  const name = $("su-name").value.trim(), email = $("su-email").value.trim(), password = $("su-password").value;
  if (!name) { err.textContent = "Enter your name."; return; }
  if (!email) { err.textContent = "Enter your email."; return; }
  if (password.length < 8) { err.textContent = "Choose a password with at least 8 characters."; return; }
  state.signingUp = true;
  busy(true, "Creating your account…");
  try {
    state.user = await data.signUp({ name, email, password, role: state.signupRole });
    state.sessions = { right: [], left: [] };
    show(state.user.role === "physio" ? "patients" : "setup");
  } catch (ex) {
    err.textContent = authMessage(ex);
  } finally {
    state.signingUp = false;
    busy(false);
  }
});

// ---------- הגדרה ראשונה של מטופל ----------
document.querySelectorAll("[data-setup-arm]").forEach((b) => b.addEventListener("click", () => {
  state.setupArm = b.dataset.setupArm;
  document.querySelectorAll("[data-setup-arm]").forEach((x) => {
    x.classList.toggle("on", x === b);
    x.setAttribute("aria-checked", String(x === b));
  });
}));
async function finishSetup(withCode) {
  $("setup-error").textContent = "";
  const a = state.setupArm;
  const arms = { right: a === "right" || a === "both", left: a === "left" || a === "both" };
  busy(true, "Saving…");
  try {
    const code = $("setup-code").value.trim();
    if (withCode && code) {
      const name = await data.connectTherapist(code);
      state.user.therapistName = name;
      toast(`Connected to ${name}`);
    }
    await data.updateMyProfile({ arms, setupDone: true });
    Object.assign(state.user, { arms, setupDone: true });
    state.user = await data.loadProfile(data.currentUid());
    await refreshMySessions();
    show("home");
  } catch (err) {
    $("setup-error").textContent = err.message || "Couldn't save. Try again.";
  } finally { busy(false); }
}
$("btn-setup-done").addEventListener("click", () => finishSetup(true));
$("btn-setup-skip").addEventListener("click", () => finishSetup(false));

// =====================================================================
// HOME (מטופל)
// =====================================================================
function renderHome() {
  const u = state.user;
  if (!u) return;
  const h = new Date().getHours();
  $("home-hello").textContent = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  $("home-name").textContent = "Hi, " + String(u.name || "").split(" ")[0];

  const sides = rehabSides(u);
  if (!sides.includes(state.side)) {
    // ברירת מחדל: יד שעוד לא תורגלה היום
    const today = dayKey(new Date());
    state.side = sides.find((s) => !state.sessions[s].some((x) => dayKey(new Date(x.date)) === today)) || sides[0] || "right";
  }
  $("arm-cards").innerHTML = sides.map((s) => {
    const last = lastTrainedText(state.sessions[s]);
    return `<button class="arm-card${s === state.side ? " on" : ""}" data-arm="${s}" role="radio" aria-checked="${s === state.side}">
      <span class="top"><b>${SIDE_NAME[s]}</b><span class="radio"></span></span>
      <span class="lvl">Level ${levelOf(diffOf(u, s))}</span>
      <span class="last${last === "Trained today" ? " done" : ""}">${last}</span></button>`;
  }).join("");
  $("arm-cards").querySelectorAll("[data-arm]").forEach((b) => b.addEventListener("click", () => {
    state.side = b.dataset.arm;
    renderHome();
  }));
  $("btn-start-label").textContent = `Start ${state.side} arm session`;
}

$("btn-start").addEventListener("click", beginSession);

async function beginSession() {
  unlock(); // מאפשר דיבור באייפון — חייב לקרות בתוך לחיצה
  $("start-status").textContent = "";
  busy(true, "Loading camera and pose model…");
  try {
    if (!state.detector) state.detector = await createPoseDetector();
    await startCamera();
  } catch (err) {
    busy(false);
    $("start-status").textContent = explainError(err);
    console.error(err);
    return;
  }
  busy(false);

  state.session = {
    side: state.side,
    startedAt: Date.now(),
    difficulty: { ...diffOf(state.user, state.side) },
    sets: [],
    decisions: [],
  };
  show("camera");
  startCalibration();
  requestAnimationFrame(loop);
}

async function startCamera() {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: false,
    video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
  });
  $("video").srcObject = stream;
  await $("video").play();
}
function stopCamera() {
  const stream = $("video").srcObject;
  if (stream) stream.getTracks().forEach((t) => t.stop());
  $("video").srcObject = null;
}
function explainError(err) {
  if (err && err.name === "NotAllowedError") return "Camera access was blocked. Allow camera access in your browser settings and try again.";
  if (err && err.name === "NotFoundError") return "No camera was found on this device.";
  if (!window.isSecureContext) return "The camera only works over https.";
  return "Couldn't start: " + (err && err.message ? err.message : err);
}

// =====================================================================
// CAMERA — כיול, ספירה ותרגיל
// =====================================================================
$("btn-exit").addEventListener("click", () => {
  if (state.session && state.session.sets.length > 0) finishSession();
  else { stopAll(); show("home"); }
});
$("btn-mute").addEventListener("click", () => {
  setMuted(!isMuted());
  $("mute-waves").style.display = isMuted() ? "none" : "";
  $("btn-mute").setAttribute("aria-label", isMuted() ? "Unmute voice" : "Mute voice");
});

function stopAll() {
  state.mode = "idle";
  clearInterval(state.restTimer);
  stopCamera();
}

function setCameraUI(mode) {
  const calib = mode === "calibrating" || mode === "countdown";
  $("calib-sheet").hidden = !calib;
  $("ex-panel").hidden = mode !== "exercise";
  $("countdown").hidden = mode !== "countdown";
  $("set-bars").hidden = mode !== "exercise";
  $("cam-level").hidden = mode !== "exercise";
  $("cam-eyebrow").textContent = calib ? "Step 1 of 2" : `Step 2 of 2 · ${state.side === "left" ? "Left" : "Right"} arm`;
  $("cam-title").textContent = calib ? "Calibration" : `Set ${state.session.sets.length + 1} of ${SETS}`;
}

function startCalibration() {
  state.calibration = new Calibration();
  state.radius = null;
  Object.values(state.smooth).forEach((s) => s.reset());
  state.mode = "calibrating";
  ["chk-view", "chk-arm", "chk-len"].forEach((id) => $(id).classList.remove("ok"));
  setCameraUI("calibrating");
  say("Stand still with your arm down.");
}

function startSet(now) {
  const d = state.session.difficulty;
  state.exercise = new ClockExercise(state.side, {
    zoneFraction: zoneRadiusFraction(d),     // פרשנות D1: r_z = 2·sin(τ/2) באורכי זרוע
    pickHour: () => targetHour(d, state.side), // Model A: כל החזרות בסט באותה זווית יעד
  });
  state.setStats = { target: repsOf(d), done: 0, hits: 0, times: [], maxAngle: 0 };
  state.mode = "exercise";
  setCameraUI("exercise");
  $("cam-level").textContent = "Level " + levelOf(d);
  $("ex-reps").textContent = "0";
  $("ex-reps-total").textContent = String(repsOf(d));
  $("set-bars").style.gridTemplateColumns = `repeat(${SETS}, 1fr)`;
  $("set-bars").innerHTML = Array.from({ length: SETS }, (_, i) =>
    `<i class="${i < state.session.sets.length ? "done" : i === state.session.sets.length ? "now" : ""}"></i>`).join("");
  state.exercise.start(now);
  say("Reach to " + NUMBER_WORDS[state.exercise.hour % 12] + ".");
}

// ---------- הלולאה הראשית ----------
function loop() {
  if (state.mode === "idle" || state.mode === "rest") return;
  requestAnimationFrame(loop);

  const video = $("video");
  if (video.readyState < 2) return;
  const W = video.videoWidth, H = video.videoHeight;
  const canvas = $("canvas");
  if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
  const unit = Math.min(W, H) / 100;

  const now = Math.max(performance.now(), state.lastTimestamp + 1); // MediaPipe דורש זמנים עולים
  state.lastTimestamp = now;

  // 1. זיהוי + מדידת זמן עיבוד (מדד הצלחה: פחות מ-100ms)
  const t0 = performance.now();
  const landmarks = detectPose(state.detector, video, now);
  const took = performance.now() - t0;
  state.latencyMs = state.latencyMs ? state.latencyMs * 0.9 + took * 0.1 : took;
  $("ex-latency").textContent = Math.round(state.latencyMs) + " ms";

  drawMirroredVideo(ctx, video, W, H);
  if (!landmarks) { $("cam-warning").textContent = "Step into view of the camera"; return; }

  // 2. היד המתאמנת אחרי החלקה
  const raw = extractArm(landmarks, state.side, W, H);
  const arm = { visible: raw.visible };
  for (const key of Object.keys(state.smooth)) arm[key] = state.smooth[key].update(raw[key]);

  // 3. זווית
  const elevation = shoulderElevation(arm.shoulder, arm.hip, arm.wrist);

  if (state.mode === "calibrating") runCalibration(arm, elevation, now, unit);
  else if (state.mode === "countdown") runCountdown(arm, now, unit);
  else runExercise(arm, elevation, now, unit, W, H);
}

function runCalibration(arm, elevation, now, unit) {
  const res = state.calibration.update(arm, elevation, now);
  drawArm(ctx, arm, unit);
  $("cam-warning").textContent = arm.visible ? "" : "Step back so your whole upper body is visible";
  $("chk-view").classList.toggle("ok", arm.visible);
  $("chk-arm").classList.toggle("ok", arm.visible && elevation <= 30);
  $("calib-ring").style.strokeDashoffset = (169.6 * (1 - res.progress)).toFixed(1);
  $("calib-pct").textContent = Math.round(res.progress * 100) + "%";

  if (res.done) {
    $("chk-len").classList.add("ok");
    $("calib-title").textContent = "You're all set";
    $("calib-sub").textContent = "Arm length measured. The clock is sized to your body.";
    state.mode = "countdown";
    state.countdownStart = now;
    setCameraUI("countdown");
    say("Get ready. Three, two, one.");
  } else {
    $("calib-title").textContent = "Hold still";
    // בזמן המדידה מציגים הסבר קבוע; אם משהו לא תקין — את ההודעה של הכיול
    $("calib-sub").textContent = res.progress > 0 ? "Stand in view with your arm relaxed at your side." : res.message;
  }
}

function runCountdown(arm, now, unit) {
  drawArm(ctx, arm, unit);
  const left = 3 - Math.floor((now - state.countdownStart) / 1000);
  $("countdown-num").textContent = String(Math.max(1, left));
  if (left <= 0) startSet(now);
}

function runExercise(arm, elevation, now, unit, W, H) {
  const ex = state.exercise;
  const { armToShoulderRatio } = state.calibration.result;

  // השעון: מרכז בכתף, רדיוס = אורך הזרוע (מתעדכן לפי רוחב הכתפיים הנוכחי)
  const center = arm.shoulder;
  const target = armToShoulderRatio * dist(arm.shoulder, arm.otherShoulder);
  state.radius = state.radius === null ? target : state.radius + 0.1 * (target - state.radius);
  const radius = state.radius;

  if (arm.visible) {
    const rep = ex.update(arm.wrist, elevation, center, radius, now);
    if (rep) onRep(rep);
    else if (ex.readyForNext(elevation, now)) {
      if (state.setStats.done >= state.setStats.target) { endSet(); return; }
      ex.start(now);
      say("Reach to " + NUMBER_WORDS[ex.hour % 12] + ".");
    }
  }

  const view = ex.targetView(radius, now);
  drawClock(ctx, center, radius, state.side, view, unit);
  drawArm(ctx, arm, unit);

  // לוח התחתון: הוראה גדולה + חזרות + זווית
  const goal = hourToElevation(ex.hour, state.side);
  const prompts = { reach: `Reach to ${ex.hour}`, hold: "Hold it…", done: "Great reach!", miss: "Lower your arm" };
  let prompt = prompts[view.state];
  if (view.state === "done" && now - ex.resultAt > ex.flashMs) prompt = "Lower your arm";
  $("ex-prompt").textContent = arm.visible ? prompt : "Step into view";
  $("ex-prompt").className = "prompt " + view.state;
  $("ex-goal").textContent = goal + "°";
  $("ex-angle").textContent = Math.round(elevation) + "°";
  $("ex-angle").classList.toggle("near", Math.abs(elevation - goal) < 8);

  // אזהרה אם השעון יוצא מהחלק הנראה של המסך
  const vis = visibleArea(W, H);
  const out = center.x - radius < vis.x || center.x + radius > vis.x + vis.w || center.y - radius < vis.y;
  $("cam-warning").textContent = !arm.visible ? "Keep your whole arm in view" : out ? "Take a step back so the clock fits" : "";
}

/** ה-canvas מוצג ב-"cover", אז חלק מהתמונה נחתך. מחשב מה באמת נראה. */
function visibleArea(W, H) {
  const c = $("canvas");
  const scale = Math.max(c.clientWidth / W, c.clientHeight / H);
  const w = c.clientWidth / scale, h = c.clientHeight / scale;
  return { x: (W - w) / 2, y: (H - h) / 2, w, h };
}

function onRep(rep) {
  const s = state.setStats;
  s.done++;
  s.maxAngle = Math.max(s.maxAngle, rep.maxElevation);
  if (rep.hit) { s.hits++; s.times.push(rep.timeToReachMs); say("Great reach!"); }
  else say("Lower your arm. Let's try the next one.");
  $("ex-reps").textContent = String(s.done);
}

// =====================================================================
// סוף סט → החלטת התאמה → מנוחה
// =====================================================================
function endSet() {
  const s = state.setStats;
  const d = state.session.difficulty;
  const result = {
    difficulty: { ...d },
    reps: s.done,
    hits: s.hits,
    successRate: s.done ? s.hits / s.done : 0, // = target accuracy ב-Reward של עמית
    avgTimeMs: s.times.length ? s.times.reduce((a, b) => a + b, 0) / s.times.length : null,
    maxAngle: s.maxAngle,
  };
  state.session.sets.push(result);
  const decision = decide(d, { accuracy: result.successRate });
  state.session.decisions.push(decision);
  state.session.difficulty = decision.next;

  if (state.session.sets.length >= SETS) { finishSession(); return; }
  showRest(result, d, decision);
}

function showRest(result, before, decision) {
  state.mode = "rest";
  const n = state.session.sets.length;
  $("rest-eyebrow").textContent = `Set ${n} of ${SETS} complete`;
  $("rest-next").textContent = `until set ${n + 1}`;
  $("rest-success").textContent = `${result.hits} of ${result.reps} targets · ${Math.round(result.successRate * 100)}%`;
  $("rest-time").textContent = result.avgTimeMs ? `Avg reach ${(result.avgTimeMs / 1000).toFixed(1)} s` : "No targets reached";

  const after = decision.next;
  // שורה לכל מימד של רמת הקושי. התגית (Harder/Same/Easier) נקבעת לפי הרמות עצמן.
  const row = (label, a, b) =>
    `<div class="adapt-row"><div>${label}</div><div class="val">${a !== b ? `<s>${a}</s> → ${b}` : b}</div><span class="badge"></span></div>`;
  $("adapt-rows").innerHTML =
    row("Target angle", angleDeg(before) + "°", angleDeg(after) + "°") +
    row("Target zone", "±" + toleranceDeg(before) + "°", "±" + toleranceDeg(after) + "°") +
    row("Repetitions", repsOf(before), repsOf(after));
  setBadges(decision.executed);
  $("adapt-reason").textContent = decision.reason;
  show("rest");
  const dir = decision.executed.difficultyDirection;
  say(dir === 0 ? "Nice work. Rest for thirty seconds." : dir > 0 ? "Nice work. Next set is a little harder." : "Good effort. Next set is a little easier.");

  let left = REST_SEC;
  const tick = () => {
    $("rest-clock").textContent = `0:${String(left).padStart(2, "0")}`;
    $("rest-ring").style.strokeDashoffset = (490.1 * (1 - left / REST_SEC)).toFixed(1);
  };
  tick();
  clearInterval(state.restTimer);
  state.restTimer = setInterval(() => { left--; tick(); if (left <= 0) resumeAfterRest(); }, 1000);
}

/**
 * התגית בכל שורה (Harder / Same / Easier) לפי הפעולה שבוצעה בפועל.
 * הכיוון מגיע מ-Model A: ב-INCREASE_ZONE האזור גדל, ולכן התרגיל קל יותר.
 */
function setBadges(executed) {
  const dims = [ANGLE, ZONE, REPS];
  [...$("adapt-rows").children].forEach((rowEl, i) => {
    const badge = rowEl.querySelector(".badge");
    const dir = executed.dimension === dims[i] ? executed.difficultyDirection : 0;
    badge.className = "badge" + (dir > 0 ? " harder" : dir < 0 ? " easier" : "");
    badge.textContent = dir > 0 ? "Harder" : dir < 0 ? "Easier" : "Same";
  });
}

function resumeAfterRest() {
  clearInterval(state.restTimer);
  show("camera");
  state.mode = "exercise";
  startSet(performance.now());
  requestAnimationFrame(loop);
}
$("btn-skip").addEventListener("click", resumeAfterRest);
$("btn-finish").addEventListener("click", finishSession);

// =====================================================================
// סיכום ושמירה
// =====================================================================
async function finishSession() {
  const ses = state.session;
  stopAll();
  if (!ses || ses.sets.length === 0) { show("home"); return; }

  const reps = ses.sets.reduce((a, s) => a + s.reps, 0);
  const hits = ses.sets.reduce((a, s) => a + s.hits, 0);
  const times = ses.sets.filter((s) => s.avgTimeMs).map((s) => s.avgTimeMs);
  const success = reps ? hits / reps : 0;
  const maxAngle = Math.max(...ses.sets.map((s) => s.maxAngle));
  const durationSec = Math.round((Date.now() - ses.startedAt) / 1000);

  const record = {
    date: new Date().toISOString(),
    side: ses.side,
    durationSec,
    sets: ses.sets.length,
    successRate: Math.round(success * 100) / 100,
    avgTimeMs: times.length ? Math.round(times.reduce((a, b) => a + b, 0) / times.length) : null,
    maxAngle,
    level: levelOf(ses.sets[ses.sets.length - 1].difficulty),
    setResults: ses.sets.map((s) => ({ ...s })),
    decisions: ses.decisions.map((d) => ({
      policy: d.policy, proposed: d.proposed.name, executed: d.executed.name,
      overridden: d.overridden, reason: d.reason, next: d.next,
    })),
  };
  // שמירה ב-Firebase: הסשן + רמת הקושי החדשה של היד (הסשן הבא ממשיך ממנה)
  try {
    await data.saveSession(record, ses.difficulty);
    state.user.difficulty = { ...state.user.difficulty, [ses.side]: ses.difficulty };
    state.sessions[ses.side].push(record);
  } catch (err) {
    console.error(err);
    toast("Couldn't save this session. Check your connection.");
  }

  // מסך הסיכום
  const p = Math.round(success * 100);
  $("sum-meta").textContent = `${ses.side === "left" ? "Left" : "Right"} arm · Clock exercise · ${Math.floor(durationSec / 60)}:${String(durationSec % 60).padStart(2, "0")}`;
  $("sum-pct").textContent = p + "%";
  $("sum-ring-label").setAttribute("aria-label", `Success rate ${p} percent`);
  $("sum-ring").style.strokeDashoffset = (238.8 * (1 - success)).toFixed(1);
  const [title, sub] = success >= 0.9 ? ["Strong session", "Targets were within easy reach. Next time asks for more."]
    : success >= 0.5 ? ["Right in the challenge zone", "Targets were hard enough to help, without being too hard to finish."]
    : ["Good effort", "Targets were a stretch today. Next time starts a little easier."];
  $("sum-title").textContent = title;
  $("sum-sub").textContent = sub;
  $("sum-reps").textContent = String(reps);
  $("sum-time").textContent = times.length ? (times.reduce((a, b) => a + b, 0) / times.length / 1000).toFixed(1) + " s" : "–";
  $("sum-angle").textContent = maxAngle + "°";
  $("sum-bars").innerHTML = ses.sets.map((s, i) => {
    const h = Math.max(4, Math.round(s.successRate * 80));
    return `<div class="bar"><b>${Math.round(s.successRate * 100)}%</b><i class="${s.successRate >= 0.9 ? "low" : ""}" style="height:${h}px"></i><span>Set ${i + 1}</span></div>`;
  }).join("");
  const lastDecision = ses.decisions[ses.decisions.length - 1];
  $("sum-next").textContent = `Next ${ses.side} arm session starts at a ${angleDeg(ses.difficulty)}° target, ±${toleranceDeg(ses.difficulty)}° zone and ${repsOf(ses.difficulty)} reps per set. ${lastDecision ? lastDecision.reason : ""}`;
  state.progArm = ses.side;
  show("summary");
  say("Session complete. Well done.");
}

// =====================================================================
// PROGRESS (מטופל)
// =====================================================================
function armSegmented(el, sides, current, onPick) {
  el.innerHTML = sides.length < 2 ? "" : sides.map((s) =>
    `<button data-seg="${s}" class="${s === current ? "on" : ""}">${SIDE_NAME[s]}</button>`).join("");
  el.querySelectorAll("[data-seg]").forEach((b) => b.addEventListener("click", () => onPick(b.dataset.seg)));
}
function renderProgressScreen() {
  const u = state.user;
  const sides = rehabSides(u);
  if (!sides.includes(state.progArm)) state.progArm = sides[0] || "right";
  armSegmented($("prog-arms"), sides.map((s) => s), state.progArm, (s) => { state.progArm = s; renderProgressScreen(); });
  $("prog-arms").querySelectorAll("[data-seg]").forEach((b) => {
    b.textContent = `${SIDE_NAME[b.dataset.seg]} · Level ${levelOf(diffOf(u, b.dataset.seg))}`;
  });
  const list = state.sessions[state.progArm];
  renderProgressInto($("prog-body"), list);
  const any = sides.some((s) => state.sessions[s].length);
  $("btn-share").hidden = !any;
  $("btn-share-top").hidden = !any;
}
async function share() {
  const bySide = {};
  for (const s of rehabSides(state.user)) bySide[s] = state.sessions[s];
  const text = shareText(state.user.name, bySide);
  try {
    if (navigator.share) await navigator.share({ title: "SmartPhysio report", text });
    else { await navigator.clipboard.writeText(text); toast("Report copied"); }
  } catch (err) {
    if (err && err.name !== "AbortError") toast("Couldn't share the report");
  }
}
$("btn-share").addEventListener("click", share);
$("btn-share-top").addEventListener("click", share);
$("btn-sample").addEventListener("click", async () => {
  busy(true, "Adding sample history…");
  try {
    await data.addSampleHistory(state.progArm);
    await refreshMySessions();
    renderProgressScreen();
    toast("Sample history added");
  } catch (err) { console.error(err); toast("Couldn't add sample data"); }
  finally { busy(false); }
});

// =====================================================================
// SETTINGS (מטופל + פיזיותרפיסטית)
// =====================================================================
function setSwitch(el, on) {
  el.classList.toggle("on", on);
  el.setAttribute("aria-checked", String(on));
}
function renderSettings() {
  const u = state.user;
  if (!u) return;
  const role = u.role;
  document.querySelectorAll("#screen-settings [data-only]").forEach((el) => (el.hidden = el.dataset.only !== role));
  $("set-avatar").textContent = initials(u.name);
  $("set-name").textContent = u.name || "–";
  $("set-email").textContent = `${u.email || ""} · ${role === "physio" ? "Physiotherapist" : "Patient"}`;
  setSwitch($("sw-voice"), !isMuted());
  if (role === "physio") { $("set-my-code").textContent = u.patientCode || "–"; return; }
  for (const s of SIDES) {
    setSwitch($("sw-" + s), !!(u.arms && u.arms[s]));
    $(`sw-${s}-sub`).textContent = `Level ${levelOf(diffOf(u, s))}`;
  }
  const connected = !!u.therapistId;
  $("phys-connected").hidden = !connected;
  $("phys-none").hidden = connected;
  $("code-error").textContent = "";
  if (connected) {
    $("phys-name").textContent = u.therapistName || "Your physiotherapist";
    $("phys-avatar").textContent = initials(u.therapistName);
  }
}
for (const s of SIDES) {
  $("sw-" + s).addEventListener("click", async () => {
    const arms = { ...state.user.arms, [s]: !state.user.arms[s] };
    if (!arms.right && !arms.left) { toast("At least one arm needs to stay in rehab"); return; }
    try {
      await data.updateMyProfile({ arms });
      state.user.arms = arms;
      renderSettings();
    } catch { toast("Couldn't save. Check your connection."); }
  });
}
$("sw-voice").addEventListener("click", () => {
  setMuted(!isMuted());
  try { localStorage.setItem("smartphysio.voice", isMuted() ? "off" : "on"); } catch { /* אין אחסון */ }
  renderSettings();
});
$("btn-connect").addEventListener("click", async () => {
  $("code-error").textContent = "";
  try {
    const name = await data.connectTherapist($("set-code").value);
    state.user.therapistName = name;
    state.user.therapistId = "connected";
    state.user = await data.loadProfile(data.currentUid());
    $("set-code").value = "";
    renderSettings();
    toast(`Connected to ${name}`);
  } catch (err) { $("code-error").textContent = err.message || "Couldn't connect. Try again."; }
});
$("btn-disconnect").addEventListener("click", async () => {
  try {
    await data.disconnectTherapist();
    state.user.therapistId = null;
    state.user.therapistName = null;
    renderSettings();
    toast("Disconnected");
  } catch { toast("Couldn't disconnect. Check your connection."); }
});
$("btn-logout").addEventListener("click", async () => {
  stopAll();
  state.user = null;
  state.sessions = { right: [], left: [] };
  await data.logOut();
});

// =====================================================================
// PHYSIOTHERAPIST: רשימת מטופלים + מסך מטופל
// =====================================================================
async function loadPatients() {
  const u = state.user;
  if (!u) return;
  $("pt-me").textContent = `${u.name} · Physiotherapist`;
  $("pt-code").textContent = u.patientCode || "–";
  $("pt-list").innerHTML = '<p class="muted small">Loading patients…</p>';
  try {
    const patients = await data.listMyPatients();
    const withSessions = await Promise.all(patients.map(async (p) => ({ ...p, sessions: await data.loadSessions(p.uid) })));
    state.patients = withSessions.sort((a, b) => String(a.name).localeCompare(String(b.name)));
    renderPatientList();
  } catch (err) {
    console.error(err);
    $("pt-list").innerHTML = '<p class="form-error">Couldn\'t load your patients. Check your connection.</p>';
  }
}
function renderPatientList() {
  const q = $("pt-search").value.trim().toLowerCase();
  const list = state.patients.filter((p) => !q || String(p.name).toLowerCase().includes(q));
  $("pt-count").textContent = `${state.patients.length} patient${state.patients.length === 1 ? "" : "s"}`;
  if (!state.patients.length) {
    $("pt-list").innerHTML = `<div class="card"><div class="card-title">No patients yet</div>
      <p class="muted small">Give patients your code. Once they enter it in the app, they show up here.</p></div>`;
    return;
  }
  const today = new Date();
  $("pt-list").innerHTML = list.map((p, i) => {
    const days = new Set(p.sessions.map((s) => dayKey(new Date(s.date))));
    const week = Array.from({ length: 7 }, (_, k) => {
      const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 6 + k);
      return `<i class="${days.has(dayKey(d)) ? "on" : ""}"></i>`;
    }).join("");
    const last = p.sessions.length ? new Date(p.sessions[p.sessions.length - 1].date) : null;
    const idle = last ? Math.round((new Date(today.toDateString()) - new Date(last.toDateString())) / 86400000) : null;
    const alert = idle === null ? "No sessions yet" : idle >= 5 ? `No activity ${idle} days` : "";
    const arms = rehabSides(p).map((s) => `${s === "right" ? "R" : "L"} · L${levelOf(diffOf(p, s))}`).join(" / ") || "No arm set";
    const lastText = last ? lastTrainedText(p.sessions).replace("Last: ", "").replace("Trained today", "Today") : "–";
    return `<button class="pt-row" data-pt="${state.patients.indexOf(p)}">
      <div class="avatar">${esc(initials(p.name))}</div>
      <div class="info"><div class="nm">${esc(p.name)}${alert ? `<span class="alert">${esc(alert)}</span>` : ""}</div>
        <div class="sub">${esc(arms)} · ${esc(lastText)}</div>
        <div class="week" role="img" aria-label="Training days in the last 7 days">${week}</div></div>
      <svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg></button>`;
  }).join("");
  $("pt-list").querySelectorAll("[data-pt]").forEach((b) => b.addEventListener("click", () => openPatient(state.patients[+b.dataset.pt])));
}
$("pt-search").addEventListener("input", renderPatientList);
$("btn-copy-code").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(state.user.patientCode); toast("Code copied"); }
  catch { toast(state.user.patientCode); }
});
$("btn-share-code").addEventListener("click", async () => {
  const text = `Join me on SmartPhysio. After you sign up, enter my code in Settings: ${state.user.patientCode}`;
  try {
    if (navigator.share) await navigator.share({ title: "SmartPhysio code", text });
    else { await navigator.clipboard.writeText(text); toast("Invite copied"); }
  } catch { /* המשתמש ביטל */ }
});

function openPatient(p) {
  state.pd = p;
  const sides = rehabSides(p);
  if (!sides.includes(state.pdArm)) state.pdArm = sides[0] || "right";
  $("pd-avatar").textContent = initials(p.name);
  $("pd-name").textContent = p.name;
  $("pd-meta").textContent = sides.length === 2 ? "Both arms" : sides.length ? SIDE_NAME[sides[0]] : "No arm set";
  renderPatientDetail();
  for (const s of SCREENS) $("screen-" + s).hidden = s !== "patient";
}
function renderPatientDetail() {
  const p = state.pd;
  const sides = rehabSides(p);
  armSegmented($("pd-arms"), sides, state.pdArm, (s) => { state.pdArm = s; renderPatientDetail(); });
  const d = diffOf(p, state.pdArm);
  const lvl = levelOf(d);
  $("pd-level").innerHTML = `
    <div><div class="card-title">Current level</div><div class="muted tiny">${SIDE_NAME[state.pdArm]} · set by the adaptation agent</div></div>
    <div class="level-row"><div class="level-num">${lvl}<small> / ${LEVEL_MAX}</small></div>
      <div class="level-bars" style="grid-template-columns: repeat(${LEVEL_MAX}, 1fr)">${Array.from({ length: LEVEL_MAX }, (_, i) => `<i class="${i < lvl ? "on" : ""}"></i>`).join("")}</div></div>
    <div class="params"><div><div class="k">Target angle</div><div class="v">${angleDeg(d)}°</div></div>
      <div><div class="k">Target zone</div><div class="v">±${toleranceDeg(d)}°</div></div>
      <div><div class="k">Reps per set</div><div class="v">${repsOf(d)}</div></div></div>`;
  renderProgressInto($("pd-body"), p.sessions.filter((s) => s.side === state.pdArm));
}
