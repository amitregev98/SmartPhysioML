# DEV-004B: Plan

Author: Planner · Revision: 1 · Date: 2026-12-05

Task type: analysis and documentation only. **No production code and no test changes.**
Model A (`backend/core`, `backend/rl`, `backend/simulation`) stays exactly as it is and
remains the explicitly experimental simulation baseline (TASK.md restrictions).

Labels as in RES-002 (`docs/MDP_DESIGN.md` §0): **[REQ]** spec requirement, **[EVID]**
Tsiakas et al. (2015), **[PROP]** engineering proposal, **[SIM]** simulation-only value,
**[APPROVAL]** needs academic or clinical approval (`TBD, requires validation`).
Clinician statements from the interview are "clinician input", never [EVID].

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-004B/TASK.md` | yes | Scope, restrictions (milestone 2, gate A delegated for routine reversible items only) |
| `CLAUDE.md`, `workflow/STATUS.md`, `workflow/TASKS.md` | yes | Order DEV-004B → DEV-005 → DEV-006; 855 tests before milestone 2 |
| `references/extracted/final_project_official.txt` | yes | §4.1, §4.3.1, §4.3.2, §4.4.1, §4.6.1 FR2/FR3, §4.9 II, §4.10 test 1 |
| `references/extracted/project_specification.txt` | partly (grep) | Same Clock Exercise wording (older §3.x numbering), as RES-002 found |
| `references/extracted/final_project_official_equations.txt` | yes | EQ8 state |
| `references/extracted/media/spec_official/image2.png` .. `image6.png` | yes (viewed) | image3 = Fig. 1 mock-up; image5 = Fig. 3 MDP; image6 = Fig. 4 Dyna-Q |
| `references/extracted/physiotherapist_interview.txt` | yes | Lines 23, 25, 40, 44-46, 50 relevant |
| `references/extracted/tsiakas_2015.txt` | yes | No clock geometry; only general MDP/reward context |
| `references/notebooklm_mdp_research.txt` | grep | Lines 20-21: equates target angle with ROM and zone with "radius" (proposal, unsupported) |
| `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md`, `docs/DECISIONS.md`, `docs/ADVISOR_QUESTIONS.md` | yes | Q-11, Q-12, P-1, P-3, P-4, D-027 are the existing hooks |
| `backend/core/{difficulty,actions,transitions}.py`, `backend/rl/{spaces,episode}.py`, `backend/safety/*`, `backend/simulation/{profiles,patient}.py` | yes | See §3 |

## 2. Requirements
| ID | Requirement | Source (file, section) | Status |
|----|-------------|------------------------|--------|
| R-1 | The user stands in front of a camera and moves the arm toward targets "positioned around them according to a clock-face model" | Spec §4.1 | [REQ] Approved (spec) |
| R-2 | "The target position on the clock determines the required movement angle, while the size of the target zone defines the level of accuracy required" | Spec §4.3.1 | [REQ] |
| R-3 | target_angle: "Each position on the clock corresponds to a different shoulder angle"; target_zone_size: "allowable target zone surrounding the goal position"; larger zone easier | Spec §4.4.1, EQ8 | [REQ]; mapping, plane and units undefined |
| R-4 | Motion analysis computes "the shoulder angle" and "updates the position of the user's hand relative to the current target" | Spec §4.3.2 | [REQ] (two distinct quantities: angle and hand position) |
| R-5 | FR2: shoulder angle "based on the positions of the shoulder, elbow, and wrist joints"; FR3: detect whether the user reached the target | Spec §4.6.1 | [REQ] |
| R-6 | Shoulder angle error < 10 degrees vs reference measurement | Spec §4.9 II | [REQ] (a success metric, not a difficulty value) |
| R-7 | Test 1: "The user reaches toward the number 3 on the clock" → angle calculated correctly | Spec §4.10 | [REQ] |
| R-8 | Fig. 3: "The user's arm acts as the clock hand and reaches to the target position" (clock drawn around the figure, arm pivoting at the shoulder, pointing at 2) | Spec Fig. 3 (image5.png) | [REQ] illustration |
| R-9 | Fig. 1 mock-up: "Target: 1-2 o'clock", "Shoulder angle 128°", joint angles shoulder 128 / elbow 164 / wrist 178, progress chart titled "Shoulder flexion", back view of a raised right arm | Spec Fig. 1 (image3.png) | [REQ] illustration only (RES-002 V-4) |
| R-10 | Clinician: external-focus cue, "a clock of points around him, the system tells him to reach for number 8" | Interview line 23 | Clinician input |
| R-11 | Clinician: resistance-band variant; strong hand at the chest = clock centre, weak hand = moving hand; measures "how far he took the hand and to which angle he moved the shoulder"; "enlarge the clock" to require more effort | Interview lines 44-46 | Clinician input (distance and angle measured separately) |
| R-12 | Range of motion is measured clinically ("how far can he raise the arm") | Interview line 25 | Clinician input |
| R-13 | Model A stays the experimental baseline; no silent replacement; geometry questions are documented, not approved | TASK.md restrictions; D-007 Preliminary, D-027 Proposed | Approved (task brief) |
| R-14 | RL independent of CV/frontend | CLAUDE.md §3-4; D-005 | Preliminary |

## 3. Current state of the code
- `backend/core/difficulty.py:9-10` states the target angle is "an abstract demanded angle... NOT a
  clock position and NOT an anatomical shoulder angle". `ExerciseSettings` (`:97-117`) has
  `target_angle_deg`, `target_zone_tolerance_deg`, `required_repetitions`. So **the zone is an
  angular tolerance (1-D)**, not an area.
- `backend/simulation/patient.py:166-170`: reached angle `e_k`, `err_k = |e_k - theta|`,
  `hit_k = [err_k <= tau]`. One scalar capacity angle `C_n` (`:112`). No radius, no direction,
  no 2-D hand position. `SetObservation.mean_target_error_deg` is in degrees.
- `backend/rl/spaces.py:84-90` (index formula) and `backend/rl/episode.py` use `DifficultyState`
  (3 named levels) and `Action` (7 members named after dimensions, `backend/core/actions.py:25-31`).
  **No clock, pixel, landmark or degree semantics in `backend.rl`.** But `backend.rl` is coupled to
  the *structure* of Model A (three dimensions). `backend/safety/constraints.py` is level-based and
  geometry-free.
- Therefore: geometry independence of the RL engine is **mostly achieved** (no geometry in rl);
  **structure independence is not** (a 4-dimensional state would change `core.difficulty`,
  `core.actions`, `rl.spaces`, `safety.constraints.LevelRangeConstraint` and the simulator).

## 4. Design and implementation steps
The Developer writes documentation only. Steps:

1. Create `docs/EXERCISE_GEOMETRY.md` (English) with the structure in §4.1.
2. Update `docs/MDP_DESIGN.md`: in §3 replace nothing; add a short "Geometry (DEV-004B)" note
   pointing to `EXERCISE_GEOMETRY.md`; add Q-17..Q-21 to §14 (§4.4 below); add cross-references
   from Q-11, Q-12 (status stays Open).
3. Update `docs/ADVISOR_QUESTIONS.md`: add A-10..A-12 and P-10..P-15 (§4.5).
4. Update `docs/RESEARCH_NOTES.md`: add findings F-16..F-19 (§4.6) and working assumption A-8;
   add a known limitation (2-D camera projection).
5. Update `docs/DECISIONS.md`: add exactly one entry **D-033 (Proposed)** with a rationale
   section (§4.7). Do not change any existing status.
6. Optional: one status line in `docs/ROADMAP.md`. No `learning/` changes (EDU-002 does that).
7. Run the full suite once to confirm nothing changed; record the count.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `docs/EXERCISE_GEOMETRY.md` | new | Developer |
| `docs/MDP_DESIGN.md` | add geometry note, Q-17..Q-21 | Developer |
| `docs/ADVISOR_QUESTIONS.md` | add A-10..A-12, P-10..P-15 | Developer |
| `docs/RESEARCH_NOTES.md` | add F-16..F-19, A-8, limitation | Developer |
| `docs/DECISIONS.md` | add D-033 (Proposed) + rationale | Developer |
| `docs/ROADMAP.md` | optional status line | Developer |
| `workflow/tasks/DEV-004B/IMPLEMENTATION.md` | report | Developer |
| `backend/**`, `tests/**` | **no change** | none |

### 4.1 Required content of `docs/EXERCISE_GEOMETRY.md`
Sections (headings may differ, content may not be omitted):

**§1 Status and sources.** Analysis only, nothing implemented, Model A unchanged and remains the
experimental baseline; labels; sources list as in §1 above.

**§2 Seven distinct quantities.** One table: name, symbol, unit, reference frame, what defines it,
source label. Must contain:

| Quantity | Symbol | Unit | Frame | Defined by | Label |
|----------|--------|------|-------|-----------|-------|
| Clock-face target direction | phi (or hour h; phi = 30·h deg clockwise from 12) | deg or hour | clock face (display / body frame) | task (which number) | [REQ] §4.1, §4.3.1; Fig. 3 |
| Anatomical shoulder angle | alpha | deg | body; plane must be stated (frontal = abduction, sagittal = flexion) | patient movement, measured | [REQ] §4.3.2, FR2; plane [APPROVAL] |
| Radial reach distance | rho | arm lengths (normalised) | shoulder-centred | hand position | [PROP]; interview line 45-46 as clinician input |
| Target zone | disc of radius r_z around target point P* | arm lengths | same as target | task difficulty | [REQ] §4.4.1 "surrounding the goal position"; area reading = owner's description [PROP] |
| Hand-to-target distance | d = ‖P_hand − P*‖ | arm lengths | same | measured | [PROP] (R-4 "hand relative to target") |
| Range of motion | ROM | deg | anatomical, clinician-measured | patient capability | Clinician input line 25; not a task parameter |
| Repetition completion | (event) | count | time | completion rule | [REQ] FR3/§4.10 test 4; rule [APPROVAL] |

State explicitly: the current code models the zone as an **angular tolerance** (cite
`difficulty.py:97-117`, `patient.py:169-170`); an area zone is a different (2-D) criterion.

**§3 What the sources say and do not say.** Spec: mapping clock→angle, plane, unit, zone unit,
clock centre, side/mirroring, completion rule are undefined [REQ gap]. Figures: Fig. 3 arm as
clock hand pivoting at the shoulder; Fig. 1 "1-2 o'clock" with 128° is *consistent with* a
frontal-plane elevation measured from arm-down with 30° per hour (1 o'clock = 150°, 2 o'clock =
120°, 128° lies between), but Fig. 1 also labels the chart "Shoulder flexion" (a sagittal-plane
term) while showing a back view with the arm raised to the side: the mock-up is internally
ambiguous and is an illustration, not a definition. Interview: band variant has the clock centred
at the chest (strong hand), not at the shoulder, and "enlarging the clock" is an effort
progression (band tension), not a ROM progression. NotebookLM lines 20-21 equate target angle
with ROM and zone with a radius: recommendation only, no source.

**§4 Coordinate frames (proposal [PROP]).** ASCII sketch plus definitions:
- Image frame: MediaPipe normalised landmark x, y are relative to image width and height (to be
  verified in the motion-analysis task; MediaPipe documentation is not in `references/`). Convert
  to pixels (X = x·W, Y = y·H) **before** computing angles or distances, otherwise the aspect
  ratio distorts both.
- Body (shoulder) frame for the exercising arm: origin = that shoulder landmark; +y = up (image
  −Y); +x = lateral (away from the body midline) for that arm; unit = arm length
  L = |shoulder→elbow| + |elbow→wrist| (pixels), measured per frame or calibrated at session start
  [PROP]. Hand point P_hand = wrist (or a hand landmark; [APPROVAL] which).
  p = (s_lat·(X_w − X_s), −(Y_w − Y_s)) / L, with s_lat = ±1 depending on arm side and view.
- Derived: rho = ‖p‖; elevation alpha = atan2(p_x, −p_y) in degrees: arm down → 0, lateral
  horizontal → 90, straight up → 180, negative → medial / cross-body.
- Clock hour is a **presentation label**: for the lateral half of the clock, h = (180 − alpha)/30
  [PROP]; which screen side carries 3 o'clock depends on arm side and on whether the display is
  mirrored (Q-17). Test 1 ("number 3") is therefore ambiguous until Q-17 is answered.
- 2-D limitation: a camera image is a projection. Out-of-plane arm motion shortens the projected
  arm (rho < 1) and changes the projected angle; MediaPipe depth is not used here [PROP].
- FR2 lists shoulder, elbow, wrist only; an angle *at the shoulder* also needs a trunk reference
  (hip or vertical axis). Trunk reference vs image vertical behave differently under trunk lean
  (a compensation) [APPROVAL] (Q-21).

**§5 Representations A, B, C, D.** For each: a Mermaid diagram (or ASCII coordinate sketch), a
numeric example and a consequence table with the rows: state, |S|, actions |A|, Q-table entries,
transition example, simulator changes, reward implications, MediaPipe integration, frontend
coordinates, spec conformance (EQ8). Use exactly these numbers (verify arithmetic):

- **A (current Model A).** s = (angle level, zone level, reps level), [SIM] (5, 3, 4):
  |S| = 60, |A| = 7, Q entries 420. Example: (2,1,1) = (90°, 10°, 5) → INCREASE_ANGLE →
  (3,1,1) = (120°, 10°, 5). Simulator: unchanged. Reward: hit fraction under an angular
  tolerance. MediaPipe: measure one angle and compare with theta. Frontend: needs a theta→clock
  mapping that does not exist. EQ8: literal match.
- **B (explicit direction + radial distance).** s = (direction, radius, zone, reps). Example
  levels [SIM, illustrative only]: 5 directions (1..5 o'clock on the lateral side), 3 radii
  (0.6, 0.8, 1.0 L), 3 zones, 4 rep counts → |S| = 5·3·3·4 = 180; |A| = 1 + 2·4 = 9;
  Q entries 1620 (3.9× Model A). Transition example: (2 o'clock, 0.8 L, z1, r1) →
  INCREASE_RADIUS → (2 o'clock, 1.0 L, z1, r1). Problem: "direction ±1 hour" has no difficulty
  order, so it does not fit the spec's increase/decrease-difficulty action semantics (§4.4.2,
  §4.4.4). Simulator: needs a 2-D reach model (elevation capacity, reach capacity, 2-D error) and
  new [SIM] parameters; D-032 would need revision. Reward: hit = d ≤ r_z. MediaPipe: alpha and rho
  from the body frame. Frontend: draws P* = shoulder + rho·L·(direction vector). EQ8: deviates
  (4 dimensions) → architectural change, needs approval.
- **C (direction as context, radius as difficulty).** Direction chosen by a schedule or
  prescription, not by the agent; difficulty = (radius, zone, reps) with 3, 3, 4 levels
  [SIM, illustrative]: |S_diff| = 36, |A| = 7. Two variants: (C1) direction excluded from the
  state → it acts as hidden variation (worse Markov property, MDP_DESIGN §7); (C2) direction as
  exogenous context in the state: 5 × 36 = 180 states, 7 actions, 1260 Q entries; context
  transitions are set by the schedule, not by actions. In a free-arm frontal exercise rho ≤ 1
  (the arm cannot reach further than its length) and a smaller rho means a bent elbow, which is
  not obviously easier; radius as difficulty fits the band variant (interview line 46), not the
  spec's free-arm description. EQ8: replaces target_angle by radius → deviation, needs approval.
- **D (other defensible interpretations).** At least:
  - **D1, "A with an explicit geometry adapter" [PROP, recommended for documentation]:** keep
    Model A unchanged; interpret target_angle as frontal-plane elevation alpha on the lateral half
    of the clock and render the target at h = (180 − theta)/30. The [SIM] levels 30, 60, 90, 120,
    150° map to hours 5, 4, 3, 2, 1 (an observation about the arithmetic, not an approved
    mapping). The area zone of radius r_z at rho = 1 is equivalent to an angular tolerance
    tau = 2·arcsin(r_z / 2) for a hand on the circle (chord), so the [SIM] tolerances 5, 10,
    15° correspond to r_z = 2·sin(tau/2) = 0.0872, 0.1743, 0.2611 L. |S| = 60, |A| = 7, no code
    change. Limitation, with a worked example: the equivalence holds only for rho = 1. A hand
    at 3° angular error but rho = 0.8 (bent elbow) is a hit under the angular rule (3 ≤ 5) and a
    miss under the area rule: d = sqrt(1 + 0.64 − 1.6·cos 3°) ≈ 0.205 L > 0.0872 L.
  - **D2, plane variants:** the same clock in the sagittal plane (flexion, side camera) or in the
    scapular plane; Fig. 1's "flexion" label vs the frontal view shows the ambiguity [APPROVAL].
  - **D3, trajectory task:** interview line 45 (writing digits) = a path of targets; difficulty
    could be path length or number of targets. Out of scope; listed for completeness.

**§6 Hazards (must be argued, not assumed).**
- "Larger clock angle is harder" is not self-evident: (a) clock hours wrap (12 is next to 1) and
  numbers on the medial half require crossing the body, so the hour number has no difficulty
  order; (b) with alpha as elevation, the gravitational moment of a straight arm about the
  shoulder is proportional to sin(alpha) (elementary statics, [PROP]), equal at 30° and 150°
  and largest at 90°, while the ROM demand increases with alpha. Which notion of "harder" applies
  is [APPROVAL] (P-1, P-15). `HARDER_DIRECTION` in code stays as the spec states it (§4.4.4), with
  its existing "needs clinical approval" comment.
- "Radial reach equals ROM" is false in general: the same hand position can be reached with
  different joint configurations (elbow flexion, trunk lean, shoulder hike: compensations), and
  2-D projection shortens rho when the arm leaves the image plane. ROM is an anatomical joint
  excursion measured clinically (interview line 25).
- Hand-to-target distance (accuracy) is not shoulder angle accuracy: a target can be hit with a
  compensating trunk.
- Mirroring and arm side change which screen side "3 o'clock" is on.
- Normalised MediaPipe coordinates must be converted to pixels before geometry.

**§7 Interface boundary (recommendation [PROP]) and current-code check.**
Mermaid flow: Frontend (clock, pixels) ↔ Geometry adapter (future package; settings → target
geometry in body frame; landmarks → per-repetition measurements) → Performance evaluation /
reward (DEV-005; observation → scalar) → RL engine (state index, permitted-action mask, scalar
reward, terminal/truncated flags only) → Difficulty adaptation (core: level → `ExerciseSettings`).
Rules: (1) `backend.rl` never sees degrees, pixels, clock hours or landmarks; (2) the DEV-006
agent API takes `n_states`, `n_actions`, an integer state, a mask/tuple of permitted action
indices and a float reward; `StateSpace`, `action_index` and `SafetyGate` are the adapter;
(3) the reward consumes unit-free observations (accuracy as a fraction) so it does not depend on
the zone geometry; (4) any geometry package depends on `core`, never the reverse (CLAUDE.md §4).
Current-code check: report the §3 findings above with file:line references (geometry-free rl,
but structure-coupled to Model A); state what would change under B, C, D1.

**§8 Recommendation.** Keep Model A as the experimental baseline, unchanged. Document D1 as the
working *interpretation* for future frontend/MediaPipe work [PROP], without approving its
mapping. Do not implement B or C without advisor and physiotherapist answers. Keep geometry out
of `backend.rl` (D-033). A generic N-dimensional state space is deferred.

**§9 Open questions.** List Q-17..Q-21 and the new A-/P- questions with cross-references.

### 4.4 New MDP_DESIGN open questions (status Open)
- Q-17: Clock reference frame: patient frame or screen frame; mirrored display; which side is
  3 o'clock for each arm (affects Spec §4.10 test 1).
- Q-18: Clock centre: shoulder of the moving arm (Fig. 3) or chest/midline (interview line 44)
  or a fixed screen point.
- Q-19: Target zone: an area around a target point (2-D, unit e.g. fraction of arm length) or an
  angular tolerance (1-D, degrees)? (Refines Q-12.)
- Q-20: Repetition completion rule: hand inside the zone (for how long?), return to a start pose?
- Q-21: Shoulder angle definition for FR2: which vectors (upper arm or shoulder→wrist versus
  trunk or vertical), which plane, which landmarks (FR2 names no trunk landmark).

### 4.5 New advisor and physiotherapist questions
Advisor: A-10 (may EQ8's target_angle be implemented as an elevation level with a documented
clock mapping, D1, keeping three dimensions?), A-11 (would a direction + radius state, B or C, be
an acceptable deviation from EQ8, given 3-4× more Q-table entries?), A-12 (what is the expected
measured angle in test 1, "reaches toward the number 3"?).
Physiotherapist: P-10 (clock centre and plane for the free-arm exercise; which arm(s)), P-11
(which clock positions are used per arm; are cross-body positions in scope?), P-12 (zone as an
area: what size relative to arm length?), P-13 (is reaching further, a larger radius, a
meaningful progression without a band?), P-14 (what counts as one completed repetition?),
P-15 (is a higher elevation, e.g. 150°, harder than 90°, given the arm's weight acts most at
90°: ROM demand versus load?).

### 4.6 New RESEARCH_NOTES findings
F-16 (seven quantities are distinct; spec defines none of the mappings), F-17 (Fig. 1 consistent
with 30°/hour elevation but internally ambiguous: "flexion" label vs frontal view), F-18
(interview: band variant centres the clock at the chest and uses radius as effort progression;
distance and angle measured separately), F-19 (current code: angular tolerance, geometry-free
rl, structure-coupled to Model A). Assumption A-8 [PROP]: until Q-17..Q-21 are answered, the
target angle of Model A is read as an abstract demanded angle (unchanged, D-027), and D1 is only
a documented interpretation. Limitation: 2-D projection (rho and alpha) under out-of-plane motion.

### 4.7 D-033 (Proposed)
"Exercise geometry stays outside the RL engine. Model A (3 dimensions, angular tolerance) remains
the experimental baseline; the agent sees only a state index, permitted actions and a scalar
reward. Clock direction, radius, zone area and MediaPipe normalisation belong to a future
geometry adapter that depends on `backend.core`. Representations B and C are not adopted without
advisor and physiotherapist approval; D1 is a documented interpretation only." Rationale with
context, alternatives (B, C, generic N-dimensional state space now), consequences.

### Expected mathematical behaviour
- phi(h) = 30·h degrees clockwise from 12. Lateral-half mapping (proposal): alpha = 180 − 30·h,
  h ∈ [0, 6]; theta ∈ {30, 60, 90, 120, 150} ↔ h ∈ {5, 4, 3, 2, 1}; 128° ↔ h ≈ 1.73.
- Body frame: alpha = atan2(p_x, −p_y): (0, −1) → 0°, (1, 0) → 90°, (0, 1) → 180°, (−1, 0) → −90°.
- Chord equivalence at rho = 1: hit ⇔ 2·sin(|Δphi|/2) ≤ r_z ⇔ |Δphi| ≤ 2·arcsin(r_z/2).
  tau = 5, 10, 15° ⇒ r_z = 0.0872, 0.1743, 0.2611 (4 d.p.).
- Off-circle counterexample: rho = 0.8, Δphi = 3° ⇒ d = sqrt(1.64 − 1.6·cos 3°) ≈ 0.2054.
- State-space sizes: A 60/7/420; B 180/9/1620; C1 36/7/252; C2 180/7/1260; D1 60/7/420.
- Gravity moment of a straight arm ∝ sin(alpha): sin 30° = sin 150° = 0.5, sin 90° = 1.

## 5. Risks and dependencies
- Risk: the document is read as approving a mapping. Mitigation: every mapping is [PROP] and
  every clinical meaning [APPROVAL]; D1 is "interpretation only".
- Risk: MediaPipe facts (normalised coordinates, landmark names) are not in `references/`. Label
  them "[PROP], to verify in the motion-analysis task"; cite no external source.
- Risk: invented anthropometric numbers. Use normalised units (arm lengths); if a metric example
  is given, label it illustrative (no clinical or measured value).
- Dependency: DEV-005 uses the conclusion that the reward consumes a unit-free accuracy fraction.
- Dependency: DEV-006 should follow the §7 agent API recommendation (not binding; Proposed).

## 6. Decisions required (human approval)
None blocks this task (documentation only). The new questions Q-17..Q-21, A-10..A-12,
P-10..P-15 and D-033 are recorded as open/Proposed for the advisor and physiotherapist.

## 7. Acceptance criteria
- AC-1: `docs/EXERCISE_GEOMETRY.md` exists, in English, with sections §1-§9 of PLAN §4.1; its §2
  table defines all seven quantities with symbol, unit, frame, definer and label, and states that
  the current code models the zone as an angular tolerance with file references.
- AC-2: Representations A, B, C (C1, C2) and D (D1, D2, D3) are each given with a Mermaid diagram
  or ASCII sketch and a consequence table covering state, |S|, |A|, Q entries, a transition
  example, simulator changes, reward implications, MediaPipe integration, frontend coordinates
  and EQ8 conformance.
- AC-3: All numbers match PLAN "Expected mathematical behaviour" (sizes 60/7/420, 180/9/1620,
  36/7/252, 180/7/1260; r_z 0.0872/0.1743/0.2611; d ≈ 0.205; hours 5..1; 128° ≈ 1.73 h).
- AC-4: The document argues (not assumes) that a larger clock angle is not necessarily harder and
  that radial reach is not ROM, with the reasons in PLAN §4.1 §6, and lists the mirroring,
  aspect-ratio, 2-D projection, FR2-landmark and Fig. 1 ambiguity hazards.
- AC-5: An interface-boundary recommendation and a current-code check with file:line references
  are present; the check states that `backend.rl` is geometry-free but structure-coupled to
  Model A, and names the files a representation B would change.
- AC-6: Model A is preserved: no file under `backend/`, `tests/`, `experiments/`, `scripts/` is
  changed; the docs say Model A remains the experimental baseline and no representation is adopted.
- AC-7: MDP_DESIGN has Q-17..Q-21 (Open) and a pointer to the new doc; ADVISOR_QUESTIONS has
  A-10..A-12 and P-10..P-15; RESEARCH_NOTES has F-16..F-19, A-8 and the 2-D limitation;
  DECISIONS has exactly one new entry D-033 with status Proposed and a rationale; no existing
  status changed.
- AC-8: Every substantive claim carries a label; no invented references, clinical values or
  thresholds; MediaPipe specifics are labelled as to be verified; interview content is "clinician
  input".
- AC-9: The full suite passes unchanged (`.venv/Scripts/python.exe -m pytest`), same test count
  as before the task.

## 8. Test strategy
- Developer tests: none new (documentation task). Run the full suite once; report the count.
- Independent reviewer tests: none required. The reviewer verifies AC-3 arithmetic independently
  (by hand or in a throwaway Python session, not committed), checks `git status`/`git diff` for
  code changes, and checks DECISIONS statuses with `git diff docs/DECISIONS.md`.
- Parallel test design allowed? Not applicable.

## 9. Deferred (out of scope)
- Implementing any geometry adapter, MediaPipe processing, frontend coordinates.
- Representations B or C in code; a generic N-dimensional `StateSpace`.
- Changing `HARDER_DIRECTION`, the [SIM] configuration or the simulator.
- `learning/` updates (EDU-002).

## 10. Developer handoff prompt
```
Task ID: DEV-004B (Clock Exercise geometry review). Documentation only.
Input files: workflow/tasks/DEV-004B/TASK.md and PLAN.md; references/extracted/final_project_official.txt
  (§4.1, §4.3.1-4.3.2, §4.4.1, §4.6.1, §4.9, §4.10); final_project_official_equations.txt (EQ8);
  references/extracted/media/spec_official/image3.png (Fig. 1), image5.png (Fig. 3);
  references/extracted/physiotherapist_interview.txt (lines 23, 25, 44-46);
  docs/MDP_DESIGN.md, RESEARCH_NOTES.md, DECISIONS.md, ADVISOR_QUESTIONS.md;
  backend/core/difficulty.py, backend/simulation/patient.py, backend/rl/spaces.py, backend/rl/episode.py.
Approved decisions: D-016..D-019 only. D-020..D-032 are Proposed (experimental baseline). Milestone 2
  authorisation: routine reversible decisions pre-approved; clinical/academic assumptions are not.
Expected outputs: new docs/EXERCISE_GEOMETRY.md; updates to docs/MDP_DESIGN.md (pointer, Q-17..Q-21),
  docs/ADVISOR_QUESTIONS.md (A-10..A-12, P-10..P-15), docs/RESEARCH_NOTES.md (F-16..F-19, A-8, 2-D
  limitation), docs/DECISIONS.md (one new Proposed entry D-033 + rationale); optional ROADMAP line;
  workflow/tasks/DEV-004B/IMPLEMENTATION.md (Cycle 1).
Scope restrictions: do NOT change backend/, tests/, experiments/, scripts/, learning/. Do not change
  any decision status. Do not invent references, clinical values, thresholds or anthropometric
  numbers; use arm-length-normalised units. MediaPipe details not in references/ are "[PROP], to
  verify". Model A stays the experimental baseline; no representation is adopted.
Acceptance criteria: AC-1..AC-9 in PLAN §7.
Instructions: follow PLAN §4.1 section by section; use the exact numbers in "Expected mathematical
  behaviour" and re-derive them yourself; use [REQ]/[EVID]/[PROP]/[SIM]/[APPROVAL] labels; Mermaid
  diagrams are fine (GitHub renders them) or ASCII sketches. Run .venv/Scripts/python.exe -m pytest
  and report the count. Report files changed, git status, open questions.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-004B (Clock Exercise geometry review). Documentation only.
Input files: workflow/tasks/DEV-004B/PLAN.md and IMPLEMENTATION.md; docs/EXERCISE_GEOMETRY.md;
  diffs of docs/MDP_DESIGN.md, RESEARCH_NOTES.md, ADVISOR_QUESTIONS.md, DECISIONS.md; the sources
  listed in PLAN §1 (spec text, Fig. 1/Fig. 3 images, interview).
Approved decisions: D-016..D-019. Everything else Proposed/Preliminary.
Expected outputs: workflow/tasks/DEV-004B/REVIEW.md (Cycle 1) with verdict APPROVED /
  CHANGES_REQUIRED / BLOCKED. No tests/review file is required.
Scope restrictions: do not edit docs or code. Max 2 correction cycles (TASK.md).
Acceptance criteria: AC-1..AC-9 in PLAN §7.
Instructions: (1) git status / git diff: confirm no change under backend/, tests/, experiments/,
  scripts/, learning/ by this task; (2) git diff docs/DECISIONS.md: only additions, one new D-033
  "Proposed"; (3) re-derive every number in AC-3 independently; (4) check each cited spec section,
  figure and interview line says what the doc claims (especially Fig. 1 "1-2 o'clock"/128°/
  "Shoulder flexion" and interview lines 44-46); (5) check that "larger angle = harder" and
  "reach = ROM" are argued against, not assumed, and that no mapping is presented as approved;
  (6) look for invented references, clinical numbers or MediaPipe facts presented as evidence;
  (7) run .venv/Scripts/python.exe -m pytest and compare the count with IMPLEMENTATION.md.
```
