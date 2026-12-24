// =====================================================================
// main.js — the "conductor": manages screens, accounts and the session flow
// ---------------------------------------------------------------------
// Sign-in:
//   Log in / Create account → (new patient) Setup → Home
//   Physiotherapist → Patients → Patient detail
//
// Session (one arm):
//   Home → calibration → 3-2-1 countdown → set 1 → rest (+ adaptation decision) → … → set 5 → summary → saved to Firebase
//
// On every camera frame (about 30 times per second):
//   1. MediaPipe detects the skeleton              (pose.js)
//   2. Extract the exercising arm and smooth noise (pose.js, geometry.js)
//   3. Compute the shoulder angle                  (geometry.js)
//   4. Update calibration / exercise               (exercise.js)
//   5. Draw                                        (draw.js)
// =====================================================================

import { createPoseDetector, detectPose, extractArm } from "./pose.js";
import { shoulderElevation, PointSmoother, dist, hourToElevation } from "./geometry.js";
import { drawMirroredVideo, drawArm, drawClock } from "./draw.js";
import { Calibration, ClockExercise, PHASE } from "./exercise.js";
const MISS_TIME_MS = new ClockExercise("right").timeoutMs; // a missed repetition counts as the maximum time
import { ANGLE, ZONE, REPS, angleDeg, toleranceDeg, repsOf, levelOf, LEVEL_MAX, zoneRadiusFraction, hourForAngle, repetitionAngles, normalizeState, SETS_PER_SESSION } from "./difficulty.js";
import { loadPrior, makeAgent, SessionLearner } from "./learner.js";
import { closeSet, endSessionEarly, savedSetCount, RestCountdown, loadSavedAgent, agentToSave } from "./session.js";
import * as data from "./data.js";
import { say, unlock, onSay, NUMBER_WORDS, isMuted, setMuted } from "./voice.js";
import { renderProgressInto, shareText, lastTrainedText, dayKey } from "./progress.js";
import { keepScreenOn, allowScreenOff } from "./wakelock.js";
import { QualityTracker } from "./quality.js";
import { placementInstruction, PlacementTracker, PLACEMENT, PLACEMENT_TEXT } from "./positioning.js";
import { runDemo, DEMO_PROFILES } from "./demo.js";
import { decisionsHtml } from "./decisions.js";
import { FrameStats, captureFrom } from "./metrics.js";
import { sessionsCsv, measurementsCsv, fileSlug } from "./export.js";

const SETS = SETS_PER_SESSION; // from Model A (Python)
const REST_SEC = 30;
const SIDES = ["right", "left"];
const SIDE_NAME = { right: "Right arm", left: "Left arm" };

const $ = (id) => document.getElementById(id);
const ctx = $("canvas").getContext("2d");

// ---------- App state ----------
const state = {
  user: null,          // the signed-in user's profile (from Firestore)
  signingUp: false,
  signupRole: "patient",
  setupArm: "both",
  sessions: { right: [], left: [] }, // my sessions, by arm
  progArm: "right",
  patients: [],        // (physiotherapist) my patients + their sessions
  pd: null,            // (physiotherapist) the patient currently open
  pdArm: "right",

  side: "right",
  mode: "idle",        // idle | calibrating | countdown | exercise | rest
  paused: false,       // true while "End session?" is open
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
    otherHip: new PointSmoother(0.5),
  },
  quality: null,       // QualityTracker of the current session (movement quality, quality.js)
};

// =====================================================================
// Small helpers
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

// Every spoken sentence is also shown as a caption
onSay((text) => document.querySelectorAll(".voice-text").forEach((el) => (el.textContent = `“${text}”`)));
try { if (localStorage.getItem("smartphysio.voice") === "off") setMuted(true); } catch { /* no storage */ }

// =====================================================================
// Screen navigation
// =====================================================================
const SCREENS = ["login", "signup", "setup", "home", "camera", "rest", "summary", "progress", "settings", "patients", "patient", "demo"];
function show(name) {
  for (const s of SCREENS) $("screen-" + s).hidden = s !== name;
  if (name === "home") renderHome();
  if (name === "progress") renderProgressScreen();
  if (name === "settings") renderSettings();
  if (name === "patients") loadPatients();
  if (name === "demo") renderDemoProfiles();
}
document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => show(b.dataset.tab)));
document.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => show(b.dataset.go)));

