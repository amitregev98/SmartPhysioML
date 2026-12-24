// =====================================================================
// decisions.js — "why did the agent decide that?" for the physiotherapist (pure logic + HTML)
// ---------------------------------------------------------------------
// Every saved session keeps its set results and the agent's decision after each set
// (main.js → finishSession). This module turns them into a readable history: what each set
// asked for, how the patient did, what the agent chose, and whether a safety rule had the
// final say. It is read-only and makes the adaptive agent transparent.
// =====================================================================

import { normalizeState, angleDeg, toleranceDeg, repsOf } from "./difficulty.js";

const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// Stored session documents are not validated: numbers count only if they are finite numbers (AUD-001 F-03).
const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);
const list = (v) => (Array.isArray(v) ? v : []);

export const ACTION_TEXT = Object.freeze({
  KEEP: "Same level",
  INCREASE_ANGLE: "Higher target angle",
  DECREASE_ANGLE: "Lower target angle",
  DECREASE_ZONE: "Smaller target zone",
  INCREASE_ZONE: "Larger target zone",
  INCREASE_REPS: "More repetitions",
  DECREASE_REPS: "Fewer repetitions",
});
const DIRECTION = Object.freeze({
  KEEP: 0, INCREASE_ANGLE: 1, DECREASE_ANGLE: -1, DECREASE_ZONE: 1, INCREASE_ZONE: -1, INCREASE_REPS: 1, DECREASE_REPS: -1,
});

export const levelLabel = (difficulty) => {
  const d = normalizeState(difficulty);
  return `up to ${angleDeg(d)}° · ±${toleranceDeg(d)}° · ${repsOf(d)} reps`;
};

/** One row per set of a saved session, with the decision taken after it (null after the last set). */
export function sessionRows(session) {
  const sets = list(session.setResults);
  const decisions = list(session.decisions);
  return sets.map((s0, i) => {
    const s = s0 || {};
    const d = decisions[i] || null;
    const action = d ? d.executed : null;
    const hits = num(s.hits), reps = num(s.reps), quality = num(s.quality);
    return {
      set: i + 1,
      label: levelLabel(s.difficulty),
      hits,
      reps,
      pct: reps && hits !== null ? Math.round((100 * hits) / reps) : 0,
      quality: quality === null ? null : Math.round(100 * quality),
      decision: d && {
        action,
        text: ACTION_TEXT[action] || action,
        direction: DIRECTION[action] ?? 0,
        reason: d.reason || "",
        // A direction rule limited the options (the agent chose within them); an override replaced its choice.
        rules: [d.guardActive && "No-harder rule", d.highGuardActive && "No-easier rule", d.progression && "Progression rule"].filter(Boolean),
        overridden: !!d.overridden,
        safety: !!(d.overridden || d.guardActive || d.highGuardActive),
        explored: !!d.explored,
        policy: d.policy || "",
      },
    };
  });
}

/** Totals over sessions: how often the agent went harder / easier / kept, and safety-rule cases. */
export function decisionSummary(sessions) {
  const t = { decisions: 0, harder: 0, easier: 0, same: 0, safety: 0, explored: 0 };
  for (const s of sessions) {
    for (const r of sessionRows(s)) {
      if (!r.decision) continue;
      t.decisions += 1;
      t[r.decision.direction > 0 ? "harder" : r.decision.direction < 0 ? "easier" : "same"] += 1;
      t.safety += r.decision.safety ? 1 : 0;
      t.explored += r.decision.explored ? 1 : 0;
    }
  }
  return t;
}

const DATE_FMT = { weekday: "short", day: "numeric", month: "short" };

/** HTML for the physiotherapist: the latest `limit` sessions, newest first. */
export function decisionsHtml(sessions, { limit = 5 } = {}) {
  const recent = [...sessions].sort((a, b) => (a.date < b.date ? 1 : -1)).slice(0, limit);
  if (!recent.length) return `<p class="muted small">No sessions yet.</p>`;
  const t = decisionSummary(recent);
  const head = `<p class="muted small">Last ${recent.length} session${recent.length > 1 ? "s" : ""}: ${t.decisions} decisions —
    ${t.harder} harder, ${t.easier} easier, ${t.same} same${t.safety ? ` · a safety rule limited the options in ${t.safety}` : ""}.</p>`;
  const blocks = recent.map((s) => {
    const rows = sessionRows(s);
    const date = new Date(s.date).toLocaleDateString("en-GB", DATE_FMT);
    const status = s.completed === false ? `<span class="chip amber">Stopped early</span>` : `<span class="chip teal">Completed</span>`;
    const body = rows.map((r) => {
      const q = r.quality === null ? "" : ` · quality ${r.quality}%`;
      const dec = r.decision
        ? `<div class="dec ${r.decision.direction > 0 ? "up" : r.decision.direction < 0 ? "down" : "same"}">
             ${r.decision.direction > 0 ? "▲" : r.decision.direction < 0 ? "▼" : "●"} ${esc(r.decision.text)}
             ${r.decision.rules.map((x) => `<span class="tag">${esc(x)}</span>`).join("")}${r.decision.overridden ? `<span class="tag">Safety override</span>` : ""}${r.decision.explored ? `<span class="tag">Exploring</span>` : ""}
           </div><div class="why">${esc(r.decision.reason)}</div>`
        : `<div class="why">${s.completed === false ? "The patient stopped here." : "Last set — the next session starts at this level."}</div>`;
      return `<div class="dec-row"><div class="dec-top"><span class="strong">Set ${r.set}</span><span class="muted small">${esc(r.label)}</span></div>
        <div class="small">${r.hits ?? "–"} of ${r.reps ?? "–"} targets · ${r.pct}%${q}</div>${dec}</div>`;
    }).join("");
    return `<details class="dec-session"><summary><span class="strong">${esc(date)}</span>
      <span class="muted small">${rows.length} set${rows.length === 1 ? "" : "s"}</span>${status}</summary>${body}</details>`;
  }).join("");
  return head + blocks;
}
