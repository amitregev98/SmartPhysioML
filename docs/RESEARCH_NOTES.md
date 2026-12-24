# Research Notes

**Purpose:** record research findings, assumptions and limitations, keeping
verified facts separate from proposals. Labels ([REQ], [EVID], [PROP], [SIM],
[APPROVAL]) are defined in `MDP_DESIGN.md` §0. "Spec" uses the official
numbering (`FINAL PROJECT.docx`; official §4.x = older §3.x).

**Rule:** do not invent academic references. Cite only documents that exist in
`references/` or that the user provides.

## 1. Source status

| Source | DEV-001B | RES-002 (2026-12-04) |
|--------|----------|----------------------|
| `FINAL PROJECT.docx` (official, newer; `references/extracted/final_project_official.txt`) | Not known | Reviewed in full |
| `references/project_specification.docx` (older; named primary in CLAUDE.md) | Present, not reviewed | Reviewed in full; compared with the official version (§4) |
| Equations EQ1-EQ17 (`*_equations.txt`) | Not known | Reviewed as linearised text; original `.docx` objects not opened |
| Figures (architecture, MDP, Dyna-Q) from both versions | Not known | Viewed; visually identical apart from the new Fig. 1 |
| `references/tsiakas_2015.pdf` | Present, not reviewed | Reviewed (all 8 pages, per the RES-002 plan); source of [EVID] items |
| `references/notebooklm_mdp_research.txt` | Present, not reviewed | Reviewed; recommendations only, several claims checked (F-14) |
| `references/extracted/physiotherapist_interview.txt` (21.4.2026, Hebrew) | Not known | Reviewed; clinician opinion, domain input only |
| `final project presentaion.pptx` | Not known | **Not reviewed** (cannot be extracted) |

## 2. Findings

Status values: Requirement / Verified evidence / Recommendation (unapproved) /
Clinician input / Background. "Tsiakas" = `references/tsiakas_2015.pdf`, PDF pages.

