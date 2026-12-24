// =====================================================================
// export.js — CSV files for the evaluation (pure logic)
// ---------------------------------------------------------------------
// sessionsCsv: one row per set of every session (what was asked, how the patient did, the
//              agent's decision, and the session's response time and detection rate).
// measurementsCsv: the accuracy-test captures (app angle vs goniometer angle).
// Both are read by scripts/analyze_trial.py. Values are written with "." decimals and quoted
// when needed, so Excel and Python read them the same way.
// =====================================================================

import { normalizeState, angleDeg, toleranceDeg, repsOf } from "./difficulty.js";

// A text cell starting with = + - @ (or a tab / carriage return) could run as a formula when the file
// is opened in a spreadsheet; it gets a leading ' so it stays text (AUD-001 S-04). Numbers are never
// changed, so a negative error such as -3.6 stays a number.
const FORMULA_START = /^[=+\-@\t\r]/;
const cell = (v) => {
  if (v === null || v === undefined) return "";
  let s = String(v);
  if (typeof v !== "number" && FORMULA_START.test(s)) s = "'" + s;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};
export const toCsv = (header, rows) => [header, ...rows].map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";

export const SESSION_COLUMNS = [
  "participant", "session_date", "arm", "session_completed", "set", "target_angle_deg", "tolerance_deg",
  "repetitions", "hits", "hit_rate", "avg_reach_s", "max_angle_deg", "movement_quality",
  "decision", "decision_reason", "rule_no_harder", "rule_no_easier", "explored",
  "session_frames", "session_detection_rate", "session_mean_ms", "session_p95_ms",
];

const round = (v, d = 3) => (v === null || v === undefined || !Number.isFinite(v) ? null : Math.round(v * 10 ** d) / 10 ** d);

/** One row per set of each session. `participant` labels the rows (a name or a trial code). */
export function sessionsCsv(sessions, participant = "") {
  const rows = [];
  for (const s of [...sessions].sort((a, b) => (a.date < b.date ? -1 : 1))) {
    const perf = s.perf || {};
    // A stored session is read back from the browser, so a damaged record may hold something other
    // than an array here; it then contributes no rows instead of stopping the export (INT-001W R-2).
    const setResults = Array.isArray(s.setResults) ? s.setResults : [];
    const decisions = Array.isArray(s.decisions) ? s.decisions : [];
    setResults.forEach((set, i) => {
      const d = normalizeState(set.difficulty);
      const dec = decisions[i];
      rows.push([
        participant, s.date, s.side, s.completed === false ? "no" : "yes", i + 1, angleDeg(d), toleranceDeg(d),
        set.reps, set.hits, set.reps ? round(set.hits / set.reps) : null,
        set.avgTimeMs ? round(set.avgTimeMs / 1000, 2) : null, round(set.maxAngle, 1), round(set.quality),
        dec ? dec.executed : null, dec ? dec.reason : null,
        dec ? (dec.guardActive ? "yes" : "no") : null, dec ? (dec.highGuardActive ? "yes" : "no") : null,
        dec ? (dec.explored ? "yes" : "no") : null,
        perf.frames ?? null, perf.detectionRate ?? null, perf.meanMs ?? null, perf.p95Ms ?? null,
      ]);
    });
  }
  return toCsv(SESSION_COLUMNS, rows);
}

export const MEASUREMENT_COLUMNS = [
  "participant", "time", "arm", "lighting", "position", "app_angle_deg", "goniometer_deg", "error_deg",
  "frames", "detection_rate", "mean_ms",
];

export function measurementsCsv(rows) {
  return toCsv(MEASUREMENT_COLUMNS, rows.map((m) => [
    m.participant, m.time, m.arm, m.lighting, m.position, m.appAngle, m.goniometer,
    m.appAngle === null || m.goniometer === null ? null : round(m.appAngle - m.goniometer, 1),
    m.frames, m.detectionRate, m.meanMs,
  ]));
}

/** A safe file name part (letters, digits, dashes). */
export const fileSlug = (text) => String(text || "data").normalize("NFKD").replace(/[^\w-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "data";
