// =====================================================================
// exercise.js — calibration and Clock Exercise logic
// ---------------------------------------------------------------------
// This file knows nothing about the camera or drawing. It receives points and numbers
// and decides: has calibration finished? Did the user reach the target? What is the next target?
// That is why it can be tested without a phone (see tests/).
// =====================================================================

import {
  dist,
  median,
  clockPosition,
  hourToElevation,
  reachableHours,
} from "./geometry.js";

// ---------------------------------------------------------------------
// Calibration: the user stands with the arm down while we measure the arm length.
// ---------------------------------------------------------------------
export class Calibration {
  /**
   * @param durationMs how long the user must stand still (milliseconds)
   * @param maxRestAngle the arm counts as "down" when the shoulder angle is below this
   */
  constructor(durationMs = 1500, maxRestAngle = 30) {
    this.durationMs = durationMs;
    this.maxRestAngle = maxRestAngle;
    this.reset();
  }

  reset() {
    this.startTime = null;
    this.armSamples = [];
    this.widthSamples = [];
    this.result = null;
  }

  /**
   * Called on every frame. Returns { done, progress (0–1), message }.
   * If the conditions break midway (arm raised / left the frame), it starts over.
   */
  update(arm, elevation, now) {
    if (this.result) return { done: true, progress: 1, message: "" };

    if (!arm || !arm.visible) {
      this.reset();
      return { done: false, progress: 0, message: "Step into view so your whole upper body is visible" };
    }
    if (elevation > this.maxRestAngle) {
      this.reset();
      return { done: false, progress: 0, message: "Lower your arm to your side and stand still" };
    }

    if (this.startTime === null) this.startTime = now;
    // Arm length = shoulder→elbow + elbow→wrist (works even if the arm is slightly bent)
    this.armSamples.push(dist(arm.shoulder, arm.elbow) + dist(arm.elbow, arm.wrist));
    this.widthSamples.push(dist(arm.shoulder, arm.otherShoulder));

    const progress = Math.min(1, (now - this.startTime) / this.durationMs);
    if (progress >= 1) {
      const armLength = median(this.armSamples);
      const shoulderWidth = median(this.widthSamples);
      this.result = {
        armLength,
        shoulderWidth,
        // This ratio stays constant when the user moves closer to or away from the phone,
        // so the clock size can be recomputed on every frame from the shoulder width.
        armToShoulderRatio: armLength / shoulderWidth,
      };
      return { done: true, progress: 1, message: "" };
    }
    return { done: false, progress, message: "Calibrating… hold still" };
  }
}

// ---------------------------------------------------------------------
// Clock Exercise: target → reach and hold → hit/miss → lower the arm → new target
// ---------------------------------------------------------------------
/**
 * Safety net after a repetition: if the arm is not detected as lowered within this time, move on to the next repetition.
 * Normally the patient lowers the arm within 1–2 seconds and the next target appears at once;
 * this value only matters when something goes wrong (instruction not heard, unstable detection).
 * ⚠ App value, not clinical — TBD, requires validation with a physiotherapist.
 */
export const RETURN_TIMEOUT_MS = 5000;

export const PHASE = {
  REACH: "reach",   // waiting for the user to reach the target
  RETURN: "return", // repetition ended (hit or miss) — waiting for the arm to be lowered
};

export class ClockExercise {
  /**
   * @param side "right" or "left"
   * @param opts.zoneFraction target zone size relative to the clock radius (0.2 = 20%)
   * @param opts.holdMs how long the hand must stay in the target to count as a hit
   * @param opts.restAngle below this angle the arm counts as "down"
   * @param opts.timeoutMs time without reaching after which the repetition counts as a miss
   * @param opts.returnTimeoutMs safety net: time after which the next repetition starts even if the arm was not detected as lowered
   * @param opts.pickHour function that picks the next hour (receives the previous hour and the
   *                      number of repetitions already completed in the set)
   * @param opts.random random function (can be replaced in tests)
   */
  constructor(side, opts = {}) {
    this.side = side;
    this.zoneFraction = opts.zoneFraction ?? 0.2;
    this.holdMs = opts.holdMs ?? 600;
    this.restAngle = opts.restAngle ?? 30;
    this.timeoutMs = opts.timeoutMs ?? 8000;
    this.returnTimeoutMs = opts.returnTimeoutMs ?? RETURN_TIMEOUT_MS;
    this.flashMs = 700;
    this.random = opts.random ?? Math.random;
    this.pickHour = opts.pickHour ?? ((prev) => this.randomHour(prev));

    this.reps = []; // repetition history — the data used by the adaptation algorithm
    this.phase = null;
    this.hour = null;
    this.lastHit = false;
  }

  /** Default: a random target on the arm's side, different from the previous one. */
  randomHour(prev) {
    const options = reachableHours(this.side).filter((h) => h !== prev);
    return options[Math.floor(this.random() * options.length)];
  }

  start(now) {
    this.hour = this.pickHour(this.hour, this.reps.length);
    this.phase = PHASE.REACH;
    this.targetShownAt = now;
    this.holdStart = null;
    this.maxElevation = 0;
    this.resultAt = null;
  }

  /** Has the current repetition ended and the arm been lowered (ready for the next target)? */
  readyForNext(elevation, now) {
    if (this.phase !== PHASE.RETURN) return false;
    const lowered = elevation < this.restAngle && now - this.resultAt > this.flashMs;
    return lowered || this.returnTimedOut(now);
  }

  /** Safety net: the arm was not detected as lowered in time → continue anyway so the exercise never gets stuck. */
  returnTimedOut(now) {
    return this.phase === PHASE.RETURN && now - this.resultAt >= this.returnTimeoutMs;
  }

  finishRep(hit, now) {
    const rep = {
      hit,
      hour: this.hour,
      requiredAngle: hourToElevation(this.hour, this.side),
      timeToReachMs: hit ? Math.round(this.holdStart - this.targetShownAt) : null,
      maxElevation: Math.round(this.maxElevation),
    };
    this.reps.push(rep);
    this.lastHit = hit;
    this.phase = PHASE.RETURN;
    this.resultAt = now;
    return rep;
  }

  /**
   * Called on every frame.
   * @returns a repetition-end event { hit, hour, requiredAngle, timeToReachMs, maxElevation }
   *          or null if nothing special happened in this frame.
   */
  update(wrist, elevation, center, radius, now) {
    if (this.phase === PHASE.RETURN) return null;

    // PHASE.REACH
    this.maxElevation = Math.max(this.maxElevation, elevation);
    const targetPos = clockPosition(center, radius, this.hour);
    const inside = dist(wrist, targetPos) <= this.zoneFraction * radius;

    if (!inside) {
      this.holdStart = null; // left the target — restart the hold
      if (now - this.targetShownAt >= this.timeoutMs) return this.finishRep(false, now);
      return null;
    }
    if (this.holdStart === null) this.holdStart = now;
    if (now - this.holdStart >= this.holdMs) return this.finishRep(true, now);
    return null;
  }

  /** Display state of the target: reach / hold / done / miss */
  targetView(radius, now) {
    if (!this.hour) return null;
    let state = "reach";
    if (this.phase === PHASE.RETURN) state = this.lastHit ? "done" : "miss";
    else if (this.holdStart !== null) state = "hold";
    return {
      hour: this.hour,
      zoneRadius: this.zoneFraction * radius,
      state,
      holdProgress:
        this.holdStart === null ? 0 : Math.min(1, (now - this.holdStart) / this.holdMs),
    };
  }
}
