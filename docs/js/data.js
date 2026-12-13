// =====================================================================
// data.js — all Firebase work: sign-in, profile, sessions, physiotherapist
// ---------------------------------------------------------------------
// Firestore data model:
//
//   users/{uid}                     ← a user (patient or physiotherapist)
//     name, email, role ("patient" | "physio"), createdAt
//     arms: { right: true/false, left: true/false }     ← which arms are in rehabilitation
//     difficulty: { right: {...}, left: {...} }         ← a separate Model A state per arm
//     therapistId, therapistName                        ← if the patient is connected
//     patientCode                                       ← (physiotherapist) her patient code
//
//   users/{uid}/sessions/{id}       ← one session, of one arm
//   users/{uid}/agents/{side}       ← the Dyna-Q agent of each arm (personal Q-table)
//   codes/{code}                    ← code → which physiotherapist
//
// The security rules (firestore.rules) make sure everyone sees only their own data,
// and a physiotherapist sees (read-only) only patients who connected to her.
// =====================================================================

import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import {
  getAuth, onAuthStateChanged, createUserWithEmailAndPassword,
  signInWithEmailAndPassword, signOut, sendPasswordResetEmail,
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js";
import {
  getFirestore, initializeFirestore, persistentLocalCache, persistentMultipleTabManager,
  doc, getDoc, setDoc, updateDoc, addDoc, collection,
  query, where, orderBy, getDocs, writeBatch,
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";
import { firebaseConfig } from "./firebase-config.js";
import { INITIAL_STATE } from "./difficulty.js";

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
// Local cache on the phone: data loads without a connection, and writes made offline are kept
// on the device and uploaded automatically when the connection returns. If the browser does
// not allow it (for example some private modes), fall back to the default in-memory cache.
function openDb() {
  try {
    return initializeFirestore(app, { localCache: persistentLocalCache({ tabManager: persistentMultipleTabManager() }) });
  } catch (err) {
    console.warn("offline cache unavailable, using memory cache", err);
    return getFirestore(app);
  }
}
const db = openDb();

export { settle } from "./settle.js"; // waits for a write at most a few seconds (offline-safe)

// ---------- Sign-in ----------
export const onAuth = (fn) => onAuthStateChanged(auth, fn);
export const currentUid = () => auth.currentUser && auth.currentUser.uid;
export const logIn = (email, password) => signInWithEmailAndPassword(auth, email, password);
export const logOut = () => signOut(auth);
export const resetPassword = (email) => sendPasswordResetEmail(auth, email);

/** Sign-up: creates a user + profile document. A physiotherapist also gets a patient code. */
export async function signUp({ name, email, password, role }) {
  const cred = await createUserWithEmailAndPassword(auth, email, password);
  const uid = cred.user.uid;
  const profile = {
    name, email, role,
    createdAt: new Date().toISOString(),
    arms: { right: false, left: false },
    setupDone: role === "physio",
    difficulty: { right: { ...INITIAL_STATE }, left: { ...INITIAL_STATE } }, // Model A, a separate level per arm
    therapistId: null,
    therapistName: null,
  };
  await setDoc(doc(db, "users", uid), profile);
  if (role === "physio") {
    profile.patientCode = await createPatientCode(uid, name);
    await updateDoc(doc(db, "users", uid), { patientCode: profile.patientCode });
  }
  return { uid, ...profile };
}

// ---------- Profile ----------
export async function loadProfile(uid) {
  const snap = await getDoc(doc(db, "users", uid));
  return snap.exists() ? { uid, ...snap.data() } : null;
}
export const updateMyProfile = (fields) => updateDoc(doc(db, "users", currentUid()), fields);

// ---------- Physiotherapist code ----------
const CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"; // no 0/O or 1/I/L, which get confused
function randomCode() {
  let s = "";
  for (let i = 0; i < 6; i++) s += CODE_CHARS[Math.floor(Math.random() * CODE_CHARS.length)];
  return s.slice(0, 3) + "-" + s.slice(3);
}
async function createPatientCode(uid, name) {
  for (let attempt = 0; attempt < 5; attempt++) {
    const code = randomCode();
    const ref = doc(db, "codes", code);
    if ((await getDoc(ref)).exists()) continue; // taken — try another code
    await setDoc(ref, { therapistId: uid, therapistName: name });
    return code;
  }
  throw new Error("Couldn't create a patient code. Try again.");
}
export const normalizeCode = (raw) => {
  const s = String(raw || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
  return s.length === 6 ? s.slice(0, 3) + "-" + s.slice(3) : null;
};

/** A patient connects to a physiotherapist by code. Returns her name. */
export async function connectTherapist(rawCode) {
  const code = normalizeCode(rawCode);
  if (!code) throw new Error("A code has 6 letters and numbers, like K7P-2QX.");
  const snap = await getDoc(doc(db, "codes", code));
  if (!snap.exists()) throw new Error("We couldn't find that code. Check it with your physiotherapist.");
  const { therapistId, therapistName } = snap.data();
  await updateMyProfile({ therapistId, therapistName });
  return therapistName;
}
export const disconnectTherapist = () => updateMyProfile({ therapistId: null, therapistName: null });

// ---------- Sessions ----------
export function saveSession(session, difficultyAfter) {
  const uid = currentUid();
  // Both writes are queued at once (not one after the other), so that offline neither waits for the other.
  return Promise.all([
    addDoc(collection(db, "users", uid, "sessions"), session),
    updateDoc(doc(db, "users", uid), { [`difficulty.${session.side}`]: difficultyAfter }),
  ]);
}

// ---------- Dyna-Q agent per arm ----------
/** The arm's saved agent (or null if it has not trained yet / no permission). */
export async function loadAgent(side, uid = currentUid()) {
  const snap = await getDoc(doc(db, "users", uid, "agents", side));
  return snap.exists() ? snap.data() : null;
}
export const saveAgent = (side, agentJson) =>
  setDoc(doc(db, "users", currentUid(), "agents", side), { ...agentJson, side, updatedAt: new Date().toISOString() });

/** All sessions of a user (mine, or my patient's), oldest first. */
export async function loadSessions(uid = currentUid()) {
  const snap = await getDocs(query(collection(db, "users", uid, "sessions"), orderBy("date")));
  return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

// ---------- Physiotherapist ----------
export async function listMyPatients() {
  const snap = await getDocs(query(collection(db, "users"), where("therapistId", "==", currentUid())));
  return snap.docs.map((d) => ({ uid: d.id, ...d.data() }));
}

// ---------- Sample data (demo only, marked sample) ----------
export async function addSampleHistory(side, today = new Date()) {
  const uid = currentUid();
  const angles = side === "left"
    ? [96, 98, 100, 101, 104, 105, 108, 110, 112, 114, 116, 118]
    : [110, 112, 115, 118, 120, 122, 125, 128, 130, 131, 134, 136, 140, 142, 145, 148];
  const skip = side === "left" ? new Set([2, 4, 7, 11, 14, 17]) : new Set([3, 9, 15]);
  const batch = writeBatch(db);
  let k = 0;
  for (let i = 20; i >= 1 && k < angles.length; i--) {
    if (skip.has(i)) continue;
    const date = new Date(today);
    date.setDate(today.getDate() - i);
    date.setHours(side === "left" ? 19 : 18, 0, 0, 0);
    batch.set(doc(collection(db, "users", uid, "sessions")), {
      sample: true, date: date.toISOString(), side,
      durationSec: 540 + ((k * 37) % 120), sets: 5,
      successRate: Math.round((0.68 + ((k * 7) % 17) / 100) * 100) / 100,
      avgTimeMs: 1500 + ((k * 13) % 6) * 100,
      maxAngle: angles[k],
      level: Math.min(4, 1 + Math.floor(k / 6)),
    });
    k++;
  }
  await batch.commit();
}
