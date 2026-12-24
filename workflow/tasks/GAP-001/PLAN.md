# GAP-001: Plan (draft of SPEC_IMPLEMENTATION_GAP.md)

Author: Planner · Revision: 1 · Date: 2026-12-20

## 0. How to use this file (planner notes for the Orchestrator)

- Sections 1 to 5 below are the near-final draft of the root document `SPEC_IMPLEMENTATION_GAP.md`.
  They can be copied as they are; the heading levels already suit a standalone file.
- Sections 6 to 10 (decisions, acceptance criteria, reviewer handoff, deferred items) are for the
  workflow only. Do not publish them in the root document.
- Every `[EVIDENCE: ...]` marker is a placeholder that the Orchestrator fills in when the named phase
  closes. Section 5 lists all of them.
- **Read-only basis.** Everything in the draft comes from reading files. No code was run (the planner has
  no shell). Every number is quoted from an existing document, with its source. The only exceptions are
  two small reward calculations (G-B6), which are arithmetic on the values configured in
  `docs/js/model/model_a.js` and are labelled as such.
- **Inputs read in full:** `workflow/tasks/GAP-001/TASK.md`,
  `references/extracted/final_project_official.txt` (all 236 lines),
  `references/extracted/project_specification.txt`,
  `references/extracted/final_project_official_equations.txt`, the EQ15/EQ17 lines of
  `references/extracted/project_specification_equations.txt`, `AMIT.md`, `ALGORITHM_AUDIT.md`,
  `docs/MDP_DESIGN.md`, `docs/WEB_AGENT_EVALUATION.md`, `docs/TRIAL_PROTOCOL.md`, `docs/EXPERIMENTS.md`,
  `docs/REWARD_RESEARCH.md`, `docs/README.md`, the `docs/DECISIONS.md` summary table, and D-046..D-061 and
  D-068..D-075 in full.
- **Code read:**
  - in full: `docs/js/{geometry,pose,exercise,difficulty,session,learner,rl,reward,metrics,quality}.js`;
  - the relevant parts of `docs/js/main.js` (lines 1-120, 280-800, and the accuracy test at 1162-1259);
  - the `docs/js/model/model_a.js` reward and learning block;
  - the test names in `docs/tests/logic.test.mjs`;
  - `scripts/analyze_trial.py` (header), and the metric definition in `scripts/evaluate_web_agent.py`;
  - in the backend: the class and function index of `backend/**`,
    `backend/rl/q_learning.py` l.60-149 and `backend/simulation/profiles.py` l.100-159.
- **Task records read:** `workflow/tasks/ALG-001/TASK.md`, `ALG-001/REVIEW.md` (Cycle 1),
  `ALG-002/TASK.md`, `ALG-003/TASK.md`, `ALG-003E/TASK.md` and `ALG-003E/PLAN.md` §3.3-3.6.
- **Not read:**
  - `references/tsiakas_2015.pdf` and `notebooklm_mdp_research.txt`, which are cited here only through
    the existing project documents;
  - the figures of the specification. Fig. 4, the source of N = 100, is cited through
    `docs/MDP_DESIGN.md` §13 and `docs/RESEARCH_NOTES.md` F-13 and was not checked by the planner;
  - `ALG-001A/REVIEW.md` in full, which is cited through `ALGORITHM_AUDIT.md`;
  - the ALG-002 and ALG-003 PLAN.md files.

---

# Specification vs Implementation Gap Analysis

> Research prototype, not a medical device. Every threshold, level, weight and simulator parameter
> named below is a simulation or app setting (`[SIM]`). Each one is TBD and requires clinical
> validation. No statement in this document is a clinical claim.

## 1. Purpose, sources and status legend

### 1.1 Purpose
This document compares the project specification `FINAL PROJECT.docx` with the system as it exists in
the working tree on 2026-12-20. It covers every module, MDP element, Dyna-Q parameter, functional and
non-functional requirement, expected challenge, success metric, evaluation stage and functional test.
Each item shows what the specification asks for, what exists, how it differs, and what evidence supports
it. It also separates confirmed bugs from modelling limitations, research assumptions, proposed
improvements and clinical validation requirements.

### 1.2 Sources
| Source | Role | Location |
|---|---|---|
| `FINAL PROJECT.docx` (official, primary) | Requirements. Section numbers below are the official ones (§4.x) | `references/extracted/final_project_official.txt` (verified identical to a fresh extraction on 2026-12-20, GAP-001 TASK.md); the equations are in `references/extracted/final_project_official_equations.txt` |
| `references/project_specification.docx` (older) | Comparison only | `references/extracted/project_specification.txt` |
| Implementation: web app (runtime) | What patients and physiotherapists use; runs fully in the browser | `docs/js/**`, `docs/index.html`, `docs/sw.js` |
| Implementation: Python research backend | Reference implementation of the MDP, reward, Q-Learning and Dyna-Q, safety and simulator; trains the prior that the app ships | `backend/**`, `scripts/**`, `experiments/**` |
| Design and evidence documents | Decisions, analysis, recorded results | `docs/DECISIONS.md`, `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md`, `docs/REWARD_RESEARCH.md`, `docs/EXPERIMENTS.md`, `docs/WEB_AGENT_EVALUATION.md`, `docs/TRIAL_PROTOCOL.md`, `ALGORITHM_AUDIT.md`, `AMIT.md` |
| Algorithm validation program | Phases 1-3 and the root-cause study | `workflow/tasks/ALG-001*`, `ALG-002`, `ALG-003`, `ALG-003E` |

**Spec text limitation.** The specification stores formulas as Word equation objects. These are missing
from the plain-text extract: for example, "the following value was selected:" is followed by an empty
line. The values α = 0.1 (EQ15), γ = 0.9 (EQ17), the state tuple (EQ8), the reward sum (EQ9) and
T = P(s′|s,a) (EQ10) come from the linearised equations file
(`final_project_official_equations.txt`). They are not in the text extract. The planning-step count
(100) appears only in Fig. 4, according to `docs/MDP_DESIGN.md` §13 and `docs/RESEARCH_NOTES.md` F-13. It
is not in the specification text.

