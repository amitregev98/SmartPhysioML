// =====================================================================
// progress.js — progress view for one arm
// ---------------------------------------------------------------------
// The same view is used in two places:
//   • the patient's Progress screen
//   • the patient screen in the physiotherapist's view (read-only)
// Takes the sessions of one arm and returns HTML. No exercise logic here.
// =====================================================================

const DAY = 24 * 3600 * 1000;
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export const dayKey = (d) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;

// Saved sessions are written by the patient's own app, but the stored documents are not validated, and
// the physiotherapist sees them too. Nothing stored goes into HTML as is: numbers are shown only if
// they are finite numbers ("–" otherwise), and any text is escaped (AUD-001 F-03).
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);
const shown = (v) => (num(v) === null ? "–" : String(v));
const pct = (x) => (num(x) === null ? "–" : Math.round(x * 100) + "%");

export function fmtDate(iso, today = new Date()) {
  const d = new Date(iso);
  if (dayKey(d) === dayKey(today)) return "Today";
  if (dayKey(d) === dayKey(new Date(today - DAY))) return "Yesterday";
  return d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" });
}
const fmtDuration = (sec) => (num(sec) === null ? "–" : `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, "0")}`);

/** "Trained today" / "Last: 3 days ago" / "Not trained yet" */
export function lastTrainedText(sessions, today = new Date()) {
  if (!sessions.length) return "Not trained yet";
  const last = new Date(sessions[sessions.length - 1].date);
  const days = Math.round((new Date(today.toDateString()) - new Date(last.toDateString())) / DAY);
  return days === 0 ? "Trained today" : days === 1 ? "Last: yesterday" : `Last: ${days} days ago`;
}

function calendar(sessions, today) {
  const trained = new Set(sessions.map((s) => dayKey(new Date(s.date))));
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 20);
  const head = Array.from({ length: 7 }, (_, i) => `<div>${WEEKDAYS[(start.getDay() + i) % 7]}</div>`).join("");
  const cells = Array.from({ length: 21 }, (_, i) => {
    const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
    const cls = [trained.has(dayKey(d)) ? "trained" : "", i === 20 ? "today" : ""].join(" ");
    return `<div class="${cls}">${d.getDate()}</div>`;
  }).join("");
  return `<div class="cal-head">${head}</div>
    <div class="cal" role="img" aria-label="Calendar of the last 3 weeks with training days marked in green">${cells}</div>`;
}

function chart(sessions) {
  const pts = sessions.slice(-20).map((s) => num(s.maxAngle)).filter((v) => v !== null);
  if (!pts.length) return "";
  const x = (i) => 44 + (pts.length === 1 ? 126 : (i * 252) / (pts.length - 1));
  const y = (v) => 140 - ((Math.max(90, Math.min(180, v)) - 90) / 90) * 124;
  const grid = [180, 150, 120, 90].map((v) =>
    `<line x1="34" y1="${y(v)}" x2="310" y2="${y(v)}" stroke="${v === 90 ? "#C9D6E4" : "#E6EDF6"}" stroke-width="1"/>` +
    `<text x="26" y="${y(v) + 4}" text-anchor="end">${v}°</text>`).join("");
  const line = pts.map((v, i) => `${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(" L");
  const last = pts.length - 1;
  return `<svg class="chart" viewBox="0 0 314 170" role="img" aria-label="Max shoulder angle over sessions">${grid}
    <path d="M${line} L${x(last).toFixed(1)} 140 L${x(0).toFixed(1)} 140 Z" fill="#14A8A0" fill-opacity="0.12" stroke="none"/>
    <path d="M${line}" stroke="#14A8A0" stroke-width="3"/>
    <circle cx="${x(last)}" cy="${y(pts[last])}" r="6" fill="#0B2A5B" stroke="#fff" stroke-width="2"/>
    <text x="44" y="162" text-anchor="middle">First</text><text x="296" y="162" text-anchor="middle">Latest</text></svg>`;
}

/** Renders the full progress of one arm into the element el. */
export function renderProgressInto(el, sessions, today = new Date()) {
  if (!sessions.length) {
    el.innerHTML = `<div class="card"><div class="card-title">No sessions yet</div>
      <p class="muted small">Training days, angles and results for this arm will show up here after the first session.</p></div>`;
    return;
  }
  const first = sessions[0], last = sessions[sessions.length - 1];
  const gain = num(last.maxAngle) !== null && num(first.maxAngle) !== null ? last.maxAngle - first.maxAngle : null;
  const rates = sessions.map((s) => num(s.successRate)).filter((v) => v !== null);
  const avg = rates.length ? rates.reduce((a, v) => a + v, 0) / rates.length : null;
  const level = (s) => shown(s.level);
  const rows = sessions.slice(-6).reverse().map((s) => `
    <div class="srow">
      <div><div class="d">${esc(fmtDate(s.date, today))}</div>
        <div class="m">${fmtDuration(s.durationSec)} · ${shown(s.sets)} sets · Level ${level(s)}</div></div>
      <div><div class="a">${shown(s.maxAngle)}°</div><div class="r">${pct(s.successRate)} success</div></div>
    </div>`).join("");
  el.innerHTML = `
    <div class="card">
      <div class="card-title">Training days</div>
      <div class="muted small">Last 3 weeks</div>
      ${calendar(sessions, today)}
      <div class="legend"><span><i class="sw green"></i>Trained</span><span><i class="sw today"></i>Today</span></div>
    </div>
    <div class="card">
      <div class="muted small">Max shoulder angle</div>
      <div class="big-row"><span class="big">${shown(last.maxAngle)}°</span>
        <span class="chip teal">${gain > 0 ? `+${gain}° since first session` : `First session ${shown(first.maxAngle)}°`}</span></div>
      ${chart(sessions)}
    </div>
    <div class="tiles">
      <div class="tile"><div class="k">Sessions</div><div class="v">${sessions.length}</div></div>
      <div class="tile"><div class="k">Avg success</div><div class="v">${pct(avg)}</div></div>
      <div class="tile"><div class="k">Level</div><div class="v">${level(first) === level(last) ? level(last) : `${level(first)} → ${level(last)}`}</div></div>
    </div>
    <div class="card list"><div class="card-title">Recent sessions</div>${rows}</div>
    ${sessions.some((s) => s.sample) ? '<p class="fineprint">Includes sample data</p>' : ""}`;
}

/** Report text for sharing (WhatsApp, email, etc.). */
export function shareText(name, bySide, today = new Date()) {
  const lines = [`SmartPhysio – Clock exercise report${name ? " for " + name : ""}`];
  for (const [side, sessions] of Object.entries(bySide)) {
    if (!sessions.length) continue;
    const first = sessions[0], last = sessions[sessions.length - 1];
    const since = new Date(today - 20 * DAY);
    const days = new Set(sessions.filter((s) => new Date(s.date) >= since).map((s) => dayKey(new Date(s.date)))).size;
    lines.push("", `${side === "left" ? "Left" : "Right"} arm`,
      `• Sessions: ${sessions.length} (${days} training days in the last 3 weeks)`,
      `• Max shoulder angle: ${first.maxAngle}° → ${last.maxAngle}°`,
      `• Current level: ${last.level}`,
      ...sessions.slice(-3).reverse().map((s) =>
        `• ${new Date(s.date).toLocaleDateString("en-GB")}: max ${s.maxAngle}°, ${pct(s.successRate)} success`));
  }
  return lines.join("\n");
}
