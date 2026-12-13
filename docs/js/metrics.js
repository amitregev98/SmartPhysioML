// =====================================================================
// metrics.js — measurements for the specification's success metrics (pure logic)
// ---------------------------------------------------------------------
// Spec 4.9: (I) the body is detected and tracked, (II) the shoulder angle error is under 10°,
// (III) the response time is under 100 ms. During a session and in the accuracy test the app
// records, for every camera frame, the processing time and whether the exercising arm was found.
//
// Note (III): the app measures the processing time of a frame (pose detection and analysis), a
// proxy for "movement to feedback" that leaves out the camera's own capture delay and the display.
// =====================================================================

/** Collects per-frame processing time and detection. Keeps every time for exact percentiles. */
export class FrameStats {
  constructor() {
    this.times = [];
    this.detected = 0;
  }

  add(tookMs, detected) {
    if (Number.isFinite(tookMs) && tookMs >= 0) this.times.push(tookMs);
    if (detected) this.detected += 1;
  }

  summary() {
    const n = this.times.length;
    if (!n) return { frames: 0, detectedFrames: 0, detectionRate: null, meanMs: null, p95Ms: null };
    const sorted = [...this.times].sort((a, b) => a - b);
    const p95 = sorted[Math.min(n - 1, Math.ceil(0.95 * n) - 1)];
    const round1 = (v) => Math.round(v * 10) / 10;
    return {
      frames: n,
      detectedFrames: this.detected,
      detectionRate: Math.round((this.detected / n) * 1000) / 1000,
      meanMs: round1(sorted.reduce((a, b) => a + b, 0) / n),
      p95Ms: round1(p95),
    };
  }
}

/** Median of the values (null for none). */
export function median(values) {
  if (!values.length) return null;
  const s = [...values].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

/**
 * One accuracy-test capture from the recent samples {t, angle, visible, tookMs}.
 * The app's angle is the median over the last `windowMs` of frames where the arm was found;
 * the detection rate is over the last `detectWindowMs`.
 */
export function captureFrom(samples, now, { windowMs = 1000, detectWindowMs = 3000 } = {}) {
  const recent = samples.filter((s) => now - s.t <= detectWindowMs);
  const angles = samples.filter((s) => now - s.t <= windowMs && s.visible && Number.isFinite(s.angle)).map((s) => s.angle);
  const times = recent.map((s) => s.tookMs).filter(Number.isFinite);
  return {
    appAngle: angles.length ? Math.round(median(angles) * 10) / 10 : null,
    frames: recent.length,
    detectionRate: recent.length ? Math.round((recent.filter((s) => s.visible).length / recent.length) * 1000) / 1000 : null,
    meanMs: times.length ? Math.round((times.reduce((a, b) => a + b, 0) / times.length) * 10) / 10 : null,
  };
}
