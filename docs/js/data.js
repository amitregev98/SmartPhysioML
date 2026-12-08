// =====================================================================
// data.js — כל העבודה מול Firebase: התחברות, פרופיל, סשנים, פיזיותרפיסטית
// ---------------------------------------------------------------------
// מבנה הנתונים ב-Firestore:
//
//   users/{uid}                     ← משתמש (מטופל או פיזיותרפיסטית)
//     name, email, role ("patient" | "physio"), createdAt
//     arms: { right: true/false, left: true/false }     ← אילו ידיים בשיקום
//     difficulty: { right: {...}, left: {...} }         ← מצב Model A נפרד לכל יד
//     agent: { right: {...}, left: {...} }              ← (בהמשך) טבלת Q לכל יד
//     therapistId, therapistName                        ← אם המטופל מחובר
//     patientCode                                       ← (לפיזיותרפיסטית) הקוד שלה
//
//   users/{uid}/sessions/{id}       ← סשן אחד, של יד אחת
//   codes/{code}                    ← קוד → איזו פיזיותרפיסטית
//
// כללי האבטחה (firestore.rules) מבטיחים שכל אחד רואה רק את שלו,
// ופיזיותרפיסטית רואה (קריאה בלבד) רק מטופלים שהתחברו אליה.
// =====================================================================

import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import {
  getAuth, onAuthStateChanged, createUserWithEmailAndPassword,
  signInWithEmailAndPassword, signOut, sendPasswordResetEmail,
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js";
import {
  getFirestore, doc, getDoc, setDoc, updateDoc, addDoc, collection,
  query, where, orderBy, getDocs, writeBatch,
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";
import { firebaseConfig } from "./firebase-config.js";
import { INITIAL_STATE } from "./difficulty.js";

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);

// ---------- התחברות ----------
export const onAuth = (fn) => onAuthStateChanged(auth, fn);
export const currentUid = () => auth.currentUser && auth.currentUser.uid;
export const logIn = (email, password) => signInWithEmailAndPassword(auth, email, password);
export const logOut = () => signOut(auth);
export const resetPassword = (email) => sendPasswordResetEmail(auth, email);

/** הרשמה: יוצר משתמש + מסמך פרופיל. לפיזיותרפיסטית גם קוד מטופלים. */
export async function signUp({ name, email, password, role }) {
  const cred = await createUserWithEmailAndPassword(auth, email, password);
  const uid = cred.user.uid;
  const profile = {
    name, email, role,
    createdAt: new Date().toISOString(),
    arms: { right: false, left: false },
    setupDone: role === "physio",
    difficulty: { right: { ...INITIAL_STATE }, left: { ...INITIAL_STATE } }, // Model A, רמה נפרדת לכל יד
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

// ---------- פרופיל ----------
export async function loadProfile(uid) {
  const snap = await getDoc(doc(db, "users", uid));
  return snap.exists() ? { uid, ...snap.data() } : null;
}
export const updateMyProfile = (fields) => updateDoc(doc(db, "users", currentUid()), fields);

// ---------- קוד פיזיותרפיסטית ----------
const CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"; // בלי 0/O ו-1/I/L שמתבלבלים
function randomCode() {
  let s = "";
  for (let i = 0; i < 6; i++) s += CODE_CHARS[Math.floor(Math.random() * CODE_CHARS.length)];
  return s.slice(0, 3) + "-" + s.slice(3);
}
async function createPatientCode(uid, name) {
  for (let attempt = 0; attempt < 5; attempt++) {
    const code = randomCode();
    const ref = doc(db, "codes", code);
    if ((await getDoc(ref)).exists()) continue; // תפוס — מנסים קוד אחר
    await setDoc(ref, { therapistId: uid, therapistName: name });
    return code;
  }
  throw new Error("Couldn't create a patient code. Try again.");
}
export const normalizeCode = (raw) => {
  const s = String(raw || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
  return s.length === 6 ? s.slice(0, 3) + "-" + s.slice(3) : null;
};

/** מטופל מתחבר לפיזיותרפיסטית לפי קוד. מחזיר את שמה. */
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

// ---------- סשנים ----------
export async function saveSession(session, difficultyAfter) {
  const uid = currentUid();
  await addDoc(collection(db, "users", uid, "sessions"), session);
  await updateDoc(doc(db, "users", uid), { [`difficulty.${session.side}`]: difficultyAfter });
}

/** כל הסשנים של משתמש (שלי, או של מטופל שלי), מהישן לחדש. */
export async function loadSessions(uid = currentUid()) {
  const snap = await getDocs(query(collection(db, "users", uid, "sessions"), orderBy("date")));
  return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

// ---------- פיזיותרפיסטית ----------
export async function listMyPatients() {
  const snap = await getDocs(query(collection(db, "users"), where("therapistId", "==", currentUid())));
  return snap.docs.map((d) => ({ uid: d.id, ...d.data() }));
}

// ---------- נתוני דוגמה (להדגמה בלבד, מסומנים sample) ----------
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
