# Trial protocol — stage 1 evaluation with five healthy participants

Specification sections 4.9 (success metrics) and 4.10 (stage 1). This protocol says what to measure,
how, and how to compute metrics I–III with `scripts/analyze_trial.py`. Metric IV is evaluated in
simulation (`docs/WEB_AGENT_EVALUATION.md`); metric V uses the questionnaire at the end.

SmartPhysio is a research prototype, not a medical device. The trial checks the software's
measurements; it does not assess anyone's shoulder. Details marked **TBD** must be agreed with the
advisor and the supervising physiotherapist before the trial.

## 1. Participants and consent

- Five healthy adults without current shoulder pain or injury (spec 4.10).
- Each participant gets a code, P1…P5. Use the code, not a name, in the app's accuracy test and in
  every file. Store the link between names and codes separately, or not at all.
- Explain the procedure, that participation is voluntary, and that they may stop at any time.
  Written consent according to the college's rules (**TBD**).
- Stop immediately if a movement is painful.

## 2. Equipment and setup

- A phone with the app (GitHub Pages address, opened once online so it also works offline).
- A tripod at chest height, the phone upright, about two metres from the participant. The app's
  calibration checks the position and tells the participant where to stand.
- A universal goniometer, and an examiner trained to use it (**TBD**: who measures, and the exact
  landmarks; a common choice is the axis at the acromion, the fixed arm along the trunk, the moving
  arm along the humerus, abduction in the frontal plane).
- Lighting: ordinary room light ("Normal"), plus two harder conditions for metric I: a dim room
  ("Dim") and a window or lamp behind the participant ("Backlit").
- A trial account per participant (for example `p1.trial@…`) so their session data can be exported.

## 3. Procedure per participant (about 20 minutes)

### 3.1 Accuracy test (metrics I and II)

In the app: **Settings → Accuracy test**. Enter the participant code, the arm, the lighting and the
position before each capture.

1. The participant stands where the whole upper body is visible.
2. For each position — 30°, 60°, 90°, 120°, 150° of shoulder elevation — the participant raises the
   arm sideways and holds it still for about three seconds.
3. The examiner measures with the goniometer and types the reading; while the arm is still held,
   tap **Capture**. The app stores its own angle (the median of the last second), the detection rate
   of the last three seconds and the processing time, and shows the error.
4. Do this for both arms under **Normal** light (5 positions × 2 arms = 10 captures), then for the
   right arm at 60°, 90° and 120° under **Dim** and **Backlit** light (6 captures). 16 captures in all.

The captures stay on the phone. At the end of the day tap **Export CSV** (one file for all
participants), then **Clear** before the next trial day.

### 3.2 Training sessions (metrics I and III, and a check of the adaptation)

1. Sign in with the participant's trial account and do one full session (calibration and five sets)
   with one arm, under Normal light.
2. Optionally a second session, to see the level carried over and the agent's decisions.
3. Export: **Progress → Export my data (CSV)** (or, from the physiotherapist's account, the patient
   screen → **Export this patient's data**). Each session row includes the session's processing time
   (mean and 95th percentile) and detection rate.

## 4. Analysis

```
python scripts/analyze_trial.py --accuracy smartphysio-accuracy-*.csv --sessions smartphysio-*-sessions.csv
```

| Metric (spec 4.9) | How it is computed | Target |
|---|---|---|
| I Detection | Scenario = participant × lighting. Tracked when its mean detection rate is at least 90 % (**interpretation, TBD**). Result = share of tracked scenarios. | ≥ 80 % |
| II Angle accuracy | Mean absolute difference between the app's angle and the goniometer reading, over all captures (also shown per position). | < 10° |
| III Response time | Mean processing time per camera frame (pose detection and analysis), one value per session and per capture. | < 100 ms |

Limitation of metric III: the app measures the processing time of each frame. The camera's own
capture delay and the screen's display delay are not included, so this is a lower bound of
"movement to feedback". A high-speed video of the screen and the arm could measure the full delay
(**TBD** whether needed).

## 5. Physiotherapist questionnaire (metric V)

After seeing the app (patient flow, the physiotherapist's patient screen with the agent's
decisions, and demo mode), the supervising physiotherapist answers each item from 1 (strongly
disagree) to 5 (strongly agree). Target: an average of at least 4 (spec 4.9, V).

1. The app is easy to use for a patient at home.
2. The instructions (spoken and on screen) are clear.
3. The calibration and positioning help the patient stand correctly.
4. The changes in difficulty are appropriate for the patient's performance.
5. The explanations of the agent's decisions are understandable.
6. The information on the patient screen is useful for following a patient's progress.
7. The app could contribute to home-based shoulder rehabilitation.
8. Overall, I am satisfied with the system.

Free text: what should be improved first?

## 6. Records

Keep the exported CSV files, the questionnaire and a short note per participant (date, conditions,
anything unusual). Report every result, including metrics that are not met.
