// =====================================================================
// difficulty.js — רמת הקושי = המצב (State) של ה-MDP
// ---------------------------------------------------------------------
// שלושה משתנים, בדיוק כמו במסמך הפרויקט:
//   angleLevel  1–4  → target_angle        (60° / 90° / 120° / 150°)
//   zoneLevel   1–3  → target_zone_size    (גדול / בינוני / קטן)
//   repsLevel   1–3  → repetitions_level   (3 / 5 / 8 חזרות)
// =====================================================================

export const ANGLES = [60, 90, 120, 150];
export const ZONES = [
  { name: "Large", fraction: 0.28 },
  { name: "Medium", fraction: 0.2 },
  { name: "Small", fraction: 0.14 },
];
export const REPS = [3, 5, 8];

export const LIMITS = { angleLevel: 4, zoneLevel: 3, repsLevel: 3 };

export const DEFAULT_DIFFICULTY = { angleLevel: 2, zoneLevel: 1, repsLevel: 2 };

export const angleOf = (d) => ANGLES[d.angleLevel - 1];
export const zoneOf = (d) => ZONES[d.zoneLevel - 1];
export const repsOf = (d) => REPS[d.repsLevel - 1];

/** השעה על השעון שמתאימה לזווית מסוימת, לכל יד. */
export function hourForAngle(angle, side) {
  return side === "right" ? (180 - angle) / 30 : 6 + angle / 30;
}

/**
 * בוחר את המטרות בתוך סט: רוב הזמן הזווית של הרמה הנוכחית,
 * ולפעמים שעה אחת קלה יותר — כדי שהתרגיל לא יהיה מונוטוני.
 */
export function makeHourPicker(d, side, random = Math.random) {
  const main = hourForAngle(angleOf(d), side);
  const easier = d.angleLevel > 1 ? hourForAngle(ANGLES[d.angleLevel - 2], side) : main;
  return () => (random() < 0.65 ? main : easier);
}

/** מספר הרמה שמוצג למשתמש ("Level 3") = רמת הזווית. */
export const levelOf = (d) => d.angleLevel;
