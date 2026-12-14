// =====================================================================
// model_a.js — GENERATED FILE, DO NOT EDIT BY HAND.
// Source: backend/ (Python). Regenerate with: python scripts/export_web_model.py
// ---------------------------------------------------------------------
// The Model A configuration of the Python backend, for the web app.
// All values are [SIM] simulation settings, not clinical values.
// =====================================================================

export const MODEL_A = Object.freeze({
  "dimensions": [
    "target_angle_level",
    "target_zone_level",
    "repetitions_level"
  ],
  "targetAnglesDeg": [
    30.0,
    60.0,
    90.0,
    120.0,
    150.0
  ],
  "targetZoneTolerancesDeg": [
    5.0,
    10.0,
    15.0
  ],
  "repetitionCounts": [
    3,
    5,
    7,
    10
  ],
  "actions": [
    {
      "index": 0,
      "name": "KEEP",
      "dimension": null,
      "delta": 0,
      "difficultyDirection": 0
    },
    {
      "index": 1,
      "name": "INCREASE_ANGLE",
      "dimension": "target_angle_level",
      "delta": 1,
      "difficultyDirection": 1
    },
    {
      "index": 2,
      "name": "DECREASE_ANGLE",
      "dimension": "target_angle_level",
      "delta": -1,
      "difficultyDirection": -1
    },
    {
      "index": 3,
      "name": "INCREASE_ZONE",
      "dimension": "target_zone_level",
      "delta": 1,
      "difficultyDirection": -1
    },
    {
      "index": 4,
      "name": "DECREASE_ZONE",
      "dimension": "target_zone_level",
      "delta": -1,
      "difficultyDirection": 1
    },
    {
      "index": 5,
      "name": "INCREASE_REPS",
      "dimension": "repetitions_level",
      "delta": 1,
      "difficultyDirection": 1
    },
    {
      "index": 6,
      "name": "DECREASE_REPS",
      "dimension": "repetitions_level",
      "delta": -1,
      "difficultyDirection": -1
    }
  ],
  "initialLevels": {
    "target_angle_level": 2,
    "target_zone_level": 1,
    "repetitions_level": 1
  },
  "setsPerSession": 5,
  "mixedTargets": true,
  "ruleBaseline": {
    "accuracyUp": 0.9,
    "accuracyDown": 0.6,
    "harderOrder": [
      "INCREASE_ANGLE",
      "INCREASE_REPS",
      "DECREASE_ZONE"
    ],
    "easierOrder": [
      "INCREASE_ZONE",
      "DECREASE_REPS",
      "DECREASE_ANGLE"
    ]
  },
  "performance": {
    "levels": [
      "LOW",
      "MEDIUM",
      "HIGH"
    ],
    "mediumFrom": 0.6,
    "highFrom": 0.9,
    "nStatesModelB": 180
  },
  "safety": {
    "noHarderBelowAccuracy": 0.6,
    "noEasierFromAccuracy": 0.9
  },
  "learning": {
    "learningRate": 0.1,
    "discount": 0.9,
    "initialQ": 0.0,
    "planningSteps": 100,
    "modelKind": "last_observation",
    "onlineEpsilon": 0.05,
    "continueAcrossSessions": true,
    "progressionMinHighStreak": 2
  },
  "reward": {
    "name": "spec",
    "accuracyWeight": 0.0,
    "movementQualityWeight": 1.0,
    "timeWeight": 1.0,
    "completionWeight": 1.0,
    "sessionCompletionBonus": 1.0,
    "quitPenalty": 5.0,
    "changeCost": 0.25,
    "timeScore": {
      "fullScoreSecondsPerRep": 4.0,
      "zeroScoreSecondsPerRep": 12.0
    },
    "challenge": {
      "weight": 1.0,
      "bandLow": 0.6,
      "bandHigh": 0.9,
      "ramp": 0.3,
      "floor": -1.0,
      "rampHigh": 0.1
    }
  }
});