// =====================================================================
// Log in / sign up
// =====================================================================
data.onAuth(async (fbUser) => {
  if (state.signingUp) return; // sign-up handles navigation itself
  if (!fbUser) { state.user = null; show("login"); return; }
  busy(true);
  try {
    state.user = await data.loadProfile(fbUser.uid);
    if (!state.user) { busy(false); show("signup"); return; }
    await afterLogin();
  } catch (err) {
    console.error(err);
    toast(navigator.onLine ? "Couldn't load your account. Check your connection." : "You're offline. Connect once to sign in on this phone.");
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

// ---------- First-time patient setup ----------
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
// HOME (patient)
// =====================================================================
function renderHome() {
  const u = state.user;
  if (!u) return;
  const h = new Date().getHours();
  $("home-hello").textContent = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  $("home-name").textContent = "Hi, " + String(u.name || "").split(" ")[0];

  const sides = rehabSides(u);
  if (!sides.includes(state.side)) {
    // default: an arm not yet trained today
    const today = dayKey(new Date());
    state.side = sides.find((s) => !state.sessions[s].some((x) => dayKey(new Date(x.date)) === today)) || sides[0] || "right";
  }
  $("arm-cards").innerHTML = sides.map((s) => {
    const last = lastTrainedText(state.sessions[s]);
    return `<button class="arm-card${s === state.side ? " on" : ""}" data-arm="${s}" role="radio" aria-checked="${s === state.side}">
      <span class="top"><b>${SIDE_NAME[s]}</b><span class="radio"></span></span>
      <span class="lvl">Level ${levelOf(diffOf(u, s))}</span>
      <span class="lvl-detail">up to ${angleDeg(diffOf(u, s))}° · ±${toleranceDeg(diffOf(u, s))}° · ${repsOf(diffOf(u, s))} reps</span>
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
  unlock(); // enables speech on iPhone — must happen inside a tap
  keepScreenOn(); // the screen won't turn off mid-exercise
  $("start-status").textContent = "";
  busy(true, "Loading camera and pose model…");
  try {
    if (!state.detector) state.detector = await createPoseDetector();
    await startCamera();
  } catch (err) {
    allowScreenOff();
    busy(false);
    $("start-status").textContent = explainError(err);
    console.error(err);
    return;
  }
  const { learner, agentLoadFailed } = await prepareLearner(state.side);
  busy(false);

  state.frameStats = new FrameStats(); // response time and detection rate (spec 4.9, metrics I and III)
  state.setStats = null; // no set of a previous session can count in this one
  state.session = {
    learner,
    agentLoadFailed, // the stored agent could not be read: it is not overwritten at the end (session.js)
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

/**
 * The arm's agent: Dyna-Q with Model B. Loaded from Firebase if the patient has trained before,
 * otherwise starts from the table pre-trained in simulation. If anything fails (no network / permissions),
 * the session continues with the rule baseline — the patient is never stuck.
 * If the saved agent could not be read (offline without a cached copy, a network or permission error),
 * the session learns from the prior in memory but agentLoadFailed keeps it from overwriting the
 * patient's stored agent at the end (AUD-001 S-01).
 */
async function prepareLearner(side) {
  try {
    if (!state.prior) state.prior = await loadPrior();
    const { saved, loadFailed, error } = await loadSavedAgent(() => data.loadAgent(side));
    if (loadFailed) console.warn("agent not loaded, starting from the prior; the stored agent will not be overwritten", error);
    const agent = makeAgent(saved, state.prior);
    return { learner: new SessionLearner(agent, diffOf(state.user, side), SETS), agentLoadFailed: loadFailed };
  } catch (err) {
    console.error("Dyna-Q unavailable, using the rule baseline", err);
    return { learner: null, agentLoadFailed: false };
  }
}

async function startCamera() {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: false,
    video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
  });
  $("video").srcObject = stream;
  await $("video").play();
  // Another app may take the camera mid-session: pause instead of getting stuck.
  stream.getVideoTracks()[0].addEventListener("ended", () => {
    if (state.session && CAMERA_MODES.includes(state.mode) && !state.paused) {
      pauseSession("Camera stopped", "The camera stopped, maybe another app is using it. Tap Keep going to restart it.");
    }
  });
}
function stopCamera() {
  const stream = $("video").srcObject;
  if (stream) stream.getTracks().forEach((t) => t.stop());
  $("video").srcObject = null;
}
function explainError(err) {
  if (!navigator.onLine && !state.detector) return "You're offline. The pose model has to download once with an internet connection.";
  if (err && err.name === "NotAllowedError") return "Camera access was blocked. Allow camera access in your browser settings and try again.";
  if (err && err.name === "NotFoundError") return "No camera was found on this device.";
  if (!window.isSecureContext) return "The camera only works over https.";
  return "Couldn't start: " + (err && err.message ? err.message : err);
}

// =====================================================================
// CAMERA — calibration, countdown and exercise
// =====================================================================
// "End" asks for confirmation first, so an accidental tap doesn't end the session.
// The exercise is paused while the question is open (no misses are counted).
$("btn-exit").addEventListener("click", () => {
  if (state.mode === "measure") { stopAll(); show("settings"); return; }
  if (!state.session) { stopAll(); show("home"); return; }
  pauseSession("End session?", "");
  say("Paused.");
});

const CAMERA_MODES = ["calibrating", "countdown", "exercise"];

/** Pause the camera part of a session and ask whether to keep going or end it. */
function pauseSession(title, note) {
  const n = savedSetCount(state.session, state.setStats); // a full set waiting for the arm to be lowered is saved too
  const saved = n === 0
    ? "Nothing has been saved yet. You can start again any time."
    : `Your ${n} completed ${n === 1 ? "set is" : "sets are"} saved. The adaptive agent will take into account that you stopped early.`;
  $("end-title").textContent = title;
  $("end-text").textContent = note ? `${note} ${saved}` : saved;
  state.paused = true;
  $("end-confirm").hidden = false;
}

// Leaving the app mid-exercise (a call, another app) pauses the session, so no misses are counted.
document.addEventListener("visibilitychange", () => {
  if (document.hidden && state.session && CAMERA_MODES.includes(state.mode) && !state.paused) {
    pauseSession("Paused", "The session paused while you were away.");
  }
});

$("btn-end-cancel").addEventListener("click", () => { resumeFromPause(); });
$("btn-end-confirm").addEventListener("click", () => {
  $("end-confirm").hidden = true;
  state.paused = false;
  if (state.session && savedSetCount(state.session, state.setStats) > 0) finishSession({ quit: true });
  else { stopAll(); show("home"); }
});

/** Continue after "Keep going": calibration restarts, the countdown restarts, and in a set a fresh target is shown. */
async function resumeFromPause() {
  const track = $("video").srcObject && $("video").srcObject.getVideoTracks()[0];
  if (!track || track.readyState === "ended") {
    try { await startCamera(); } // the camera was taken by another app or stopped while away
    catch (err) { console.error(err); $("end-text").textContent = explainError(err); return; }
  }
  $("end-confirm").hidden = true;
  state.paused = false;
  const now = Math.max(performance.now(), state.lastTimestamp + 1);
  if (state.mode === "calibrating") startCalibration();
  else if (state.mode === "countdown") state.countdownStart = now;
  else if (state.mode === "exercise" && state.exercise) {
    if (state.setStats && state.setStats.done >= state.setStats.target) { endSet(); return; }
    state.exercise.start(now); // the paused repetition is not counted
    say("Reach to " + NUMBER_WORDS[state.exercise.hour % 12] + ".");
  }
}
$("btn-mute").addEventListener("click", () => {
  setMuted(!isMuted());
  $("mute-waves").style.display = isMuted() ? "none" : "";
  $("btn-mute").setAttribute("aria-label", isMuted() ? "Unmute voice" : "Mute voice");
});

function stopAll() {
  state.mode = "idle";
  state.paused = false;
  $("end-confirm").hidden = true;
  allowScreenOff();
  clearInterval(state.restTimer);
  stopCamera();
}

function setCameraUI(mode) {
  const calib = mode === "calibrating" || mode === "countdown";
  $("measure-panel").hidden = mode !== "measure";
  if (mode === "measure") {
    ["calib-sheet", "ex-panel", "countdown", "set-bars", "cam-level"].forEach((id) => { $(id).hidden = true; });
    $("cam-eyebrow").textContent = "Trial";
    $("cam-title").textContent = "Accuracy test";
    return;
  }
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
  state.quality = new QualityTracker(); // baseline posture is measured during calibration
  state.placement = new PlacementTracker(); // the whole clock must fit on screen before measuring
  state.placementSpokenAt = -Infinity;
  state.calibRadius = null;
  state.radius = null;
  Object.values(state.smooth).forEach((s) => s.reset());
  state.mode = "calibrating";
  ["chk-view", "chk-arm", "chk-len"].forEach((id) => $(id).classList.remove("ok"));
  setCameraUI("calibrating");
  say("Stand so you can see the whole clock around you.");
}

function startSet(now) {
  const d = state.session.difficulty;
  const repAngles = repetitionAngles(d); // the target angle of each repetition of this set
  state.exercise = new ClockExercise(state.side, {
    zoneFraction: zoneRadiusFraction(d),     // interpretation D1: r_z = 2·sin(τ/2) in arm lengths
    // D-098: the level's angle is the hardest target; it alternates with lower angles (repetitionAngles)
    pickHour: (prev, done) => hourForAngle(repAngles[Math.min(done, repAngles.length - 1)], state.side),
  });
  state.setStats = { target: repsOf(d), done: 0, hits: 0, times: [], maxAngle: 0, totalMs: 0, qualities: [] };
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

// ---------- Main loop ----------
function loop() {
  if (state.mode === "idle" || state.mode === "rest") return;
  requestAnimationFrame(loop);

  const video = $("video");
  if (video.readyState < 2) return;
  const W = video.videoWidth, H = video.videoHeight;
  const canvas = $("canvas");
  if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
  const unit = Math.min(W, H) / 100;

  const now = Math.max(performance.now(), state.lastTimestamp + 1); // MediaPipe requires increasing timestamps
  state.lastTimestamp = now;

  // 1. Detection + processing time (success metric: under 100 ms)
  const t0 = performance.now();
  const landmarks = detectPose(state.detector, video, now);
  const took = performance.now() - t0;
  state.latencyMs = state.latencyMs ? state.latencyMs * 0.9 + took * 0.1 : took;
  $("ex-latency").textContent = Math.round(state.latencyMs) + " ms";

  drawMirroredVideo(ctx, video, W, H);
  if (state.paused) return; // "End session?" is open
  const raw = landmarks ? extractArm(landmarks, state.side, W, H) : null;
  if (state.frameStats && state.mode !== "measure") state.frameStats.add(took, !!(raw && raw.visible));
  if (state.mode === "measure") { runMeasure(raw, now, took, unit); return; }
  if (!landmarks) { $("cam-warning").textContent = "Step into view of the camera"; return; }

  // 2. The exercising arm after smoothing
  const arm = { visible: raw.visible };
  for (const key of Object.keys(state.smooth)) arm[key] = state.smooth[key].update(raw[key]);

  // 3. Angle
  const elevation = shoulderElevation(arm.shoulder, arm.hip, arm.wrist);

  if (state.mode === "calibrating") runCalibration(arm, elevation, now, unit, W, H);
  else if (state.mode === "countdown") runCountdown(arm, now, unit);
  else runExercise(arm, elevation, now, unit, W, H);
}

const PLACEMENT_REPEAT_MS = 4000; // repeat a positioning instruction while it still applies

/**
 * Positioning (before measuring): the clock is drawn around the patient, and calibration only
 * measures while the whole clock fits on screen. Otherwise it restarts and the patient hears
 * where to move (positioning.js).
 */
function placementStep(arm, now, unit, W, H) {
  if (!arm.visible) return state.placement.update("not_visible", now);
  const armLength = dist(arm.shoulder, arm.elbow) + dist(arm.elbow, arm.wrist);
  state.calibRadius = state.calibRadius === null ? armLength : state.calibRadius + 0.2 * (armLength - state.calibRadius);
  const vis = visibleArea(W, H);
  const placement = placementInstruction(arm.shoulder, state.calibRadius, unit * 7.5, vis, overlayTop($("calib-sheet"), W, H));
  drawClock(ctx, arm.shoulder, state.calibRadius, state.side, null, unit);
  return state.placement.update(placement, now);
}

function runCalibration(arm, elevation, now, unit, W, H) {
  const place = placementStep(arm, now, unit, W, H);
  const fits = place.ready;
  if (!fits) {
    state.calibration.reset(); // measure only while the patient stands where the whole clock is visible
    const text = place.placement === "not_visible" ? "Step back so your whole upper body is visible."
      : place.placement === PLACEMENT.OK ? PLACEMENT_TEXT[PLACEMENT.OK] : PLACEMENT_TEXT[place.placement];
    if (place.changed || now - state.placementSpokenAt > PLACEMENT_REPEAT_MS) {
      if (place.placement !== PLACEMENT.OK || place.changed) say(text);
      state.placementSpokenAt = now;
    }
    $("calib-title").textContent = place.placement === PLACEMENT.OK ? "Stay right there" : "Find your spot";
    $("calib-sub").textContent = text;
  }
  const res = fits ? state.calibration.update(arm, elevation, now) : { done: false, progress: 0 };
  if (res.progress > 0) state.quality.addBaseline(arm);
  drawArm(ctx, arm, unit);
  $("cam-warning").textContent = arm.visible ? "" : "Step back so your whole upper body is visible";
  $("chk-view").classList.toggle("ok", fits);
  $("chk-arm").classList.toggle("ok", arm.visible && elevation <= 30);
  $("calib-ring").style.strokeDashoffset = (169.6 * (1 - res.progress)).toFixed(1);
  $("calib-pct").textContent = Math.round(res.progress * 100) + "%";

  if (res.done) {
    state.quality.finishBaseline();
    $("chk-len").classList.add("ok");
    $("calib-title").textContent = "You're all set";
    $("calib-sub").textContent = "Arm length measured. The clock is sized to your body.";
    state.mode = "countdown";
    state.countdownStart = now;
    setCameraUI("countdown");
    say("Get ready. Three, two, one.");
  } else if (fits) {
    $("calib-title").textContent = "Hold still";
    // while measuring, show a fixed explanation; if something is wrong, show the calibration message
    $("calib-sub").textContent = res.progress > 0 ? "Stand in view with your arm relaxed at your side." : res.message;
  }
}

/** y (in camera-image pixels) of the top of an overlay at the bottom of the screen. */
function overlayTop(el, W, H) {
  const c = $("canvas"), cr = c.getBoundingClientRect(), er = el.getBoundingClientRect();
  if (!er.height) return Infinity;
  const scale = Math.max(cr.width / W, cr.height / H);
  return (er.top - cr.top) / scale + visibleArea(W, H).y;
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

  // The clock: centred on the shoulder, radius = arm length (updated from the current shoulder width)
  const center = arm.shoulder;
  const target = armToShoulderRatio * dist(arm.shoulder, arm.otherShoulder);
  state.radius = state.radius === null ? target : state.radius + 0.1 * (target - state.radius);
  const radius = state.radius;

  // Move to the next repetition when the arm is lowered — or via the safety net (RETURN_TIMEOUT_MS), even if the arm is not detected
  // Movement quality: watch for compensation while the patient reaches (one spoken reminder per repetition)
  if (arm.visible && ex.phase === PHASE.REACH) {
    const q = state.quality.update(arm, ex.targetShownAt, now);
    if (q.remind) say(q.remind);
  }
  const repKey = ex.targetShownAt;
  const rep = arm.visible ? ex.update(arm.wrist, elevation, center, radius, now) : null;
  if (rep) rep.quality = state.quality.endRep(repKey);
  if (rep) onRep(rep);
  else if (ex.readyForNext(arm.visible ? elevation : Infinity, now)) {
    if (state.setStats.done >= state.setStats.target) { endSet(); return; }
    const byTimeout = ex.returnTimedOut(now);
    ex.start(now);
    say((byTimeout ? "Let's try the next one. " : "") + "Reach to " + NUMBER_WORDS[ex.hour % 12] + ".");
  }

  const view = ex.targetView(radius, now);
  drawClock(ctx, center, radius, state.side, view, unit);
  drawArm(ctx, arm, unit);

  // Bottom panel: large instruction + repetitions + angle
  const goal = hourToElevation(ex.hour, state.side);
  const prompts = { reach: `Reach to ${ex.hour}`, hold: "Hold it…", done: "Great reach!", miss: "Lower your arm" };
  let prompt = prompts[view.state];
  if (view.state === "done" && now - ex.resultAt > ex.flashMs) prompt = "Lower your arm";
  $("ex-prompt").textContent = arm.visible ? prompt : "Step into view";
  $("ex-prompt").className = "prompt " + view.state;
  $("ex-goal").textContent = goal + "°";
  $("ex-angle").textContent = Math.round(elevation) + "°";
  $("ex-angle").classList.toggle("near", Math.abs(elevation - goal) < 8);

  // Warning if the clock goes outside the visible part of the screen
  const vis = visibleArea(W, H);
  const out = center.x - radius < vis.x || center.x + radius > vis.x + vis.w || center.y - radius < vis.y;
  $("cam-warning").textContent = !arm.visible ? "Keep your whole arm in view" : out ? "Take a step back so the clock fits" : "";
}

/** The canvas is shown with "cover", so part of the image is cropped. Computes what is actually visible. */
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
  s.totalMs += rep.hit ? rep.timeToReachMs : MISS_TIME_MS; // set time for the reward (T)
  s.qualities.push(rep.quality ?? null); // movement quality of this repetition (null = not measured)
  if (rep.hit) { s.hits++; s.times.push(rep.timeToReachMs); say("Great reach!"); }
  else say("Lower your arm. Let's try the next one.");
  $("ex-reps").textContent = String(s.done);
}

// =====================================================================
// End of set → adaptation decision → rest
// =====================================================================
function endSet() {
  // session.js: stores the set result, the agent learns and decides the next set (rule baseline without an agent)
  const { result, before, decision } = closeSet(state.session, state.setStats, SETS);
  if (!decision) { finishSession(); return; }
  showRest(result, before, decision);
}

function showRest(result, before, decision) {
  state.mode = "rest";
  const n = state.session.sets.length;
  $("rest-eyebrow").textContent = `Set ${n} of ${SETS} complete`;
  $("rest-next").textContent = `until set ${n + 1}`;
  $("rest-success").textContent = `${result.hits} of ${result.reps} targets · ${Math.round(result.successRate * 100)}%`;
  const reach = result.avgTimeMs ? `Avg reach ${(result.avgTimeMs / 1000).toFixed(1)} s` : "No targets reached";
  $("rest-time").textContent = result.quality === null ? reach : `${reach} · Movement quality ${Math.round(result.quality * 100)}%`;

  const after = decision.next;
  // One row per difficulty dimension. The badge (Harder/Same/Easier) follows the levels themselves.
  const row = (label, a, b) =>
    `<div class="adapt-row"><div>${label}</div><div class="val">${a !== b ? `<s>${a}</s> → ${b}` : b}</div><span class="badge"></span></div>`;
  $("adapt-rows").innerHTML =
    row("Highest target", angleDeg(before) + "°", angleDeg(after) + "°") +
    row("Target zone", "±" + toleranceDeg(before) + "°", "±" + toleranceDeg(after) + "°") +
    row("Repetitions", repsOf(before), repsOf(after));
  setBadges(decision.executed);
  $("adapt-reason").textContent = decision.reason;
  show("rest");
  const dir = decision.executed.difficultyDirection;
  say(dir === 0 ? "Nice work. Rest for thirty seconds." : dir > 0 ? "Nice work. Next set is a little harder." : "Good effort. Next set is a little easier.");

  // The countdown stands still while the app is hidden, so the next set never starts while the
  // patient is away (no miss for time they could not use, D-060.3; AUD-001 F-02).
  const countdown = new RestCountdown(REST_SEC);
  const tick = () => {
    $("rest-clock").textContent = `0:${String(countdown.left).padStart(2, "0")}`;
    $("rest-ring").style.strokeDashoffset = (490.1 * (1 - countdown.left / REST_SEC)).toFixed(1);
  };
  tick();
  clearInterval(state.restTimer);
  state.restTimer = setInterval(() => {
    const over = countdown.tick(document.hidden);
    tick();
    if (over) resumeAfterRest();
  }, 1000);
}

/**
 * The badge in each row (Harder / Same / Easier), from the action actually executed.
 * The direction comes from Model A: INCREASE_ZONE enlarges the zone, so the exercise gets easier.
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
$("btn-finish").addEventListener("click", () => finishSession({ quit: true }));

// =====================================================================
// Summary and saving
// =====================================================================
async function finishSession({ quit = false } = {}) {
  const ses = state.session;
  stopAll();
  if (!ses) { show("home"); return; }
  // Leaving before the session ends = PATIENT_QUIT: the agent learns that the last decision led to quitting (quit penalty).
  // A full set still waiting for the arm to be lowered is closed first as a completed set (session.js, AUD-001 F-01).
  if (quit) {
    const { learningError } = endSessionEarly(ses, state.setStats, SETS);
    if (learningError) console.error("the agent could not learn from the early end; the session is still saved", learningError);
  }
  if (ses.sets.length === 0) { show("home"); return; }
  const finishedAll = ses.sets.length >= SETS;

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
    completed: finishedAll,
    perf: state.frameStats ? state.frameStats.summary() : null,
    decisions: ses.decisions.map((d) => ({
      policy: d.policy, proposed: d.proposed.name, executed: d.executed.name,
      overridden: d.overridden, reason: d.reason, next: d.next,
      ...(d.performance ? {
        performance: d.performance, explored: d.explored, stateIndex: d.stateIndex,
        guardActive: d.guardActive, highGuardActive: d.highGuardActive, progression: !!d.progression,
      } : {}),
    })),
    ...(ses.learner ? { learning: ses.learner.log } : {}),
  };
  // Save to Firebase: the session + the arm's new difficulty (the next session continues from it)
  try {
    const saving = data.saveSession(record, ses.difficulty);
    const agentJson = agentToSave(ses); // null if the stored agent could not be read (never overwrite it)
    if (ses.learner && !agentJson) console.warn("agent not saved: the stored agent could not be read at the start of this session");
    const agentSaving = agentJson
      ? data.saveAgent(ses.side, agentJson).catch((err) => console.warn("agent not saved (check the Firestore rules for /agents)", err))
      : Promise.resolve();
    const writes = Promise.all([saving, agentSaving]);
    const status = await data.settle(writes); // a quick failure throws → the catch below
    if (status === "pending") {
      toast("Saved on this phone. It will upload when you're back online.");
      writes.catch((err) => { console.error(err); toast("The saved session couldn't be uploaded."); });
    }
    state.user.difficulty = { ...state.user.difficulty, [ses.side]: ses.difficulty };
    state.sessions[ses.side].push(record);
  } catch (err) {
    console.error(err);
    toast("Couldn't save this session. Check your connection.");
  }

  // Summary screen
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
  $("sum-next").textContent = `Next ${ses.side} arm session starts with targets up to ${angleDeg(ses.difficulty)}°, ±${toleranceDeg(ses.difficulty)}° zone and ${repsOf(ses.difficulty)} reps per set. ${lastDecision ? lastDecision.reason : ""}`;
  state.progArm = ses.side;
  show("summary");
  say("Session complete. Well done.");
}

// =====================================================================
// PROGRESS (patient)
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
// SETTINGS (patient + physiotherapist)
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
  try { localStorage.setItem("smartphysio.voice", isMuted() ? "off" : "on"); } catch { /* no storage */ }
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
// PHYSIOTHERAPIST: patient list + patient screen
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
  } catch { /* the user cancelled */ }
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
    <div class="params"><div><div class="k">Highest target</div><div class="v">${angleDeg(d)}°</div></div>
      <div><div class="k">Target zone</div><div class="v">±${toleranceDeg(d)}°</div></div>
      <div><div class="k">Reps per set</div><div class="v">${repsOf(d)}</div></div></div>`;
  const armSessions = p.sessions.filter((s) => s.side === state.pdArm);
  $("pd-decisions").innerHTML = decisionsHtml(armSessions); // decisions.js escapes all saved text
  renderProgressInto($("pd-body"), armSessions);
}

// =====================================================================
// DEMO MODE — a simulated patient trains three sessions; the real agent adapts (demo.js)
// =====================================================================
const DEMO_STEP_MS = 550; // pace of the animation, one set per step
let demoProfile = "average";
let demoTimer = null;

function renderDemoProfiles() {
  const seg = $("demo-profiles");
  seg.innerHTML = "";
  for (const [key, profile] of Object.entries(DEMO_PROFILES)) {
    const b = document.createElement("button");
    b.textContent = profile.label;
    b.classList.toggle("on", key === demoProfile);
    b.addEventListener("click", () => { demoProfile = key; renderDemoProfiles(); });
    seg.appendChild(b);
  }
}

const SVG_NS = "http://www.w3.org/2000/svg";
function svgEl(tag, attrs, text) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  return el;
}

/** Difficulty line and hit-rate bars for the sets shown so far (total = all sets of the demo). */
function drawDemoChart(shown, total, setsPerSession) {
  const svg = $("demo-chart");
  svg.innerHTML = "";
  const left = 26, top = 14, width = 296, height = 112, bottom = top + height;
  const step = width / total, y = (v) => bottom - v * height;
  for (const v of [0, 0.5, 1]) {
    svg.appendChild(svgEl("line", { class: "grid", x1: left, x2: left + width, y1: y(v), y2: y(v) }));
    svg.appendChild(svgEl("text", { x: 2, y: y(v) + 3 }, String(v)));
  }
  for (let k = 0; k * setsPerSession < total; k++) {
    const x = left + k * setsPerSession * step;
    if (k > 0) svg.appendChild(svgEl("line", { class: "sep", x1: x, x2: x, y1: top - 6, y2: bottom }));
    svg.appendChild(svgEl("text", { x: x + 4, y: top - 4 }, `Session ${k + 1}`));
  }
  shown.forEach((e, i) => {
    const h = e.accuracy * height;
    svg.appendChild(svgEl("rect", { class: "dbar", x: left + i * step + step * 0.18, y: bottom - h, width: step * 0.64, height: h, rx: 2 }));
  });
  const pts = shown.map((e, i) => `${(left + (i + 0.5) * step).toFixed(1)},${y(e.d).toFixed(1)}`);
  if (pts.length > 1) svg.appendChild(svgEl("polyline", { class: "dline", points: pts.join(" ") }));
  shown.forEach((e, i) => svg.appendChild(svgEl("circle", { class: "ddot", cx: left + (i + 0.5) * step, cy: y(e.d), r: 3 })));
}

function demoCard(e) {
  const card = document.createElement("div");
  card.className = "demo-set";
  const head = document.createElement("div");
  head.className = "row";
  const title = document.createElement("span");
  title.className = "strong";
  title.textContent = `Set ${e.set}`;
  const chip = document.createElement("span");
  chip.className = "chip navy";
  chip.textContent = e.label;
  head.append(title, chip);
  const result = document.createElement("div");
  result.className = "row small";
  result.textContent = `${e.hits} of ${e.reps} targets reached · ${Math.round(e.accuracy * 100)}%`;
  const dir = document.createElement("div");
  const why = document.createElement("div");
  why.className = "why";
  if (e.decision) {
    const d = e.decision.executed.difficultyDirection;
    dir.className = "demo-dir " + (d > 0 ? "up" : d < 0 ? "down" : "same");
    dir.textContent = d > 0 ? "▲ Next set: harder" : d < 0 ? "▼ Next set: easier" : "● Next set: same level";
    why.textContent = e.decision.reason;
  } else {
    dir.className = "demo-dir same";
    dir.textContent = "Session complete — the next session starts at this level";
    why.textContent = "The agent learns from the whole session before the next one.";
  }
  card.append(head, result, dir, why);
  return card;
}

$("btn-demo-run").addEventListener("click", async () => {
  clearTimeout(demoTimer);
  const btn = $("btn-demo-run");
  btn.disabled = true;
  try {
    if (!state.prior) state.prior = await loadPrior();
  } catch (err) {
    console.error(err);
    $("demo-list").textContent = "Could not load the adaptive agent. Check the connection and try again.";
    btn.disabled = false;
    return;
  }
  const events = runDemo(state.prior, demoProfile, { sessions: 3, seed: Math.floor(Math.random() * 1e9) });
  const list = $("demo-list");
  list.innerHTML = "";
  $("demo-chart-card").hidden = false;
  let i = 0;
  const step = () => {
    if ($("screen-demo").hidden) { btn.disabled = false; return; } // the user left the screen
    const e = events[i];
    if (e.set === 1) {
      const h = document.createElement("div");
      h.className = "demo-session";
      h.textContent = `Session ${e.session}`;
      list.appendChild(h);
    }
    list.appendChild(demoCard(e));
    drawDemoChart(events.slice(0, i + 1), events.length, SETS);
    i += 1;
    if (i < events.length) demoTimer = setTimeout(step, DEMO_STEP_MS);
    else btn.disabled = false;
  };
  step();
});

// =====================================================================
// OFFLINE — keep a copy of the app on the phone (sw.js) and tell the user about the connection
// =====================================================================
if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
  navigator.serviceWorker.register("./sw.js").catch((err) => console.warn("service worker not registered", err));
}
window.addEventListener("offline", () => toast("You're offline. Sessions are saved on this phone and upload later."));
window.addEventListener("online", () => toast("Back online."));

// =====================================================================
// ACCURACY TEST — trial measurements for spec 4.9 (metrics I–III), see docs/TRIAL_PROTOCOL.md
// The participant holds the arm still; the examiner measures with a goniometer and enters the
// reading; the app stores its own angle (median of the last second), the detection rate and the
// processing time. Captures stay on this device until exported.
// =====================================================================
const MEASURE_KEY = "smartphysio.measurements";
const MEASURE_KEEP_MS = 5000;

function loadMeasurements() {
  try { return JSON.parse(localStorage.getItem(MEASURE_KEY) || "[]"); } catch { return []; }
}
function saveMeasurements(rows) {
  try { localStorage.setItem(MEASURE_KEY, JSON.stringify(rows)); return true; } catch { return false; }
}
function measureStatus(text) {
  const n = loadMeasurements().length;
  $("m-status").textContent = text || (n ? `${n} capture${n === 1 ? "" : "s"} saved on this device` : "No captures yet");
}

async function startMeasure() {
  unlock();
  keepScreenOn();
  busy(true, "Loading camera and pose model…");
  try {
    if (!state.detector) state.detector = await createPoseDetector();
    await startCamera();
  } catch (err) {
    allowScreenOff();
    busy(false);
    toast(explainError(err));
    console.error(err);
    return;
  }
  busy(false);
  state.session = null;
  state.side = $("m-arm").value;
  state.measureSamples = [];
  Object.values(state.smooth).forEach((sm) => sm.reset());
  state.mode = "measure";
  show("camera");
  setCameraUI("measure");
  measureStatus();
  requestAnimationFrame(loop);
}

function runMeasure(raw, now, took, unit) {
  let angle = null, visible = false;
  if (raw) {
    const arm = { visible: raw.visible };
    for (const key of Object.keys(state.smooth)) arm[key] = state.smooth[key].update(raw[key]);
    visible = arm.visible;
    if (visible) { angle = shoulderElevation(arm.shoulder, arm.hip, arm.wrist); drawArm(ctx, arm, unit); }
  }
  state.measureSamples.push({ t: now, angle, visible, tookMs: took });
  while (state.measureSamples.length && now - state.measureSamples[0].t > MEASURE_KEEP_MS) state.measureSamples.shift();
  const c = captureFrom(state.measureSamples, now);
  $("m-angle").textContent = c.appAngle === null ? "–" : String(Math.round(c.appAngle));
  const pct = c.detectionRate === null ? null : Math.round(c.detectionRate * 100);
  $("m-detect").textContent = pct === null ? "Detection –" : `Detection ${pct}% · ${Math.round(c.meanMs)} ms`;
  $("m-detect").classList.toggle("low", pct !== null && pct < 90);
  $("cam-warning").textContent = visible ? "" : "Arm not detected: step into view";
}

$("btn-measure").addEventListener("click", startMeasure);
$("m-arm").addEventListener("change", () => {
  state.side = $("m-arm").value;
  Object.values(state.smooth).forEach((sm) => sm.reset());
  state.measureSamples = [];
});
$("btn-m-capture").addEventListener("click", () => {
  const gonio = Number($("m-gonio").value);
  if ($("m-gonio").value === "" || !Number.isFinite(gonio) || gonio < 0 || gonio > 180) {
    measureStatus("Enter the goniometer reading (0–180°) first.");
    return;
  }
  const c = captureFrom(state.measureSamples, Math.max(performance.now(), state.lastTimestamp));
  if (c.appAngle === null) { measureStatus("The arm was not detected in the last second. Try again."); return; }
  const rows = loadMeasurements();
  rows.push({
    participant: $("m-participant").value.trim() || "P?", time: new Date().toISOString(), arm: state.side,
    lighting: $("m-lighting").value, position: $("m-position").value, appAngle: c.appAngle, goniometer: gonio,
    frames: c.frames, detectionRate: c.detectionRate, meanMs: c.meanMs,
  });
  if (!saveMeasurements(rows)) { measureStatus("Couldn't save on this device (storage is blocked)."); return; }
  $("m-gonio").value = "";
  say("Captured.");
  measureStatus(`Captured: app ${c.appAngle}°, goniometer ${gonio}° (error ${Math.round((c.appAngle - gonio) * 10) / 10}°)`);
});
let clearArmedUntil = 0;
$("btn-m-clear").addEventListener("click", () => {
  if (Date.now() > clearArmedUntil) { clearArmedUntil = Date.now() + 3000; measureStatus("Tap Clear again to delete all captures on this device."); return; }
  saveMeasurements([]);
  measureStatus();
});
$("btn-m-export").addEventListener("click", () => {
  const rows = loadMeasurements();
  if (!rows.length) { measureStatus("Nothing to export yet."); return; }
  downloadCsv(`smartphysio-accuracy-${new Date().toISOString().slice(0, 10)}.csv`, measurementsCsv(rows));
});

// =====================================================================
// CSV EXPORT — sessions (patient: own data; physiotherapist: a connected patient)
// =====================================================================
function downloadCsv(name, text) {
  const blob = new Blob(["\ufeff" + text], { type: "text/csv;charset=utf-8" }); // BOM: Excel reads UTF-8
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
$("btn-export-mine").addEventListener("click", () => {
  const all = [...state.sessions.right, ...state.sessions.left];
  if (!all.length) { toast("No sessions to export yet."); return; }
  downloadCsv(`smartphysio-${fileSlug(state.user && state.user.name)}-sessions.csv`, sessionsCsv(all, state.user ? state.user.name : ""));
});
$("btn-export-patient").addEventListener("click", () => {
  const p = state.pd;
  if (!p || !p.sessions.length) { toast("No sessions to export yet."); return; }
  downloadCsv(`smartphysio-${fileSlug(p.name)}-sessions.csv`, sessionsCsv(p.sessions, p.name));
});
