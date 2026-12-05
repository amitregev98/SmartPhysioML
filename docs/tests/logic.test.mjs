// =====================================================================
// בדיקות ללוגיקה (בלי מצלמה). הרצה מהמחשב:
//   node docs/tests/logic.test.mjs
// =====================================================================
import assert from "node:assert/strict";
import {
  angleBetween, shoulderElevation, clockPosition, hourToElevation, median,
} from "../js/geometry.js";
import { Calibration, ClockExercise, PHASE } from "../js/exercise.js";
import { ANGLES, hourForAngle, makeHourPicker } from "../js/difficulty.js";
import { decide, applyAction, ACTIONS } from "../js/adapt.js";
import { lastTrainedText } from "../js/progress.js";

let passed = 0;
function test(name, fn) {
  fn();
  passed++;
  console.log("✓", name);
}
const near = (a, b, eps = 0.5) => assert.ok(Math.abs(a - b) <= eps, `${a} ≉ ${b}`);

// --- גאומטריה ---
test("זווית בין וקטורים", () => {
  near(angleBetween({ x: 1, y: 0 }, { x: 0, y: 1 }), 90);
  near(angleBetween({ x: 1, y: 0 }, { x: -1, y: 0 }), 180);
});

const shoulder = { x: 500, y: 400 };
const hip = { x: 500, y: 800 }; // אגן מתחת לכתף
test("יד למטה = 0°", () => near(shoulderElevation(shoulder, hip, { x: 500, y: 700 }), 0));
test("יד לצד = 90°", () => near(shoulderElevation(shoulder, hip, { x: 800, y: 400 }), 90));
test("יד למעלה = 180°", () => near(shoulderElevation(shoulder, hip, { x: 500, y: 100 }), 180));

test("מיקומי שעון", () => {
  const c = { x: 0, y: 0 };
  const p12 = clockPosition(c, 100, 12); near(p12.x, 0); near(p12.y, -100);
  const p3 = clockPosition(c, 100, 3); near(p3.x, 100); near(p3.y, 0);
  const p9 = clockPosition(c, 100, 9); near(p9.x, -100); near(p9.y, 0);
});

test("שעה → זווית נדרשת", () => {
  assert.equal(hourToElevation(3, "right"), 90);
  assert.equal(hourToElevation(12, "right"), 180);
  assert.equal(hourToElevation(4, "right"), 60);
  assert.equal(hourToElevation(9, "left"), 90);
  assert.equal(hourToElevation(12, "left"), 180);
  assert.equal(hourToElevation(8, "left"), 60);
});

test("השעה על השעון מתאימה לזווית שנמדדת", () => {
  // יד ימין שמגיעה בדיוק לשעה 2 צריכה להימדד כ-120°
  const wrist = clockPosition(shoulder, 300, 2);
  near(shoulderElevation(shoulder, hip, wrist), hourToElevation(2, "right"));
  const wristL = clockPosition(shoulder, 300, 10);
  near(shoulderElevation(shoulder, hip, wristL), hourToElevation(10, "left"));
});

test("חציון", () => {
  assert.equal(median([3, 1, 2]), 2);
  assert.equal(median([4, 1, 3, 2]), 2.5);
});

// --- כיול ---
const armDown = {
  visible: true,
  shoulder: { x: 500, y: 400 },
  elbow: { x: 500, y: 550 },
  wrist: { x: 500, y: 700 },
  hip: { x: 500, y: 800 },
  otherShoulder: { x: 300, y: 400 },
};

test("כיול מסתיים אחרי הזמן ומחשב אורך זרוע", () => {
  const cal = new Calibration(1000);
  assert.equal(cal.update(armDown, 0, 0).done, false);
  assert.equal(cal.update(armDown, 0, 500).done, false);
  assert.equal(cal.update(armDown, 0, 1000).done, true);
  assert.equal(cal.result.armLength, 300);
  assert.equal(cal.result.armToShoulderRatio, 1.5);
});

test("כיול מתאפס אם היד עולה באמצע", () => {
  const cal = new Calibration(1000);
  cal.update(armDown, 0, 0);
  cal.update(armDown, 60, 500); // יד עלתה
  assert.equal(cal.update(armDown, 0, 1000).done, false);
  assert.equal(cal.update(armDown, 0, 2000).done, true);
});

// --- תרגיל ---
test("חזרה מוצלחת: הגעה, החזקה, הורדה, מטרה חדשה", () => {
  const ex = new ClockExercise("right", { holdMs: 600, random: () => 0 });
  ex.start(0);
  const hour = ex.hour;
  assert.ok([5, 4, 3, 2, 1, 12].includes(hour));
  const center = shoulder, radius = 300;
  const target = clockPosition(center, radius, hour);
  const far = { x: 0, y: 0 };

  assert.equal(ex.update(far, 10, center, radius, 100), null);       // רחוק
  assert.equal(ex.targetView(radius, 100).state, "reach");
  assert.equal(ex.update(target, 150, center, radius, 1000), null);  // נכנס
  assert.equal(ex.targetView(radius, 1000).state, "hold");
  const rep = ex.update(target, 150, center, radius, 1600);          // 600ms
  assert.equal(rep.hit, true);
  assert.equal(rep.timeToReachMs, 1000);
  assert.equal(rep.requiredAngle, hourToElevation(hour, "right"));
  assert.equal(ex.phase, PHASE.RETURN);
  assert.equal(ex.targetView(radius, 1700).state, "done");

  assert.equal(ex.readyForNext(10, 2000), false);  // עוד בהבהוב ההצלחה
  assert.equal(ex.readyForNext(60, 2400), false);  // היד עדיין למעלה
  assert.equal(ex.readyForNext(10, 2400), true);   // היד ירדה
  ex.start(2400);
  assert.notEqual(ex.hour, hour);                   // מטרה חדשה ושונה
  assert.equal(ex.reps.length, 1);
});

