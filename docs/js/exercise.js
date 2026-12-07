// =====================================================================
// exercise.js — הלוגיקה של הכיול ושל תרגיל השעון
// ---------------------------------------------------------------------
// הקובץ לא יודע כלום על מצלמה או ציור. הוא מקבל נקודות ומספרים,
// ומחליט: האם הכיול הסתיים? האם המשתמש הגיע למטרה? מה המטרה הבאה?
// בגלל זה אפשר לבדוק אותו גם בלי טלפון (ראו tests/).
// =====================================================================

import {
  dist,
  median,
  clockPosition,
  hourToElevation,
  reachableHours,
} from "./geometry.js";

// ---------------------------------------------------------------------
// כיול: המשתמש עומד עם יד למטה, ואנחנו מודדים את אורך הזרוע.
// ---------------------------------------------------------------------
export class Calibration {
  /**
   * @param durationMs כמה זמן המשתמש צריך לעמוד יציב (במילישניות)
   * @param maxRestAngle היד נחשבת "למטה" אם זווית הכתף קטנה מזה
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
   * נקרא בכל פריים. מחזיר { done, progress (0–1), message }.
   * אם התנאים נשברים באמצע (יד עלתה / יצא מהפריים) — מתחילים מחדש.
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
    // אורך הזרוע = כתף←מרפק + מרפק←שורש כף יד (עובד גם אם היד מעט כפופה)
    this.armSamples.push(dist(arm.shoulder, arm.elbow) + dist(arm.elbow, arm.wrist));
    this.widthSamples.push(dist(arm.shoulder, arm.otherShoulder));

    const progress = Math.min(1, (now - this.startTime) / this.durationMs);
    if (progress >= 1) {
      const armLength = median(this.armSamples);
      const shoulderWidth = median(this.widthSamples);
      this.result = {
        armLength,
        shoulderWidth,
        // היחס הזה נשאר קבוע גם כשהמשתמש מתקרב/מתרחק מהטלפון,
        // ולכן אפשר לחשב את גודל השעון מחדש בכל פריים לפי רוחב הכתפיים.
        armToShoulderRatio: armLength / shoulderWidth,
      };
      return { done: true, progress: 1, message: "" };
    }
    return { done: false, progress, message: "Calibrating… hold still" };
  }
}

// ---------------------------------------------------------------------
// תרגיל השעון: מטרה → הגעה והחזקה → הצלחה/פספוס → הורדת היד → מטרה חדשה
// ---------------------------------------------------------------------
export const PHASE = {
  REACH: "reach",   // מחכים שהמשתמש יגיע למטרה
  RETURN: "return", // החזרה הסתיימה (הצלחה או פספוס) — מחכים שיוריד את היד
};

export class ClockExercise {
  /**
   * @param side "right" או "left"
   * @param opts.zoneFraction גודל אזור המטרה ביחס לרדיוס השעון (0.2 = 20%)
   * @param opts.holdMs כמה זמן להחזיק את היד במטרה כדי שייחשב הצלחה
   * @param opts.restAngle מתחת לזווית הזו היד נחשבת "למטה"
   * @param opts.timeoutMs אחרי כמה זמן בלי הגעה החזרה נחשבת פספוס
   * @param opts.pickHour פונקציה שבוחרת את השעה הבאה (מקבלת את הקודמת)
   * @param opts.random פונקציית אקראיות (אפשר להחליף בבדיקות)
   */
  constructor(side, opts = {}) {
    this.side = side;
    this.zoneFraction = opts.zoneFraction ?? 0.2;
    this.holdMs = opts.holdMs ?? 600;
    this.restAngle = opts.restAngle ?? 30;
    this.timeoutMs = opts.timeoutMs ?? 8000;
    this.flashMs = 700;
    this.random = opts.random ?? Math.random;
    this.pickHour = opts.pickHour ?? ((prev) => this.randomHour(prev));

    this.reps = []; // היסטוריית החזרות — זה המידע שמשמש את אלגוריתם ההתאמה
    this.phase = null;
    this.hour = null;
    this.lastHit = false;
  }

  /** ברירת מחדל: מטרה אקראית מהצד של היד, שונה מהקודמת. */
  randomHour(prev) {
    const options = reachableHours(this.side).filter((h) => h !== prev);
    return options[Math.floor(this.random() * options.length)];
  }

  start(now) {
    this.hour = this.pickHour(this.hour);
    this.phase = PHASE.REACH;
    this.targetShownAt = now;
    this.holdStart = null;
    this.maxElevation = 0;
    this.resultAt = null;
  }

  /** האם החזרה הנוכחית הסתיימה והמשתמש כבר הוריד את היד (מוכן למטרה הבאה). */
  readyForNext(elevation, now) {
    return this.phase === PHASE.RETURN && elevation < this.restAngle && now - this.resultAt > this.flashMs;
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
   * נקרא בכל פריים.
   * @returns אירוע סיום חזרה { hit, hour, requiredAngle, timeToReachMs, maxElevation }
   *          או null אם לא קרה כלום מיוחד בפריים הזה.
   */
  update(wrist, elevation, center, radius, now) {
    if (this.phase === PHASE.RETURN) return null;

    // PHASE.REACH
    this.maxElevation = Math.max(this.maxElevation, elevation);
    const targetPos = clockPosition(center, radius, this.hour);
    const inside = dist(wrist, targetPos) <= this.zoneFraction * radius;

    if (!inside) {
      this.holdStart = null; // יצא מהמטרה — מתחילים את ההחזקה מחדש
      if (now - this.targetShownAt >= this.timeoutMs) return this.finishRep(false, now);
      return null;
    }
    if (this.holdStart === null) this.holdStart = now;
    if (now - this.holdStart >= this.holdMs) return this.finishRep(true, now);
    return null;
  }

  /** מצב התצוגה של המטרה: reach / hold / done / miss */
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
