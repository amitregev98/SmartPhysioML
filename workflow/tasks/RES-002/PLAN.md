# RES-002: Plan

Author: Planner · Revision: 1 · Date: 2026-12-04

Documentation-only task. The Developer applies the documentation changes in §4;
the Reviewer checks them against the sources. No code.

### Label legend (used throughout this plan and to be used in `docs/`)

| Tag | Meaning |
|-----|---------|
| **[REQ]** | (1) ORIGINAL REQUIREMENT. Cites the spec section, equation (EQ) or figure. |
| **[EVID]** | (2) VERIFIED ACADEMIC EVIDENCE. Tsiakas et al. 2015, section and PDF page, read by the Planner. |
| **[PROP]** | (3) ENGINEERING PROPOSAL. Not approved. |
| **[SIM]** | (4) SIMULATION-ONLY ASSUMPTION. Not clinically approved, never presented as such. |
| **[APPROVAL]** | (5) REQUIRES ACADEMIC OR CLINICAL APPROVAL. Stays `TBD, requires validation`. |

**Citation conventions.** "Spec" means `FINAL PROJECT.docx` (official, newer;
extracted to `references/extracted/final_project_official.txt`). Its section
numbers are used; the older numbering in `references/project_specification.docx`
is the same minus one chapter for the engineering part (official §4.x = older
§3.x; official §3.1–3.4 = older §2.4.3–2.4.6). EQ1–EQ17 are from
`final_project_official_equations.txt` (identical in both versions).
Figures use the official numbering (Fig. 2 architecture, Fig. 3 MDP, Fig. 4 Dyna-Q).
"Tsiakas" = `references/tsiakas_2015.pdf`, pages are PDF pages 1–8.
"Interview line N" = `references/extracted/physiotherapist_interview.txt`,
a clinician's opinion (domain input), **not** a validated threshold.

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/RES-002/TASK.md`, DEV-002/003/004 `TASK.md` | Yes | Scope and downstream needs. |
| `references/extracted/final_project_official.txt` | Yes, full | Current wording. |
| `references/extracted/project_specification.txt` | Yes, full | Older revision; compared line by line in content. |
| `references/extracted/*_equations.txt` | Yes | 17 equations, identical in both versions. Linearised by the Orchestrator; the Planner cannot open the `.docx` to cross-check. |
| `media/spec_official/image1–6.png`, `image7.svg` | Yes, all | See §2.3. |
| `media/spec_local/image1–5.png`, `image6.svg` | Yes, all | Same figures as official minus the new MediaPipe mock-up. SVGs are textually identical. |
| `references/extracted/physiotherapist_interview.txt` | Yes, full (Hebrew) | Interview dated 21.4.2026. Domain input only. |
| `references/notebooklm_mdp_research.txt` | Yes, full | Proposals; several claims checked against Tsiakas (see F-13). |
| `references/tsiakas_2015.pdf` | Yes, all 8 pages | Text and tables read. |
| `final project presentaion.pptx` | **No** | Cannot be extracted by the Planner. Not reviewed. |
| `docs/MDP_DESIGN.md`, `RESEARCH_NOTES.md`, `DECISIONS.md`, `ROADMAP.md`, `CLAUDE.md`, `workflow/STATUS.md`, `workflow/TASKS.md` | Yes | Baseline to update. |
| `backend/**`, `tests/**` | Listed | Only package stubs exist; no MDP code yet. |

## 2. Requirements and findings

### 2.1 Requirements this task relies on

| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | State = (target_angle, target_zone_size, repetitions_level) | Spec §4.4.1, EQ8 | [REQ] |
| R-2 | Each action changes one dimension by one level; increase, decrease or keep | Spec §4.4.2, §4.4.4; Fig. 3 | [REQ] |
| R-3 | Harder = larger target angle, smaller zone, more repetitions; easier = the opposite | Spec §4.4.4 (paragraphs 4–5) | [REQ] |
| R-4 | Transition model T = P(s' given s, a) | Spec §4.4.4, EQ10 | [REQ] |
| R-5 | Reward = Accuracy + Movement Quality + Time + Completion − Quit Penalty; too easy → r ≈ 0, optimal → r > 0, too hard → r < 0 | Spec §4.4.3, EQ9; Fig. 4 | [REQ] (definition of components: [APPROVAL]) |
| R-6 | Q-Learning update; α = 0.1; γ = 0.9; ε-greedy; planning steps after each real interaction | Spec §3.3, §4.5, EQ1, EQ15, EQ17 | [REQ] |
| R-7 | 100 simulated (planning) updates per real update | Spec Fig. 4 only (not in the text) | [REQ] (figure-level) |
| R-8 | Terminal states: Goal ("Session complete"), Quit ("User stopped early") | Spec Fig. 4; §4.10 tests 4–5 | [REQ] |
| R-9 | Performance metrics: target accuracy, movement quality, completion time, completion status | Spec §4.3.3, FR4 | [REQ] |
| R-10 | Dyna-Q evaluated in a computer simulation (learning, adaptation, convergence) | Spec §4.10 | [REQ] |
| R-11 | Personalised policy per user over the rehabilitation programme | Spec §4.5 (last paragraph), NFR5 | [REQ] |
| R-12 | Simulation-only example configuration: angles 30/60/90/120/150°, tolerances 5/10/15°, reps 3/5/7/10; clock-face and anatomical angles not interchangeable; Model B experimental | Milestone brief (DEV-002 TASK.md) | [SIM] |
| R-13 | Independent safety constraints with final say | CLAUDE.md §3; D-010 (Preliminary) | [PROP] (**not in the spec**) |

### 2.2 Analysis (the core of RES-002)

**F-1 State representation.**
- Model A = R-1 exactly [REQ]. The code names `target_angle_level`,
  `target_zone_level`, `repetitions_level` are level indices for these three
  quantities [PROP].
- Inconsistency in the spec: §4.4.1 says the state "represents the user's
  current condition", but EQ8 contains only exercise parameters. The state is a
  *difficulty configuration*, not a patient condition [PROP, analysis].
- `target_angle`: §4.4.1 says "each position on the clock corresponds to a
  different shoulder angle" but defines no mapping, plane of motion or unit.
  Fig. 1 (new mock-up) shows "Target: 1–2 o'clock" next to "Shoulder angle 128°";
  it is an illustration, not a requirement. Treat clock positions and anatomical
  angles as distinct quantities [APPROVAL]. Simulation values 30–150° are [SIM].
- `target_zone_size`: unit is not defined (pixels, cm or degrees). The milestone
  uses an angular tolerance [SIM]. Interview line 46 describes a different
  progression (enlarging the *clock radius* in a resistance-band variant); that
  would be a different dimension and is not in the spec [APPROVAL].
- `repetitions_level`: the spec says "number of repetitions required during the
  exercise *session*" (§4.4.1), while D-006 adapts *per set*. Whether repetitions
  are per set or per session is open [APPROVAL].

**F-2 Action space.**
- R-2 [REQ]. "Increase, decrease or keep for each dimension" gives three
  identical keeps; merging them gives |A| = 7 (KEEP + 6) [PROP, consistent with REQ].
- Fig. 4 lists only ↑/↓ per dimension (no keep); Fig. 3 and §4.4.4 include
  "maintain". Minor figure inconsistency; the text wins [REQ].
- Naming hazard: per R-3, INCREASE_ZONE makes the exercise *easier*. Action names
  refer to the physical quantity; the "harder" direction per dimension must be
  explicit in configuration [PROP].
- Whether a larger angle is always harder (monotonic difficulty) is a clinical
  assumption [APPROVAL].

**F-3 Transition model.**
- R-4 [REQ]; Tsiakas defines T the same way, as part of the 5-tuple {S, A, R, T, γ}
  (Tsiakas §3, p.2) [EVID].
- With Model A, the next difficulty is a deterministic function of (s, a).
  The only stochastic part of P(s' given s, a) is whether the episode ends (goal or
  quit); performance enters through the reward, not the state [PROP, analysis].
- Spec §4.4.4 ("transitions ... are determined according to the user's
  performance ... and the reward") mixes the *policy* (which action the agent
  picks given performance) with the *dynamics*. Proposal: keep a deterministic
  difficulty transition separate from the stochastic patient outcome
  (observations, termination) [PROP]. This is the split DEV-003/DEV-004 need.
- In Tsiakas the state includes patient features, so transitions are genuinely
  stochastic and were simulated with hand-defined probability tables
  (Tsiakas §5, pp.4–6, Tables 2–6) [EVID].

**F-4 Markov property limitations.**
- Under Model A, outcomes for the same (s, a) depend on hidden history: reps
  already done in the session, fatigue, pain, day-to-day variation and long-term
  improvement. Relative to Model A the process is partially observable and
  non-stationary [PROP, analysis]. The spec acknowledges fatigue, pain and
  day-to-day variability only as a sim-to-real challenge (§4.8 II) [REQ].
- Tsiakas puts patient-side features in the state: exercise correctness,
  duration (time units), facial pain detection, NRS-11 pain report, report age,
  quit signal (Tsiakas §4.2, pp.3–4; Table 1, p.4) [EVID]. Tsiakas §2 (p.2)
  mentions that other systems used a POMDP with fatigue levels; that is a
  secondary citation, not verified by us.
- Options: accept Model A as a documented approximation, or Model B. Choosing
  is an academic-model decision [APPROVAL].

**F-5 Decision-step granularity.**
- The spec does not define the step. Evidence is mixed: §4.3 "carried forward
  to the next training cycle"; Fig. 4 loop labelled "next attempt" after a
  "User attempt"; §4.10 test 3 "misses the target several times → decreases
  difficulty" [REQ, ambiguous].
- Adapting per attempt is incoherent with `repetitions_level` in the state
  (the required repetition count would change after every repetition). Per set
  (a block of repetitions at fixed difficulty) is the most coherent reading,
  i.e. keep D-006 [PROP]. Confirmation needed [APPROVAL].
- Tsiakas acts per exercise execution within a session (Tsiakas §4.1, p.3)
  [EVID]; it does **not** discuss set-level aggregation. NotebookLM §6 claims
  Tsiakas and Santello support set-level adaptation; that claim is not
  supported by what we read in Tsiakas, and Santello is not available (F-13).

**F-6 Episode semantics and terminal states.**
- Episode = one session ending in Goal (session complete) or Quit (user stopped
  early) [REQ: Fig. 4, §4.10 tests 4–5, EQ9 completion/quit terms]. Tsiakas uses
  the same structure: a session runs until a final state, which is either a goal
  state (whole set of exercises completed) or a quit state (Tsiakas §4.1, p.3)
  [EVID].
- Proposal [PROP]: session = sequence of sets; one decision at the end of each
  non-final set; outcome kinds CONTINUE, SESSION_COMPLETED, EARLY_TERMINATION.
  A stop imposed by the safety layer is recorded with a different reason from a
  patient quit, so a future Quit Penalty is not applied to safety stops.
  A step limit in simulation is a truncation, not a terminal state.
- Sets per session: not specified anywhere [SIM] for simulation, [APPROVAL] for real use.
- R-11 implies the Q-table persists per patient across sessions [REQ, interpreted];
  whether difficulty carries over between sessions is open [APPROVAL].

**F-7 Model A (original).** Model A is the spec's model (R-1, R-2, R-4, R-5) [REQ].
|S_A| = 5 × 3 × 4 = 60 states with the simulation configuration [SIM]; 7 actions.

**F-8 Model B (proposed).**
- Model B does **not** appear in either spec version. It comes from the DEV-001
  brief and NotebookLM §7 [PROP]; it remains experimental and is not
  implemented in this milestone [APPROVAL].
- Candidate proxies: fatigue, recent performance, or a pain/discomfort report.
  Tsiakas uses pain (detected and self-reported), not fatigue (Tsiakas §4.2)
  [EVID]. The physiotherapist said that working while tired is where the body
  improves most, and that the key is telling "hard" apart from "painful"
  (interview line 50). So a fatigue proxy is not obviously a "reduce
  difficulty" signal. Which proxy to use is [APPROVAL].
- NotebookLM's "20% drop in peak angular velocity" fatigue proxy has no source
  and must not be used as a threshold.

**F-9 Patient performance observations.**
- Required metrics R-9 [REQ]; quit detection (§4.10 test 5) [REQ]. Units,
  per-set aggregation and the movement-quality definition are unspecified
  [APPROVAL].
- Pain is not in the spec's metric list. Tsiakas observes pain (§4.2) [EVID];
  the interviewee uses a 0–10 pain scale (interview line 40). Whether the system
  may ask for a pain rating is [APPROVAL].

**F-10 Reward function requirements (analysis only; out of scope).**
- R-5 [REQ]. EQ9 is an unweighted sum; components are only qualitative; the
  Accuracy and Movement Quality rewards are non-monotonic ("accurate but
  effortful" is best), which requires an effort signal the spec does not define
  [PROP, analysis]. Weights, scales and functions are [APPROVAL].
- Tsiakas' reward is different: R = 10 on success, −100 on quit,
  e^level · N(time; 3, 2) otherwise (Tsiakas §4.4, p.4) [EVID]. The spec's
  reward is the project's own design, not taken from Tsiakas.
- Circularity risk: the simulator must not be shaped so that a particular reward
  or policy succeeds [PROP].

**F-11 Cold-start behaviour.**
- Not specified in the spec: initial difficulty, Q initialisation and ε
  schedule are missing [REQ gap].
- Tsiakas: every session starts from the same start state with all features
  zero; ε starts at 0.9 and decreases by 0.01% after each successful session;
  Q and Model are initialised for all (s, a) (Tsiakas §6, p.6; Fig. 2, p.3) [EVID].
- Interview: progression must be controlled and not start at too high an
  intensity; post-surgical protocols apply (lines 10, 30) [APPROVAL].
- Proposal: the initial difficulty is an explicit input (set by a clinician in
  real use; configured in simulation) [PROP]/[SIM]. High exploration such as
  ε = 0.9 on real patients is acceptable only behind the safety layer [APPROVAL].

**F-12 Safety constraints.**
- The spec justifies single-step actions as "gradual and safe" (§4.4.2, §4.4.4)
  [REQ] but defines **no** independent safety layer, pain input or hard limits.
  The independent layer is a project rule (CLAUDE.md §3, D-010) [PROP].
- Tsiakas handles safety inside the learned policy (lower difficulty on pain,
  ask for a pain report) and through the large quit penalty (Tsiakas §4.3–4.4,
  p.4) [EVID]. This contrasts with our hard-constraint layer.
- Interview: gradual progression is the most important thing; skipping it is
  "the most serious mistake" (line 13); imprecise angles "can't harm as much as
  they can fail to help" (line 14); pain 3–4 is acceptable, 7–8 means reducing
  intensity (line 40); stop when very painful (line 48). These are clinician
  statements, not validated thresholds [APPROVAL].
- Interface proposal for DEV-003: see §4.3 [PROP]/[SIM].

**F-13 Dyna-Q model and planning requirements.**
- R-6, R-7 [REQ]. Tsiakas: γ = 0.9, N = 100 planning steps, ε-greedy with decay,
  30 000 simulated interactions; evaluated by number of quits and average
  discounted reward per 1000 sessions (Tsiakas §6, pp.6–7) [EVID]. Planning samples
  only previously visited (s, a) pairs (Tsiakas §3, p.3) [EVID]. The model update
  in Tsiakas Fig. 2 is `Model(s,a) ← s', r` "assuming deterministic environment"
  (p.3) [EVID].
- **No learning-rate value was found in Tsiakas.** Spec §4.5 cites Tsiakas for the
  configuration paragraph, but α = 0.1 is the spec's own value [REQ], not
  verified evidence.
- Patient outcomes are stochastic and non-stationary, so a deterministic
  last-outcome model can mislead planning; 100 planning updates per real step
  amplify model error when there are few real sets [PROP, analysis, later task].
- With Model A, the learned model's useful content is mostly the reward and
  termination distribution, because difficulty transitions are deterministic [PROP].

**F-14 NotebookLM claims checked.** Its ReADAPT summary (state features, actions,
reward 10 / −100 / e^level·N(time;3,2)) matches Tsiakas §4.2–4.4 [EVID]. Unsupported:
the set-level claim (F-5), "clinical literature confirms ..." (§7, no source), the
20% velocity threshold (F-8). It also cites the older spec numbering (§3.4).

**F-15 Spec editorial issues (both versions unless noted).** Sutton & Barto (2018)
and Kim et al. (2023) are cited but missing from the reference list; Pope (1997) and
Sassi et al. (2025) are listed but not cited. Official only: §4.4 still says the
Dyna-Q configuration is "described in Section 3.5" (now §4.5), and §4.5 ends with
a dangling "is illustrated in" before Fig. 4. Report to the advisor; we do not edit
the spec.

### 2.3 Specification version differences (substantive check)

`FINAL PROJECT.docx` (official) vs `references/project_specification.docx` (older):

| # | Difference | Substantive? |
|---|------------|--------------|
| V-1 | Abstract, first paragraph rewritten (home-rehabilitation framing instead of shoulder-pain prevalence) | No |
| V-2 | GitHub link added (`SmartPhysioML`) | No |
| V-3 | Restructure: MDP, RL, Dyna-Q and MediaPipe background moved from §2.4.3–2.4.6 to a new chapter 3 (§3.1–3.4); §2.4 renamed "Adaptive Rehabilitation Systems"; Engineering Process renumbered §3 → §4 | No (numbering only) |
| V-4 | New Fig. 1 (MediaPipe Pose mock-up: "Target 1–2 o'clock", "Shoulder angle 128°", "Repetitions 6/10"); later figures renumbered | No (illustrative only; see F-1) |
| V-5 | Stale cross-reference "Section 3.5" and dangling sentence before Fig. 4 | No (editorial defect, F-15) |
| V-6 | Wording, e.g. "Therefore" → "Accordingly"; reflowed lines | No |

**No substantive differences** were found in the model, requirements or values:
state, actions, reward, transition model, α, γ, ε-greedy, planning, FR1–FR6,
NFR1–NFR6, success metrics, evaluation plan and the test table are identical;
all 17 equations are identical; the architecture, MDP and Dyna-Q figures are
visually identical (the two Dyna-Q SVGs are textually identical). The Planner did
not compare PNG bytes. Which file is authoritative is a decision for the human
(DR-1), because CLAUDE.md names the older file.

### 2.4 Inaccessible or unreviewed content

- `final project presentaion.pptx`: not reviewed (cannot be extracted).
- Original `.docx` equation objects: only seen via the Orchestrator's linearised text.
- Cited works not in `references/` (Sassi 2024/2025, Lucas 2022, Santello 2020,
  Lin 2025, Kaelbling 1996, Sutton & Barto 2018, Kim 2023, Pope 1997): not reviewed;
  nothing in the docs may rely on them.
- Tsiakas: figure 5 plots are read only visually; the YouTube demo is not reviewed;
  works cited inside Tsiakas (e.g. its POMDP reference [17]) are not reviewed.

## 3. Current state of the code

Only package stubs (`backend/core`, `backend/rl`, `backend/simulation`) and
infrastructure tests exist. This task changes documentation only; the suite
(441 tests at the last run) must still pass.

## 4. Design and implementation steps (documentation changes)

The Developer writes all text in English, uses the label tags from the legend,
and cites exactly as in §2. Keep each document short; prefer tables.

1. **`docs/MDP_DESIGN.md`**: rewrite as "MDP Design (Model A original, Model B
   experimental)".
   - Replace the "Source limitation" banner with: sources reviewed in RES-002,
     the label legend, and the citation conventions.
   - Sections (each item labelled): 1 Problem statement; 2 Decision epoch (F-5,
     D-006 kept as working assumption); 3 Difficulty dimensions (R-1, F-1; a table
     with columns Spec name / code name / unit / simulation values [SIM] / clinical
     values `TBD, requires validation`; the explicit "harder" direction per R-3);
     4 State space (Model A [REQ], |S_A| formula and 60 with the [SIM] config;
     Model B [PROP]/[APPROVAL] with the candidate proxies from F-8);
     5 Action space (|A| = 7, the naming hazard); 6 Transition model (EQ10;
     deterministic difficulty transition plus stochastic patient outcome, F-3);
     7 Markov property limitations (F-4); 8 Episodes and terminal states (F-6);
     9 Performance observations (F-9); 10 Reward requirements, analysis only (F-10,
     with the sign rules from Fig. 4); 11 Cold start (F-11); 12 Safety layer
     (F-12, the interface shape from §4.3 below); 13 Learning algorithms (EQ1,
     α = 0.1, γ = 0.9 [REQ]; N = 100 [REQ, Fig. 4]; ε schedule not specified;
     F-13); 14 Open questions.
   - Open questions table: keep Q-1..Q-10 and add a Status column (Open /
     Partly answered by spec / Answered by spec). Q-4 partly answered (EQ9);
     Q-5 partly (session episode, Fig. 4); Q-9 open (spec ambiguous). Add Q-11 to
     Q-15: angle semantics (F-1), zone unit (F-1), reps per set or per session (F-1),
     authoritative spec version (DR-1), α source (F-13).
2. **`docs/RESEARCH_NOTES.md`**:
   - Source status table: add columns for RES-002, covering every input in §1
     including the pptx (not reviewed) and the interview (domain input).
   - Findings F-1..F-15 in the existing template (Source / Finding / Status /
     Impact), condensed from §2.2. Status values: Requirement / Verified evidence /
     Recommendation (unapproved) / Clinician input / Background.
   - New section "Specification versions": the §2.3 table and conclusion.
   - New section "Inaccessible content": §2.4.
   - Update working assumptions A-1..A-5 with labels; add A-6 (simulation config
     [SIM]) and A-7 (clock-face angle is not an anatomical angle).
   - Limitations: add sim-to-real (spec §4.8 II), Markov limitation (F-4),
     stochastic model in Dyna-Q (F-13), single-interview clinical input.
3. **`docs/DECISIONS.md`**: append rows D-020 to D-027, **all `Proposed`**, with
   source "RES-002", plus a short rationale subsection for each. Do not change any
   existing status. Add a note under D-006 and D-008 pointing to F-5 and F-8
   (text only, status unchanged).

   | ID | Decision (Proposed) |
   |----|---------------------|
   | D-020 | Treat `FINAL PROJECT.docx` as the current wording of the specification; no substantive model difference from `references/project_specification.docx` (§2.3). Needs human approval; CLAUDE.md §2 is updated only by the Orchestrator. |
   | D-021 | Task renumbering for the milestone: DEV-003 = MDP transition model plus a simulation-only safety-constraint interface; DEV-004 = synthetic patient simulator plus CLI demo; EDU-001 = owner learning; reward function, Q-Learning, Dyna-Q and later stages move to DEV-005 onward. Supersedes the provisional titles in the old ROADMAP. |
   | D-022 | Separate the deterministic difficulty transition (s, a) → s' from the stochastic patient outcome (observations, termination). |
   | D-023 | Episode = one session (sequence of sets); outcomes CONTINUE / SESSION_COMPLETED / EARLY_TERMINATION; safety stops are distinguished from patient quits; step limits in simulation are truncation. Pending advisor confirmation. |
   | D-024 | Action semantics: 7 actions with a single KEEP; names refer to the physical quantity (INCREASE_ZONE = larger zone = easier); the "harder" direction per dimension is explicit configuration (from spec §4.4.4). |
   | D-025 | Actions that would leave the level bounds are invalid: excluded by `valid_actions(state)` and rejected explicitly when applied, never silently converted to KEEP. KEEP is always valid. |
   | D-026 | Safety-constraint interface (simulation-only in this milestone): independent of the agent, deterministic, configurable; the permitted action set is a non-empty subset of the valid actions; it contains no clinical values; the default configuration only enforces level bounds. Note: the spec does not define a safety layer (F-12). |
   | D-027 | Simulation-only difficulty configuration (angles 30/60/90/120/150°, tolerances 5/10/15°, repetitions 3/5/7/10), not clinically approved; angle levels are not identified with clock positions or anatomical angles. |

4. **`docs/ROADMAP.md`**: replace the stage table and descriptions.
   - Opening paragraph: the milestone order RES-002 → DEV-002 → DEV-003 → DEV-004
     → EDU-001 was scheduled by the human on 2026-12-04; later stages are proposed.
   - Table: DEV-001 Done; DEV-001B Done; RES-002 In progress; DEV-002 State and
     action space (Model A); DEV-003 MDP transition model + simulation-only safety
     interface; DEV-004 Synthetic patient simulator + CLI demo; EDU-001 Owner
     learning and defence preparation (Hebrew), all four "Not started (milestone)";
     then Proposed: DEV-005 Reward function (after approval of its definition),
     DEV-006 Tabular Q-Learning, DEV-007 Dyna-Q, DEV-008 Simulation experiments and
     evaluation (Model B only if approved), DEV-009 Motion analysis (MediaPipe),
     DEV-010 Backend API / frontend integration, DEV-011 System testing and final
     evaluation. Reference D-021.
5. **`docs/ADVISOR_QUESTIONS.md`** (new): two separate, prioritised sections. Each
   question is one or two sentences and references a finding or open question.
   - *Academic advisor (Dr. Anat Dahan)*, in priority order:
     A-1 Decision step: per set (our working assumption), per attempt (Fig. 4
     "next attempt") or per session? (F-5)
     A-2 Episode = one session; Q-table kept per patient across sessions; does
     difficulty carry over between sessions? (F-6)
     A-3 Markov limitation of Model A: accept as documented approximation, or approve
     Model B, and with which proxy? (F-4, F-8)
     A-4 May we describe T = P(s' given s, a) as a deterministic difficulty change plus a
     stochastic patient outcome and termination? (F-3)
     A-5 Is an independent safety layer (not in the spec) acceptable, and should
     learning use the proposed or the executed action? (F-12, Q-6)
     A-6 Is EQ9 intentionally unweighted; may components be normalised or weighted
     in the later reward task? (F-10)
     A-7 Source of α = 0.1 (not found in Tsiakas) and the ε schedule. (F-13)
     A-8 How to operationalise success metric IV ("90% of cases where a change is
     required") in simulation. (spec §4.9 IV)
     A-9 Which document is authoritative, and the editorial issues in F-15.
   - *Physiotherapist*, in priority order:
     P-1 Which movement and plane does the clock exercise train, and do clock
     positions map to anatomical shoulder angles? Is a larger angle always harder? (F-1, F-2)
     P-2 Reasonable number of levels and ranges for angle, tolerance and repetitions
     (our simulation values are not clinical). (Q-1)
     P-3 Target zone: angular tolerance or spatial radius? Is "enlarging the clock"
     (interview line 46) a separate difficulty dimension? (F-1)
     P-4 Which variant: free arm reach in front of a camera, or the resistance-band
     version from the interview (line 44)? (F-1)
     P-5 Starting difficulty for a new patient, and per-patient maximum levels
     (post-surgical protocols). (F-11)
     P-6 May the system ask for a 0–10 pain rating, and how should pain change the
     session? (F-9, F-12)
     P-7 Which observable signs distinguish "hard" from "too hard or painful"? Should
     fatigue reduce difficulty, pause, or neither? (F-8)
     P-8 Sets per session, rest between sets, and the largest acceptable change within
     one session. (F-6)
     P-9 Which compensatory movements (e.g. trunk lean, shoulder hike) indicate poor
     movement quality? (F-9)
6. **`workflow/tasks/RES-002/IMPLEMENTATION.md`**: Cycle 1 section listing the files
   changed and any deviation from this plan.

### Files to create or change

| Path | Change | Owner |
|------|--------|-------|
| `docs/MDP_DESIGN.md` | Rewrite with labels (step 1) | developer |
| `docs/RESEARCH_NOTES.md` | Findings, versions, limitations (step 2) | developer |
| `docs/DECISIONS.md` | Append D-020..D-027 as Proposed; notes on D-006, D-008 (step 3) | developer |
| `docs/ROADMAP.md` | Align with milestone (step 4) | developer |
| `docs/ADVISOR_QUESTIONS.md` | New (step 5) | developer |
| `workflow/tasks/RES-002/IMPLEMENTATION.md` | Cycle 1 report | developer |
| `tests/review/**`, `workflow/tasks/RES-002/REVIEW.md` | Review | reviewer |

### 4.1 Expected mathematical behaviour (for MDP_DESIGN.md)

- Levels: L_d = {0, …, n_d − 1} for d in {angle, zone, reps}; level index ordered
  by ascending physical value [PROP]. With the [SIM] config n = (5, 3, 4).
- State s = (i_angle, i_zone, i_reps); |S_A| = n_angle · n_zone · n_reps.
- Action a = KEEP or (d, δ) with δ ∈ {+1, −1}. Transition f(s, a): KEEP → s;
  (d, δ) → s with i_d replaced by i_d + δ; valid iff 0 ≤ i_d + δ ≤ n_d − 1.
- Invariants: for non-KEEP, exactly one coordinate changes, by exactly 1
  (L1 distance = 1); KEEP is valid in every state; f never leaves the bounds;
  difficulty direction h_d = +1 for angle and reps, −1 for zone (R-3).
- Edge cases: n_d = 1 (dimension has no valid ±1 action); corner states (minimum
  valid action count 4 = KEEP + 3 with n_d ≥ 2 for all d); maximum 7.
- Episode: s_0 = configured initial difficulty; at each set end the agent proposes
  a, the safety layer returns a_exec ∈ Permitted(s, context) ⊆ Valid(s), and
  s_{t+1} = f(s_t, a_exec) unless the outcome is terminal.

### 4.2 Guidance for DEV-002 (all items [PROP] unless marked)

- Code names `target_angle_level`, `target_zone_level`, `repetitions_level` and the
  7 actions from the milestone brief; immutable state; stable row-major index
  (angle, zone, reps); enumeration in index order.
- Physical values live only in a configuration object labelled simulation-only
  [SIM]; no anatomical naming (do not call the angle "flexion" or a clock hour).
- The "harder" direction is part of the configuration or documented constants,
  following R-3 [REQ].
- No Model B code; at most a docstring note that it is experimental.

### 4.3 Guidance for DEV-003 ([PROP] / [SIM])

- `apply_action(state, action) -> state` (pure, deterministic), `valid_actions(state)`,
  explicit error for invalid actions (D-025).
- A transition result type separate from the state, with an outcome kind
  CONTINUE / SESSION_COMPLETED / EARLY_TERMINATION and an optional reason (e.g.
  patient quit vs safety stop). The terminal decision comes from session bookkeeping
  and the patient outcome, never from the difficulty transition (D-022, D-023).
- Safety interface shape: a `SafetyConstraint` protocol with
  `permitted_actions(state, context) -> frozenset[Action]`, and a gate that returns
  a decision record (proposed action, executed action, overridden flag, reason).
  Invariants: permitted ⊆ valid, never empty, deterministic; the gate's fallback
  rule is fixed and documented (e.g. KEEP if permitted). Example constraint:
  configurable per-dimension maximum levels [SIM]. It should not live in
  `backend.rl` (the agent must not own it); the exact package is DEV-003's
  decision.

### 4.4 Guidance for DEV-004 ([PROP] / [SIM])

- Observation per set (from R-9 and the DEV-004 brief): target accuracy, movement
  quality proxy, completion time, completed repetitions, required repetitions,
  completion status, early-termination flag. Simulated fatigue is a latent variable,
  reported separately and labelled simulation-only; it is not part of Model A.
- Keep latent patient parameters (ability per dimension, fatigue rate, improvement
  rate, variability) separate from observations.
- No dependency on any reward or agent code; performance depends on difficulty
  versus latent ability only (no circular validation, F-10).
- Seeded `numpy.random.Generator`; profiles from the brief, all [SIM]. Tsiakas also
  evaluated with manually defined probabilistic user models (Tsiakas §5, p.4)
  [EVID]; that supports the method, not any parameter value.

## 5. Risks and dependencies

- Over-claiming evidence: the main risk in a research-documentation task. The
  Reviewer must spot-check citations (AC-2).
- The Developer could change existing decision statuses by accident; the Reviewer checks.
- DEV-002/003 start before the advisor answers; guidance is labelled [PROP]/[SIM] so
  it can be revised.
- CLAUDE.md still names the older spec as primary; only the Orchestrator can change it.

## 6. Decisions required (human approval)

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| DR-1 | Authoritative specification file | Older `references/project_specification.docx` / official `FINAL PROJECT.docx` | Official newer version (D-020); Orchestrator updates CLAUDE.md if approved | Process |
| DR-2 | Task renumbering (D-021) | Accept / modify | Accept; routine and reversible, within the milestone delegation | Process |
| DR-3 | Decision step | Per attempt / per set / per session | Per set as working assumption; confirm with advisor (A-1) | Mathematical |
| DR-4 | Episode and terminal semantics (D-023) | As proposed / other | Accept as working assumption; confirm (A-2) | Mathematical |
| DR-5 | Repetitions per set or per session | — | Open; simulation treats them per set | Mathematical/clinical |
| DR-6 | Meaning of target angle and zone units | — | `TBD, requires validation` (P-1, P-3) | Clinical |
| DR-7 | Model B and its proxy | Fatigue / recent performance / pain report / none | Keep experimental; ask advisor and physiotherapist | Academic/clinical |
| DR-8 | Independent safety layer, absent from the spec | Keep (D-010, D-026) / drop | Keep; inform the advisor (A-5) | Architectural |
| DR-9 | Initial difficulty and cold start | Clinician-set / easiest level / other | Explicit input; clinician-set in real use | Clinical |
| DR-10 | D-022, D-024, D-025, D-027 | Accept / modify | Accept as Proposed working basis for DEV-002/003 | Architectural (reversible) |

## 7. Acceptance criteria

- AC-1: `docs/MDP_DESIGN.md` covers, in labelled sections, state, actions, transition
  model, Markov limitations, decision step, episodes and terminal states, Model A,
  Model B, observations, reward requirements (analysis only, no final reward),
  cold start, safety and Dyna-Q requirements; the old "Source limitation" banner is replaced.
- AC-2: Every [REQ] item cites a spec section, EQ or figure; every [EVID] item cites a
  Tsiakas section and page, and its content matches §2.2 of this plan. No [EVID] label
  is attached to NotebookLM, the interview or unavailable references. The Reviewer
  checks at least six [EVID] citations against the PDF.
- AC-3: Every numeric difficulty or clinical value in `docs/` is labelled [SIM] or
  `TBD, requires validation`; interview statements appear only as clinician input
  with line references; no new academic reference is introduced.
- AC-4: `docs/RESEARCH_NOTES.md` contains the updated source status (including the
  pptx as not reviewed), findings F-1..F-15, the specification-version section
  stating that no substantive differences were found, and the inaccessible-content list.
- AC-5: `docs/DECISIONS.md` contains D-020..D-027, each `Proposed` with a rationale;
  D-021 records the renumbering; no existing row's status changed; only D-016..D-019
  are Approved.
- AC-6: `docs/ROADMAP.md` lists RES-002, DEV-002, DEV-003, DEV-004 and EDU-001 as the
  milestone stages with the titles in §4 step 4; reward function, Q-Learning and
  Dyna-Q are later, Proposed stages.
- AC-7: `docs/ADVISOR_QUESTIONS.md` exists, with separate, prioritised advisor and
  physiotherapist sections; each question references a finding or open question.
- AC-8: The MDP_DESIGN open-question table has a status for Q-1..Q-10 and adds Q-11..Q-15.
- AC-9: Only the files in "Files to create or change" were modified; no source code or
  test changes by the Developer; the full suite passes with
  `.venv/Scripts/python.exe -m pytest` and the result is recorded in IMPLEMENTATION.md.
- AC-10: Proportionality and style: English, no emojis, tables preferred; the five
  documents together are readable in about 20 minutes (guide: MDP_DESIGN.md under
  about 250 lines, ADVISOR_QUESTIONS.md under about 80 lines).

## 8. Test strategy

- Developer: no new tests are needed (documentation only); run the full suite.
- Reviewer: verify citations against the sources (AC-2, AC-3); diff DECISIONS.md
  statuses (AC-5). Optionally add one small test in `tests/review/` that checks that
  `docs/ADVISOR_QUESTIONS.md` exists and that "Approved" appears only in rows
  D-016..D-019 of `docs/DECISIONS.md`.
- Parallel test design: not needed.

## 9. Deferred (out of scope)

- Final reward function, Q-Learning, Dyna-Q, Model B implementation, MediaPipe,
  API, persistence, frontend.
- Editing the specification documents or CLAUDE.md.
- Reviewing the pptx and the unavailable cited literature.

## 10. Developer handoff prompt

```
Task ID: RES-002 (documentation step).
Input files: workflow/tasks/RES-002/TASK.md and PLAN.md (this plan: §2 analysis,
  §4 exact changes); docs/MDP_DESIGN.md, RESEARCH_NOTES.md, DECISIONS.md,
  ROADMAP.md; references/extracted/final_project_official.txt and
  *_equations.txt; references/tsiakas_2015.pdf;
  references/extracted/physiotherapist_interview.txt.
Approved decisions: milestone authorisation 2026-12-04; D-016..D-019 (infrastructure
  only). Everything else is Preliminary/Proposed.
Expected outputs: updated docs/MDP_DESIGN.md, docs/RESEARCH_NOTES.md,
  docs/DECISIONS.md (D-020..D-027 Proposed), docs/ROADMAP.md; new
  docs/ADVISOR_QUESTIONS.md; workflow/tasks/RES-002/IMPLEMENTATION.md (Cycle 1).
Scope restrictions: documentation only; no code or tests; do not change any existing
  decision status and never write "Approved" for a new entry; do not edit CLAUDE.md,
  workflow status files or references; do not invent sources, page numbers or
  clinical values; use only the citations listed in PLAN §2.
Acceptance criteria: AC-1..AC-10 in PLAN §7.
Instructions: use the label tags [REQ] [EVID] [PROP] [SIM] [APPROVAL] and the citation
  conventions at the top of PLAN.md. Condense; prefer tables; keep the documents
  proportional (AC-10). If a source contradicts this plan, follow the source and
  record the deviation in IMPLEMENTATION.md. Run .venv/Scripts/python.exe -m pytest
  and report the result.
```

## 11. Reviewer handoff prompt

```
Task ID: RES-002 (documentation review).
Input files: workflow/tasks/RES-002/PLAN.md and IMPLEMENTATION.md; changed docs/*;
  the sources: references/extracted/final_project_official.txt,
  project_specification.txt, *_equations.txt, media/ figures,
  physiotherapist_interview.txt, references/notebooklm_mdp_research.txt,
  references/tsiakas_2015.pdf.
Approved decisions: milestone authorisation 2026-12-04; D-016..D-019 only.
Expected outputs: workflow/tasks/RES-002/REVIEW.md (Cycle 1) with verdict APPROVED /
  CHANGES_REQUIRED / BLOCKED; optionally one small test in tests/review/.
Scope restrictions: do not edit docs/ or code; at most 2 correction cycles.
Acceptance criteria: AC-1..AC-10 in PLAN §7.
Instructions: independently check at least six [EVID] citations against the Tsiakas
  PDF (section and page) and at least six [REQ] citations against the official spec;
  confirm no evidence label is attached to NotebookLM, the interview or unavailable
  literature; confirm that every numeric difficulty/clinical value is [SIM] or TBD;
  confirm the spec-version conclusion (no substantive differences) by your own
  comparison; diff docs/DECISIONS.md to confirm no status changed and D-020..D-027
  are Proposed; check that git status shows changes only in the planned files; run
  .venv/Scripts/python.exe -m pytest.
```
