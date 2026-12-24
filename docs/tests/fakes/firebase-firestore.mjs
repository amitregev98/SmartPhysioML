// =====================================================================
// In-memory FAKE of the Firestore functions that docs/js/data.js imports (ALG-003, D-085 Proposed).
// TEST-ONLY. It replaces https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js through the
// fail-closed resolver in register.mjs, so the REAL data.js / session.js / learner.js / rl.js run
// against it with no network.
//
// Contract (what the fake checks, and what it does NOT model):
//   • a document is stored as a DEEP CLONE under its slash path, e.g. "users/u1/agents/right";
//   • writes are rejected like Firestore rejects them: an array directly inside an array (nested
//     arrays) and `undefined` values (data.js does not set ignoreUndefinedProperties);
//   • reads return clones with exists() / data(); updateDoc applies dotted field paths;
//   • every operation is appended to `fake.log` as [operation, path];
//   • `fake.failGetDoc(path)` can be set to make getDoc throw (read failure, S-01).
// NOT modelled: the SDK's offline cache and write ordering, security rules (firestore.rules), server
// timestamps, transactions, listeners. Claims from tests that use this fake are limited to the app's
// own code paths (PLAN §5 R-6).
// =====================================================================

export const fake = {
  store: new Map(),
  log: [],
  failGetDoc: null, // (path) => true to make getDoc(path) throw
  nextId: 1,
  reset() {
    this.store.clear();
    this.log.length = 0;
    this.failGetDoc = null;
    this.nextId = 1;
  },
};

function check(value, path, insideArray = false) {
  if (value === undefined) throw new Error(`Function setDoc() called with invalid data. Unsupported field value: undefined (${path})`);
  if (Array.isArray(value)) {
    if (insideArray) throw new Error(`Function setDoc() called with invalid data. Nested arrays are not supported (${path})`);
    value.forEach((v, i) => check(v, `${path}[${i}]`, true));
  } else if (value && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) check(v, `${path}.${k}`, false);
  }
}

const clone = (value) => structuredClone(value);
const pathOf = (parts) => parts.join("/");

export function initializeFirestore() { return { fake: true }; }
export function getFirestore() { return { fake: true }; }
export function persistentLocalCache(options) { return { persistentLocalCache: options }; }
export function persistentMultipleTabManager() { return { tabManager: true }; }

export function doc(_db, ...parts) { return { type: "doc", path: pathOf(parts), id: parts[parts.length - 1] }; }
export function collection(_db, ...parts) { return { type: "collection", path: pathOf(parts) }; }
export function where(field, op, value) { return { where: [field, op, value] }; }
export function orderBy(field) { return { orderBy: field }; }
export function query(ref, ...constraints) { return { ...ref, constraints }; }

function snapshot(path) {
  const stored = fake.store.get(path);
  return { id: path.split("/").pop(), exists: () => stored !== undefined, data: () => (stored === undefined ? undefined : clone(stored)) };
}

export async function getDoc(ref) {
  fake.log.push(["getDoc", ref.path]);
  if (fake.failGetDoc && fake.failGetDoc(ref.path)) throw new Error(`fake read failure: ${ref.path}`);
  return snapshot(ref.path);
}

export async function setDoc(ref, data) {
  check(data, ref.path);
  fake.log.push(["setDoc", ref.path]);
  fake.store.set(ref.path, clone(data));
}

export async function updateDoc(ref, fields) {
  check(fields, ref.path);
  fake.log.push(["updateDoc", ref.path]);
  const current = clone(fake.store.get(ref.path) ?? {});
  for (const [dotted, value] of Object.entries(fields)) {
    const keys = dotted.split(".");
    let target = current;
    for (const k of keys.slice(0, -1)) target = target[k] ??= {};
    target[keys[keys.length - 1]] = clone(value);
  }
  fake.store.set(ref.path, current);
}

export async function addDoc(ref, data) {
  check(data, ref.path);
  const id = `auto${fake.nextId++}`;
  const path = `${ref.path}/${id}`;
  fake.log.push(["addDoc", path]);
  fake.store.set(path, clone(data));
  return { id, path };
}

export async function getDocs(q) {
  fake.log.push(["getDocs", q.path]);
  const prefix = `${q.path}/`;
  const docs = [...fake.store.keys()]
    .filter((p) => p.startsWith(prefix) && !p.slice(prefix.length).includes("/"))
    .map((p) => snapshot(p));
  return { docs };
}

export function writeBatch() {
  const ops = [];
  return {
    set(ref, data) { check(data, ref.path); ops.push([ref.path, clone(data)]); },
    async commit() { for (const [p, d] of ops) { fake.log.push(["batch.set", p]); fake.store.set(p, d); } },
  };
}
