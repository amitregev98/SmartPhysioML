// =====================================================================
// Fail-closed module resolver for the persistence tests (TEST-ONLY, ALG-003, D-085 Proposed).
// Import this module BEFORE dynamically importing docs/js/data.js. It maps exactly the three Firebase
// CDN specifiers that data.js imports to the in-memory fakes in this folder and THROWS for any other
// http: / https: specifier, so no remote code can be loaded and no live Firebase can be reached.
// Uses node:module registerHooks (synchronous, in-thread; Node >= 22.15 / 23.5).
// =====================================================================
import { registerHooks } from "node:module";

const BASE = "https://www.gstatic.com/firebasejs/10.12.2/";
const MAP = {
  [`${BASE}firebase-app.js`]: new URL("./firebase-app.mjs", import.meta.url).href,
  [`${BASE}firebase-auth.js`]: new URL("./firebase-auth.mjs", import.meta.url).href,
  [`${BASE}firebase-firestore.js`]: new URL("./firebase-firestore.mjs", import.meta.url).href,
};

export const resolverLog = { mapped: [], rejected: [] };

if (typeof registerHooks !== "function") throw new Error("node:module registerHooks is required (Node >= 22.15)");

registerHooks({
  resolve(specifier, context, nextResolve) {
    if (Object.hasOwn(MAP, specifier)) {
      resolverLog.mapped.push(specifier);
      return { url: MAP[specifier], shortCircuit: true };
    }
    if (/^https?:/i.test(specifier)) {
      resolverLog.rejected.push(specifier);
      throw new Error(`fail-closed resolver: remote module ${specifier} is not allowed in tests`);
    }
    return nextResolve(specifier, context);
  },
});
