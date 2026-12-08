// =====================================================================
// quality.js — movement quality from compensatory movements (pure logic, no camera)
// ---------------------------------------------------------------------
// The specification's reward has a Movement Quality component (EQ9, FR4). The app measures it
// from two compensations a physiotherapist watches for during the Clock Exercise:
//
//   trunk lean     the trunk line (mid-hips → mid-shoulders) tilts sideways, compared with how the
//                  patient stood during calibration (so a slightly tilted phone does not count);
//   shoulder hike  the exercising shoulder rises towards the ear relative to the other shoulder,
//                  in shoulder widths, compared with calibration.
//
// For each repetition the worst value of each compensation during the reach is scored:
//   score(x) = 1 if x ≤ ok;  0 if x ≥ zero;  linear in between
//   q_rep    = min(score(lean), score(hike))       (the worst compensation decides)
// The set's movement quality is the mean q_rep over the repetitions that had measurements,
// the same aggregation as the backend's simulator (SetObservation.movement_quality).
//
// ⚠ All thresholds are [SIM] app values, NOT clinical — TBD, requires validation by a
//   physiotherapist (open advisor question P-9). Normal scapulohumeral rhythm also raises the
//   shoulder landmark when the arm goes overhead, which is why the hike threshold is lenient.
// =====================================================================

import { median } from "./geometry.js";

export const QUALITY_CONFIG = Object.freeze({
  leanOkDeg: 5,        // [SIM] TBD
  leanZeroDeg: 20,     // [SIM] TBD
  hikeOk: 0.10,        // [SIM] TBD, shoulder widths
  hikeZero: 0.30,      // [SIM] TBD, shoulder widths
  feedbackAfterMs: 400, // a compensation must last this long before the spoken reminder
  minVisibility: 0.5,
});

const mid = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });

/** Signed sideways tilt of the trunk (degrees, 0 = upright on screen). Screen y grows downwards. */
export function trunkTiltDeg(shoulder, otherShoulder, hip, otherHip) {
  const top = mid(shoulder, otherShoulder), bottom = mid(hip, otherHip);
  return (Math.atan2(top.x - bottom.x, bottom.y - top.y) * 180) / Math.PI;
}

/** How much higher the exercising shoulder is than the other one, in shoulder widths (positive = higher). */
export function shoulderRise(shoulder, otherShoulder) {
  const width = Math.hypot(shoulder.x - otherShoulder.x, shoulder.y - otherShoulder.y);
  return width > 0 ? (otherShoulder.y - shoulder.y) / width : 0;
}

/** 1 up to `ok`, 0 from `zero`, linear in between. */
export function linearScore(value, ok, zero) {
  if (value <= ok) return 1;
  if (value >= zero) return 0;
  return (zero - value) / (zero - ok);
}

/** Score of one repetition from its worst lean (degrees) and worst hike (shoulder widths). */
export function repQuality(maxLeanDeg, maxHike, cfg = QUALITY_CONFIG) {
  return Math.min(linearScore(maxLeanDeg, cfg.leanOkDeg, cfg.leanZeroDeg), linearScore(maxHike, cfg.hikeOk, cfg.hikeZero));
}

const usable = (arm, cfg) =>
  arm && arm.visible && arm.otherHip && arm.otherShoulder &&
  [arm.otherHip, arm.otherShoulder].every((p) => (p.visibility ?? 1) >= cfg.minVisibility);

/**
 * Tracks compensation across repetitions.
 *   during calibration: addBaseline(arm) on each frame, then finishBaseline()
 *   during a reach:     update(arm, repKey, now) → { lean, hike, remind } (remind = text to say, or null)
 *   when a rep ends:    endRep(repKey) → quality in [0, 1], or null if nothing was measured
 */
export class QualityTracker {
  constructor(cfg = QUALITY_CONFIG) {
    this.cfg = cfg;
    this.tiltSamples = [];
    this.riseSamples = [];
    this.baseline = null;
    this.rep = null;
  }

  addBaseline(arm) {
    if (!usable(arm, this.cfg)) return;
    this.tiltSamples.push(trunkTiltDeg(arm.shoulder, arm.otherShoulder, arm.hip, arm.otherHip));
    this.riseSamples.push(shoulderRise(arm.shoulder, arm.otherShoulder));
  }

  finishBaseline() {
    this.baseline = this.tiltSamples.length
      ? { tilt: median(this.tiltSamples), rise: median(this.riseSamples) }
      : null; // other side not visible during calibration → quality is not measured
  }

  _repFor(key) {
    if (!this.rep || this.rep.key !== key) this.rep = { key, maxLean: 0, maxHike: 0, samples: 0, since: null, reminded: false };
    return this.rep;
  }

  update(arm, key, now) {
    if (!this.baseline || !usable(arm, this.cfg)) return { lean: null, hike: null, remind: null };
    const r = this._repFor(key);
    const lean = Math.abs(trunkTiltDeg(arm.shoulder, arm.otherShoulder, arm.hip, arm.otherHip) - this.baseline.tilt);
    const hike = shoulderRise(arm.shoulder, arm.otherShoulder) - this.baseline.rise;
    r.maxLean = Math.max(r.maxLean, lean);
    r.maxHike = Math.max(r.maxHike, hike);
    r.samples += 1;

    // One spoken reminder per repetition, only for a compensation that lasts.
    const leaning = lean > this.cfg.leanOkDeg, hiking = hike > this.cfg.hikeOk;
    let remind = null;
    if (leaning || hiking) {
      if (r.since === null) r.since = now;
      if (!r.reminded && now - r.since >= this.cfg.feedbackAfterMs) {
        r.reminded = true;
        remind = leaning ? "Keep your body straight." : "Keep your shoulder down.";
      }
    } else r.since = null;
    return { lean, hike, remind };
  }

  endRep(key) {
    const r = this.rep && this.rep.key === key ? this.rep : null;
    this.rep = null;
    return r && r.samples > 0 ? repQuality(r.maxLean, r.maxHike, this.cfg) : null;
  }
}

/** Mean of the measured repetition qualities, or null if none was measured. */
export function setQuality(values) {
  const measured = values.filter((v) => v !== null && v !== undefined);
  return measured.length ? measured.reduce((a, b) => a + b, 0) / measured.length : null;
}