test("פספוס אחרי זמן קצוב", () => {
  const ex = new ClockExercise("right", { timeoutMs: 5000, pickHour: () => 3 });
  ex.start(0);
  assert.equal(ex.update({ x: 0, y: 0 }, 40, shoulder, 300, 4000), null);
  const rep = ex.update({ x: 0, y: 0 }, 70, shoulder, 300, 5000);
  assert.equal(rep.hit, false);
  assert.equal(rep.timeToReachMs, null);
  assert.equal(rep.maxElevation, 70);
  assert.equal(ex.targetView(300, 5100).state, "miss");
});

test("יציאה מהמטרה מאפסת את ההחזקה", () => {
  const ex = new ClockExercise("left", { holdMs: 600, random: () => 0.5 });
  ex.start(0);
  const radius = 300;
  const target = clockPosition(shoulder, radius, ex.hour);
  ex.update(target, 120, shoulder, radius, 100);
  ex.update({ x: 0, y: 0 }, 120, shoulder, radius, 400); // יצא
  assert.equal(ex.update(target, 120, shoulder, radius, 800), null);
  assert.equal(ex.update(target, 120, shoulder, radius, 1300), null);
  assert.ok(ex.update(target, 120, shoulder, radius, 1400).hit);
});

// --- רמת קושי והתאמה ---
test("השעה לפי זווית, לשתי הידיים", () => {
  assert.equal(hourForAngle(90, "right"), 3);
  assert.equal(hourForAngle(150, "right"), 1);
  assert.equal(hourForAngle(90, "left"), 9);
  assert.equal(hourForAngle(60, "left"), 8);
  for (const side of ["right", "left"])
    for (const a of ANGLES) assert.equal(hourToElevation(hourForAngle(a, side), side), a);
});

test("בורר המטרות נשאר ברמה או רמה אחת קלה יותר", () => {
  const d = { angleLevel: 3, zoneLevel: 2, repsLevel: 2 };
  assert.equal(makeHourPicker(d, "right", () => 0.1)(), 2);  // 120°
  assert.equal(makeHourPicker(d, "right", () => 0.9)(), 3);  // 90°
  assert.equal(makeHourPicker({ ...d, angleLevel: 1 }, "left", () => 0.9)(), 8); // אין קל יותר מ-60°
});

test("התאמה: קל מדי → מקשים מימד אחד בלבד", () => {
  const d = { angleLevel: 2, zoneLevel: 1, repsLevel: 2 };
  const r = decide(d, { successRate: 1, avgTimeMs: 1200 });
  assert.equal(r.action.id, "angle+");
  assert.deepEqual(r.next, { angleLevel: 3, zoneLevel: 1, repsLevel: 2 });
  const top = decide({ angleLevel: 4, zoneLevel: 1, repsLevel: 2 }, { successRate: 1, avgTimeMs: 1200 });
  assert.equal(top.action.id, "zone+");
});

test("התאמה: קשה מדי → מקלים, באמצע → משאירים", () => {
  const d = { angleLevel: 3, zoneLevel: 2, repsLevel: 2 };
  assert.equal(decide(d, { successRate: 0.2, avgTimeMs: null }).action.id, "zone-");
  assert.equal(decide({ ...d, zoneLevel: 1 }, { successRate: 0.2, avgTimeMs: null }).action.id, "angle-");
  assert.equal(decide(d, { successRate: 0.8, avgTimeMs: 1500 }).action.id, "keep");
  assert.equal(decide(d, { successRate: 1, avgTimeMs: 4000 }).action.id, "keep"); // הצליח אבל לאט
});

test("פעולה לא חורגת מהגבולות", () => {
  const d = { angleLevel: 1, zoneLevel: 1, repsLevel: 1 };
  for (const a of ACTIONS) {
    const n = applyAction(d, a);
    assert.ok(n.angleLevel >= 1 && n.zoneLevel >= 1 && n.repsLevel >= 1);
  }
  const all = decide(d, { successRate: 0, avgTimeMs: null });
  assert.equal(all.action.id, "keep");
});

test("קוד פיזיותרפיסטית: נרמול", () => {
  // הפונקציה לא תלויה ב-Firebase, אז בודקים עותק שלה
  const normalizeCode = (raw) => {
    const s = String(raw || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    return s.length === 6 ? s.slice(0, 3) + "-" + s.slice(3) : null;
  };
  assert.equal(normalizeCode("k7p2qx"), "K7P-2QX");
  assert.equal(normalizeCode(" K7P-2QX "), "K7P-2QX");
  assert.equal(normalizeCode("K7P"), null);
});

test("טקסט 'אימון אחרון'", () => {
  const today = new Date(2026, 11, 5, 20);
  assert.equal(lastTrainedText([], today), "Not trained yet");
  assert.equal(lastTrainedText([{ date: new Date(2026, 11, 5, 9).toISOString() }], today), "Trained today");
  assert.equal(lastTrainedText([{ date: new Date(2026, 11, 4, 9).toISOString() }], today), "Last: yesterday");
  assert.equal(lastTrainedText([{ date: new Date(2026, 11, 1, 9).toISOString() }], today), "Last: 4 days ago");
});

console.log(`\nכל ${passed} הבדיקות עברו ✔`);
