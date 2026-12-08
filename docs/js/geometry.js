// =====================================================================
// geometry.js — pure math functions (no camera, no drawing)
// ---------------------------------------------------------------------
// All points here are screen pixels: {x, y}
// Note: on screen, the y axis grows downwards (0 = top).
// =====================================================================

/** Distance between two points (Pythagoras). */
export function dist(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

/**
 * The angle (degrees) between two vectors, in the range 0–180.
 * Uses the dot product: cos(θ) = (v1·v2) / (|v1|·|v2|)
 */
export function angleBetween(v1, v2) {
  const dot = v1.x * v2.x + v1.y * v2.y;
  const norms = Math.hypot(v1.x, v1.y) * Math.hypot(v2.x, v2.y);
  if (norms === 0) return 0;
  // Math.min/max guard against small rounding errors outside [-1, 1]
  const cos = Math.max(-1, Math.min(1, dot / norms));
  return (Math.acos(cos) * 180) / Math.PI;
}

/**
 * Shoulder elevation angle:
 * the angle between the torso (shoulder → hip) and the arm (shoulder → wrist).
 *   0°   = arm down, against the body
 *   90°  = arm horizontal to the side (like 3 or 9 o'clock)
 *   180° = arm straight up (12 o'clock)
 */
export function shoulderElevation(shoulder, hip, wrist) {
  const trunk = { x: hip.x - shoulder.x, y: hip.y - shoulder.y };
  const arm = { x: wrist.x - shoulder.x, y: wrist.y - shoulder.y };
  return angleBetween(trunk, arm);
}

/**
 * Screen position of a number on the clock.
 * 12 at the top, 3 on the right, 6 at the bottom, 9 on the left.
 * Each hour = 30 degrees (360 / 12).
 */
export function clockPosition(center, radius, hour) {
  const theta = ((hour % 12) * 30 * Math.PI) / 180;
  return {
    x: center.x + radius * Math.sin(theta),
    y: center.y - radius * Math.cos(theta), // minus because y grows downwards
  };
}

/**
 * Shoulder elevation needed to reach a given hour.
 * Right arm (right side of the screen): 12→180°, 1→150°, 2→120°, 3→90°, 4→60°, 5→30°
 * Left arm (left side of the screen): 12→180°, 11→150°, 10→120°, 9→90°, 8→60°, 7→30°
 */
export function hourToElevation(hour, side) {
  const h = hour % 12; // 12 becomes 0
  if (side === "right") return 180 - h * 30;
  return h === 0 ? 180 : (h - 6) * 30;
}

/** Hours the exercising arm can reach (the half of the clock on its side). */
export function reachableHours(side) {
  return side === "right" ? [5, 4, 3, 2, 1, 12] : [7, 8, 9, 10, 11, 12];
}

/** Median of an array of numbers — more robust to camera noise than the mean. */
export function median(values) {
  if (values.length === 0) return 0;
  const s = [...values].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

/**
 * Point smoothing (Exponential Moving Average).
 * The camera jitters slightly from frame to frame; smoothing stabilises the clock and skeleton.
 * alpha near 1 = responsive, alpha near 0 = very smooth but slow.
 */
export class PointSmoother {
  constructor(alpha = 0.5) {
    this.alpha = alpha;
    this.value = null;
  }
  update(p) {
    if (!this.value) this.value = { ...p };
    else {
      this.value.x += this.alpha * (p.x - this.value.x);
      this.value.y += this.alpha * (p.y - this.value.y);
      this.value.visibility = p.visibility; // visibility is not smoothed: always the current frame's
    }
    return this.value;
  }
  reset() {
    this.value = null;
  }
}
