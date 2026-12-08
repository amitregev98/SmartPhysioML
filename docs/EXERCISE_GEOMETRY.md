# Clock Exercise Geometry Review (DEV-004B)

**Status:** analysis and documentation only (DEV-004B, 2026-12-05). Nothing in this
document is implemented. No file under `backend/`, `tests/`, `experiments/` or `scripts/`
was changed by this task. **Model A stays exactly as it is and remains the explicitly
experimental simulation baseline.** No representation below is adopted; every mapping is a
proposal and every clinical meaning is open. This is a research prototype, not a medical
device.

## 1. Status and sources

Labels as in `MDP_DESIGN.md` §0: **[REQ]** specification requirement, **[EVID]** Tsiakas et
al. (2015), **[PROP]** engineering proposal, **[SIM]** simulation-only value, **[APPROVAL]**
needs academic or clinical approval (`TBD, requires validation`). Statements of the
physiotherapist are "clinician input" (one interview, 21.4.2026), never [EVID].

Sources used:

| Source | Used for |
|--------|----------|
| Official spec `references/extracted/final_project_official.txt` §4.1, §4.3.1, §4.3.2, §4.4.1, §4.6.1 (FR2, FR3), §4.9 II, §4.10 test 1 | Clock model, angle, zone, target reached |
| `final_project_official_equations.txt` EQ8 | State definition |
| Spec figures Fig. 1 (`image3.png`), Fig. 3 (`image5.png`) | Illustrations only |
| `references/extracted/physiotherapist_interview.txt` lines 23, 25, 44-46 | Clinician input |
| `references/tsiakas_2015.pdf` | Contains no clock geometry (general MDP and reward context only) |
| `references/notebooklm_mdp_research.txt` lines 20-21 | Recommendation only: equates target angle with ROM and the zone with a "radius", no source |
| Code: `backend/core/difficulty.py`, `backend/simulation/patient.py`, `backend/rl/spaces.py`, `backend/rl/episode.py`, `backend/core/actions.py`, `backend/safety/constraints.py` | Current-code check (§7) |

MediaPipe documentation is **not** in `references/`; every MediaPipe statement below is
[PROP], to be verified in the motion-analysis task.

## 2. Seven distinct quantities

The specification uses "clock position", "shoulder angle", "target zone" and "accuracy"
without separating them. They are seven different quantities. Distances are in
**arm lengths** L (normalised); no anthropometric or clinical number is used anywhere in
this document.

| Quantity | Symbol | Unit | Frame | Defined by | Label |
|----------|--------|------|-------|------------|-------|
| Clock-face target direction | phi (or hour h; phi = 30 h deg clockwise from 12) | deg or hour | clock face (display or body frame) | the task (which number is shown) | [REQ] Spec §4.1, §4.3.1, Fig. 3 |
| Anatomical shoulder angle | alpha | deg | body; the plane must be stated (frontal plane = abduction, sagittal plane = flexion) | patient movement, measured | [REQ] §4.3.2, FR2; the plane is [APPROVAL] |
| Radial reach distance | rho | arm lengths (normalised) | shoulder-centred | hand position | [PROP]; interview lines 45-46 as clinician input |
| Target zone | disc of radius r_z around the target point P* | arm lengths | same as the target | task difficulty | [REQ] §4.4.1 "allowable target zone surrounding the goal position"; the area reading is the owner's description [PROP] |
| Hand-to-target distance | d = norm(P_hand - P*) | arm lengths | same | measured | [PROP] (Spec §4.3.2 "position of the user's hand relative to the current target") |
| Range of motion | ROM | deg | anatomical, clinician-measured | patient capability | clinician input, line 25; not a task parameter |
| Repetition completion | (event) | count | time | a completion rule | [REQ] FR3, §4.10 test 4; the rule is [APPROVAL] |

**Current code** (line numbers as of DEV-004B; DEV-005 later added a numerical guard that
shifts `patient.py` lines). The zone is modelled as an **angular tolerance** (one-dimensional), not as
an area: `ExerciseSettings` carries `target_angle_deg`, `target_zone_tolerance_deg` and
`required_repetitions` (`backend/core/difficulty.py:97-117`), and the simulator decides a hit
by `err_k = |e_k - theta|`, `hit_k = [err_k <= tau]` (`backend/simulation/patient.py:169-170`).
`backend/core/difficulty.py:9-10` states that the target angle is "an abstract demanded angle
... NOT a clock position and NOT an anatomical shoulder angle". An area zone is a different,
two-dimensional criterion (§5, D1).

