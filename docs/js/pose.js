// =====================================================================
// pose.js — skeleton detection with MediaPipe Pose (browser version)
// ---------------------------------------------------------------------
// MediaPipe returns 33 body landmarks. Each is {x, y, visibility},
// with x, y normalised between 0 and 1 (fraction of the image width/height).
// This file: (1) loads the model, (2) runs it on a frame,
// (3) extracts only the points we need — of the exercising arm — in pixels.
// =====================================================================

import {
  PoseLandmarker,
  FilesetResolver,
} from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";

const WASM_URL =
  "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm";
// "lite" model — the smallest and fastest, suitable for phones
const MODEL_URL =
  "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task";

// MediaPipe landmark numbers we need.
// One pair for each side of the body.
const SIDE_A = { shoulder: 11, elbow: 13, wrist: 15, hip: 23 };
const SIDE_B = { shoulder: 12, elbow: 14, wrist: 16, hip: 24 };

/** Minimum MediaPipe "confidence" that the point is actually visible in the image. */
export const MIN_VISIBILITY = 0.5;

/**
 * Loads the MediaPipe model. Tries the graphics card first (GPU — fast),
 * and falls back to the processor (CPU) if the phone doesn't support it.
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
    console.warn("GPU unavailable, falling back to CPU", err);
    return await PoseLandmarker.createFromOptions(vision, options("CPU"));
  }
}

/** Runs the model on the current frame and returns 33 points (or null if no person). */
export function detectPose(detector, video, timestampMs) {
  const result = detector.detectForVideo(video, timestampMs);
  return result.landmarks && result.landmarks.length > 0
    ? result.landmarks[0]
    : null;
}

/**
 * Extracts the exercising arm's points, in pixels, on a "mirror" screen.
 *
 * Why a mirror? The front camera captures you flipped. So that users see themselves as in
 * a mirror, the x axis is flipped:  x_screen = (1 - x) * width.
 *
 * How do we know which arm? We don't rely on MediaPipe's "left/right" labels
 * (they sometimes get confused with the front camera). Instead: "right arm" = the arm whose shoulder
 * is on the right side of the screen. In a mirror, that really is the user's right arm.
 *
 * Returns: { shoulder, elbow, wrist, hip, otherShoulder, otherHip, visible }
 * (otherHip is used only for movement quality; `visible` does not depend on it)
 */
export function extractArm(landmarks, side, width, height) {
  const toScreen = (i) => ({
    x: (1 - landmarks[i].x) * width,
    y: landmarks[i].y * height,
    visibility: landmarks[i].visibility ?? 1,
  });

  const aShoulderX = toScreen(SIDE_A.shoulder).x;
  const bShoulderX = toScreen(SIDE_B.shoulder).x;
  // The side whose shoulder is further right on screen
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
    otherHip: toScreen(other.hip),
  };
  arm.visible = [arm.shoulder, arm.elbow, arm.wrist, arm.hip].every(
    (p) => p.visibility >= MIN_VISIBILITY
  );
  return arm;
}