### 1.3 Differences between the two specification versions that matter here
These come from a line-by-line reading of both extracts.
- **Section numbering.** The requirements are identical in substance, but the old §3.x is the
  official §4.x. The official version adds a separate chapter 3 ("Algorithmic and Technological
  Foundations"), a GitHub link and a reworded abstract. Older project documents still cite §3.x;
  `docs/REWARD_RESEARCH.md`, for example, cites "§3.4.3".
- **Stale cross-reference.** §4.4 of the official version says "whose configuration is described in
  Section 3.5". The Dyna-Q configuration is now §4.5; §3.5 was correct only in the old version. §4.5 also
  ends with a dangling "is illustrated in" (also recorded in `docs/RESEARCH_NOTES.md` F-15).
- **Equations.** α = 0.1 and γ = 0.9 are the same in both equation files (EQ15, EQ17).
- D-020 records that "no substantive model difference" exists between the versions. It is still
  Proposed, so which file is authoritative remains an open human decision (Q-14 in `docs/MDP_DESIGN.md`
  §14).

### 1.4 Status legend
| Status | Meaning |
|---|---|
| **Implemented** | The requirement is met by existing code, as the specification describes it |
| **Partially implemented** | Some of the requirement is met; a named part is missing or not met |
| **Not implemented** | Nothing in the code meets it yet. Tooling may exist |
| **Implemented differently** | A working implementation exists, but it deviates from the specification's wording or mechanism. The difference is named |
| **Exceeds spec** | The implementation adds substantial capability the specification does not ask for (also listed in the "improvements" column) |
| **Not verifiable yet** | Code or tooling exists, but whether the requirement is met can only be decided with hardware, participants or the physiotherapist |

A row may combine a primary status with a qualifier, for example "Implemented; Not verifiable yet on a
device".

Evidence terms:
- "not measured" means that no run, test or result exists for the claim.
- `[EVIDENCE: ALG-00x pending]` means that a running or queued phase will supply the evidence (section 5).
- Every number in the table is quoted from the named document. None was produced for this document.

## 2. Master requirements table

Issue IDs such as G-A1 or G-B3 refer to the classification in section 3. "App" means the web app in
`docs/js/`; "backend" means the Python code.

### 2.1 System architecture modules (§4.3.1-§4.3.5)

| ID | Spec § | Original requirement | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| M-1 | 4.3.1 | A virtual clock is shown; "at each stage a target is selected" for the arm to reach. "The target position on the clock determines the required movement angle", and "the size of the target zone defines the level of accuracy required". Real-time visual feedback shows whether the target was reached | Clock drawn around the patient's shoulder, with radius = calibrated arm length (`docs/js/draw.js` `drawClock`; `main.js` `runExercise` l.592-638). Target hour from the set's angle level: h = (180 − θ)/30, mirrored for the left arm (`difficulty.js` `hourForAngle` l.55-59). The zone is a disc of radius 2·sin(τ/2) arm lengths (D1, `difficulty.js` l.48; D-046). Target states reach, hold (progress ring), done and miss (`exercise.js` `targetView` l.186-198); the live angle and goal angle are shown (`main.js` l.624-632) | Implemented differently | Positioning check before calibration (D-057, `positioning.js`); voice prompts and captions (`voice.js`); hold-progress ring; a rest screen that explains each decision (`main.js` `showRest` l.669-706) | (1) Every repetition in a set uses the **same** target: the set's angle (`main.js` l.465, Model A has one angle per state). The spec implies a target per stage. (2) Only the half of the clock on the arm's side is used (`geometry.js` `reachableHours`). (3) The angle→hour mapping and the disc-shaped zone are the D1 interpretation (G-C2); the spec defines no mapping, plane or unit | not measured (no usability or real-device study). Unit tests of the geometry and repetition logic only: `docs/tests/logic.test.mjs` "clock positions", "D1 geometry", "successful repetition" | Advisor confirmation of D1 and of one target per set (Q-11, Q-17..Q-20 in `docs/MDP_DESIGN.md` §14). Real-device check in stage 1 (§4.10) |
| M-2 | 4.3.2 | Acquire the video stream; MediaPipe Pose detects the shoulder, elbow and wrist in real time; compute the shoulder angle; update the hand position relative to the target | MediaPipe Tasks Vision 0.10.14, `pose_landmarker_lite`, VIDEO mode, one pose, GPU with CPU fallback (`pose.js` l.10-46). The arm is chosen by screen side, not by MediaPipe's labels (`pose.js` `extractArm` l.69-96). A landmark is visible at ≥ 0.5 (`MIN_VISIBILITY`). Points are smoothed with an EMA (`geometry.js` `PointSmoother`; α 0.5-0.6 in `main.js` l.71-78). Angle = `shoulderElevation(shoulder, hip, wrist)` (`main.js` l.514). The wrist is compared with the target each frame (`exercise.js` `update` l.167-183) | Implemented | Mirror-correct side assignment; smoothing; tracking of the other shoulder and hip for movement quality | The angle uses **shoulder, hip and wrist**, not shoulder, elbow and wrist (see FR2, G-C4). The elbow is used only for visibility and for arm length (`exercise.js` l.56) | not measured (FR1/NFR1/NFR2 need hardware; section 4) | Stage-1 trial (`docs/TRIAL_PROTOCOL.md` §3.1) |
| M-3 | 4.3.3 | Compute "target accuracy, movement quality, completion time, and exercise completion status"; these feed the MDP | Per set (`session.js` `setResultOf` l.21-32, `main.js` `onRep` l.648-657):<br>• accuracy = hits / performed repetitions;<br>• quality = mean per-repetition compensation score (trunk lean, shoulder hike relative to the calibration posture; `quality.js`, D-049);<br>• time = time to the start of the hold for hits, with each miss counted as the 8 s limit (`MISS_TIME_MS`, `main.js` l.23, l.652);<br>• completion = all required repetitions attempted (`learner.js` `observationOf` l.166-177);<br>• session completion = all 5 sets done (`main.js` l.746).<br>The backend simulator provides the same fields (`backend/simulation/patient.py` `SetObservation`) | Implemented differently | Spoken compensation reminder (one per repetition, after a lasting compensation of 400 ms); per-frame performance stats (`metrics.js`) | Movement quality measures **compensation**, not "controlled and effortful" movement (§4.4.3). D-049 states that compensation does not measure effort (G-C5). A set is "completed" when every repetition was attempted, including misses. When the other side of the body is not visible, quality is null and scores 0 in the reward (G-C11) | not measured on real users. Reward and Model B paths are golden-tested against Python (`logic.test.mjs` "Reward: every golden case", "reward uses the measured movement quality") | Clinical validation of the quality thresholds (G-E3); an advisor answer on how effort should be measured (spec ambiguity S-5) |
| M-4 | 4.3.4 | The MDP model and Dyna-Q update the policy from state, reward and training information, and select the most appropriate action; the module learns over time per user | App: Dyna-Q on Model B (180 states, 7 actions), α 0.1, γ 0.9, n = 100, last-observation model (`rl.js`, `learner.js`). It starts from a pre-trained prior: the mean Q-table of 5 agents, 30,000 simulated sessions each (`docs/js/model/dyna_q_prior.json`, D-056). It learns online after every set with ε = 0.05 (`model_a.js` `onlineEpsilon`). Agents are stored per patient and per arm (`users/{uid}/agents/{side}`, `docs/README.md`). Backend: `backend/rl/q_learning.py`, `dyna_q.py`, `model_b.py`, `backend/training/runner.py` and `model_b_runner.py`; the Python and JS implementations are golden-tested against each other | Implemented; Exceeds spec | Simulation pre-training; ensemble prior; per-arm agents; continuation across sessions (D-051, D-052); a physiotherapist "Agent decisions" view (D-059); a demo mode (D-058); a rule-baseline fallback if the agent cannot load (`adapt.js`, `main.js` l.315-326) | The state is Model B, not the spec's three-variable state (MDP-1). Planning runs online in the app starting from an empty model (G-B3). In fallback mode no Dyna-Q is used | Phase 1: the formulation is internally consistent, but neither model is Markov with respect to the simulator (`ALGORITHM_AUDIT.md` §1.4, §1.8). Simulation evaluation: `docs/WEB_AGENT_EVALUATION.md`. Learning correctness and the value of planning: [EVIDENCE: ALG-002/003 pending] | ALG-002 (Q-Learning), ALG-003 (Dyna-Q, persistence isolation); a human decision on Model B (DR-G1) |
| M-5 | 4.3.5 | After the selected action, update the exercise parameters: target angle, target zone size and number of repetitions | `applyAction` changes one dimension by one level (`difficulty.js` l.89-93; `backend/core/transitions.py`). An independent safety gate takes the final decision: it applies level bounds, D-048 (no harder after accuracy < 0.6) and D-055 (no easier after accuracy ≥ 0.9) (`learner.js` `permittedMask` l.55-59; `backend/safety/gate.py`, `constraints.py`). The new level drives the next set (`main.js` `startSet` l.461-478) and is saved per arm to carry over to the next session | Implemented; Exceeds spec | Safety layer (D-010 Preliminary; D-026, D-031, D-048, D-055 Proposed); an explanation on the rest screen; level carry-over between sessions | The spec defines no safety layer (`docs/MDP_DESIGN.md` §12). The guards remove actions, which can turn a proposal into KEEP | `tests/test_safety.py`, `tests/test_low_accuracy_guard.py`; `logic.test.mjs` "safety gate: permitted actions identical to Python's SafetyGate (360 cases)" | Clinical approval of the guard thresholds (G-E2) |

### 2.2 MDP model (§4.4.1-§4.4.4)

| ID | Spec § | Original requirement | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| MDP-1 | 4.4.1, EQ8 | State = (target_angle, target_zone_size, repetitions_level); it "represents the user's current condition" | **Model A** (backend; the spec's model): (i_angle, i_zone, i_reps) with 5 × 3 × 4 = 60 states. The [SIM] values are 30-150°, ±5/10/15° and 3/5/7/10 repetitions (`backend/core/difficulty.py` `simulation_example_config`, `backend/rl/spaces.py`; D-007 Preliminary, D-027 Proposed). **Model B** (deployed app): Model A + p ∈ {LOW < 0.6 ≤ MEDIUM < 0.9 ≤ HIGH} = the last set's accuracy level, giving 180 states (`backend/core/performance.py`, `backend/rl/model_b.py`, `learner.js` l.33-40; D-047 **Proposed**) | Implemented differently | Model B lets the policy react to the last set; Model A's greedy policy is one fixed sequence per session (D-047 context) | (1) The app does not use the spec's state; it adds p. Model B appears in neither spec version and is pending academic approval (CLAUDE.md §3, D-008). (2) The levels and values are [SIM], not clinical. (3) The state is a difficulty configuration, not "the user's condition" (spec ambiguity S-2) | Phase 1: Model A has 326 valid pairs and Model B 978; every state is reachable; Model A and Model B are POMDP approximations (set index, fatigue, capacity and profile are hidden; exact TV up to 0.614 within a profile) (`ALGORITHM_AUDIT.md` §1.2, §1.4, §1.5). Alternative states: [EVIDENCE: ALG-001 Cycle 2 (D-075) pending] | Human/academic decision on Model B (DR-G1); clinical values (G-E1) |
| MDP-2 | 4.4.2 | Each action changes one dimension by one level (increase, decrease) or keeps; the reasons given are clinical (gradual, interpretable) and computational | 7 actions: KEEP, angle ±1, zone ±1 (+1 = larger zone = easier), reps ±1. Out-of-range actions are invalid and raise an error; they are never silently turned into KEEP (`backend/core/actions.py`, `transitions.py`; `difficulty.js` l.75-93; D-009 Preliminary, D-024 and D-025 Proposed) | Implemented | Action names refer to the physical quantity; the harder direction is explicit configuration | The three per-dimension "keep" options are merged into one KEEP (`docs/MDP_DESIGN.md` §5) | Phase 1: valid-pair counts and corner states verified (`tests/test_mdp_model_a.py`); Python and JS give the same next state for all 60 states (`logic.test.mjs`) | None |
| MDP-3 | 4.4.3, EQ9 | Reward = Accuracy + Movement Quality + Time + Completion − Quit Penalty. A high reward means an appropriate challenge; **near zero means too easy; negative means too hard**. Accuracy and quality peak at "accurate but effortful". The time reward is lower for long times or a timeout. A completion bonus applies when all repetitions or exercises are completed. Voluntary stopping is penalised | `reward_for_step` (`backend/reward/set_reward.py` l.342-434; JS port `reward.js` l.80-112). R = w_a·A + w_q·Q + w_t·s_time + w_c·m/R + b·[completed] + w_ch·g(A) − P·[quit] − c·[changed]. **App ("spec" reward, D-050):** w_a = 0; w_q = w_t = w_c = b = 1; P = 5; time 1 up to 4 s per repetition and 0 from 12 s; challenge g = 1 in [0.6, 0.9], falling to −1 at A = 0 and to 0 at A = 1.0; change cost 0.25 (`model_a.js` l.127-146). **Backend default (D-034):** w_a = 1, challenge off, no change cost. The reward is computed per set, from the set played after the decision | Partially implemented | Optimal-challenge term (D-050); change cost to discourage needless changes (D-050, §4.4.4 "maintain"); strict input validation (fail loudly, never clamp) | (1) The app's accuracy reward is replaced by a band term on the hit rate; the spec asks for "accurate but effortful", but no effort signal exists (S-5). (2) The **sign rules are not met** (G-B6): a perfect easy set still scores about +3, and a completed all-miss set is ≥ +0.25. Only a quit is negative. (3) The quality term is compensation (M-3). (4) The weights are [SIM]; the spec gives none. (5) The reward is per set, not per repetition | Default reward ranks the easiest cell first for all six profiles (`docs/REWARD_RESEARCH.md` §3.4; `docs/EXPERIMENTS.md` §8.2, `fixed_easiest` highest return). Longer training converges to "safe and easy" (D-053 Rejected). A larger challenge weight is no better (D-054 Rejected). Reward audit: Phase 4, not started; needs approval (`ALGORITHM_AUDIT.md` phase table) | Phase 4 (needs explicit owner approval); DEV-009 strategies C1-C4 unreviewed (D-064 Proposed); clinical/advisor answers RQ-1..RQ-12 (`docs/REWARD_RESEARCH.md` §11) |
| MDP-4 | 4.4.4, EQ10 | T = P(s′\|s,a). Each transition changes one dimension by one level. Transitions are "determined according to the user's performance ... and the reward"; go harder when performance shows it is too easy, easier when too hard, and keep when well matched | The difficulty transition is deterministic: d′ = f(d, a_exec), with a_exec = Gate(d, a, context) (D-022). Under Model B, P((d′, p′)\|(d, p), a) = 1[d′ = f(d,a)]·P(p′\|d′, hidden). The episode is a session of 5 sets; set 1 is played without a decision. Terminal, truncated and D-052 semantics are in `ALGORITHM_AUDIT.md` §1.2 (`backend/rl/episode.py`, `learner.js` l.117-128) | Implemented | Separating the deterministic transition from the stochastic outcome makes it testable. Direction guards (D-048, D-055) enforce the spec's "harder if too easy / easier if too hard" as a prohibition of the opposite direction | (1) The spec mixes policy and dynamics ("determined by ... the reward"; S-6). (2) The process is not Markov in the state used (G-B1). (3) Under D-052 a completed session is not terminal for learning in the app (G-B2) | Phase 1: the exact kernel is normalised within 10⁻¹²; it matches the simulator (χ² at α = 10⁻⁴); terminal handling is tested (`ALGORITHM_AUDIT.md` §1.5; `tests/test_mdp_reference_kernel.py`, `test_mdp_episode_semantics.py`) | Course-boundary fix (D-073, deferred); state-representation results [EVIDENCE: ALG-001 Cycle 2 pending] |

### 2.3 Dyna-Q configuration (§4.5)

| ID | Spec § | Original requirement | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| DQ-1 | 4.5, EQ14-15 | Learning rate α = 0.1, "gradually incorporate new experiences while maintaining relative stability" | α = 0.1 in `spec_example_config` (`backend/rl/q_learning.py` l.125-141) and in the app (`model_a.js` learning block → `learner.js` `AGENT_SETTINGS`) | Implemented | none | None in value. A constant α does not satisfy the Robbins-Monro conditions, so no convergence theorem applies as stated (ALG-002 TASK.md, item 3). No source for α was found in Tsiakas (Q-15) | Reference MDPs R1-R4: Q-Learning recovers Q* (max error < 10⁻⁶ on direct samples) with α = 0.1 (`ALGORITHM_AUDIT.md` §1.6). Hyperparameter justification: [EVIDENCE: ALG-002 pending] | ALG-002 |
| DQ-2 | 4.5, EQ16-17 | Discount γ = 0.9, chosen high for long-term rehabilitation success | γ = 0.9 (same files as DQ-1), applied **per set** | Implemented | none | γ per set over a 4-decision session gives a short effective horizon. Under D-052 the same γ is also applied across the gap between days (F-16, `ALGORITHM_AUDIT.md` §1.7) | Phase 1, R4: Q(KEEP) = 35 ± 0.5 = r₀/(1 − γ) for a constant patient (`ALGORITHM_AUDIT.md` §1.6) | ALG-002 (hyperparameter justification) |
| DQ-3 | 4.5 | ε-greedy exploration, so the system "occasionally test[s] new difficulty adjustments" even after an effective policy exists | Training: ε_k = max(ε_min, 0.9·0.9999^k), with k = successful sessions (Tsiakas reading, D-038). The app: constant ε = 0.05 [SIM] (D-047 item 4). Random tie-break among maximisers; selection only among permitted actions (`rl.js` `selectAction` l.51-60) | Implemented | Exploration happens only inside the safety mask | The spec gives no ε value or schedule (S-8). The decay reading of Tsiakas ("−0.01 %") is an interpretation (`docs/MDP_DESIGN.md` §13). Using ε = 0.05 on real patients needs approval (G-E6) | DEV-008 (Model A): ε is still ≈ 0.88 after 300 sessions, so training behaviour is mostly exploratory (`docs/EXPERIMENTS.md` §8.4). Exploration effects: [EVIDENCE: ALG-002 pending] | ALG-002; clinical/advisor decision on online exploration |
| DQ-4 | 4.5 (Fig. 4 for the number) | "a number of planning steps after each real interaction", using previously acquired experience | n = 100 planning updates per real step; uniform sampling over observed pairs; a deterministic last-observation model (`backend/rl/dyna_q.py`, D-039; `rl.js` l.93-119). An all-outcomes model exists as an option in Python only | Implemented | Separate planning random stream (backend); an all-outcomes model option | 100 is the Fig. 4 / Tsiakas value, not stated in the spec text. In the app the planning model starts empty each session, so a single observation drives 100 updates (R-6, G-B3) | DEV-008: n = 100 "supported" for sample efficiency under the default reward only, inconclusive under the challenge reward, and less reproducible policies (`docs/EXPERIMENTS.md` §8.6, §9.1). Reference MDP R1: n = 10 needs about 1,300-1,450 real steps against about 62,000-67,500 for Q-Learning. R2: the last-observation model is biased on a stochastic MDP (Q error 1.244 vs 0.282) (`ALGORITHM_AUDIT.md` §1.6). Budgets 0-100 and model comparison: [EVIDENCE: ALG-003 pending] | ALG-003 |

### 2.4 Functional requirements (§4.6.1)

| ID | Spec § | Original requirement | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| FR1 | 4.6.1 | Detect and track the user's arm movements in real time with a camera and MediaPipe Pose | See M-2. A per-frame loop driven by `requestAnimationFrame` (`main.js` `loop` l.481-519); front camera at an ideal 1280×720 (`main.js` l.328-341) | Implemented; Not verifiable yet on a device | Pause on app switch or camera loss; resume restarts the camera (D-060) | none | not measured on hardware. The per-frame detection rate is recorded for every session (`metrics.js` `FrameStats`, D-061) | Stage-1 trial, metric I (section 4) |
| FR2 | 4.6.1 | Calculate the shoulder movement angle "based on the positions of the shoulder, elbow, and wrist joints" | θ = angle between the trunk vector (shoulder → hip) and the arm vector (shoulder → wrist), in 2-D screen pixels (`geometry.js` `shoulderElevation` l.33-37). 0° = arm down, 90° = to the side, 180° = overhead | Implemented differently | none | (1) It uses the **hip** as the trunk reference instead of the elbow. FR2 names no trunk landmark, but an elevation angle needs one (S-4). (2) It is a 2-D projection on the image plane, so it measures frontal-plane elevation only. Movement out of that plane is lost (G-C4). (3) Shoulder → wrist, not shoulder → elbow, defines the arm line, so elbow flexion changes the angle | not measured against a reference. Synthetic unit tests only: `logic.test.mjs` "arm down = 0°", "arm to the side = 90°", "arm up = 180°" | Metric II in the trial; advisor confirmation of the angle definition (Q-21) |
| FR3 | 4.6.1 | Determine whether the user reached the displayed target | Hit = the smoothed wrist stays inside the zone disc around the target point for 600 ms. Miss = no hit within 8 s of the target appearing (`exercise.js` `update` l.167-183; defaults l.105-108). There is a return safety net of 5 s (`RETURN_TIMEOUT_MS`, l.85) | Implemented | Hold requirement (a hold, not a touch); spoken feedback | Reaching is decided by wrist **position**, not by the shoulder angle. The hold and timeout values are app values without a [SIM] tag in `exercise.js` (G-E4). While the arm is not visible no update runs, but the 8 s timer keeps running, so tracking loss longer than 8 s becomes a miss on reappearance (G-C11) | Unit tests: "successful repetition", "miss after the time limit", "leaving the target resets the hold" (`logic.test.mjs`). Real-device: not measured | Stage-1 trial; clinical validation of the hold and timeout values |
| FR4 | 4.6.1 | Evaluate performance by movement accuracy, movement quality, completion time and exercise completion status | See M-3 | Implemented (quality: implemented differently) | See M-3 | See M-3 (quality = compensation; time = time to reach, with misses at 8 s; completion = repetitions attempted) | not measured on real users | See M-3 |
| FR5 | 4.6.1 | Automatically adjust difficulty by changing the target angle, zone size and number of repetitions | See M-5 and MDP-2. Adaptation happens after every non-final set (D-006 Preliminary) | Implemented | Safety gate; explanation shown to the patient and the physiotherapist | The decision step (per set) is an interpretation; the spec is ambiguous (S-1) | Simulation: adjustments per session and difficulty index D (`docs/EXPERIMENTS.md` §8.3; `docs/WEB_AGENT_EVALUATION.md`) | Advisor confirmation of the set-level decision step (Q-9) |
| FR6 | 4.6.1 | Use Dyna-Q to learn continuously from performance and improve future adaptation | See M-4. Online learning after every set, persisted per arm; D-052 continues learning across sessions | Implemented; Exceeds spec | Simulation prior; ensemble (D-056) | When the agent cannot be loaded, the session uses the rule baseline, not Dyna-Q (`main.js` l.322-325). The online model is not seeded from the prior (G-B3) | Python/JS equivalence of the Dyna-Q trace (`logic.test.mjs` "Dyna-Q: learning and planning trace"). ALG-001A R-6: one session changes a greedy action in 57 of 180 states (9 without planning) (`ALGORITHM_AUDIT.md` §1.7). Usefulness: [EVIDENCE: ALG-002/003 pending] | ALG-003 (online planning, persistence isolation) |

### 2.5 Non-functional requirements (§4.6.2)

| ID | Spec § | Original requirement | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| NFR1 | 4.6.2 | Motion tracking, angle calculation and performance evaluation in real time | Everything runs in the browser, per frame, with no server round-trip. The lite pose model is used for speed (`pose.js` l.17-19). A live latency display shows an EMA of the detection time (`main.js` l.496-500) | Not verifiable yet | Per-session frame statistics (mean and 95th percentile) saved with every session (D-061) | The latency measured covers `detectPose` only (`main.js` l.496-498); camera capture, the rest of the analysis, drawing and display are excluded (G-C9) | not measured | Stage-1 trial, metric III |
| NFR2 | 4.6.2 | Accurate joint detection and reliable shoulder-angle calculation | Visibility threshold 0.5; EMA smoothing; median of the last second in the accuracy test (`metrics.js` `captureFrom`) | Not verifiable yet | Accuracy-test tool with goniometer comparison and CSV export (D-061) | Angle definition as in FR2 | not measured | Metrics I and II |
| NFR3 | 4.6.2 | Simple, clear, intuitive UI; no specialised training needed | Voice guidance with captions; automatic positioning and calibration with spoken instructions (D-057); a rest screen with plain-language reasons; End with confirmation; demo mode | Not verifiable yet | Voice, positioning, physiotherapist view | none | not measured (no usability study) | Metric V questionnaire items 1-3, 5 (`docs/TRIAL_PROTOCOL.md` §5) |
| NFR4 | 4.6.2 | Standard camera only; no wearables, controllers or special hardware | A phone or laptop front camera in a browser (PWA) | Implemented | Offline use after one online visit (D-060) | Not hardware, but needed: internet on first load (MediaPipe and the pose model from a CDN, Firebase) and an account (`AMIT.md` §3.1) | Code reading only | none |
| NFR5 | 4.6.2 | Dynamic difficulty adaptation from each user's performance and progress | A per-patient, per-arm agent that learns online; Model B reacts to the last set; levels carry over between sessions (D-051) | Partially implemented | Personal agent per arm | Personalisation is cautious: the frozen app agent plays mean D 0.38 (limited) to 0.48 (intermediate), against 0.13-0.98 for the rule baseline. Advanced patients are kept at about the start level (G-B11) | `docs/WEB_AGENT_EVALUATION.md` (seeds 77 and 2027; finding 4); D-056 result (advanced D 0.45 ensemble vs 0.77 single agent). Root causes: [EVIDENCE: ALG-003E pending] | ALG-003E; Phase 4 (reward) |
| NFR6 | 4.6.2 | Stable, continuous operation throughout sessions | Pause and resume on app switch or camera loss; rest countdown stops while hidden; offline save queue (`settle.js`); safety net when the arm is not detected as lowered; a learning error never blocks the save (`session.js` `endSessionEarly`); fail-safe fallback to the rule baseline | Implemented; Not verifiable yet on a device | Offline/PWA, persistent cache (D-060) | Known open issues (`AMIT.md` §10): the camera ending on the rest screen does not pause; a failed profile write after sign-up can block the user; the session is lost if the tab or app is closed (no unload handler, G-A9) | Bugs #1, #2, #4 fixed and covered by node tests (`AMIT.md` §8). Real-device behaviour not tested (`AMIT.md` §9) | Real-device test pass (`AMIT.md` §11 item 4) |

### 2.6 Expected challenges (§4.8) and how they are addressed

| ID | Spec § | Original requirement (challenge) | How it is addressed now | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| CH-I | 4.8 I | Detection accuracy may suffer from lighting, camera position, image quality, occlusion and bulky clothing | Positioning check before calibration (D-057); visibility threshold; smoothing; a pause when the camera is lost; "step into view" prompts. The trial protocol includes Normal, Dim and Backlit lighting (`docs/TRIAL_PROTOCOL.md` §2, §3.1) | Partially implemented | Positioning and spoken correction | Clothing and occlusion are not specifically handled. Tracking loss can become a miss (G-C11) | not measured | Stage-1 trial, metric I; clothing is not in the protocol (DR-G6) |
| CH-II | 4.8 II | Simulation-to-reality gap: real users differ in fatigue, pain and day-to-day variability | The simulator models within-session fatigue, day-to-day variability, gradual improvement and six profiles (D-032; `backend/simulation/`). Online learning per patient in the app. Accuracy guards act at run time | Partially implemented | Exact simulator kernel for validation (`experiments/mdp_validation.py`) | Pain is not modelled anywhere. Recovery between sessions is not modelled. The simulator has no link from the chosen difficulty to future ability (`docs/REWARD_RESEARCH.md` §5.3) | Phase 1: hidden fatigue, capacity and profile break the Markov property (`ALGORITHM_AUDIT.md` §1.4). D-048: fatigue-sensitive quits are not predictable from accuracy. No real-patient data | Real use; Phase 5 (simulator) is outside the current program; [EVIDENCE: ALG-003E profile audit pending] |
| CH-III | 4.8 III | Reward design: an unbalanced reward can favour exercises that are too easy or too hard | Measured and documented: the default reward ranks the easiest cell first (D-063). The app uses the D-050 "spec" reward. Rejected alternatives: D-053 (longer training) and D-054 (larger challenge weight). Candidates C1-C4 are implemented as opt-in (D-064) | Partially implemented | A pre-registered reward research protocol (`docs/REWARD_RESEARCH.md` §10) | The challenge the spec names is confirmed: the trained agent drifts easy or stays safe (`docs/EXPERIMENTS.md` §9 item 3; D-053) | `docs/REWARD_RESEARCH.md` §3.4; `docs/EXPERIMENTS.md` §8.2, §8.6 (H2 supported for Dyna-Q n = 20 and 100) | Phase 4 (needs approval); DEV-009 review |
| CH-IV | 4.8 IV | Generalisation across users with different body structure, range of motion and impairment | Calibration sizes the clock from the arm-length / shoulder-width ratio (`exercise.js` `Calibration` l.20-74). Per-arm agents. Pre-training on a mixture of six profiles; ensemble prior | Partially implemented | Per-arm personalisation; body-scaled clock | One prior averages six profiles (hidden-profile aliasing, F-4). Advanced patients are under-challenged (appropriate adjustment 0.01) | `docs/WEB_AGENT_EVALUATION.md` (per-profile tables); Phase 1, profile TV 0.518-1.0 (`ALGORITHM_AUDIT.md` §1.4). [EVIDENCE: ALG-003E pending] | ALG-003E; state-representation study [EVIDENCE: ALG-001 Cycle 2 pending] |

### 2.7 Success metrics (§4.9)

| ID | Spec § | Original requirement | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| SM-I | 4.9 I | Correct detection and tracking in ≥ 80 % of tested scenarios, including different lighting and camera qualities | Per-frame detection rate per session and per accuracy capture (`metrics.js`). `scripts/analyze_trial.py`: a scenario = participant × lighting; it counts as tracked at a mean detection rate ≥ 0.90 (`DETECTION_RATE_FOR_TRACKED`, an interpretation, D-061) | Not verifiable yet | Automated analysis script | "Correctly detect" is operationalised as "arm landmarks visible ≥ 0.5 in ≥ 90 % of frames". This is TBD and needs the advisor. Camera quality is not a protocol factor (one phone) | not measured | Stage-1 trial; advisor approval of the definition (DR-G5) |
| SM-II | 4.9 II | Mean shoulder-angle error < 10° against a physiotherapist's or other reference measurement | Accuracy test: the app angle (median of the last second) against a typed goniometer reading, at 30°, 60°, 90°, 120° and 150°, both arms (`main.js` l.1162-1259; `docs/TRIAL_PROTOCOL.md` §3.1); the MAE is computed by `analyze_trial.py` | Not verifiable yet | Per-position error; CSV export | The app measures the 2-D frontal-plane trunk-arm angle (FR2), while the protocol suggests goniometric abduction; the landmarks and the examiner are TBD | not measured | Stage-1 trial |
| SM-III | 4.9 III | Mean response time from movement to visual feedback < 100 ms | Mean per-frame processing time (`metrics.js`; `analyze_trial.py`) | Not verifiable yet | 95th percentile also recorded | Proxy: the detection time is a **lower bound** of movement-to-feedback (camera and display delay excluded; `docs/TRIAL_PROTOCOL.md` §4). In code it covers `detectPose` only (G-C9) | not measured | Stage-1 trial; decide whether a high-speed video check is needed (TBD in the protocol) |
| SM-IV | 4.9 IV | ≥ 90 % appropriate adjustment "using the Dyna-Q learning mechanism" in "cases in which the user's performance indicates that a change ... is required" | Simulation metric (`scripts/evaluate_web_agent.py` l.19-22, l.105-138): among decisions after accuracy < 0.6 (easier needed) or ≥ 0.9 (harder needed), the share executed in the needed direction | Partially implemented (target not met in simulation) | Also reports wrong-direction changes, completion and D; multi-seed; fresh evaluation seed | (1) "Requiring a change" and "appropriate" are not defined in the spec (S-12). The operational definition is an interpretation that reuses the rule baseline's thresholds, so the rule "scores high by construction" (`docs/WEB_AGENT_EVALUATION.md` finding 3). (2) wrong_direction = 0 for the app agent is enforced by the guards, not learned (ALG-003E PLAN §3.3 M2; to be verified) | App agent: 0.68 (seed 77) and 0.69 (seed 2027) against the 0.9 target; rule baseline 0.86; advanced 0.01 (`docs/WEB_AGENT_EVALUATION.md`). **Not met in simulation.** Root-cause attribution: [EVIDENCE: ALG-003E pending] | ALG-003E (sensitivity variants reported next to the original, never replacing it, per the ALG-003E DR-1 gate); advisor definition of the metric (DR-G4) |
| SM-V | 4.9 V | The supervising physiotherapist gives ≥ 4/5 on a questionnaire about usability, personalisation and contribution | Draft 8-item questionnaire, 1-5 scale, target mean ≥ 4 (`docs/TRIAL_PROTOCOL.md` §5) | Not verifiable yet | Agent-decision view and demo mode to support the assessment | The questionnaire is project-written and not validated; "satisfaction score" is operationalised as the item mean | not measured | Advisor approval of the questionnaire; the session with the physiotherapist |

### 2.8 Evaluation stages (§4.10)

| ID | Spec § | Original requirement | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| EV-1 | 4.10 stage 1 | Test the complete system with **five healthy participants** under normal conditions: detection, angle estimation, response time, difficulty adaptation during sessions | Protocol (`docs/TRIAL_PROTOCOL.md`); in-app accuracy test; CSV exports; `scripts/analyze_trial.py` (D-061, Approved by the owner as tooling) | Not implemented (tooling ready) | Coded participant IDs; dim and backlit lighting conditions | The protocol adds lighting conditions beyond "normal operating conditions". Consent, examiner and landmarks are TBD | not measured: the trial has not been run | Run the trial (section 4) |
| EV-2 | 4.10 stage 2 | Evaluate Dyna-Q in computer simulation: the learning process, adjustment to performance, and the convergence rate toward a stable policy | DEV-008 pre-registered experiment (Model A: Q-Learning and Dyna-Q n ∈ {0, 5, 20, 100}, 6 profiles × 10 replicates; `docs/EXPERIMENTS.md`). Web-agent multi-seed evaluation (Model B, courses of 20 sessions; `docs/WEB_AGENT_EVALUATION.md`). Phase 1 reference MDPs | Implemented (convergence evidence partial) | Frozen-policy evaluation, bootstrap CIs, pre-registered hypotheses, baselines (D-040..D-044) | "Convergence rate toward a stable policy" has no criterion in the spec (S-14). The policy-change fraction and learning curves are used. Single-agent completion was still rising at 30,000 sessions (`docs/WEB_AGENT_EVALUATION.md` finding 6) | `docs/EXPERIMENTS.md` §8-9 (H1 not robustly supported; H2 supported for n = 20 and 100; H3 mixed); `docs/WEB_AGENT_EVALUATION.md`. Convergence and Q-correctness: [EVIDENCE: ALG-002/003 pending] | ALG-002, ALG-003 |

### 2.9 Functional tests (§4.10, tests 1-5)

| ID | Spec § | Scenario → expected result | Current implementation | Status | Improvements beyond spec | Differences from spec | Experimental evidence | Remaining work |
|---|---|---|---|---|---|---|---|---|
| FT-1 | 4.10 test 1 | The user reaches toward 3 on the clock → the arm movement is detected and the shoulder angle calculated correctly | 3 o'clock is 90° for the right arm and 9 o'clock for the left (`geometry.js` `hourToElevation`). The angle comes from `shoulderElevation` | Not verifiable yet | none | Only the right arm has "3" on its side; the left arm reaches 9 (S-9) | Synthetic unit tests: "arm to the side = 90°", "the clock hour matches the measured angle" (`logic.test.mjs` l.46, l.65). No camera test | Execute in stage 1 (the 90° capture of the accuracy test) |
| FT-2 | 4.10 test 2 | The user reaches the target → success identified and an appropriate reward assigned | A hit is detected per repetition (FR3). The reward is assigned **per set**, at the decision step after the next set, not per repetition (`learner.js` `_learnPending` l.117-128) | Implemented differently | Golden-tested reward | "Appropriate reward" is undefined (S-5). A hit contributes through the set's accuracy (challenge band), time and quality | `logic.test.mjs` "successful repetition", "Reward: every golden case" | Advisor confirmation that set-level reward satisfies test 2 |
| FT-3 | 4.10 test 3 | The user misses the target several times → difficulty decreases accordingly | After a set below 60 % accuracy the D-048 guard removes every harder action; KEEP and easier actions remain. The agent chooses among them | Implemented differently | Hard guarantee of "never harder" | The implementation guarantees **not harder**, not **easier**: KEEP stays permitted (D-048; G-C14). "Several times" is not quantified (S-13). For the D-047 single-seed prior, after a LOW set the greedy action was easier in 31, KEEP in 21 and harder in 8 of 60 states before the guard existed (D-048 context) | `logic.test.mjs` l.346 "never makes it harder (all 60 states)"; `tests/test_low_accuracy_guard.py` l.87. The share of easier actions after LOW sets for the deployed ensemble: not measured separately; [EVIDENCE: ALG-003E pending] | Decide whether test 3 requires a forced easier action (DR-G3, clinical); ALG-003E |
| FT-4 | 4.10 test 4 | The user completes all required repetitions → successful session completion identified | After the 5th set the outcome is SESSION_COMPLETED (bonus b = 1). The session record is saved with `completed: true` (`main.js` l.746, l.765) | Implemented | Summary screen; level carried over | Under D-052 the completed session is not terminal for learning (G-B2). The spec's "all required repetitions" is read as all sets of the session | `logic.test.mjs` l.299 "full session: 4 decisions, 4 learning steps"; `tests/test_mdp_episode_semantics.py` | None |
| FT-5 | 4.10 test 5 | The user stops before completion → Quit State detected and the session terminated | End → confirm, or Finish on the rest screen → `endSessionEarly` → PATIENT_QUIT (terminal, −5) when sets remain; the session is saved (`session.js` l.73-92; `main.js` l.389-394, l.730) | Implemented differently | A full set waiting to close is saved first (bug #1 fix); a pause is not a quit | A quit is detected only from an **explicit user action**. Walking away or closing the app is not detected (S-10, G-A9) | `logic.test.mjs` l.328 "quitting midway: a terminal step with the quit penalty" and the F-01 tests (l.661-737) | Decide whether implicit quits must be detected (DR-G2) |

## 3. Classification of every difference and issue

Each item is in exactly one class:
- (a) confirmed implementation bug, fixed or open;
- (b) mathematical modelling limitation;
- (c) research assumption;
- (d) proposed algorithmic improvement;
- (e) clinical validation requirement.

"Affects" lists the rows of section 2. Spec ambiguities, which are not implementation issues, are listed
separately in §3.6.

### 3.1 (a) Confirmed implementation bugs

| ID | Bug | Affects | State | Source / evidence |
|---|---|---|---|---|
| G-A1 | The D-050 change cost was silently not charged in the Model A runner and the frozen evaluation (AUD-002 B-01) | MDP-3, SM-IV (Model A column) | **Fixed** (INT-001). The recorded Model A numbers in `docs/WEB_AGENT_EVALUATION.md` predate the fix; they are annotated, not regenerated | `AMIT.md` §8 #6; `docs/DECISIONS.md` INT-001 notes |
| G-A2 | The D-048 and D-055 guards were inert in Model A runs (`SafetyContext` without the accuracy) (AUD-002 B-02) | M-5, MDP-4 | **Fixed** (INT-001) | `AMIT.md` §8 #7 |
| G-A3 | Ending a session right after the last repetition lost the whole session | NFR6, FT-5 | **Fixed** (INT-001W, `session.js`) | `AMIT.md` §8 #1; `logic.test.mjs` F-01 tests |
| G-A4 | The rest timer ran while the app was hidden, so a set could start in the background | NFR6 | **Fixed**; real-device behaviour not tested | `AMIT.md` §8 #2 |
| G-A5 | A failed read of the patient's agent led to overwriting the stored Q-table | NFR5, NFR6, FR6 | **Fixed** | `AMIT.md` §8 #4; `logic.test.mjs` "S-01" |
| G-A6 | Robustness and security defects: stored XSS in the physiotherapist screen (#3); CSV formula injection (#5); a CSV crash on malformed records (#15); `OverflowError` instead of `ValueError` (#10) | NFR6 | **Fixed** | `AMIT.md` §8 |
| G-A7 | ALG-001 F-6: a completed set without an accuracy gave p = LOW but switched the guards off. It was latent | MDP-1, M-5 | **Fixed** (D-071, Proposed; regression test) | `ALGORITHM_AUDIT.md` §1.7 |
| G-A8 | ALG-001 F-9: in pre-training, the last session of every 20-session course still bootstraps (D-052), although that simulated patient never plays again | M-4, DQ-2 | **Open, deferred** (D-073, Proposed); fixing it requires regenerating the prior (human decision) | `ALGORITHM_AUDIT.md` §1.7; `tests/test_mdp_episode_semantics.py` (characterisation) |
| G-A9 | **Found by GAP-001 code reading, not confirmed on a device.** `docs/js` has no `beforeunload` or `pagehide` handler. If the patient closes the tab or app mid-session, the session is not saved and no PATIENT_QUIT is learned | FT-5, NFR6, MDP-3 (quit penalty) | **Open; classification needed** (a bug or an accepted limitation, DR-G2) | Grep of `docs/js` for `beforeunload\|pagehide\|unload`: no match |
| G-A10 | Known open issues: (1) the camera ending while on the rest screen does not pause the session (needs a device to confirm); (2) a failed profile write after account creation can leave the user stuck on sign-up | NFR6 | **Open** | `AMIT.md` §10 |
| G-A11 | Documentation defects: `docs/README.md` mentions a `start.bat` that does not exist; the `docs/DECISIONS.md` summary table has no one-line rows for D-046..D-061 or D-068 onward; the header of `docs/MDP_DESIGN.md` still says "Nothing here is implemented yet", qualified only by a note | none (documentation) | **Open** | `AMIT.md` §10; `docs/MDP_DESIGN.md` l.3-6 |

### 3.2 (b) Mathematical modelling limitations

| ID | Limitation | Affects | Source / evidence |
|---|---|---|---|
| G-B1 | Neither Model A nor Model B is Markov with respect to the simulator. The set index, within-session fatigue, day capacity and the patient profile are hidden. The process is a time-dependent, non-stationary POMDP approximation (D-068, Proposed). The approximation is poor near the patient's capacity, which is where decisions matter | MDP-1, MDP-4, M-4 | `ALGORITHM_AUDIT.md` §1.4, §1.8 (exact TV up to 0.614 within a profile, up to 1.0 between profiles); reference MDP R3 shows that aliasing can cost return |
| G-B2 | The D-052 bootstrap uses the last state of the session, not the next session's first decision state. The first-set reward of the next session is never credited, and γ = 0.9 also spans the gap between days | MDP-4, FT-4, DQ-2 | F-7, F-16; TV 0.605 (fatigue_sensitive) between p_N and p_1′ (`docs/MDP_DESIGN.md` §7) |
| G-B3 | The online Dyna-Q in the app starts each session with an empty model and plans 100 updates from one observation: only 0.9¹⁰¹ ≈ 2.4·10⁻⁵ of the prior's value for that pair remains. The last-observation model is biased on stochastic outcomes | DQ-4, FR6, M-4 | ALG-001A R-6 (one session changes a greedy action in 57 of 180 states, 9 without planning); R2 Q error 1.244 vs 0.282 (`ALGORITHM_AUDIT.md` §1.6-1.7). [EVIDENCE: ALG-003 pending] |
| G-B4 | The prior was trained without the guards but runs with them: 39 of 180 states have a different greedy action under the mask, 5 valid pairs were never updated, and in state 27 every permitted action is untrained (a tie at Q = 0) | M-4, M-5 | F-8 / R-7 (`ALGORITHM_AUDIT.md` §1.5, §1.7). [EVIDENCE: ALG-002 pending] |
| G-B5 | The meaning of the performance level depends on the repetition level. With 3 repetitions, A ∈ {0, 1/3, 2/3, 1}; HIGH at 5 or 7 repetitions needs every repetition to hit. The challenge band has the same granularity effect | MDP-1, MDP-3 | F-13 (`ALGORITHM_AUDIT.md` §1.5); `docs/REWARD_RESEARCH.md` §4.1 f |
| G-B6 | **The spec's sign rules for the reward are not satisfied by the app reward.** This is arithmetic on the configured values in `model_a.js`, not a measurement. A too-easy set (A = 1.0) has g = 0, so its total is Q + s_time + 1, up to 3 (plus b on the last set). A completed set with every repetition missed has s_time = time_score(8 s) = 0.5 and g = −1, so its total is Q + 0.5 ≥ 0.5, or ≥ 0.25 with the change cost. Only a quit is negative. Under the backend default reward the easiest cell has the highest mean reward for all profiles | MDP-3, CH-III | `docs/REWARD_RESEARCH.md` §3.3-3.4, D-063; `docs/MDP_DESIGN.md` §10 ("too easy gives r near 0 is not implemented") |
| G-B7 | A constant α = 0.1 does not meet the Robbins-Monro step-size conditions; the MDP is not stationary; GLIE does not hold with a constant online ε. So no convergence theorem applies to the deployed learner as stated | DQ-1, DQ-3, EV-2 | ALG-002 TASK.md item 3 and Q-3 gate. [EVIDENCE: ALG-002 pending] |
| G-B8 | The ensemble prior is the mean of five Q-tables. It is not the fixed point of a single learner; it favours actions the seeds agree on (often KEEP) and challenges advanced patients less (D 0.45 vs 0.77 for a single agent) | M-4, NFR5 | D-056 result; ALG-003E PLAN §3.5 item 6 (hypothesis). [EVIDENCE: ALG-003E pending] |
| G-B9 | Non-stationarity: the patient changes across sessions (TV 0.91 for gradually_improving between sessions 0 and 19), and the policy itself changes online | MDP-4, NFR5 | F-15 (`ALGORITHM_AUDIT.md` §1.4) |
| G-B10 | The metric IV definition is structurally coupled to the rule baseline and the guards: the same thresholds (0.6, 0.9) and operators define "needed", the rule, the guards and p. Hypothesised consequences: the rule attains the upper bound on its own trajectories, and wrong_direction = 0 is structural under the guards | SM-IV | ALG-003E PLAN §3.3 propositions M1-M5 (stated as propositions to verify, not results). [EVIDENCE: ALG-003E pending] |
| G-B11 | Advanced patients are under-challenged. The frozen guarded prior never chooses an angle above 90° for any profile (7,188 decisions); the advanced profile's appropriate-adjustment score is 0.01. Hypothesised mechanism: when capacity does not bind, the simulator gives no one-step gain for a larger angle (aim = min(θ, A_k)) | NFR5, SM-IV, CH-IV | ALG-001A R-12 (`ALGORITHM_AUDIT.md` §1.7); ALG-003E PLAN §3.5 (hypothesis). [EVIDENCE: ALG-002/ALG-003E pending] |
| G-B12 | From the start state (2,1,1), four corner states cannot be reached within one session (4 decisions) | MDP-1 | F-14 (`ALGORITHM_AUDIT.md` §1.5) |

### 3.3 (c) Research assumptions (not derived from the spec; documented interpretations)

| ID | Assumption | Affects | Status / source |
|---|---|---|---|
| G-C1 | One decision per completed set; 5 sets per session; 30 s rest (`main.js` l.39) | FR5, MDP-4 | D-006 Preliminary; sets per session [SIM] (`docs/MDP_DESIGN.md` §8) |
| G-C2 | [SIM] difficulty levels; D1 geometry (angle → clock hour, tolerance → zone disc of radius 2·sin(τ/2) arm lengths); one target per set; only the half clock on the arm's side | M-1, MDP-1 | D-027, D-046 (Proposed); `docs/EXERCISE_GEOMETRY.md` §5.4 |
| G-C3 | The start level (2,1,1) = 90°, ±10°, 5 repetitions; each session starts at the level the previous one ended at | MDP-1, NFR5 | D-051 (Proposed); `docs/MDP_DESIGN.md` §11 (Q-8 open) |
| G-C4 | The shoulder angle is the 2-D image-plane angle between shoulder → hip and shoulder → wrist (frontal-plane elevation) | FR2, M-2, SM-II, FT-1 | `geometry.js` l.26-37; Q-21 open |
| G-C5 | Movement quality = compensation (trunk lean, shoulder hike) | M-3, FR4, MDP-3 | D-049 (Proposed) |
| G-C6 | Completion time = time to the start of the hold; a miss counts as 8 s. Time score: 1 up to 4 s per repetition, 0 from 12 s | M-3, MDP-3 | D-047 item 4; D-034 |
| G-C7 | The synthetic patient (capacity versus demand, fatigue, day-to-day variability, exogenous improvement) and six profiles. Difficulty does not affect future ability | CH-II, EV-2, SM-IV | D-032 (Proposed); `docs/REWARD_RESEARCH.md` §5.3. [EVIDENCE: ALG-003E profile audit pending] |
| G-C8 | The Model B proxy is the last set's accuracy level, with thresholds 0.6 and 0.9 | MDP-1 | D-047 (Proposed) |
| G-C9 | Metric III proxy: per-frame `detectPose` time (a lower bound) | NFR1, SM-III | D-061; `docs/TRIAL_PROTOCOL.md` §4 |
| G-C10 | Operational definitions of metrics I (tracked at a detection rate ≥ 90 %), IV (the needed direction from the 0.6/0.9 thresholds) and V (the mean of 8 items) | SM-I, SM-IV, SM-V | D-061; `scripts/evaluate_web_agent.py` l.19-22; `docs/TRIAL_PROTOCOL.md` §5 (all TBD) |
| G-C11 | Missing data: tracking loss longer than 8 s becomes a miss; unmeasured quality scores 0 in the reward | FR3, M-3, CH-I | `exercise.js` l.175-177 with `main.js` l.609; D-034 (missing = 0); `docs/REWARD_RESEARCH.md` §4.1 d |
| G-C12 | Exploration: training ε0 = 0.9 with a factor 0.9999 (a Tsiakas reading); online ε = 0.05. Planning n = 100 from Fig. 4 | DQ-3, DQ-4 | D-038, D-039, D-047 (Proposed); Q-15 |
| G-C13 | A quit is an explicit End or Finish. A safety stop would be truncated, not terminal (no safety-stop rule exists) | FT-5, MDP-4 | D-030 (Proposed), Q-16 |
| G-C14 | Functional test 3 ("decreases the difficulty") is read as satisfied by "never harder after a low set" | FT-3 | D-048 (Proposed) |
| G-C15 | The agent learns from the **executed** (gated) action, not the proposed one | M-4, MDP-4 | D-037 (Proposed), Q-6 |

### 3.4 (d) Proposed algorithmic improvements (none adopted)

| ID | Proposal | Addresses | Status / evidence |
|---|---|---|---|
| G-D1 | Add to the state: the set index, a fatigue proxy from time per repetition (r between latent fatigue and time per repetition from 0.087 to 0.902), the previous performance level, or a profile estimate | G-B1 | D-070, D-075 (Proposed). [EVIDENCE: ALG-001 Cycle 2 pending] |
| G-D2 | Course-boundary fix in pre-training: make the last session terminal, or bootstrap from a fresh start state | G-A8, G-B2 | D-073 (Proposed; needs a regenerated prior) |
| G-D3 | Alternative Dyna-Q models (all-outcomes / empirical distribution) and planning budgets 0-100; online model seeding | G-B3, DQ-4 | ALG-003 scope. [EVIDENCE: ALG-003 pending] |
| G-D4 | Reward strategies C1 (difficulty-weighted), C2 (gated improvement), C3 (safe progression), C4 (potential shaping, a control) | G-B6, CH-III | D-063, D-064 (Proposed; DEV-009 not reviewed); Phase 4 needs approval |
| G-D5 | A safety constraint for repeated LOW sets ("struggle guard") | FT-3, CH-II | D-047 "Open" item; not designed |
| G-D6 | A committed runner-level Python/JS golden session trace | M-4 | D-074 (Proposed) |
| G-D7 | Sensitivity variants of metric IV, reported next to the original and never replacing it | SM-IV, G-B10 | ALG-003E PLAN §4.6. [EVIDENCE: ALG-003E pending] |
| G-D8 | A simulator in which the chosen difficulty influences future ability | G-C7, CH-II | `AMIT.md` §11 item 8; Phase 5, outside the current program |
| G-D9 | Regenerate the web-agent evaluation now that the change cost is charged consistently in Model A | G-A1 | `AMIT.md` §11 item 3 |

### 3.5 (e) Clinical validation requirements (all TBD, requires validation)

| ID | Item requiring a qualified professional | Current [SIM]/app value | Affects |
|---|---|---|---|
| G-E1 | Difficulty levels and physical values; whether a larger angle is always harder; the start level | 30-150°, ±5/10/15°, 3/5/7/10 repetitions; start (2,1,1) | MDP-1, MDP-2 |
| G-E2 | Accuracy thresholds used by Model B, the guards, the challenge band, the rule baseline and metric IV | 0.6 and 0.9 | M-5, MDP-1, MDP-3, SM-IV |
| G-E3 | Compensation thresholds; the normal scapulohumeral rhythm caveat | lean 5°/20°, hike 0.10/0.30 shoulder widths | M-3 |
| G-E4 | Exercise timing: hold, miss timeout, return safety net, rest, sets per session, calibration hold | 0.6 s, 8 s, 5 s, 30 s, 5 sets, 1.5 s (arm below 30°) | FR3, G-C1 |
| G-E5 | Reward weights, quit penalty, change cost, time thresholds | 1/1/1/1, b 1, P 5, c 0.25, 4 s/12 s | MDP-3 |
| G-E6 | Whether online exploration (ε = 0.05) on patients is acceptable | 0.05 | DQ-3 |
| G-E7 | Whether "never harder after a low set / never easier after a high set" is clinically right, and whether repeated misses must force an easier level | D-048, D-055 | FT-3, M-5 |
| G-E8 | The trial protocol: goniometer landmarks, the examiner, consent, stopping rules | TBD in `docs/TRIAL_PROTOCOL.md` §1-2 | SM-II, EV-1 |
| G-E9 | Clock geometry: centre (shoulder vs chest), plane, the side for each arm, the zone definition | D1 | M-1, FT-1 |
| G-E10 | Pain and discomfort input. It is absent from the spec's metric list and from the system; Tsiakas uses pain | none | CH-II, MDP-1 |
| G-E11 | The simulator profiles are not clinical populations and must not be presented as such | six profiles | CH-II, CH-IV, EV-2 |

### 3.6 Ambiguities in the specification itself

| ID | Spec location | Ambiguity | How the implementation resolved it (interpretation) |
|---|---|---|---|
| S-1 | §4.3 ("next training cycle"), Fig. 4 ("next attempt"), §4.10 test 3 ("several times") | The decision step is undefined: attempt, set or session | Per set (G-C1) |
| S-2 | §4.4.1 vs EQ8 | The state "represents the user's current condition", but EQ8 holds only exercise parameters | A difficulty-only state (Model A). Model B adds one performance observation |
| S-3 | §4.4.1 | "repetitions required during the exercise session" vs adaptation within a session | Repetitions per set (Q-13 open) |
| S-4 | FR2 | An angle from shoulder, elbow and wrist cannot be a shoulder elevation angle without a trunk reference; no plane or unit is given | Shoulder-hip-wrist, 2-D (G-C4) |
| S-5 | §4.4.3 | The accuracy reward peaks at "accurate but effortful", and quality at "effortful but controlled", but no effort signal, scale or weight is defined. "Appropriate reward" (test 2) is undefined | Challenge band on the hit rate (D-050); compensation as quality (D-049) |
| S-6 | §4.4.4 | Transitions are "determined according to the user's performance ... and the reward", which mixes the policy with the dynamics | Deterministic difficulty transition and a stochastic outcome (D-022) |
| S-7 | §4.5 | α and γ exist only as equation objects, and the planning count only in Fig. 4. §4.4 points to "Section 3.5" (stale), and §4.5 ends with "is illustrated in" | Values taken from EQ15, EQ17 and Fig. 4 (`docs/RESEARCH_NOTES.md` F-13, F-15) |
| S-8 | §4.5 | ε-greedy is named without a value or schedule; the initial difficulty and Q initialisation are unspecified | G-C3, G-C12 |
| S-9 | §4.10 test 1 | "Number 3" is reachable only by the right arm in a mirrored half-clock; the left arm's equivalent is 9 | `hourToElevation` maps 3 (right) and 9 (left) to 90° |
| S-10 | §4.10 test 5 | How the "Quit State" is detected (explicit or inferred) is not stated | Explicit End or Finish only (G-C13) |
| S-11 | §4.9 I, III | "Correctly detect", "tested scenarios" and "movement to feedback" have no measurement method | G-C9, G-C10 |
| S-12 | §4.9 IV | "Appropriate adjustment" and "cases ... requiring a change" are undefined | The thresholds 0.6/0.9 shared with the rule (G-B10) |
| S-13 | §4.10 test 3 | "Several times" is not quantified; "decreases accordingly" leaves open whether KEEP is acceptable | A single low set triggers the guard; KEEP is allowed (G-C14) |
| S-14 | §4.10 stage 2 | "Convergence rate toward a stable policy" has no criterion | Learning curves and the policy-change fraction (`docs/EXPERIMENTS.md` §5) |
| S-15 | §4.4.2, §4.4.4 | Safety is argued from single-step actions; no independent safety layer, pain input or hard limits are defined | An independent safety gate as a project rule (D-010 Preliminary) |
| S-16 | §4.9 V | The questionnaire is not given | Draft in `docs/TRIAL_PROTOCOL.md` §5 |

## 4. Items that cannot be verified without hardware or participants

None of these can be settled by simulation or unit tests. The tooling exists (D-061) and the procedure is
`docs/TRIAL_PROTOCOL.md`. Nothing has been measured yet.

| Item | What is needed to verify it | Protocol section / tool | Open TBDs that block it |
|---|---|---|---|
| SM-I detection ≥ 80 % (also FR1, NFR2, CH-I) | Five participants × lighting scenarios (Normal, Dim, Backlit) on the trial phone. The detection rate per session and capture comes from the exported CSV | `docs/TRIAL_PROTOCOL.md` §3.1-3.2, §4; `scripts/analyze_trial.py` | Definition "tracked at ≥ 90 % of frames" (advisor); camera-quality variation is not in the protocol (one phone); clothing and occlusion are not in the protocol |
| SM-II angle error < 10° (also FR2, NFR2, FT-1) | 16 captures per participant: 5 positions × 2 arms under Normal light, plus 3 positions × 2 extra lighting conditions; a goniometer reading by a trained examiner | §3.1; Settings → Accuracy test; `analyze_trial.py` | Examiner and landmarks; the plane of the reference (abduction) vs the app's 2-D frontal angle (G-C4); consent |
| SM-III response < 100 ms (also NFR1) | The mean per-frame processing time from session and capture CSVs. For the full movement-to-feedback delay, an external measurement such as high-speed video | §4 and its limitation paragraph | Whether the lower-bound proxy is accepted, or a video check is required (TBD) |
| SM-V physiotherapist ≥ 4/5 (also NFR3) | The supervising physiotherapist sees the patient flow, the decision view and demo mode, then fills in the 8-item questionnaire | §5 | Approval of the questionnaire items and the scoring rule (item mean) |
| EV-1 stage 1 (adaptation during real sessions) | One or two full sessions per participant; export the decisions and level carry-over | §3.2 | Trial accounts; consent rules |
| NFR6 and the bug fixes on devices | Android and iOS test pass: background/foreground, camera taken by another app, offline save, ending on the rest screen | `AMIT.md` §9, §11 item 4 | none (owner task) |
| FT-5 implicit quit | Observe what happens when a participant closes the app mid-session | G-A9 | DR-G2 |
| SM-IV on real users | Not planned. The spec's metric IV is evaluated in simulation (`docs/TRIAL_PROTOCOL.md` intro). With healthy participants it would need an agreed definition of "change required" | n/a | DR-G4 |

Reporting rule (from `docs/TRIAL_PROTOCOL.md` §6): report every result, including metrics that are not
met.

## 5. Evidence placeholders and the Phase 1 results already available

### 5.1 Phase 1 (ALG-001): results already used in section 2
Status at drafting time:
- Part 1 of `ALGORITHM_AUDIT.md` exists as a draft. Its status and review markers (`PHASE1_STATUS`,
  `PHASE1_REVIEW`) are not yet filled in.
- Review Cycle 1 returned CHANGES_REQUIRED for wording and evidence strength only (R-1..R-4, R-6). It
  confirmed the mathematics independently and found no new bug (`workflow/tasks/ALG-001/REVIEW.md`).
- Cycle 2, the isolated state-representation experiment (D-075), is in progress.

Phase 1 results used above:
- The formulation is internally consistent: 326 and 978 valid pairs, masks, gate, and TD targets
  (terminal, truncated, D-052) all check out, and Python and JS agree (`ALGORITHM_AUDIT.md` §1.5, §1.8).
  Rows: MDP-1, MDP-2, MDP-4, M-4.
- Not Markov with respect to the simulator, so it is classified as a POMDP approximation (D-068). Rows:
  MDP-1, MDP-4, CH-II, G-B1.
- Reference MDPs R1-R4 (Q-Learning and Dyna-Q recover Q*; last-observation bias; aliasing cost; D-052
  value). Rows: DQ-1, DQ-2, DQ-4.
- Bugs F-6 (fixed) and F-9 (deferred); limitations F-1..F-5, F-7, F-8, F-13..F-16, R-6, R-12. Rows:
  G-A7, G-A8, G-B1..G-B5, G-B9, G-B11, G-B12.

Wording note for the Orchestrator:
- When ALG-001's corrections land, recheck the rows that quote D-068 or the R3 reference MDP. R-1 asks
  that "Q-Learning on the aliased state is suboptimal" be phrased as an enumeration result, and R-6 that
  the fixed-point statement be hedged.
- The draft already words G-B1 as "a POMDP approximation" without a convergence claim.

### 5.2 Placeholders to fill in

| Marker | Rows | What fills it |
|---|---|---|
| `[EVIDENCE: ALG-001 Cycle 2 (D-075) pending]` (also written `[EVIDENCE: ALG-001 Cycle 2 pending]`) | MDP-1, MDP-4, CH-IV, G-D1 | Results of arms B0, Bt, BF, BH, BO (oracle), B0-term and B0-true; the verdict by the pre-registered rule; adopting a representation remains academic decision DR-8 |
| `[EVIDENCE: ALG-002 pending]` | M-4, DQ-1, DQ-2, DQ-3, FR6, EV-2, G-B4, G-B7, G-B11 | Bellman-update audit, independent oracle, reference-environment measurements (Q error, policy agreement, coverage, initialisation, exploration), whether the hyperparameters are justified, and the R-12 diagnosis |
| `[EVIDENCE: ALG-003 pending]` | M-4, DQ-4, FR6, EV-2, G-B3, G-D3 | Correctness of Dyna-Q, planning budgets 0, 1, 5, 10, 20, 50 and 100, last-observation vs empirical model, model bias, whether Dyna-Q beats Q-Learning under fair conditions, and Q-table/model persistence isolation (patient, arm, session) |
| `[EVIDENCE: ALG-003E pending]` | NFR5, CH-II, CH-IV, SM-IV, FT-3, G-B8, G-B10, G-B11, G-C7, G-D7 | Root-cause attribution of 0.68 vs 0.9 and of advanced = 0.01 (ablations, propositions M1-M5); labelled metric-IV sensitivity variants; the share of easier actions after LOW sets for the deployed prior (FT-3); profile audit (`docs/EVALUATION_ROOT_CAUSES.md`, `docs/PROFILE_AUDIT.md`) |
| Phase 4 (not started, needs explicit owner approval) | MDP-3, CH-III, G-B6, G-D4 | Reward audit. Until then, the rows cite D-063 and `docs/REWARD_RESEARCH.md` only |
| Stage-1 trial (not scheduled) | SM-I, SM-II, SM-III, SM-V, EV-1, FR1, FR2, NFR1-NFR3, FT-1 | `analyze_trial.py` output and the questionnaire |

---

*End of the SPEC_IMPLEMENTATION_GAP.md draft. The sections below are workflow-only.*

## 6. Decisions required (human approval)

None of these is decided by this plan. Most already exist as open questions elsewhere; the IDs here are
local to GAP-001.

| ID | Question | Options | Planner recommendation | Type |
|---|---|---|---|---|
| DR-G1 | Model B is deployed in the app but is "pending academic approval" (CLAUDE.md §3, D-008, D-047 Proposed). How should the gap document present it? | (a) as "Implemented differently, pending approval" (as drafted); (b) obtain the advisor's approval first | (a) until the advisor decides; do not describe Model B as approved | architectural / academic |
| DR-G2 | G-A9: closing the app mid-session saves nothing and learns no quit. Is this a bug, or an accepted limitation of FT-5? | (a) a bug: open a task to record a quit or save on `pagehide`; (b) an accepted limitation, documented | Owner decision. The planner does not classify it | architectural (FT-5 semantics) |
| DR-G3 | Functional test 3: is "never harder after a low set" (KEEP allowed) enough, or must repeated misses force an easier level? | (a) keep D-048 as is; (b) a struggle guard (G-D5); (c) leave it to the agent | Ask the physiotherapist or advisor; no recommendation on the clinical content | clinical |
| DR-G4 | The operational definition of metric IV ("requiring a change", "appropriate") | (a) keep the existing thresholds-based definition as primary (per the ALG-003E DR-1 gate) and add labelled sensitivity variants; (b) an advisor-defined alternative | (a) until the advisor defines it; never replace the primary number | mathematical / evaluation |
| DR-G5 | Metric I definition ("tracked" at a detection rate ≥ 90 %) and metric III proxy acceptance | Accept as interpretation / redefine / add a video measurement | Advisor decision before the trial | evaluation |
| DR-G6 | Should the trial protocol add camera-quality and clothing conditions (spec §4.9 I and §4.8 I name them)? | Add them / document them as not covered | Owner/advisor decision; the protocol currently covers lighting only | evaluation |
| DR-G7 | Should the root document also list the internal architecture difference (the runtime adaptation is a JS port that runs in the browser; Python is offline training and reference), even though the spec names no technology? | Include it as an informational note / omit it | Include it as a note in §1.2 (already reflected in the sources table) | documentation |

## 7. Acceptance criteria (for publishing SPEC_IMPLEMENTATION_GAP.md)

- AC-1: Every requirement listed in the GAP-001 handoff has exactly one row in the master table:
  §4.3.1-§4.3.5 (M-1..M-5); §4.4.1-§4.4.4 (MDP-1..MDP-4); α, γ, ε and planning (DQ-1..DQ-4); FR1-FR6;
  NFR1-NFR6; §4.8 I-IV (CH-I..CH-IV); §4.9 I-V (SM-I..SM-V); §4.10 stage 1 and 2 (EV-1, EV-2); and
  tests 1-5 (FT-1..FT-5). That is 41 rows.
- AC-2: Every row has all nine columns filled. An empty evidence cell is written as "not measured" or
  as an `[EVIDENCE: ...]` marker.
- AC-3: Every status is one of the six legend values, optionally with a qualifier.
- AC-4: Every file or line reference in the table resolves in the working tree. Every quoted number
  matches its cited source document exactly.
- AC-5: Every difference or issue named in a row is classified in section 3 into exactly one of the
  classes (a)-(e). Every G-/S-/DR- ID used in section 2 is defined in section 3 or 6.
- AC-6: No clinical claim and no invented evidence. Every [SIM] value is labelled as needing
  validation. G-A9 is presented as a code-reading observation pending classification. G-B6 is labelled
  as arithmetic, not a measurement.
- AC-7: Spec ambiguities are listed (§3.6), including the two named in the handoff: the §4.4.3 accuracy
  reward peaking at effortful success, and the undefined "requiring a change" of §4.9 IV.
- AC-8: Section 4 lists metrics I, II, III and V, stage 1, and the device-level items, each with what is
  needed and the protocol section.
- AC-9: Section 5 lists every placeholder, uses the Phase 1 results, and states the Phase 1 review status
  honestly.
- AC-10: Sections 0 and 6-10 of this PLAN.md are not copied into the root document.

## 8. Test strategy (for the independent reviewer)

- No code changes, so no new unit tests are required.
- Verification by reading:
  1. Check each row against `references/extracted/final_project_official.txt` (quote accuracy) and the
     cited code lines.
  2. Re-derive the G-B6 arithmetic from `docs/js/model/model_a.js` and `docs/js/reward.js`.
  3. Confirm the G-A9 grep.
  4. Confirm that `shoulderElevation` uses the hip (FR2).
  5. Confirm that the D-048 guard leaves KEEP permitted (FT-3).
  6. Confirm that the latency covers `detectPose` only (SM-III).
- Optional: the reviewer may add a read-only check under `tests/review/` that every relative file path
  in SPEC_IMPLEMENTATION_GAP.md exists. This would be the reviewer's own file, not a requirement.

## 9. Deferred (out of scope)

- Any fix for G-A8..G-A11 or for an item in section 3. Each needs its own task.
- Running the stage-1 trial; Phase 4 (reward) and Phase 5 (simulator).
- Reconciling the older project documents that still cite the old §3.x numbering. The Orchestrator may
  note this for a documentation task.
- A traceability matrix from requirements to tests, beyond the test names cited here.

## 10. Handoff prompts

### Developer handoff prompt
```
Task ID: GAP-001
Not applicable: GAP-001 is a documentation task. The Orchestrator publishes sections 1-5 of
workflow/tasks/GAP-001/PLAN.md as SPEC_IMPLEMENTATION_GAP.md (project root) and fills in the
[EVIDENCE: ...] markers as ALG-001 Cycle 2, ALG-002, ALG-003 and ALG-003E close. No developer run is
planned. If DR-G2 is decided as "bug", open a new task for it; do not fix it under GAP-001.
```

### Reviewer handoff prompt
```
Task ID: GAP-001 (review of SPEC_IMPLEMENTATION_GAP.md)
Input files: SPEC_IMPLEMENTATION_GAP.md (project root, published from
  workflow/tasks/GAP-001/PLAN.md sections 1-5); references/extracted/final_project_official.txt and
  final_project_official_equations.txt; references/extracted/project_specification.txt;
  ALGORITHM_AUDIT.md; docs/DECISIONS.md; docs/MDP_DESIGN.md; docs/WEB_AGENT_EVALUATION.md;
  docs/TRIAL_PROTOCOL.md; docs/EXPERIMENTS.md; docs/REWARD_RESEARCH.md; AMIT.md;
  docs/js/{geometry,pose,exercise,difficulty,session,learner,rl,reward,metrics,quality,main}.js;
  docs/js/model/model_a.js; scripts/evaluate_web_agent.py; scripts/analyze_trial.py;
  backend/** as cited; workflow/tasks/ALG-00*/ records.
Approved decisions: only the Approved entries of docs/DECISIONS.md (D-016..D-019, D-045 tool,
  D-057..D-061 owner-approved UI/tooling). Everything else (D-006..D-012 Preliminary, D-020+ Proposed)
  must appear as Preliminary or Proposed, never as approved.
Expected outputs: workflow/tasks/GAP-001/REVIEW.md with verdict APPROVED / CHANGES_REQUIRED /
  BLOCKED; optional read-only checks in tests/review/.
Scope restrictions: read-only except for your own files; do not edit the gap document; no live
  Firebase; do not run long trainings.
Acceptance criteria: AC-1..AC-10 of workflow/tasks/GAP-001/PLAN.md §7.
Instructions:
  1. Verify that the 41 rows exist and that each spec quote or paraphrase is faithful (AC-1, AC-2).
  2. Spot-check at least 20 file/line references and every quoted number against its source (AC-4).
  3. Re-derive G-B6 independently from model_a.js and reward.js.
  4. Confirm these code facts:
     - the hip-based angle (geometry.js l.33-37);
     - one target per set (main.js l.465);
     - KEEP permitted after a LOW set (learner.js l.55-59);
     - latency = detectPose only (main.js l.496-498);
     - no unload handler in docs/js (G-A9);
     - a tracking loss over 8 s becomes a miss (exercise.js l.175-177 with main.js l.609).
  5. Check that no row presents a [SIM] value as clinical, Model B as approved, or a hypothesis from
     ALG-003E PLAN §3.3-3.5 as a result (AC-6).
  6. Check that every difference is classified exactly once (AC-5) and that the spec ambiguities include
     §4.4.3 and §4.9 IV (AC-7).
  7. Report missing requirements, misclassifications and any stale numbers (for example ALG-001
     wording after its Cycle 2 corrections).
```