## 3. What the sources say and do not say

**Specification [REQ].** The user "performs arm movements toward targets positioned around
them according to a clock-face model" (§4.1). "The target position on the clock determines
the required movement angle, while the size of the target zone defines the level of accuracy
required" (§4.3.1). `target_angle`: "Each position on the clock corresponds to a different
shoulder angle" (§4.4.1). Motion analysis computes "the shoulder angle" and "updates the
position of the user's hand relative to the current target" (§4.3.2): two quantities, angle
and hand position. FR2 computes the shoulder angle "based on the positions of the shoulder,
elbow, and wrist joints"; FR3 detects whether the target was reached; success metric II
requires a shoulder-angle error below 10 degrees against a reference (§4.9 II). Test 1:
"The user reaches toward the number 3 on the clock" (§4.10).

**Not defined by the specification [REQ gap]:** the mapping clock position to angle, the
plane, the angle unit, the zone unit, the clock centre, the arm side and mirroring, and the
rule that completes a repetition.

**Figures [REQ], illustrations only.** Fig. 3 draws the clock around a figure with the arm
acting as the clock hand pivoting at the shoulder, pointing at 2. Fig. 1 (a MediaPipe
mock-up) shows "Target: 1-2 o'clock", "Shoulder angle 128", joint angles 128 / 164 / 178
(shoulder / elbow / wrist) and a progress chart titled "Shoulder flexion", over a back view
of a raised right arm. With 30 degrees per hour and elevation measured from arm-down in the
frontal plane, 1 o'clock = 150 degrees and 2 o'clock = 120 degrees, so 128 degrees lies
between them: the mock-up is *consistent with* that reading. But "flexion" is a sagittal-plane
term while the picture shows an arm raised to the side, so the mock-up is internally
ambiguous. It is an illustration, not a definition (RES-002 V-4).

