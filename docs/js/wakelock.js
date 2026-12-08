// =====================================================================
// wakelock.js — keeps the phone screen on during a session
// ---------------------------------------------------------------------
// The patient stands about two metres from the phone and doesn't touch it, so without this
// the screen would turn off after 30 seconds mid-exercise. Uses the browser's Screen Wake Lock API.
// If the browser doesn't support it, we simply continue without it (no error shown to the user).
// =====================================================================

let lock = null;
let wanted = false;

async function acquire() {
  if (!wanted || lock || !("wakeLock" in navigator) || document.visibilityState !== "visible") return;
  try {
    lock = await navigator.wakeLock.request("screen");
    lock.addEventListener("release", () => { lock = null; });
  } catch (err) {
    console.warn("Wake lock not available:", err && err.message);
  }
}

// The browser releases the lock when switching to another app — request it again on return
document.addEventListener("visibilitychange", acquire);

/** Called at the start of a session (from a tap). */
export function keepScreenOn() {
  wanted = true;
  return acquire();
}

/** Called at the end of a session. */
export function allowScreenOff() {
  wanted = false;
  if (lock) lock.release().catch(() => {});
  lock = null;
}

export const isScreenKeptOn = () => !!lock;
