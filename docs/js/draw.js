// =====================================================================
// draw.js — all canvas drawing: video, skeleton, clock and target
// ---------------------------------------------------------------------
// No exercise logic here — only how things look.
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

/** Draws the camera frame as a mirror (flipped left-right). */
export function drawMirroredVideo(ctx, video, width, height) {
  ctx.save();
  ctx.translate(width, 0);
  ctx.scale(-1, 1);
  ctx.drawImage(video, 0, 0, width, height);
  ctx.restore();
}

/** Draws the arm: shoulder → elbow → wrist, plus the torso line (shoulder → hip). */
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
 * Draws the clock around the shoulder.
 * @param center   clock centre (the shoulder)
 * @param radius   radius (arm length)
 * @param side     "right" / "left" — numbers on this side are highlighted
 * @param target   { hour, zoneRadius, state, holdProgress } or null
 * @param unit     size unit relative to the screen (line width and text size)
 */
export function drawClock(ctx, center, radius, side, target, unit) {
  // The circle itself
  ctx.beginPath();
  ctx.arc(center.x, center.y, radius, 0, Math.PI * 2);
  ctx.lineWidth = unit * 0.45;
  ctx.strokeStyle = COLORS.ring;
  ctx.stroke();

  // Target zone: orange = reach, green = success, red = miss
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

    // "Hold" ring that fills in green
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

  // The 12 numbers
  const active = new Set(reachableHours(side));
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (let hour = 1; hour <= 12; hour++) {
    // Numbers sit slightly outside the circle; the target itself is on the circle
    const p = clockPosition(center, radius + unit * 5.5, hour);
    const isTarget = target && target.hour === hour;
    ctx.font = `800 ${unit * (isTarget ? 5.5 : 3.6)}px Manrope, system-ui, sans-serif`;
    ctx.fillStyle = active.has(hour) ? COLORS.clock : COLORS.clockFaded;
    if (isTarget) ctx.fillStyle = "#FFFFFF";
    ctx.fillText(String(hour), p.x, p.y);
  }
}