**Interview (clinician input).** Line 23: external-focus cue, "a clock of points around him,
the system tells him to reach for number 8". Lines 44-46: in a resistance-band variant the
strong hand held at the chest represents the clock centre and the weak hand is the moving
clock hand; the physiotherapist measures "how far he took the hand and to which angle he
moved the shoulder" (distance and angle measured separately); "enlarge the clock" makes the
patient work harder to reach the numbers. So that variant centres the clock at the chest, not
at the shoulder. Reading "enlarging the clock" as an effort progression (band tension) and
not as a range-of-motion progression is an interpretation of interview line 46 [PROP]; the
interview does not say it in those words (to be confirmed with the clinician, P-13). Line 25: range of motion is measured clinically ("how much he can
raise the arm").

**NotebookLM lines 20-21** equate target angle with ROM and the zone with a radius. This is a
recommendation without a source and is not used here.

## 4. Coordinate frames (proposal [PROP])

```
 image (pixels)                  body (shoulder) frame, unit = arm length L
 origin top-left                          +y (up)
   X ->                                    |
   +------------------+          12  .  .  | .  .  .
   | Y                |                    |   . 1
   | |    o shoulder  |             -x ----S---- +x (lateral, for this arm)
   | v   /             |                   |  .
   |    o elbow       |                    | .  alpha measured from -y (arm down)
   |     \ o wrist     |                   -y
   +------------------+          S = shoulder landmark = origin
```

- **Image frame.** MediaPipe normalised landmark x, y are relative to image width W and
  height H (to be verified in the motion-analysis task). Convert to pixels (X = x W,
  Y = y H) **before** computing any angle or distance; otherwise the aspect ratio distorts
  both.
- **Body frame for the exercising arm.** Origin = that shoulder landmark; +y = up (image -Y);
  +x = lateral (away from the body midline) for that arm; unit = arm length
  L = |shoulder to elbow| + |elbow to wrist| in pixels, measured per frame or calibrated at the
  start of a session [PROP]. The hand point P_hand is the wrist or a hand landmark
  ([APPROVAL] which one):

      p = ( s_lat * (X_w - X_s),  -(Y_w - Y_s) ) / L        s_lat = +1 or -1 by arm side and view

- **Derived quantities.** rho = norm(p). Elevation alpha = atan2(p_x, -p_y) in degrees: arm
  down (0, -1) gives 0, lateral horizontal (1, 0) gives 90, straight up (0, 1) gives 180,
  and (-1, 0) gives -90 (medial, cross-body).
- **Clock hour is a presentation label.** For the lateral half of the clock, h = (180 - alpha) / 30
  [PROP]. Which screen side carries 3 o'clock depends on the arm side and on whether the display
  is mirrored (Q-17). Spec test 1 ("number 3") is therefore ambiguous until Q-17 is answered.
- **2-D limitation.** A camera image is a projection. Out-of-plane arm movement shortens the
  projected arm (rho < 1) and changes the projected angle. MediaPipe depth is not used here.
- **FR2 landmarks.** FR2 lists shoulder, elbow and wrist only. An angle *at the shoulder* also
  needs a trunk reference (hip or the vertical axis). A trunk reference and the image vertical
  behave differently under trunk lean, a compensation [APPROVAL] (Q-21).

Mapping arithmetic (checked in a throwaway Python session): phi(h) = 30 h degrees clockwise
from 12. On the lateral half, alpha = 180 - 30 h, h in [0, 6]. The [SIM] angle levels
theta = 30, 60, 90, 120, 150 correspond to h = 5, 4, 3, 2, 1, and 128 degrees to
h = 1.7333 (about 1.73). This is an observation about arithmetic, not an approved mapping.

## 5. Representations A, B, C, D

All level values below are [SIM] and illustrative.

### 5.1 A: current Model A (three dimensions, angular tolerance)

```mermaid
flowchart LR
    S["state s = (angle level, zone level, reps level)"] --> Act["action: change one dimension by one level, or KEEP"]
    Act --> S2["next state s'"]
    S2 --> Sim["simulator: reached angle vs theta, hit if error <= tau"]
```

Example: (2,1,1) = (90 deg, 10 deg, 5 reps) with INCREASE_ANGLE gives (3,1,1) = (120 deg,
10 deg, 5 reps).

| Item | Model A |
|------|---------|
| State | s = (angle level, zone level, reps level), [SIM] n = (5, 3, 4) |
| \|S\| / \|A\| / Q entries | 60 / 7 / 420 |
| Transition example | (2,1,1) -> INCREASE_ANGLE -> (3,1,1) |
| Simulator changes | none |
| Reward implications | hit fraction under an angular tolerance (unit-free) |
| MediaPipe integration | measure one angle and compare it with theta |
| Frontend coordinates | needs a theta-to-clock mapping that does not exist yet |
| EQ8 conformance | literal match |

### 5.2 B: explicit direction plus radial distance

```mermaid
flowchart LR
    SB["state s = (direction, radius, zone, reps)"] --> ActB["actions: KEEP, plus or minus one level of direction, radius, zone or reps (9; direction has no difficulty order)"]
    ActB --> SB2["next state"]
    SB2 --> Sim2["2-D reach model: elevation capacity, reach capacity, 2-D error"]
```

Illustrative levels: 5 directions (1 to 5 o'clock on the lateral side), 3 radii (0.6, 0.8,
1.0 L), 3 zones, 4 repetition counts.

| Item | Representation B |
|------|------------------|
| State | s = (direction, radius, zone, reps) |
| \|S\| / \|A\| / Q entries | 5 x 3 x 3 x 4 = 180 / 1 + 2 x 4 = 9 / 1620 (3.9 times Model A) |
| Transition example | (2 o'clock, 0.8 L, z1, r1) -> INCREASE_RADIUS -> (2 o'clock, 1.0 L, z1, r1) |
| Problem | "direction plus or minus one hour" has no difficulty order, so it does not fit the specification's increase/decrease-difficulty action semantics (§4.4.2, §4.4.4) |
| Simulator changes | a 2-D reach model (elevation capacity, reach capacity, 2-D error) and new [SIM] parameters; D-032 would need revision |
| Reward implications | hit = (d <= r_z) |
| MediaPipe integration | alpha and rho from the body frame |
| Frontend coordinates | draws P* = shoulder + rho L (direction vector) |
| EQ8 conformance | deviates (four dimensions): an architectural change that needs approval |

### 5.3 C: direction as context, radius as difficulty

```mermaid
flowchart LR
    Sched["schedule or prescription (not the agent)"] --> Dir["direction h"]
    Dir --> SC["C2: state = (h, radius, zone, reps)"]
    SC2["C1: state = (radius, zone, reps), h hidden"] --> ActC["7 actions"]
    SC --> ActC
```

Direction is chosen by a schedule or prescription, not by the agent. Difficulty is
(radius, zone, reps) with 3, 3, 4 levels, so |S_diff| = 36 and |A| = 7.

| Item | C1 (direction not in the state) | C2 (direction as exogenous context) |
|------|---------------------------------|-------------------------------------|
| State | (radius, zone, reps) | (h, radius, zone, reps) |
| \|S\| / \|A\| / Q entries | 36 / 7 / 252 | 5 x 36 = 180 / 7 / 1260 |
| Transition example | (0.6 L, z1, r1) -> INCREASE_RADIUS -> (0.8 L, z1, r1) | same; h changes by the schedule, not by an action |
| Main issue | direction acts as hidden variation, so the Markov property is worse (`MDP_DESIGN.md` §7) | context transitions are set by the schedule |
| Simulator changes | a 2-D reach model | a 2-D reach model |
| Reward implications | hit = (d <= r_z) | hit = (d <= r_z) |
| MediaPipe / frontend | alpha, rho; draw P* | same |
| EQ8 conformance | replaces target_angle by radius: deviation, needs approval | same |

In a free-arm frontal exercise rho <= 1 (the arm cannot reach further than its length) and a
smaller rho means a bent elbow, which is not obviously easier. Radius as a difficulty
dimension fits the band variant (interview line 46) rather than the free-arm description of the
specification (P-4, P-13).

### 5.4 D: other defensible interpretations

**D1, "A with an explicit geometry adapter" [PROP, recommended for documentation].** Keep
Model A unchanged. Interpret target_angle as frontal-plane elevation alpha on the lateral half
of the clock and render the target at h = (180 - theta) / 30. The [SIM] levels 30, 60, 90, 120,
150 deg then map to hours 5, 4, 3, 2, 1. The area zone of radius r_z for a hand on the
circle rho = 1 is equivalent to an angular tolerance by the chord relation:

    hit  <=>  2 sin(|delta phi| / 2) <= r_z  <=>  |delta phi| <= 2 arcsin(r_z / 2) = tau

so the [SIM] tolerances tau = 5, 10, 15 deg correspond to r_z = 2 sin(tau / 2) = 0.0872,
0.1743 and 0.2611 L (4 decimals, verified). State space unchanged: |S| = 60, |A| = 7, Q
entries 420; no code change.

*Limitation, with a worked example.* The equivalence holds only at rho = 1. A hand at 3 degrees
of angular error but rho = 0.8 (a bent elbow) is a hit under the angular rule (3 <= 5) and a
miss under the area rule:

    d = sqrt( 1 + 0.64 - 1.6 cos 3 deg ) = 0.2054 L  >  0.0872 L

```mermaid
flowchart LR
    MA["Model A settings: theta, tau, R"] --> Ad["geometry adapter (future package, depends on core)"]
    Ad --> Disp["display target: hour h = (180 - theta) / 30, zone disc r_z"]
    Cam["landmarks"] --> Ad
    Ad --> Obs["per-repetition measurements"]
```

**D2, plane variants [APPROVAL].** The same clock in the sagittal plane (flexion, side camera)
or in the scapular plane. Fig. 1's "flexion" label versus its frontal view shows the ambiguity.

**D3, trajectory task.** Interview line 45 (writing digits with the weak hand) is a path of
targets. Difficulty could be path length or number of targets. Out of scope; listed for
completeness.

State-space sizes (all [SIM], verified): A 60 / 7 / 420; B 180 / 9 / 1620; C1 36 / 7 / 252;
C2 180 / 7 / 1260; D1 60 / 7 / 420.

## 6. Hazards

**"A larger clock angle is harder" is not self-evident.** The specification states larger angle
as harder (§4.4.4), and `HARDER_DIRECTION` in code keeps it with its existing "needs clinical
approval" comment. Two reasons why it may not hold:
- The hour number has no difficulty order: clock hours wrap (12 is next to 1) and numbers on
  the medial half require crossing the body.
- With alpha as elevation, the gravitational moment of a straight arm about the shoulder is
  proportional to sin(alpha) (elementary statics [PROP]): sin 30 deg = sin 150 deg = 0.5 and
  sin 90 deg = 1. The load is largest at 90 degrees, equal at 30 and 150, while the range-of-motion
  demand increases with alpha. Which notion of "harder" applies is [APPROVAL] (P-1, P-15).

**"Radial reach equals ROM" is false in general.** The same hand position can be reached with
different joint configurations (elbow flexion, trunk lean, shoulder hike: compensations), and
2-D projection shortens rho when the arm leaves the image plane. ROM is an anatomical joint
excursion measured clinically (interview line 25).

**Hand-to-target distance is not shoulder-angle accuracy.** A target can be hit with a
compensating trunk.

**Mirroring and arm side** change which screen side carries "3 o'clock".

**Normalised coordinates** must be converted to pixels before geometry (aspect ratio).

**Fig. 1 ambiguity:** "Shoulder flexion" label versus a frontal view with the arm raised to
the side.

**FR2 landmarks:** shoulder, elbow, wrist only; a trunk reference is missing.

**2-D projection:** rho and alpha both change under out-of-plane motion.

## 7. Interface boundary (recommendation [PROP]) and current-code check

```mermaid
flowchart LR
    FE["Frontend: clock, pixels"] <--> GA["Geometry adapter (future package): settings to target geometry, landmarks to measurements"]
    GA --> PE["Performance evaluation and reward (DEV-005): observation to scalar"]
    PE --> RL["RL engine: state index, permitted-action mask, scalar reward, terminal and truncated flags only"]
    RL --> DA["Difficulty adaptation (core): level to ExerciseSettings"]
    DA --> GA
```

Rules:
1. `backend.rl` never sees degrees, pixels, clock hours or landmarks.
2. The DEV-006 agent API takes `n_states`, `n_actions`, an integer state, a mask or tuple of
   permitted action indices and a float reward. `StateSpace`, `action_index` and `SafetyGate`
   are the adapter.
3. The reward consumes unit-free observations (accuracy as a fraction), so it does not depend on
   the zone geometry.
4. Any geometry package depends on `core`, never the reverse (CLAUDE.md §4).

**Current-code check.**
- `backend/rl/spaces.py:84-90` (index formula) and `backend/rl/episode.py` use `DifficultyState`
  (three named levels) and `Action` (seven members named after dimensions,
  `backend/core/actions.py:25-31`). There is no clock, pixel, landmark or degree semantics in
  `backend.rl`. Geometry independence of the RL engine is therefore **mostly achieved**.
- `backend.rl` is **structure-coupled to Model A** (three dimensions). `backend/safety/constraints.py`
  is level-based and geometry-free. Structure independence is not achieved.
- Under B, these files would change: `backend/core/difficulty.py` (dimensions, settings),
  `backend/core/actions.py` (action members), `backend/core/transitions.py`,
  `backend/rl/spaces.py` (index formula), `backend/safety/constraints.py`
  (`LevelRangeConstraint`) and `backend/simulation/patient.py` / `profiles.py` (2-D reach model).
  Under C the same files change (radius replaces angle; C2 additionally adds context).
  Under D1 no file changes: only a future adapter package is added.

## 8. Recommendation

Keep Model A as the experimental baseline, unchanged. Document D1 as the working
*interpretation* for future frontend and MediaPipe work [PROP], without approving its mapping.
Do not implement B or C without the advisor's and the physiotherapist's answers. Keep geometry
out of `backend.rl` (D-033, Proposed). A generic N-dimensional state space is deferred.

## 9. Open questions

- `MDP_DESIGN.md` §14: Q-17 (clock reference frame, mirroring), Q-18 (clock centre), Q-19
  (zone: area or angular tolerance; refines Q-12), Q-20 (repetition completion rule), Q-21
  (shoulder angle definition for FR2). Q-11 and Q-12 are cross-referenced; status stays Open.
- `ADVISOR_QUESTIONS.md`: A-10 (D1 interpretation), A-11 (B or C as a deviation from EQ8),
  A-12 (expected angle in test 1).
- `ADVISOR_QUESTIONS.md`: P-10 to P-15 (clock centre and plane, positions per arm, zone size,
  radius as progression, completed repetition, higher elevation harder or not).
