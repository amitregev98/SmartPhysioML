// =====================================================================
// voice.js — spoken instructions using the browser's built-in speech engine
// ---------------------------------------------------------------------
// The user stands away from the phone, so instructions are spoken aloud.
// On iPhone, speech works only after the user's first tap → unlock().
// =====================================================================

const synth = typeof window !== "undefined" ? window.speechSynthesis : null;
let muted = false;
let lastText = "";
const listeners = new Set();

export const NUMBER_WORDS = ["twelve", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven"];

/** Called from a tap (the Start button) to enable speech on iPhone. */
export function unlock() {
  if (!synth) return;
  const u = new SpeechSynthesisUtterance(" ");
  u.volume = 0;
  synth.speak(u);
}

/** Speaks a sentence aloud (and updates the caption shown on screen). */
export function say(text) {
  lastText = text;
  listeners.forEach((fn) => fn(text));
  if (!synth || muted) return;
  synth.cancel(); // a new sentence replaces the previous one
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-US";
  u.rate = 0.95;
  synth.speak(u);
}

export const onSay = (fn) => listeners.add(fn);
export const lastSaid = () => lastText;
export const isMuted = () => muted;
export function setMuted(v) {
  muted = v;
  if (muted && synth) synth.cancel();
}