| ID | Source | Finding | Status | Impact |
|----|--------|---------|--------|--------|
| F-1 | Spec §4.4.1, EQ8, Fig. 1 | State = (target_angle, target_zone_size, repetitions). Spec calls it the user's condition, but EQ8 holds only exercise parameters. No mapping from clock position to angle; zone unit undefined; repetitions "per session" vs adaptation per set. Interview line 46 describes another zone progression (clock radius). | Requirement; gaps are open | MDP_DESIGN §3-4; Q-11..Q-13; D-027 |
| F-2 | Spec §4.4.2, §4.4.4, Figs. 3-4 | One dimension, one level, increase/decrease/keep. Merged: 7 actions. Fig. 4 omits keep. Harder = larger angle, smaller zone, more reps. | Requirement (7 actions: proposal) | MDP_DESIGN §5; D-024, D-025 |
| F-3 | Spec §4.4.4, EQ10; Tsiakas §3 p.2, §5 pp.4-6 | T = P(s'\|s,a). Under Model A difficulty transition is deterministic; spec mixes policy and dynamics. Tsiakas used hand-defined probability tables. | Requirement + Verified evidence | MDP_DESIGN §6; D-022 |
| F-4 | Spec §4.8 II; Tsiakas §4.2 pp.3-4, Table 1 p.4, §2 p.2 | Model A is partially observable and non-stationary. Tsiakas puts pain, correctness, duration, quit in the state. Its POMDP-with-fatigue remark is a secondary citation, unverified. | Verified evidence + analysis | MDP_DESIGN §7; A-3 |
| F-5 | Spec §4.3, Fig. 4, §4.10 test 3; Tsiakas §4.1 p.3; NotebookLM §6 | Decision step unspecified. Per set is the coherent reading. Tsiakas acts per execution. NotebookLM's claim that Tsiakas supports set-level adaptation is not supported by what we read. | Requirement (ambiguous) | MDP_DESIGN §2; D-006; A-1 |
| F-6 | Spec Fig. 4, §4.10 tests 4-5, EQ9; Tsiakas §4.1 p.3 | Episode = session with Goal or Quit terminal states. Sets per session unspecified. Q-table per user implied. | Requirement + Verified evidence | MDP_DESIGN §8; D-023 |
| F-7 | Spec §4.4 | Model A = the spec's model. 60 states with the [SIM] configuration, 7 actions. | Requirement | MDP_DESIGN §4 |
| F-8 | DEV-001 brief; NotebookLM §7; Tsiakas §4.2; interview line 50 | Model B is in neither spec version. Tsiakas uses pain, not fatigue. Clinician: tired work is productive, key is hard vs painful. The "20% velocity drop" proxy has no source. | Recommendation (unapproved) | MDP_DESIGN §4; D-008 |
| F-9 | Spec §4.3.3, FR4, §4.10 test 5; Tsiakas §4.2; interview line 40 | Metrics: accuracy, movement quality, time, completion. Units and aggregation unspecified. Pain not in the spec list. | Requirement; clinician input | MDP_DESIGN §9 |
| F-10 | Spec §4.4.3, EQ9, Fig. 4; Tsiakas §4.4 p.4 | EQ9 unweighted sum, components qualitative, non-monotonic accuracy/quality rewards need an effort signal. Tsiakas reward is different (10, -100, e^level * N(time;3,2)); spec's reward is its own design. | Requirement + Verified evidence | MDP_DESIGN §10 (analysis only) |
| F-11 | Tsiakas §6 p.6, Fig. 2 p.3; interview lines 10, 30 | Spec gives no initial difficulty, Q init or epsilon schedule. Tsiakas: fixed start state, epsilon 0.9 decaying. Clinician: controlled progression, not too intense at the start. | Requirement gap; Verified evidence; clinician input | MDP_DESIGN §11; Q-8 |
| F-12 | Spec §4.4.2, §4.4.4; Tsiakas §4.3-4.4 p.4; interview lines 13, 14, 40, 48 | Spec has no independent safety layer. Tsiakas keeps safety inside the policy and the quit penalty. Clinician statements are not validated thresholds. | Requirement gap; Verified evidence; clinician input | MDP_DESIGN §12; D-010, D-026 |
| F-13 | Spec §3.3, §4.5, Fig. 4, EQ1, EQ15, EQ17; Tsiakas §3 p.3, §6 pp.6-7, Fig. 2 p.3 | alpha 0.1, gamma 0.9, N = 100 (figure only). Tsiakas: gamma 0.9, N = 100, deterministic model, visited pairs only. No learning rate found in Tsiakas. Deterministic last-outcome model can mislead planning on stochastic patients. | Requirement + Verified evidence | MDP_DESIGN §13; Q-15 |
| F-14 | NotebookLM §6-7 | ReADAPT summary (state, actions, reward) matches Tsiakas §4.2-4.4. Unsupported: set-level claim (F-5), "clinical literature confirms" (no source), 20% velocity threshold (F-8). Cites older spec numbering. | Recommendation (unapproved) | Do not rely on unsupported claims |
| F-15 | Both spec versions | Sutton & Barto (2018) and Kim et al. (2023) cited but not in the reference list; Pope (1997) and Sassi et al. (2025) listed but not cited. Official only: §4.4 refers to "Section 3.5" (now §4.5); §4.5 ends with a dangling "is illustrated in". | Background (editorial) | Report to advisor (A-9) |
| F-16 | Spec §4.1, §4.3.1-4.3.2, §4.4.1, FR2; `EXERCISE_GEOMETRY.md` §2 | Seven quantities are distinct: clock direction, anatomical shoulder angle, radial reach, target zone, hand-to-target distance, ROM, repetition completion. The spec defines none of the mappings (plane, unit, centre, side, completion rule). | Requirement gap (DEV-004B analysis) | Q-11, Q-17..Q-21 |
| F-17 | Spec Fig. 1 (image3.png) | "Target 1-2 o'clock" with "Shoulder angle 128" is consistent with 30 deg per hour of frontal-plane elevation (1 o'clock = 150, 2 o'clock = 120), but the chart is titled "Shoulder flexion" (sagittal term) over a frontal back view: internally ambiguous. Illustration, not a definition. | Requirement (illustration); analysis | Q-17, Q-21 |
| F-18 | Interview lines 25, 44-46 | The band variant centres the clock at the chest (strong hand); "enlarging the clock" makes the patient work harder, which we read as an effort progression rather than a range-of-motion progression [PROP, interpretation of line 46; confirm with the clinician, P-13]; distance and angle are measured separately; ROM is measured clinically. | Clinician input | Q-18, P-10, P-13 |
| F-19 | `backend/core/difficulty.py`, `backend/simulation/patient.py`, `backend/rl/*` | The zone is an angular tolerance; `backend.rl` is geometry-free but structure-coupled to Model A (three dimensions). | Code analysis | `EXERCISE_GEOMETRY.md` §7; D-033 |

## 3. Working assumptions

Not clinically validated:

- A-1 [PROP]: difficulty splits into discrete levels along three dimensions: angle,
  target zone size, repetitions (Spec §4.4.1).
- A-2 [PROP]: adapting once per set gives enough feedback per decision while
  keeping a set stable. Evidence is ambiguous (F-5); confirmation needed [APPROVAL].
- A-3 [REQ]/[PROP]: one dimension by one level per step keeps changes gradual and
  attributable (Spec §4.4.2, §4.4.4).
- A-4 [PROP]: a simulated patient suffices to develop and debug the algorithm; it
  does **not** show clinical effectiveness (Spec §4.10 calls for simulation).
- A-5 [PROP]: the state space is small enough for tabular methods; 60 states with
  the [SIM] configuration.
- A-6 [SIM]: simulation configuration of angles 30/60/90/120/150 deg, tolerances
  5/10/15 deg, repetitions 3/5/7/10, from the milestone brief. Not clinical
  (D-027).
- A-7 [PROP]/[APPROVAL]: a clock-face position is not an anatomical shoulder angle;
  no mapping is assumed.
- A-8 [PROP]: until Q-17..Q-21 are answered, the target angle of Model A is read as an
  abstract demanded angle (unchanged, D-027). Interpretation D1 (elevation on the lateral
  half of the clock, h = (180 - theta)/30) is only a documented interpretation, not an
  approved mapping (`EXERCISE_GEOMETRY.md` §5).

## 4. Specification versions

`FINAL PROJECT.docx` (official) vs `references/project_specification.docx` (older):

| # | Difference | Substantive? |
|---|------------|--------------|
| V-1 | Abstract first paragraph rewritten (home-rehabilitation framing) | No |
| V-2 | GitHub link added | No |
| V-3 | Background (MDP, RL, Dyna-Q, MediaPipe) moved from §2.4.3-2.4.6 to a new chapter 3; Engineering Process renumbered §3 to §4 | No (numbering) |
| V-4 | New Fig. 1 (MediaPipe mock-up: "Target 1-2 o'clock", "Shoulder angle 128", "Repetitions 6/10"); later figures renumbered | No (illustrative) |
| V-5 | Stale cross-reference "Section 3.5" and dangling sentence before Fig. 4 | No (editorial) |
| V-6 | Wording changes, reflowed lines | No |

**Conclusion:** no substantive differences were found in the model, requirements,
values, equations or figures (PNG bytes were not compared). Which file is
authoritative is a human decision (Q-14); CLAUDE.md still names the older file and
is unchanged. Proposed as D-020.

## 5. Inaccessible or unreviewed content

- `final project presentaion.pptx`: not reviewed.
- Original `.docx` equation objects: seen only as linearised text.
- Cited works not in `references/` (Sassi 2024/2025, Lucas 2022, Santello 2020,
  Lin 2025, Kaelbling 1996, Sutton & Barto 2018, Kim 2023, Pope 1997): not reviewed;
  nothing in the docs relies on them.
- Tsiakas: figure 5 plots read only visually; the demo video and works cited
  inside Tsiakas (including its POMDP reference) not reviewed.

## 6. Synthetic patient model (DEV-004) [SIM]

**Everything in this section is SIMULATION-ONLY.** No number comes from clinical data
or literature, and none may be presented as a clinical value. The method (hand-defined
probabilistic user models for developing the algorithm) is supported by Tsiakas §5;
no value is. Code: `backend/simulation/profiles.py`, `backend/simulation/patient.py`.
Demo: `.venv\Scripts\python.exe -m experiments.demo_simulation --seed 2026`.
Profile audit (ALG-003E, D-092 Proposed): every value classified, each named behaviour checked with the
exact kernel: `docs/PROFILE_AUDIT.md`.

### 6.1 Formulas

Notation: target angle theta, zone tolerance tau, required repetitions R (the
physical `ExerciseSettings`); `clip(x, 0, 1) = min(1, max(0, x))`.

Session start (n = sessions started before the call), one draw `delta_n ~ N(0, 1)`:

    C_n = (A0 + g * n) * exp(sigma_day * delta_n)     session capacity (> 0)
    F   = 0                                           fatigue reset

Set j: if j > 1 then `F <- (1 - rho) * F`; `F_start = F`.

Repetition k = 1..R. First draw, always all four, in this order:
`u_k ~ U[0, 1)`, then `z_e, z_q, z_t ~ N(0, 1)`. Then:

    A_k   = C_n * (1 - kappa * F)                effective capacity (> 0 since kappa < 1)
    d_k   = theta / A_k                          relative demand
    s_k   = max(0, d_k - 1) + F                  strain
    p_k   = min(1, lam * max(0, s_k - s_star))   quit probability before the repetition
    if u_k < p_k: stop (early termination; the session ends)
    aim_k = min(theta, A_k)
    e_k   = aim_k + sigma * (1 + nu * F) * z_e   reached angle
    err_k = |e_k - theta|;  hit_k = [err_k <= tau]
    q_k   = clip(exp(-s_k) + sigma_q * z_q, 0, 1)         movement-quality proxy
    t_k   = T0 * max(1, d_k) * (1 + F) * exp(sigma_T * z_t)   time of the repetition
    F     = min(1, F + phi * d_k)

Outputs with m performed repetitions: `completed = (m == R)`,
`target_accuracy = sum(hit_k)/m`, `mean_target_error_deg = sum(err_k)/m`,
`movement_quality = sum(q_k)/m` (all `None` if m = 0), `completion_time_s = sum(t_k)`.
Latent: `(n, j, C_n, F_start, F_end)`.

### 6.2 Profile values (all [SIM])

Shared defaults: rho = 0.5, kappa = 0.2, nu = 1.0, g = 0, sigma_day = 0.03,
sigma_T = 0.1, sigma_q = 0.05, s_star = 0.5, lam = 0.2. No value was changed from the
plan after the tests ran.

| Profile | A0 (deg) | sigma (deg) | phi | T0 (s) | Differences from defaults |
|---------|----------|-------------|-----|--------|---------------------------|
| limited | 70 | 8 | 0.03 | 4.0 | s_star = 0.3 |
| intermediate | 110 | 5 | 0.02 | 3.0 | none |
| advanced | 160 | 3 | 0.01 | 2.5 | none |
| fatigue_sensitive | 110 | 5 | 0.08 | 3.0 | rho = 0.3, kappa = 0.3 |
| gradually_improving | 70 | 8 | 0.03 | 4.0 | g = 5.0 deg per session |
| variable | 110 | 7 | 0.02 | 3.0 | sigma_day = 0.15, sigma_T = 0.2, sigma_q = 0.1 |

### 6.3 Mathematical properties (tested in `tests/test_simulated_patient.py`)

Two fresh patients with the same profile and seed see the same random numbers
(common random numbers), because all four numbers are drawn before the quit check.
For a first set:

- P-1: a larger tolerance changes only `target_accuracy`, and never lowers it.
- P-2: a larger angle never completes more repetitions; if both sets complete, it ends
  with at least as much fatigue.
- P-3: more repetitions cost at least as much time and fatigue; if the shorter set
  quits, the longer set quits at the same repetition.
- P-4: if strain never exceeds s_star, the patient never quits (tested at the easy
  setting 30 / 15 / 3 for every profile).
- Invariants: `0 <= m <= R`; `completed <=> m == R`; accuracy and quality in [0, 1] or
  `None` exactly when m = 0; errors and time >= 0; `0 <= F_start <= F_end <= 1`;
  `C_n > 0`.

### 6.4 Avoiding circular validation

1. Observations are generated only from latent patient parameters and the physical
   exercise settings (capacity versus demand, fatigue, noise). No formula references a
   reward, a policy, an "optimal" difficulty, a target success rate or the agent.
2. The simulator has no notion of a "correct" difficulty. It does not encode the
   specification's reward sign rules, and nothing in it is designed so that a particular
   difficulty yields a particular reward.
3. Improvement is exogenous (per session started), independent of the difficulty chosen.
4. Profile parameters are fixed before any reward function or agent exists (DEV-005+).
   Later changes need a recorded rationale that does not refer to agent performance.
5. `backend.simulation` cannot import `backend.rl` or `backend.safety`
   (`tests/test_package_boundaries.py`), and its code never names reward, policy or agent.
6. Limitation: because the reward will later be computed from these observations, the
   evaluation stays model-based; conclusions hold for this simulator only (Spec §4.8 II).

### 6.5 Simulation limitations

- A single scalar capacity per patient; the capacity angle is abstract, not anatomical (Q-11).
- No pain, no compensatory movements, no learning within a set, repetitions independent
  given fatigue (SIM-15). Improvement is linear and exogenous (SIM-13).
- The movement-quality proxy measures control (strain), not effort (F-10).
- Profile names sound clinical but the profiles are not patient models. Metric
  definitions remain [APPROVAL] (F-9, Q-3, P-6, P-7, P-9).

### 6.6 Numerical guard and pairing notes (DEV-005, from the DEV-004 review) [SIM]

- R-1 (guard): extreme but individually valid profile values (for example
  `time_noise_sd = 1000`, `session_variability_sd = 1000`, or a capacity of 1e308 with an
  improvement of 1e308 per session) used to raise a bare `OverflowError` or
  `ZeroDivisionError`, or to give infinite times. `backend/simulation/patient.py` now raises
  `SimulationNumericalError`, naming the quantity (session capacity, effective capacity,
  relative demand, reached angle, repetition time, sums). It never clamps, because that would
  change the model silently. The checks only read values: SHA-256 of `repr()` of all 2160
  sets (6 profiles, seeds 0..19, 3 settings, 2 sessions, 3 sets) is identical before and
  after the change, `695d88a6e06f6576c9089e2ca4abd18fe13fe5658a43e6304c3e47de767bb805`
  (pinned in `tests/test_simulator_numerics.py`). After this error the patient must be
  discarded (the random generator has already advanced). `profiles.py` is unchanged;
  `reach_capacity_deg = 1e-300` is numerically valid but outside the meaningful domain.
  A capacity so small that theta / A_k overflows (about A0 < 1e-306 for theta = 150) now
  raises `SimulationNumericalError`; before the guard it produced an immediate-quit
  observation (DEV-005 review R-2).
- R-2 (pairing): common random numbers pair two patients exactly only for the first set (a
  later set depends on the fatigue and on the quit point of the earlier ones). The reward
  diagnostic therefore uses first sets only. DEV-006 and DEV-008 should use fresh patients or
  one generator per session (no code change here).

## 7. Known limitations

- No clinical thresholds or difficulty values are validated. All are TBD or [SIM].
- Simulation results describe algorithm behaviour, not patient outcomes.
  Sim-to-real gaps (fatigue, pain, day-to-day variation) are acknowledged in Spec
  §4.8 II [REQ].
- Markov limitation: Model A omits hidden history; the process is partially
  observable and non-stationary (F-4).
- Dyna-Q's model is a deterministic last-outcome model in Tsiakas, whereas patient
  outcomes are stochastic; planning may amplify model error with few real sets (F-13;
  analysed and implemented in §10).
- Tabular RL needs a small discrete state space; Model B may enlarge it and slow
  learning.
- Per-patient learning has few samples per session; this motivates Dyna-Q but
  must be checked by experiment.
- Clinical input is a single interview (21.4.2026), an opinion and not validation.
- MediaPipe Pose accuracy and its effect on measured angles have not been evaluated.
- 2-D camera projection (DEV-004B): out-of-plane arm movement shortens the projected arm
  (radial reach rho) and changes the projected elevation alpha; a trunk reference for the
  shoulder angle is undefined (FR2 lists shoulder, elbow, wrist only).
- The reward of DEV-005 is a proposal with placeholder values; see section 8.
- The DEV-008 experiments (section 11, `EXPERIMENTS.md`) are descriptive, synthetic and based on 10
  replicates; their verdicts are not clinical findings and not corrected for multiple comparisons.

## 8. Experimental reward function (DEV-005) [SIM]

**Everything here is SIMULATION-ONLY and unapproved.** Code: `backend/reward/` (D-034,
Proposed). Formulas, termination table and sign-rule conformance are in `MDP_DESIGN.md` §10.
Script: `.venv\Scripts\python.exe -m experiments.reward_curves --seed 2026 [--svg-dir results/reward_curves]`.

### 8.1 [SIM] values (fixed before anything was run)

Weights 1 each (EQ9 is unweighted), session bonus 1, quit penalty 5, time score full up to
4 s and zero from 12 s per repetition (chosen from the simulator's time scale, T0 of 2.5 to
4 s, so the score is not saturated; a circularity caveat: the thresholds depend on the
simulator). Challenge term OFF; example band [0.6, 0.9], ramp 0.3, weight 1.
No value was changed after the script ran.

### 8.2 Worked examples (R, m, A, Q, T; verified by tests to 1e-12)

| # | Observation | Outcome | Total |
|---|-------------|---------|-------|
| E1 | 5, 5, 0.8, 0.7, 25 s | CONTINUE | 3.375 |
| E2 | same | SESSION_COMPLETED | 4.375 |
| E3 | 5, 2, 0.5, 0.6, 14 s, early termination | PATIENT_QUIT | -2.875 |
| E4 | 5, 0, none, none, 0 s, early termination | PATIENT_QUIT | -5.0 (all three measurements missing) |
| E5 | as E3 | SAFETY_STOP | 2.125 |
| E6 | 3, 3, 1.0, 0.95, 9 s | CONTINUE | 3.95 |
| E7 | E6 with the challenge term | CONTINUE | 4.6167 |
| E8 | E1 with the challenge term | CONTINUE | 4.375 |

### 8.3 Data categories

| Category | Examples | In simulation | From a camera | Used by the reward |
|----------|----------|---------------|---------------|--------------------|
| Measured performance | hit fraction, repetitions, time, completion | as simulated observations | yes (FR3, FR4) | yes |
| Simulated observations | `SetObservation` fields; formulas [SIM] | yes | stand-in for measurements | yes, same interface |
| Inferred effort or challenge | success band g(A); quality proxy as "control" | derived | derived | only the optional term (OFF) |
| True pain or fatigue | latent fatigue; pain | latent fatigue only | not reliably (pain needs self-report, Tsiakas §4.2; interview line 40) | never |

The simulator's quality proxy exp(-strain) correlates with latent fatigue by design; the
reward uses it as an observation, never as a fatigue measurement.

### 8.4 Easy-bias (prediction, then measurement)

Prediction before running: in the simulator a larger zone never lowers accuracy (P-1) and a
smaller angle never completes fewer repetitions (P-2), so the default reward is expected to
be highest at the easiest settings. This is the Spec §4.8 III risk ("may favor exercises
that are either too easy or too difficult") made concrete.

Measurement (descriptive, seed 2026, 200 first sets per cell, mean total, default / with the
challenge term; easy (0,2,0) = 30 deg, 15 deg, 3 reps; medium (2,1,1) = 90, 10, 5; hard
(4,0,3) = 150, 5, 10):

| Profile | easy | medium | hard |
|---------|------|--------|------|
| limited | 3.894 / 4.608 | 2.067 / 2.092 | -3.979 / -3.979 |
| intermediate | 3.971 / 4.645 | 3.885 / 4.657 | 1.817 / 1.817 |
| advanced | 3.979 / 4.646 | 3.972 / 4.642 | 3.844 / 4.732 |
| fatigue_sensitive | 3.968 / 4.635 | 3.803 / 4.578 | -1.946 / -1.946 |
| gradually_improving | 3.877 / 4.604 | 2.579 / 2.631 | -3.713 / -3.713 |
| variable | 3.919 / 4.608 | 3.738 / 4.544 | 1.244 / 1.257 |

The default reward is highest at the easy setting for all six profiles. For `advanced` the
margin is only 0.007 (3.979 against 3.972 at medium), within sampling noise, so "easy wins" is
a tendency there, not a measured ranking (DEV-005 review R-3). With the challenge
term ON the winner is easy for four profiles, medium for intermediate and hard for advanced
(by 0.012 and 0.086 over the next best, within sampling noise for intermediate), so the term helps only for strong profiles and
does not change the picture for weak ones. The values were not tuned in response. These
numbers describe the reward on this simulator; they are not a result about any agent or patient.

### 8.5 Risks and limitations

- Challenge shaping: the band is an unapproved target success rate; with the term ON the
  reward penalises accuracy above the band; the agent could shrink the zone to reach the
  band instead of increasing therapeutic load; tuning band and weight on the simulator is
  circular; multiplicative gating was rejected. A level-based reward in the style of
  Tsiakas §4.4 (growing with the exercise level [EVID]) needs the state in the reward and a
  monotonic difficulty assumption (P-1, P-15): deferred.
- "Too easy gives r near 0" (Spec Fig. 4) is not implemented: it needs an effort signal,
  a success band or a level, none of which is approved (A-13, P-16).
- Time thresholds confound patient speed (profile T0) with difficulty.
- A constant per-step offset is rejected: a negative offset makes a patient quit (terminal,
  value 0) an escape route, the argument of D-030.
- The reward is computed from simulated observations: evaluation stays model-based (§6.4).
- Not every early termination means excessive difficulty (Tsiakas §5.5 lists several causes
  [EVID]); the quit penalty is a fixed value that attributes no cause, and a safety stop
  carries none.

## 9. Tabular Q-Learning (DEV-006) [SIM]

**Everything here is SIMULATION-ONLY and experimental.** Code: `backend/rl/q_learning.py`,
`backend/training/runner.py` (D-035..D-038, Proposed). Demo:
`.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026`.

### 9.1 Values and their status

| Value | Setting | Label |
|-------|---------|-------|
| alpha | 0.1 | [REQ] Spec EQ15; no source in Tsiakas (Q-15); used experimentally |
| gamma | 0.9 | [REQ] Spec EQ17; Tsiakas also uses 0.9 [EVID] |
| epsilon | eps0 = 0.9, factor 0.9999 per successful session, minimum 0 | [EVID, interpreted] Tsiakas §6 "decrease by 0.01%"; the subtractive reading (eps - 0.0001) is the alternative |
| Q0 | 0 | [SIM] (Q-8 open) |
| sets per session N, start state (2,1,1), 300 episodes | 5, (2,1,1), 300 | [SIM] fixed before any run, not tuned |

### 9.2 Hand example (verified exactly by `tests/test_q_learning.py`)

Toy MDP: 3 states, 3 actions, alpha = 0.1, gamma = 0.9, Q0 = 0. Masks M(0) = [T,T,F],
M(1) = [T,T,T], M(2) = [T,F,T]. Seven updates in order:

| # | (s, a, r, s') | flag | max term used | target y | new Q(s, a) |
|---|---------------|------|---------------|----------|-------------|
| H1 | (0, 1, 2.0, 1) | normal | 0 | 2.0 | Q(0,1) = 0.2 |
| H2 | (1, 0, 1.0, 0) | normal | max over {0,1} of (0, 0.2) = 0.2 | 1.18 | Q(1,0) = 0.118 |
| H3 | (2, 0, -1.0, 2) | normal | max over {0,2} = 0 | -1.0 | Q(2,0) = -0.1 |
| H4 | (2, 2, -2.0, 2) | normal | max over {0,2} of (-0.1, 0) = 0 | -2.0 | Q(2,2) = -0.2 |
| H5 | (1, 2, 0.5, 2) | normal | max over {0,2} of (-0.1, -0.2) = -0.1 | 0.41 | Q(1,2) = 0.041 |
| H6 | (0, 0, 3.0, 1) | terminal | not used | 3.0 | Q(0,0) = 0.3 |
| H7 | (0, 1, 1.0, 1) | truncated | max(0.118, 0, 0.041) = 0.118 | 1.1062 | Q(0,1) = 0.29062 |

Final table: `[[0.3, 0.29062, 0], [0.118, 0, 0.041], [-0.1, 0, -0.2]]`. Contrasts that each prove
one rule: H5 with an unmasked max would give Q(1,2) = 0.05; H6 bootstrapped would give 0.31062;
H7 treated as terminal would give 0.28.

### 9.3 Runner trace (verified exactly)

With the DEV-005 observation E1 (reward 3.375 for CONTINUE, 4.375 for SESSION_COMPLETED),
N = 3, a greedy agent with Q0 = 0: the first update gives Q = 0.3375; the second gives 0.4375
(different pair) or 0.3375 + 0.1 (4.375 - 0.3375) = 0.74125 (same pair).

### 9.4 What the demo shows, and what it does not

Descriptive output of the exact command above (seed 2026, intermediate patient, default
reward, no extra safety constraint): every one of the 300 sessions was completed (the
intermediate profile never quits at these settings), 1200 real updates covered 179 of the
420 state-action pairs, and the greedy policy of the most visited states keeps the start
state (KEEP) or points back toward it (for example INCREASE_REPS from (2,1,0), DECREASE_REPS
from (2,1,2)). The greedy path from the start state stays at the start state. This is a
visit-count bias, not a learned preference: with Q0 = 0, mostly positive rewards and a table far
from converged, the most-updated entries (KEEP at the start state) have climbed furthest from
Q0 and therefore have the highest Q, which is why the greedy policy stays at the start state
(DEV-006 review R-2). With 1200
updates and epsilon near 0.9 the table is far from converged, so this is not evidence for or
against the easy-bias of §8.4. **The default reward favours easy settings on this simulator, so
a learned policy that moves toward easy settings reflects the reward and the simulator, not a
clinical finding**; this run does not show such a drift. One seed and one patient: a smoke
demonstration, not an evaluation (DEV-008).

### 9.5 Limitations

- Epsilon stays near 0.9 for the whole demo (0.9999^300 is about 0.97), so the behaviour during
  training is mostly exploratory. Q-Learning is off-policy, so the greedy policy is still
  learned from that data, but 1200 updates are a small sample.
- Non-Markov termination: the same (s, a) is a CONTINUE step at set t < N and a terminal step
  with a bonus at set N, and the set index is not in Model A (MDP_DESIGN §6 R-1). Q-Learning
  averages over this mix.
- Learning from the executed action (Q-6) and truncation on a safety stop (Q-16) are planned
  stances, not approved answers. `MaskMode.VALID` leaves "phantom" entries for actions that
  the gate always replaces by KEEP (never updated, they keep Q0).
- One patient stream per run: two agents with the same seed see the same patient draws only
  until their actions differ (DEV-004 review R-2); DEV-008 must not claim pathwise pairing.
- `safety_stop_rule` is a test hook; no stopping rule exists or is approved.
- Fix of DEV-005 review R-1: a Python int beyond float range now raises
  `InvalidObservationError` (observations) or `ValueError` (configuration) instead of a bare
  `OverflowError`.
- Fix of DEV-006 review R-3: `TrainingLog.real_steps` and `planning_updates` are PER-RUN counts
  (the change of the agent's counters during one `run_training` call), so a reused agent does
  not leak earlier runs into a log (DEV-008).

## 10. Dyna-Q model (DEV-007) [PROP] / [SIM]

**SIMULATION-ONLY and experimental.** Code: `backend/rl/dyna_q.py` (D-039, Proposed). Demo:
`.venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 100 --model last --profile intermediate --episodes 300 --seed 2026`.
The number of planning steps n = 100 is the specification Fig. 4 / Tsiakas (2015, section 6)
setting, used as an experimental value, not as an optimum.

### 10.1 Algorithm in one paragraph

After every real step: (1) the inherited Q-Learning update; (2) `Model(s, a) <- (r, s', mask of
s', terminal, truncated)`; (3) n times: draw a pair uniformly from the observed pairs with the
SEPARATE planning generator, read its stored outcome, apply the same `update`. Planning therefore
uses the same TD rules as real learning (terminal gives y = r, truncated bootstraps, masked
max), never touches an unobserved entry, and with n = 0 equals Q-Learning bit for bit.

### 10.2 Model choice

| | Last observation (baseline) | All outcomes (option) |
|---|---|---|
| Stores per (s, a) | the latest outcome | every outcome, in order |
| Planning draws | the pair | the pair, then one stored outcome uniformly (empirical distribution) |
| Source | Tsiakas Fig. 2 "assuming deterministic environment" (via MDP_DESIGN §13); Sutton and Barto tabular Dyna-Q | standard sample-model extension; no source in `references/` [PROP] |
| Stationary stochastic patient | biased toward the last sample, high variance | consistent: fixed point uses the empirical mean target |
| Non-stationary patient | follows recent outcomes of revisited pairs; rarely visited pairs replay stale ones | weighs old and new equally: slow to follow improvement |
| Memory | O(#pairs) | O(#real steps) |

### 10.3 Bias of repeated planning on one pair, (1 - alpha)^k

Planning k times on a pair with a fixed stored target y gives `Q - y <- (1 - alpha)^k (Q - y)`.
With n planning steps spread over P observed pairs, k is about n / P per real step. For
alpha = 0.1, n = 100: P = 1 gives 0.9^100 = 2.66e-5 (Q equals the last sample's target; the
alpha-averaging of noisy rewards is lost); P = 50 gives k about 2 and 0.9^2 = 0.81. So early in
learning the effective step size of Dyna-Q approaches 1 and Q follows the most recent noisy
reward [PROP, analysis]. This (1 - alpha)^k effect explains the loss of averaging (higher
variance of Q), NOT the level of the values seen in the demo below.

Observed in the demo run (seed 2026, intermediate profile, 300 episodes, n = 100; reproduced by
the Developer in DEV-007 Cycle 2): the Q values of the start state are all between 36.8 and 39.2
(last-observation model) versus 6.4 to 18.6 for Q-Learning. The level comes from the fixed point
of the learned model. The mean step reward in that run is r_bar = 3.90, so
r_bar / (1 - gamma) = 3.90 / 0.1 = about 39.0, the value of a session that never ends. Model A has
no set index, so the masked max in the target keeps following outcomes that are stored as
CONTINUE, as if the session never ended, and planning performs value iteration on a model without
a horizon. A real session from the start has at most N - 1 = 4 decisions and returns only about
13.3 discounted (mean over the 300 sessions: 13.31 for Dyna-Q, 13.24 for Q-Learning). This is a
descriptive observation of one run, not an evaluation.

### 10.4 Model content and the terminal flag

Under Model A the next state `s' = f(s, a_executed)` is deterministic (MDP_DESIGN §6), so the
stored `s'` is exact; model error is only in the reward and the terminal flag. Non-Markov
termination (MDP_DESIGN §6 R-1): the same (s, a) is CONTINUE at set t < N and a terminal
SESSION_COMPLETED step (with the bonus) at set N. The last-observation model replays whichever
came last, so planning can treat a pair as terminal with the bonus for many updates; the
all-outcomes model mixes the contexts in proportion to how the behaviour policy visited them.
Neither fixes the missing set index (a remedy needs approval). Quits make the flag and the
reward stochastic in the same way.

The opposite direction (CONTINUE replay): a pair whose last stored outcome is CONTINUE is replayed
as continuing even if it is often the last decision of a session, so planning can overestimate
values toward r_bar / (1 - gamma). ALL_OUTCOMES reduces but does not remove this: in the same run
(seed 2026, n = 100) its start-state row is 23.8 to 30.6 (last-observation: 36.8 to 39.2;
Q-Learning: 6.4 to 18.6; real discounted return about 13.3 in all three).

Note for DEV-008: the Q levels of Dyna-Q and Q-Learning are therefore not comparable as value
estimates of the real 4-decision session. Compare the policies by their real-environment
evaluation, not by Q values.

### 10.5 Other notes and limitations

- Sampling: uniform over observed PAIRS (Tsiakas section 3 wording "randomly selects previously
  visited state-action pairs"). Sutton and Barto sample a visited state, then an action taken in
  it; the difference is documented, not implemented.
- Pairing (DEV-004 review R-2): two agents with the same seed see the same patient draws only
  until their actions differ; with n > 0 the actions differ early, so runs are not pathwise
  paired. DEV-008 must not claim pairing.
- Easy-bias of the default reward (§8.4) applies equally.
- Model bias and the non-Markov terminal flag can make Dyna-Q with n = 100 learn worse or noisier
  than Q-Learning on this simulator. That is a legitimate result for DEV-008, not a defect;
  neither the simulator nor the reward was tuned for it.
- Deferred: prioritized sweeping, Dyna-Q+, model forgetting, two-stage sampling.

### 10.6 ALG-003 extension: m observed pairs, and measured results

ALG-003 extends §10.3 from k planning updates on one pair to m observed pairs. In one real step the
number of planning draws of a given pair is K ~ Binomial(n, 1/m) (the model update comes before
planning, so m is fixed during planning). For a fixed target, `Q_after - y = (1 - alpha)^(1 + K) (Q_before - y)`,
and the expected kept weight is `(1 - alpha)(1 - alpha/m)^n`, so the effective step size is
alpha_eff(n, m) = 1 - (1 - alpha)(1 - alpha/m)^n. For the app's first step (empty model, m = 1,
n = 100) the prior keeps 0.9^101, about 2.4e-5, on that pair. Python and JS tests check the identity
with K replayed from the planning random stream (`tests/test_dyna_q_validation.py`,
`docs/tests/dyna_validation.test.mjs`). The measured effect of planning budgets, of the model type
(last observation vs an empirical outcome distribution, D-083) and of the overwrite of the prior
online (D-084) is reported in ALGORITHM_AUDIT.md Part 3 (draft in
`workflow/tasks/ALG-003/IMPLEMENTATION.md`). All results there are [SIM].

## 11. Simulation experiments (DEV-008) [SIM] / [PROP]

Everything below is SYNTHETIC and NON-CLINICAL. The protocol, the hypotheses and the verdict rules were
fixed before the run (`workflow/tasks/DEV-008/PLAN.md`, reproduced in `EXPERIMENTS.md` §6); the full tables,
the schema and the commands are in `EXPERIMENTS.md`. Seed 2026, 6 profiles, 10 replicates, 300 training
episodes, frozen-policy evaluation, default and challenge reward side by side, 252.9 s on one process.

Findings (descriptive, no multiple-comparison correction):

- **Easy-bias confirmed on the evaluation level (RESEARCH_NOTES §8.4).** `fixed_easiest` (D = 0) has the
  highest discounted return under both rewards, above every learner, pooled over profiles (not in every
  profile: under the challenge reward in `advanced`, `fixed_hardest` and `dyna_q_n100` exceed it). H2 (easy
  drift under the default reward) is supported for Dyna-Q with n = 20 and n = 100 (easier than the start
  state in 4 and 5 of 6 profiles, none harder); because only the planning variants (also the least
  reproducible policies) show it, the drift cannot be attributed to the reward alone and planning-model
  artefacts are a confound. It is inconclusive for Q-Learning and n = 5. For Q-Learning the "no drift" cells are mostly
  the visit-count artefact named in advance (§9.4): its greedy path stays at the start state in 9 or 10 of 10
  replicates in 5 of 6 profiles.
- **H1 (planning is more sample efficient than Q-Learning) is not robustly supported.** Under the default
  reward n = 100 meets the pre-registered "supported" rule (4 of 6 profiles positive, none negative); n = 5 and
  n = 20 are inconclusive (`limited` is negative); under the challenge reward all three are inconclusive. Where
  the default-reward AUC rises, D falls and completion is at the ceiling (except `fatigue_sensitive`, where
  the AUC rises by 2.288 with completion 0.792), which the easy-bias predicts. The
  clearest reward-independent gain is `fatigue_sensitive` (completion 0.40 to 0.79 with n = 100); the clearest
  loss is `limited` with n = 5 and 20. This agrees with the prediction of §10.3-10.4 that replaying a
  horizon-free model can hurt.
- **Planning makes the learned policy less reproducible:** the share of replicates with the modal final greedy
  path is 0.1 to 0.3 for n = 20 and 100 (Q-Learning 0.6 to 1.0) and the second-half policy-change fraction is
  0.152 for n = 100 versus 0.054.
- **H3: no method is overall better or worse than the rule baseline** (8 of 8 overall verdicts "mixed or
  inconclusive"; RL is better where quits occur, worse on D where the patient has capacity). The rule targets
  the same [SIM] accuracy band as the challenge term.
- Q values were not compared across methods (§10.4); methods were compared by real-environment evaluation.
- Limitations: Model A greedy policies are open-loop within a session; pairing is exact only for the first set
  of an evaluation session (R-2); `gradually_improving` capacity grows without bound at the evaluated session
  index; epsilon stays near 0.88 during training; no simulator, reward or [SIM] value was tuned.

## 12. Q-Learning correctness and validation (ALG-002) [SIM] / [PROP]

Full report: `workflow/tasks/ALG-002/IMPLEMENTATION.md` (Cycle 1, with the draft of `ALGORITHM_AUDIT.md`
Part 2). Decisions D-077..D-081 are Proposed.

- **Bellman update:** bit-equal to an independent pure-Python oracle (4 settings × 10 000 transitions) and
  to hand calculations (HC-1..HC-6); the JS port (`docs/js/rl.js`, planning 0) is bit-equal too. No
  implementation bug was found in the Q-Learning update, masks, ε-greedy selection, tie-breaking,
  persistence or the training/evaluation separation.
- **Reference MDPs with known Q\*** (`experiments/q_learning_validation.py`, 220 runs, seed 2026): all
  pre-registered rules RA-1..RA-5 pass. Deterministic E1: final error < 1e-11 under uniform generative
  sampling, Q0 is forgotten; under ε = 0.1 behaviours and FAST-0 it reaches the optimal policy but not Q\*
  within the budget (max error 0.09-2.18). Stochastic E3 (large gap): optimal policy in 10/10 seeds, error ≤ B.
  E3 is a weak test of stochastic transitions: the redesign makes V\* ≡ 20, so at Q\* only the ±0.5 reward
  noise remains. H and L were a free choice within the redesign rule.
  Stochastic E2 (gaps 0.025-0.15, noise): constant α = 0.1 leaves a residual max error of 1.2-2.0 (median over seeds, per condition) and
  median agreement 0.78-0.89; a Robbins–Monro step (oracle only) reaches median agreement 1.0.
- **Convergence assumptions:** constant α is not Robbins–Monro; ε_k = 0.9·0.9999^k has a finite sum (9000)
  and is not GLIE; the simulator is not a stationary MDP in the agent's state. No theoretical convergence
  claim is made for the simulator or the app (D-079).
- **Usefulness under the simulator** (`experiments/q_learning_usefulness.py`, pure Q-Learning, 5 seeds,
  30 000 sessions): completion rises clearly over fixed difficulty and random (guarded QL-B 0.990 vs
  fixed 0.783), but band time and difficulty do not improve, and metric IV (existing definition) is
  0.146 guarded, far below the rule baseline (0.876) and the 0.9 target. Pre-registered primary verdict
  (QL-B guarded, app-like): **"not shown"**. Secondary arms (unguarded QL-B, QL-A) are reported without a
  verdict. Descriptively, they meet U1 and U2 in 5/5 seeds but not U4.
- **R-12** (the prior never goes above 90°): classified "(i) reward / Phase 4" by the pre-registered rule,
  on weak evidence. For `advanced`, the best angle ≥ 3 fixed difficulty beats the best angle ≤ 2 one by
  only 0.009 per step (CI [−0.044, 0.048]). With 3 courses that CI is just the min..max of three
  differences, so the reward looks roughly indifferent to > 90°, not opposed. The best cells were selected
  on the same courses, and E-R12a is a KEEP-only proxy. R-12 needs no Q-Learning defect to be explained,
  but a Q-Learning part is not excluded.
- Limitations: 5 (sweep: 3) seeds give coarse percentile CIs; no multiple-comparison correction;
  evaluation pairing is exact for set 1 only; every profile, reward and threshold is [SIM].
