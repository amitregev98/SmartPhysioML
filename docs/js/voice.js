// =====================================================================
// voice.js — הנחיות קוליות בעזרת מנוע הדיבור המובנה של הדפדפן
// ---------------------------------------------------------------------
// המשתמש עומד רחוק מהטלפון, ולכן ההנחיות נאמרות בקול.
// באייפון הדיבור עובד רק אחרי לחיצה ראשונה של המשתמש → unlock().
// =====================================================================

const synth = typeof window !== "undefined" ? window.speechSynthesis : null;
let muted = false;
let lastText = "";
const listeners = new Set();

export const NUMBER_WORDS = ["twelve", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven"];

/** נקרא מתוך לחיצה (כפתור Start) כדי לאפשר דיבור באייפון. */
export function unlock() {
  if (!synth) return;
  const u = new SpeechSynthesisUtterance(" ");
  u.volume = 0;
  synth.speak(u);
}

/** אומר משפט בקול (ומעדכן את הכיתוב שמוצג על המסך). */
export function say(text) {
  lastText = text;
  listeners.forEach((fn) => fn(text));
  if (!synth || muted) return;
  synth.cancel(); // משפט חדש מחליף את הקודם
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
