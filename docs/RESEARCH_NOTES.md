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

## 7. Known limitations

- No clinical thresholds or difficulty values are validated. All are TBD or [SIM].
- Simulation results describe algorithm behaviour, not patient outcomes.
  Sim-to-real gaps (fatigue, pain, day-to-day variation) are acknowledged in Spec
  §4.8 II [REQ].
- Markov limitation: Model A omits hidden history; the process is partially
  observable and non-stationary (F-4).
- Dyna-Q's model is a deterministic last-outcome model in Tsiakas, whereas patient
  outcomes are stochastic; planning may amplify model error with few real sets (F-13).
- Tabular RL needs a small discrete state space; Model B may enlarge it and slow
  learning.
- Per-patient learning has few samples per session; this motivates Dyna-Q but
  must be checked by experiment.
- Clinical input is a single interview (21.4.2026), an opinion and not validation.
- MediaPipe Pose accuracy and its effect on measured angles have not been evaluated.
