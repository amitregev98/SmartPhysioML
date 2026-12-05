// =====================================================================
// pose.js — זיהוי השלד בעזרת MediaPipe Pose (גרסת הדפדפן)
// ---------------------------------------------------------------------
// MediaPipe מחזיר 33 נקודות גוף (landmarks). כל נקודה היא {x, y, visibility}
// כאשר x,y מנורמלים בין 0 ל-1 (חלק יחסי מרוחב/גובה התמונה).
// הקובץ הזה: (1) טוען את המודל, (2) מריץ אותו על פריים,
// (3) מוציא רק את הנקודות שאנחנו צריכים — של היד המתאמנת — בפיקסלים.
// =====================================================================

import {
  PoseLandmarker,
  FilesetResolver,
} from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";

const WASM_URL =
  "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm";
// מודל "lite" — הקל והמהיר ביותר, מתאים לטלפון
const MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task";

// מספרי הנקודות של MediaPipe שאנחנו צריכים.
// זוג אחד לכל צד של הגוף.
const SIDE_A = { shoulder: 11, elbow: 13, wrist: 15, hip: 23 };
const SIDE_B = { shoulder: 12, elbow: 14, wrist: 16, hip: 24 };

/** מינימום "ביטחון" של MediaPipe שהנקודה באמת נראית בתמונה. */
export const MIN_VISIBILITY = 0.5;

/**
 * טוען את מודל MediaPipe. מנסה קודם להריץ על כרטיס המסך (GPU — מהיר),
 * ואם הטלפון לא תומך, עובר למעבד (CPU).
 */
export async function createPoseDetector() {
  const vision = await FilesetResolver.forVisionTasks(WASM_URL);
  const options = (delegate) => ({
    baseOptions: { modelAssetPath: MODEL_URL, delegate },
    runningMode: "VIDEO",
    numPoses: 1,
  });
  try {
    return await PoseLandmarker.createFromOptions(vision, options("GPU"));
  } catch (err) {
    console.warn("GPU לא זמין, עובר ל-CPU", err);
    return await PoseLandmarker.createFromOptions(vision, options("CPU"));
  }
}

/** מריץ את המודל על הפריים הנוכחי ומחזיר 33 נקודות (או null אם אין אדם). */
export function detectPose(detector, video, timestampMs) {
  const result = detector.detectForVideo(video, timestampMs);
  return result.landmarks && result.landmarks.length > 0
    ? result.landmarks[0]
    : null;
}

/**
 * מחלץ את נקודות היד המתאמנת, בפיקסלים, במסך "מראה".
 *
 * למה מראה? מצלמה קדמית מצלמת אותך הפוך. כדי שהמשתמש יראה את עצמו כמו
 * במראה, הופכים את ציר x:  x_screen = (1 - x) * width.
 *
 * איך יודעים איזו יד? לא סומכים על התוויות "ימין/שמאל" של MediaPipe
 * (הן מתבלבלות לפעמים במצלמה קדמית). במקום זה: "יד ימין" = היד שהכתף
 * שלה נמצאת בצד ימין של המסך. במראה, זו באמת יד ימין של המשתמש.
 *
 * מחזיר: { shoulder, elbow, wrist, hip, otherShoulder, visible }
 */
export function extractArm(landmarks, side, width, height) {
  const toScreen = (i) => ({
    x: (1 - landmarks[i].x) * width,
    y: landmarks[i].y * height,
    visibility: landmarks[i].visibility ?? 1,
  });

  const aShoulderX = toScreen(SIDE_A.shoulder).x;
  const bShoulderX = toScreen(SIDE_B.shoulder).x;
  // הצד שהכתף שלו יותר ימינה במסך
  const rightIdx = aShoulderX > bShoulderX ? SIDE_A : SIDE_B;
  const leftIdx = rightIdx === SIDE_A ? SIDE_B : SIDE_A;
  const idx = side === "right" ? rightIdx : leftIdx;
  const other = side === "right" ? leftIdx : rightIdx;

  const arm = {
    shoulder: toScreen(idx.shoulder),
    elbow: toScreen(idx.elbow),
    wrist: toScreen(idx.wrist),
    hip: toScreen(idx.hip),
    otherShoulder: toScreen(other.shoulder),
  };
  arm.visible = [arm.shoulder, arm.elbow, arm.wrist, arm.hip].every(
    (p) => p.visibility >= MIN_VISIBILITY
  );
  return arm;
}
