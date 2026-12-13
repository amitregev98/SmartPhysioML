// =====================================================================
// positioning.js — is the patient standing where the whole clock fits on screen? (pure logic)
// ---------------------------------------------------------------------
// Before calibration measures the arm, the patient must stand so that the clock around the
// shoulder is fully visible: the numbers, the side targets, and the lowest target (30°) above the
// bottom panel. Otherwise targets would be off screen and the exercise could not be done properly.
//
// The check returns one instruction, in the patient's own frame. The screen is a mirror, so if
// the clock is cut on the RIGHT edge of the screen the patient should move to THEIR LEFT.
//
// Values are app/UI values (screen geometry), not clinical ones.
// =====================================================================

export const PLACEMENT_CONFIG = Object.freeze({
  maxWidthFraction: 0.98,  // the clock (with its numbers) may use at most this share of the visible width
  minWidthFraction: 0.45,  // smaller than this the clock and targets are too small → step closer
  lowestTargetDeg: 30,     // the lowest target elevation (MODEL_A's smallest angle) must stay above the panel
  stableMs: 500,           // the position must hold this long before calibration starts measuring
});

export const PLACEMENT = Object.freeze({
  OK: "ok",
  STEP_BACK: "step_back",
  STEP_CLOSER: "step_closer",
  MOVE_LEFT: "move_left",    // the patient's left
  MOVE_RIGHT: "move_right",  // the patient's right
  CENTER: "center",          // vertical problem that stepping back cannot fix
});

export const PLACEMENT_TEXT = Object.freeze({
  [PLACEMENT.OK]: "Great, stay right there.",
  [PLACEMENT.STEP_BACK]: "Take a step back.",
  [PLACEMENT.STEP_CLOSER]: "Take a step closer.",
  [PLACEMENT.MOVE_LEFT]: "Move a little to your left.",
  [PLACEMENT.MOVE_RIGHT]: "Move a little to your right.",
  [PLACEMENT.CENTER]: "Move the phone so your shoulders are in the middle of the screen.",
});

/**
 * Where the clock lies on screen.
 * @param center  clock centre (the shoulder), screen pixels
 * @param radius  clock radius (arm length), screen pixels
 * @param pad     extra room for the numbers outside the circle, screen pixels
 */
export function clockExtent(center, radius, pad, cfg = PLACEMENT_CONFIG) {
  const r = radius + pad;
  return {
    left: center.x - r,
    right: center.x + r,
    top: center.y - r,
    // the lowest target sits at elevation lowestTargetDeg, i.e. cos(θ)·radius below the shoulder
    bottom: center.y + radius * Math.cos((cfg.lowestTargetDeg * Math.PI) / 180) + pad,
    width: 2 * r,
  };
}

/**
 * The instruction for the current position.
 * @param vis      visible part of the camera image {x, y, w, h} (screen pixels)
 * @param bottomY  y above which the clock must stay (top of the bottom panel)
 */
export function placementInstruction(center, radius, pad, vis, bottomY, cfg = PLACEMENT_CONFIG) {
  const e = clockExtent(center, radius, pad, cfg);
  if (e.width > vis.w * cfg.maxWidthFraction) return PLACEMENT.STEP_BACK;
  if (e.width < vis.w * cfg.minWidthFraction) return PLACEMENT.STEP_CLOSER;
  // Mirror: cut on the screen's left → move to the patient's right, and vice versa.
  if (e.left < vis.x) return PLACEMENT.MOVE_RIGHT;
  if (e.right > vis.x + vis.w) return PLACEMENT.MOVE_LEFT;
  const vertical = e.top < vis.y || e.bottom > Math.min(bottomY, vis.y + vis.h);
  if (vertical) {
    // A smaller clock may fit vertically; if it is already small, the phone has to be adjusted.
    return e.width > vis.w * (cfg.minWidthFraction + 0.15) ? PLACEMENT.STEP_BACK : PLACEMENT.CENTER;
  }
  return PLACEMENT.OK;
}

/** Requires the position to hold for stableMs; reports when the spoken instruction should change. */
export class PlacementTracker {
  constructor(cfg = PLACEMENT_CONFIG) {
    this.cfg = cfg;
    this.current = null;
    this.okSince = null;
  }

  /** @returns { placement, ready, changed } — ready = OK for at least stableMs */
  update(placement, now) {
    const changed = placement !== this.current;
    this.current = placement;
    if (placement === PLACEMENT.OK) {
      if (this.okSince === null) this.okSince = now;
    } else this.okSince = null;
    return { placement, ready: this.okSince !== null && now - this.okSince >= this.cfg.stableMs, changed };
  }
}
