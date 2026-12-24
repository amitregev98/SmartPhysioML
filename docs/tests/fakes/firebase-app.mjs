// In-memory FAKE of firebase-app.js (TEST-ONLY, ALG-003, D-085 Proposed): no network, no real project.
export function initializeApp(config) { return { fake: true, options: { ...config } }; }
