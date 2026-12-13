// =====================================================================
// voice.js — spoken instructions using the browser's built-in speech engine
// ---------------------------------------------------------------------
// The user stands away from the phone, so instructions are spoken aloud.
// On iPhone, speech works only after the user's first tap → unlock().
// On a phone set to another language (for example Hebrew) the default voice may not be English,
// so an English voice is chosen explicitly when the browser offers one.
// =====================================================================

const synth = typeof window !== "undefined" ? window.speechSynthesis : null;
let muted = false;
let lastText = "";
const listeners = new Set();
let englishVoice = null;
let pending = null;

/** Prefer an en-US voice, then any English voice. The voice list may load after the page. */
function pickVoice() {
  if (!synth) return;
  const voices = synth.getVoices();
  englishVoice = voices.find((v) => v.lang === "en-US") || voices.find((v) => /^en[-_]/i.test(v.lang)) || null;
}
if (synth) {
  pickVoice();
  if ("onvoiceschanged" in synth) synth.addEventListener("voiceschanged", pickVoice);
}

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
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-US";
  if (englishVoice) u.voice = englishVoice;
  u.rate = 0.95;
  clearTimeout(pending);
  if (synth.speaking || synth.pending) {
    synth.cancel(); // a new sentence replaces the previous one
    // Safari can drop an utterance spoken right after cancel(); wait a moment first.
    pending = setTimeout(() => synth.speak(u), 60);
  } else {
    synth.speak(u);
  }
}

export const onSay = (fn) => listeners.add(fn);
export const lastSaid = () => lastText;
export const isMuted = () => muted;
export function setMuted(v) {
  muted = v;
  if (muted && synth) { clearTimeout(pending); synth.cancel(); }
}
