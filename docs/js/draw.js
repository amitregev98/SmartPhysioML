// =====================================================================
// draw.js — כל הציור על ה-canvas: וידאו, שלד, שעון ומטרה
// ---------------------------------------------------------------------
// אין כאן לוגיקה של התרגיל — רק "איך זה נראה".
// =====================================================================

import { clockPosition, reachableHours } from "./geometry.js";

const COLORS = {
  skeleton: "#2FD3C4",
  joint: "#FFFFFF",
  clock: "rgba(255, 255, 255, 0.9)",
  clockFaded: "rgba(255, 255, 255, 0.32)",
  ring: "rgba(255, 255, 255, 0.4)",
  reach: "#FFB020",
  done: "#34D399",
  miss: "#F87171",
};

/** מצייר את פריים המצלמה כ"מראה" (הפוך ימין-שמאל). */
export function drawMirroredVideo(ctx, video, width, height) {
  ctx.save();
  ctx.translate(width, 0);
  ctx.scale(-1, 1);
  ctx.drawImage(video, 0, 0, width, height);
  ctx.restore();
}

/** מצייר את היד: כתף → מרפק → שורש כף יד, וגם קו הגו (כתף → אגן). */
export function drawArm(ctx, arm, unit) {
  ctx.lineWidth = unit * 0.8;
  ctx.strokeStyle = COLORS.skeleton;
  ctx.lineCap = "round";

  ctx.beginPath();
  ctx.moveTo(arm.hip.x, arm.hip.y);
  ctx.lineTo(arm.shoulder.x, arm.shoulder.y);
  ctx.lineTo(arm.elbow.x, arm.elbow.y);
  ctx.lineTo(arm.wrist.x, arm.wrist.y);
  ctx.stroke();

  for (const p of [arm.hip, arm.shoulder, arm.elbow, arm.wrist]) {
    ctx.beginPath();
    ctx.arc(p.x, p.y, unit * 1.2, 0, Math.PI * 2);
    ctx.fillStyle = COLORS.joint;
    ctx.fill();
  }
}

/**
 * מצייר את השעון סביב הכתף.
 * @param center   מרכז השעון (הכתף)
 * @param radius   רדיוס (אורך הזרוע)
 * @param side     "right" / "left" — המספרים בצד הזה מודגשים
 * @param target   { hour, zoneRadius, state, holdProgress } או null
 * @param unit     יחידת גודל יחסית למסך (לעובי קווים וגודל טקסט)
 */
export function drawClock(ctx, center, radius, side, target, unit) {
  // המעגל עצמו
  ctx.beginPath();
  ctx.arc(center.x, center.y, radius, 0, Math.PI * 2);
  ctx.lineWidth = unit * 0.45;
  ctx.strokeStyle = COLORS.ring;
  ctx.stroke();

  // אזור המטרה: כתום = להגיע, ירוק = הצלחה, אדום = פספוס
  if (target) {
    const p = clockPosition(center, radius, target.hour);
    const color =
      target.state === "done" ? COLORS.done : target.state === "miss" ? COLORS.miss : COLORS.reach;
    ctx.beginPath();
    ctx.arc(p.x, p.y, target.zoneRadius, 0, Math.PI * 2);
    ctx.fillStyle = color + (target.state === "done" ? "88" : "4D");
    ctx.fill();
    ctx.lineWidth = unit * 0.7;
    ctx.strokeStyle = color;
    ctx.stroke();

    // טבעת "החזקה" שמתמלאת בירוק
    if (target.state === "hold") {
      ctx.beginPath();
      ctx.arc(
        p.x, p.y, target.zoneRadius + unit * 1.2,
        -Math.PI / 2,
        -Math.PI / 2 + Math.PI * 2 * target.holdProgress
      );
      ctx.lineWidth = unit;
      ctx.lineCap = "round";
      ctx.strokeStyle = COLORS.done;
      ctx.stroke();
    }
  }

  // 12 המספרים
  const active = new Set(reachableHours(side));
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (let hour = 1; hour <= 12; hour++) {
    // המספרים יושבים מעט מחוץ למעגל, והמטרה עצמה על המעגל
    const p = clockPosition(center, radius + unit * 5.5, hour);
    const isTarget = target && target.hour === hour;
    ctx.font = `800 ${unit * (isTarget ? 5.5 : 3.6)}px Manrope, system-ui, sans-serif`;
    ctx.fillStyle = active.has(hour) ? COLORS.clock : COLORS.clockFaded;
    if (isTarget) ctx.fillStyle = "#FFFFFF";
    ctx.fillText(String(hour), p.x, p.y);
  }
}
