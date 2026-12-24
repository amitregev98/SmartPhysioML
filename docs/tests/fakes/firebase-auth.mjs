// In-memory FAKE of firebase-auth.js for docs/tests/persistence.test.mjs (TEST-ONLY, ALG-003, D-085 Proposed).
// `auth.currentUser` is set by the test (fakeAuth.signInAs); no network, no real accounts.

const auth = { currentUser: null };
const listeners = [];

export const fakeAuth = {
  auth,
  signInAs(uid) {
    auth.currentUser = uid ? { uid } : null;
    for (const fn of listeners) fn(auth.currentUser);
  },
};

export function getAuth() { return auth; }
export function onAuthStateChanged(_auth, fn) { listeners.push(fn); return () => {}; }
export async function createUserWithEmailAndPassword() { throw new Error("fake auth: sign-up is not modelled"); }
export async function signInWithEmailAndPassword() { throw new Error("fake auth: use fakeAuth.signInAs"); }
export async function signOut() { fakeAuth.signInAs(null); }
export async function sendPasswordResetEmail() {}
