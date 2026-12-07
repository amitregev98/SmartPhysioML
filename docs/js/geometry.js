// =====================================================================
// geometry.js — פונקציות מתמטיות טהורות (בלי מצלמה ובלי ציור)
// ---------------------------------------------------------------------
// כל הנקודות כאן הן בפיקסלים על המסך: {x, y}
// שימי לב: במסך, ציר y גדל כלפי מטה (0 = למעלה).
// =====================================================================

/** מרחק בין שתי נקודות (פיתגורס). */
export function dist(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

/**
 * הזווית (במעלות) בין שני וקטורים, בטווח 0–180.
 * משתמשים במכפלה סקלרית: cos(θ) = (v1·v2) / (|v1|·|v2|)
 */
export function angleBetween(v1, v2) {
  const dot = v1.x * v2.x + v1.y * v2.y;
  const norms = Math.hypot(v1.x, v1.y) * Math.hypot(v2.x, v2.y);
  if (norms === 0) return 0;
  // Math.min/max מגנים משגיאות עיגול קטנות שיוצאות מהטווח [-1, 1]
  const cos = Math.max(-1, Math.min(1, dot / norms));
  return (Math.acos(cos) * 180) / Math.PI;
}

/**
 * זווית הרמת הכתף (Shoulder Elevation):
 * הזווית בין הגו (כתף ← אגן) לבין הזרוע (כתף ← שורש כף היד).
 *   0°   = יד צמודה לגוף, למטה
 *   90°  = יד אופקית לצד (כמו השעה 3 או 9)
 *   180° = יד ישרה למעלה (השעה 12)
 */
export function shoulderElevation(shoulder, hip, wrist) {
  const trunk = { x: hip.x - shoulder.x, y: hip.y - shoulder.y };
  const arm = { x: wrist.x - shoulder.x, y: wrist.y - shoulder.y };
  return angleBetween(trunk, arm);
}

/**
 * המיקום על המסך של מספר על השעון.
 * השעה 12 למעלה, 3 מימין, 6 למטה, 9 משמאל.
 * כל שעה = 30 מעלות (360 / 12).
 */
export function clockPosition(center, radius, hour) {
  const theta = ((hour % 12) * 30 * Math.PI) / 180;
  return {
    x: center.x + radius * Math.sin(theta),
    y: center.y - radius * Math.cos(theta), // מינוס כי y גדל כלפי מטה
  };
}

/**
 * כמה מעלות הרמת כתף צריך כדי להגיע לשעה מסוימת.
 * יד ימין (בצד ימין של המסך): 12→180°, 1→150°, 2→120°, 3→90°, 4→60°, 5→30°
 * יד שמאל (בצד שמאל של המסך): 12→180°, 11→150°, 10→120°, 9→90°, 8→60°, 7→30°
 */
export function hourToElevation(hour, side) {
  const h = hour % 12; // 12 הופך ל-0
  if (side === "right") return 180 - h * 30;
  return h === 0 ? 180 : (h - 6) * 30;
}

/** השעות שהיד המתאמנת יכולה להגיע אליהן (חצי השעון בצד שלה). */
export function reachableHours(side) {
  return side === "right" ? [5, 4, 3, 2, 1, 12] : [7, 8, 9, 10, 11, 12];
}

/** חציון של מערך מספרים — עמיד יותר מממוצע לרעש של המצלמה. */
export function median(values) {
  if (values.length === 0) return 0;
  const s = [...values].sort((a, b) => a - b);
  const mid = Math.floor(s.length / 2);
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
}

/**
 * החלקה (Exponential Moving Average) של נקודה.
 * המצלמה "רועדת" מעט מפריים לפריים; ההחלקה מייצבת את השעון והשלד.
 * alpha קרוב ל-1 = מגיב מהר, alpha קרוב ל-0 = חלק מאוד אבל איטי.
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
    }
    return this.value;
  }
  reset() {
    this.value = null;
  }
}
