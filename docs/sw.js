// =====================================================================
// sw.js — service worker: the app keeps working without a connection
// ---------------------------------------------------------------------
// • The app's own files: network first (so updates always arrive), and the copy saved on the
//   phone when there is no connection.
// • Pinned library versions (Firebase SDK, MediaPipe and its pose model): saved on the phone the
//   first time and then served from there, so a session can start offline after one online visit.
// • Everything else (Firebase sign-in and database traffic) is not touched: Firestore has its own
//   offline cache (data.js).
// =====================================================================

const APP_CACHE = "smartphysio-app-v4"; // v4: learner.js validates stored agents (ALG-003 C-9, D-087 Proposed)
const LIB_CACHE = "smartphysio-libs-v1";

// Keep in sync with the files in docs/ (tests/logic.test.mjs checks every js/ file is listed).
const APP_FILES = [
  "./", "./index.html", "./manifest.json", "./css/style.css",
  "./img/logo.png", "./icons/icon-192.png", "./icons/icon-512.png",
  "./js/adapt.js", "./js/data.js", "./js/decisions.js", "./js/demo.js", "./js/difficulty.js",
  "./js/draw.js", "./js/exercise.js", "./js/export.js", "./js/firebase-config.js", "./js/geometry.js",
  "./js/learner.js", "./js/main.js", "./js/metrics.js", "./js/pose.js", "./js/positioning.js", "./js/progress.js",
  "./js/quality.js", "./js/reward.js", "./js/rl.js", "./js/session.js", "./js/settle.js", "./js/voice.js", "./js/wakelock.js",
  "./js/model/model_a.js", "./js/model/dyna_q_prior.json",
];

// Libraries with a version in the URL, so a saved copy never goes stale.
const LIBRARY_PREFIXES = [
  "https://www.gstatic.com/firebasejs/10.12.2/",
  "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14",
  "https://storage.googleapis.com/mediapipe-models/pose_landmarker/",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(APP_CACHE).then((cache) => cache.addAll(APP_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== APP_CACHE && k !== LIB_CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

async function networkFirst(request) {
  const cache = await caches.open(APP_CACHE);
  try {
    const response = await fetch(request);
    if (response.ok) cache.put(request, response.clone());
    return response;
  } catch (err) {
    const saved = await cache.match(request, { ignoreSearch: true });
    if (saved) return saved;
    if (request.mode === "navigate") return cache.match("./index.html");
    throw err;
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(LIB_CACHE);
  const saved = await cache.match(request);
  if (saved) return saved;
  const response = await fetch(request);
  if (response.ok) cache.put(request, response.clone());
  return response;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin === self.location.origin) {
    if (url.pathname.endsWith("/sw.js")) return;
    event.respondWith(networkFirst(request));
  } else if (LIBRARY_PREFIXES.some((prefix) => request.url.startsWith(prefix))) {
    event.respondWith(cacheFirst(request));
  }
  // any other request (Firebase sign-in, Firestore) goes straight to the network
});
