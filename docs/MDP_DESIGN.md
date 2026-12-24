# MDP Design (Model A original, Model B experimental)

**Status:** reviewed in RES-002 (2026-12-04). Nothing here is implemented yet.
(INT-001 note: that sentence describes the RES-002 review; Model A, the reward, the safety gate,
Q-Learning/Dyna-Q and a performance-level Model B have been implemented since, see the
"INT-001 note" paragraphs in §4, §8, §10 and §12. Decision statuses are unchanged.)
Every item is labelled; unlabelled text is connective prose only. Decisions
D-020 to D-027 in `DECISIONS.md` are **Proposed**, not approved.

## 0. Sources, labels and citation conventions

Sources reviewed in RES-002: the official specification `FINAL PROJECT.docx`
(text in `references/extracted/final_project_official.txt`), the older
`references/project_specification.docx`, the 17 equations and the figures
extracted from both, `references/tsiakas_2015.pdf`, `references/notebooklm_mdp_research.txt`,
and the physiotherapist interview (21.4.2026). Not reviewed: the presentation
`.pptx` and works cited but absent from `references/` (see `RESEARCH_NOTES.md` §5).

| Tag | Meaning |
|-----|---------|
| **[REQ]** | Original requirement. Cites spec section, equation (EQ) or figure. |
| **[EVID]** | Verified academic evidence: Tsiakas et al. (2015), section and PDF page. |
| **[PROP]** | Engineering proposal. Not approved. |
| **[SIM]** | Simulation-only assumption. Not clinically approved. |
| **[APPROVAL]** | Needs academic or clinical approval. Stays `TBD, requires validation`. |

Conventions: "Spec §x" uses the official numbering (official §4.x = older §3.x).
"Tsiakas" page numbers are PDF pages 1-8. "Interview line N" refers to
`references/extracted/physiotherapist_interview.txt`; it is a clinician's
opinion (domain input), never a validated threshold and never [EVID].
NotebookLM text is a recommendation, never [EVID].

## 1. Problem statement

Adjust the difficulty of the Clock Exercise to an individual patient so that it
stays challenging but achievable [REQ: Spec §4.4]. Adaptation is an MDP solved
with Q-Learning and Dyna-Q [REQ: Spec §3.3, §4.5, EQ1]. A personalised policy is
kept per user across the programme [REQ: Spec §4.5, NFR5]. Research prototype,
not a medical device.

## 2. Decision epoch

- Spec is ambiguous: "next training cycle" (§4.3), "next attempt" after a user
  attempt (Fig. 4), "misses the target several times" (§4.10 test 3) [REQ, ambiguous].
- Adapting per attempt conflicts with `repetitions_level` in the state (the
  required count would change after every repetition). Working assumption: one
  decision per completed **set**, step *t* = end of set *t*, the action sets the
  difficulty of set *t+1* (D-006 kept) [PROP]. Confirmation needed [APPROVAL] (Q-9).
- Tsiakas acts per exercise execution within a session (Tsiakas §4.1, p.3)
  [EVID]; it does not discuss set-level aggregation.

## 3. Difficulty dimensions

| Spec name [REQ: §4.4.1, EQ8] | Code name [PROP] | Unit | Simulation values [SIM] | Clinical values | Harder direction [REQ: §4.4.4] |
|---|---|---|---|---|---|
| target_angle | `target_angle_level` | undefined in spec | 30, 60, 90, 120, 150 deg | TBD, requires validation | larger |
| target_zone_size | `target_zone_level` | undefined in spec (sim: angular tolerance) | 5, 10, 15 deg | TBD, requires validation | smaller |
| repetitions | `repetitions_level` | count | 3, 5, 7, 10 | TBD, requires validation | more |

Notes:
- The spec says each clock position "corresponds to a different shoulder angle"
  but defines no mapping, plane or unit [REQ]. Fig. 1 of the official spec
  ("Target 1-2 o'clock", "Shoulder angle 128") is an illustration only. Clock
  positions and anatomical angles are distinct quantities [APPROVAL]; the [SIM]
  angle levels are not identified with either (D-027).
- The spec says repetitions "during the exercise session" (§4.4.1) while D-006
  adapts per set: per set or per session is open [APPROVAL] (Q-13).
- Interview line 46 describes enlarging the clock radius in a resistance-band
  variant: a different dimension, not in the spec [APPROVAL].
- Whether larger angle is always harder (monotonic difficulty) is a clinical
  assumption [APPROVAL].

**Implementation (DEV-002).** `backend/core/difficulty.py`: `Dimension`,
`DifficultyState` (three integer levels, frozen), `DifficultyConfig` (physical value
per level, validated, strictly increasing), `ExerciseSettings`, `HARDER_DIRECTION`
(angle +1, zone -1, repetitions +1) and `simulation_example_config()`, the only place
where the [SIM] numbers above appear. Code names never use anatomical movement terms.

**Geometry (DEV-004B).** The seven quantities behind "clock position", "shoulder
angle" and "target zone" (direction, anatomical angle, radial reach, zone area,
hand-to-target distance, ROM, repetition completion), the representations A, B, C, D
and the recommended interface boundary are analysed in `EXERCISE_GEOMETRY.md`.
Model A is unchanged and stays the experimental baseline; nothing is adopted (D-033,
Proposed). Open questions Q-17..Q-21 (§14).

## 4. State space

**Model A [REQ: Spec §4.4.1, EQ8]**

    s = (i_angle, i_zone, i_reps),   i_d in L_d = {0, ..., n_d - 1}
    |S_A| = n_angle * n_zone * n_reps

Level indices are ordered by ascending physical value [PROP]. With the [SIM]
configuration n = (5, 3, 4): |S_A| = 60 [SIM].

**Implementation (DEV-002).** `backend/rl/spaces.py`, class `StateSpace`. Row-major
stable index [PROP]:

    index(a, z, r) = (a * n_zone + z) * n_reps + r
    inverse:  r = i mod n_reps;  z = (i div n_reps) mod n_zone;  a = i div (n_zone * n_reps)

For the [SIM] configuration: index(0,0,0) = 0, index(0,1,0) = 4, index(1,0,0) = 12,
index(4,2,3) = 59. Enumeration order equals lexicographic order of (a, z, r).

The spec says the state "represents the user's current condition" (§4.4.1) but
EQ8 contains only exercise parameters. The state is a *difficulty
configuration*, not a patient condition [PROP, analysis].

**Model B [PROP] / [APPROVAL]**

    s = (i_angle, i_zone, i_reps, p),   p a discretised proxy

Model B appears in neither spec version; it comes from the DEV-001 brief and
NotebookLM §7. It stays experimental. **Status update (INT-001, B-03):** a Model B
variant with p = the performance level of the last set's target accuracy (LOW < 0.6
<= MEDIUM < 0.9 <= HIGH, [SIM] thresholds; None counts as LOW) is implemented for the
web app: `backend/core/performance.py`, `backend/rl/model_b.py` (180 states,
index_B = index_A * 3 + p), `backend/training/model_b_runner.py` (D-047, **Proposed**,
not approved). The choice of proxy stays open (Q-3); the fatigue/pain proxies below are
not implemented.
Candidate proxies: fatigue, recent performance, pain/discomfort report; the
choice is [APPROVAL] (Q-3). Evidence notes:
- Tsiakas uses pain (detected and self-reported), not fatigue (Tsiakas §4.2,
  pp.3-4; Table 1, p.4) [EVID].
- Clinician input: working while tired is where the body improves most; the key
  is telling "hard" from "painful" (interview line 50). A fatigue proxy is not
  obviously a "reduce difficulty" signal.
- NotebookLM's "20% drop in peak angular velocity" fatigue proxy has no source and
  must not be used as a threshold.

## 5. Action space

[REQ: Spec §4.4.2, §4.4.4, Fig. 3]: each action changes one dimension by one
level (increase, decrease) or keeps. The three per-dimension "keep" options are
identical, so after merging:

    A = { KEEP, angle+1, angle-1, zone+1, zone-1, reps+1, reps-1 }   |A| = 7   [PROP]

- Fig. 4 shows only up/down per dimension; Fig. 3 and §4.4.4 include "maintain".
  The text wins [REQ].
- Naming hazard: per the harder directions above, `zone+1` (larger zone) makes
  the exercise *easier*. Names refer to the physical quantity; the harder
  direction per dimension is explicit configuration (D-024) [PROP].
- Out-of-bounds actions are invalid: excluded by `valid_actions(state)` and
  rejected explicitly when applied, never silently turned into KEEP (D-025). KEEP
  is always valid [PROP].
- Invariants [PROP]: non-KEEP changes exactly one coordinate by exactly 1; the
  next state stays in bounds; a state has between 4 and 7 valid actions when all
  n_d >= 2 (corner minimum KEEP + 3); a dimension with n_d = 1 has no +-1 action.

**Implementation (DEV-002, DEV-003).** `backend/core/actions.py`: plain `Enum`
`Action` (KEEP=0, INCREASE_ANGLE=1, DECREASE_ANGLE=2, INCREASE_ZONE=3,
DECREASE_ZONE=4, INCREASE_REPS=5, DECREASE_REPS=6; an int is not an action),
`action_effect`, `difficulty_direction`. `backend/rl/spaces.py`: `action_index`,
`action_at`. `backend/core/transitions.py` (DEV-003): `is_valid_action`,
`valid_actions` (in `Action` order), `apply_action`, `InvalidActionError`. For the
[SIM] configuration the sum of |valid(s)| over all 60 states is 326.

## 6. Transition model

[REQ: Spec §4.4.4, EQ10]: T = P(s' | s, a). Tsiakas defines T the same way in the
5-tuple {S, A, R, T, gamma} (Tsiakas §3, p.2) [EVID].

- Under Model A the next difficulty is a deterministic function f(s, a): KEEP
  gives s; (d, delta) replaces i_d by i_d + delta [PROP, analysis]. Under Model A
  the stochastic part of P(s' | s, a) is only whether the episode ends; performance
  enters through the reward, not the state.
- Under Model B (D-047, Proposed; ALG-001 F-22, ALG-001A R-10) the state is (d, p) and
  P((d', p') | (d, p), a) = 1[d' = f(d, a)] * P(p' | d', hidden), where p' is the
  performance level of the set played at d' and "hidden" is the within-session fatigue,
  the session's capacity, the set index and the patient profile. The difficulty part
  stays deterministic; the performance part is stochastic and depends on variables that
  are not in the state, so Model B is still not Markov with respect to the simulator
  (ALG-001 measurements, see "ALG-001 validation note" in §7).
- Spec §4.4.4 says transitions "are determined according to the user's performance
  ... and the reward" [REQ], which mixes the policy with the dynamics. Proposal:
  keep the deterministic difficulty transition separate from the stochastic
  patient outcome (observations, termination) (D-022) [PROP].
- In Tsiakas the state holds patient features, so transitions are stochastic and
  were simulated with hand-defined probability tables (Tsiakas §5, pp.4-6,
  Tables 2-6) [EVID].
- R-1 (RES-002 review) [PROP, analysis]: f(s, a) is deterministic only for the
  **executed** action. If learning used the *proposed* action and the safety gate
  depended on the context, then s' = f(s, Gate(s, a, context)) would look stochastic
  from the agent's view (Q-6). The probability of ending, P(end | s, a), depends on
  the set number and on latent patient state (fatigue, ability). Neither is in
  Model A, so P(end | s, a) is neither stationary nor Markov under Model A. Possible
  remedies (set index in the state, Model B) are [APPROVAL]. The set index is not
  implemented; the performance-level Model B of §4 (D-047, Proposed) is implemented for
  the web agent and does not add the set index either.
  The unit test `test_same_state_and_action_can_have_different_outcomes` shows the
  outcome of the same (s, a) changing with the set number.

## 7. Markov property limitations

[PROP, analysis]: for a fixed (s, a) under Model A, outcomes depend on hidden
history: repetitions already done, fatigue, pain, day-to-day variation, long-term
improvement. Relative to Model A the process is partially observable and
non-stationary. The spec names fatigue, pain and day-to-day variability only as a
sim-to-real challenge (Spec §4.8 II) [REQ].

Tsiakas puts patient-side features in the state: exercise correctness, duration,
facial pain detection, NRS-11 pain report, report age, quit signal (Tsiakas §4.2,
pp.3-4; Table 1, p.4) [EVID]. Tsiakas §2 (p.2) mentions that other systems used a
POMDP with fatigue levels; that is a secondary citation, not verified by us.

DEV-004 [SIM]: the synthetic patient (`backend/simulation/`) has exactly this hidden
history: a latent fatigue that carries over between sets, and an exogenous capacity
improvement and day-to-day variability between sessions. These are the quantities that
Model A omits. They are reported in `LatentSnapshot`, separate from the observation,
and are not part of the state (D-032, RESEARCH_NOTES "Synthetic patient model").

Options: accept Model A as a documented approximation, or adopt Model B.
Choosing is an academic-model decision [APPROVAL] (A-3 in `ADVISOR_QUESTIONS.md`).
Model B is not a remedy for partial observability: it adds one observable summary of
the last set, but fatigue, capacity, the set index and the profile stay hidden, so
Model B is also an approximation of a POMDP (ALG-001A R-10, ALG-001).

**ALG-001 validation note [SIM], descriptive (Proposed framing D-068).** Phase 1 of
ALG-001 checked the formulation with exact computations on the simulator kernel
(`experiments/mdp_validation.py`) and with tests:

- Internally consistent: 326 valid Model A pairs, 978 Model B pairs, the masks, the
  safety gate with KEEP fallback and the TD targets (terminal, truncated, D-052) behave as
  documented (`tests/test_mdp_model_a.py`, `test_mdp_model_b.py`,
  `test_mdp_episode_semantics.py`). Q-Learning and Dyna-Q recover the known optimum of
  reference MDPs that satisfy the assumptions (`tests/test_reference_mdp_learning.py`).
- Not Markov with respect to the simulator (exact, `tests/test_mdp_markov_property.py`):
  the next-set outcome of the same (d, KEEP) changes with the set index (total variation
  0.614 between set 2 and set 5, `fatigue_sensitive`), with the difficulty history
  (0.44), and across sessions for `gradually_improving` (0.91). At the D-052 session
  boundary, the set after the boundary state is distributed differently from a fresh
  session's first set: with sigma_day = 0, the next set at the carried fatigue
  (1 - rho) F_end differs from a set at F = 0 by TV 0.644 (`fatigue_sensitive`) and
  0.077 (`intermediate`). The direct test of the bootstrap state itself (p_N of the last
  set versus p_1 of the next session) is ALG-001A's: TV 0.605 (`fatigue_sensitive`) and
  0.068-0.110 for the other profiles. A reference MDP with time aliasing (R3) shows by
  enumeration that a stationary policy on such a state can be strictly suboptimal.
- Classification [PROP, D-068]: Model A and Model B are approximations of a POMDP with a
  time-dependent termination and reward and non-stationary sessions. On aliased states,
  tabular TD learning can at best reach a fixed point that depends on the visitation
  distribution (for a fixed behaviour policy); convergence under changing epsilon-greedy
  behaviour was not studied in Phase 1. Adding the set index, a fatigue proxy or history
  features is a research proposal (D-070); ALG-001 Cycle 2 measures them in an isolated
  experiment (D-075).
- Pre-training course boundary (F-9, D-073 Proposed): under D-052 the last completed
  session of each pre-training course bootstraps although that patient never continues.
  Documented, not fixed (a fix needs a regenerated prior).

## 8. Episodes and terminal states

- Episode = one session ending in Goal ("Session complete") or Quit ("User stopped
  early") [REQ: Spec Fig. 4, §4.10 tests 4-5, EQ9]. Tsiakas uses the same structure
  (a session runs to a goal state or a quit state, Tsiakas §4.1, p.3) [EVID].
- Proposal (D-023) [PROP]: a session is a sequence of sets with one decision after
  each non-final set; outcome kinds CONTINUE, SESSION_COMPLETED, EARLY_TERMINATION.
  A stop imposed by the safety layer carries a different reason from a patient
  quit, so a future Quit Penalty is never applied to safety stops. A step limit
  in simulation is truncation, not a terminal state.
- R-2 (RES-002 review) [PROP]: terminal versus truncated for bootstrapping.
  Timing: set 1 is played at the initial difficulty without a decision; after set t
  (t = 1 .. N-1) the executed action gives the difficulty of set t+1, whose outcome
  classifies the transition. Precedence: safety stop, patient quit, session completed,
  continue.

  | Outcome | Reason | Terminal | Truncated | Basis |
  |---------|--------|----------|-----------|-------|
  | CONTINUE | none | no | no | |
  | SESSION_COMPLETED | none | yes | no | Goal state, Spec Fig. 4 [REQ] |
  | EARLY_TERMINATION | PATIENT_QUIT | yes | no | Quit state, Spec Fig. 4, §4.10 test 5 [REQ] |
  | EARLY_TERMINATION | SAFETY_STOP | no | yes | [PROP] |

  Rationale for "safety stop = truncation" [PROP]: a safety stop is imposed by the
  independent layer, outside the patient dynamics the agent learns. As a terminal
  with no Quit Penalty its value would be 0, which can look attractive when in-session
  rewards are negative (an escape route). With a penalty, the agent would be blamed for
  a stop it did not choose. Bootstrapping from next_state keeps the stop value-neutral.
  Trade-off: if safety stops correlate with excessive difficulty, that signal is hidden
  from learning; the reward task may revisit this. Open as Q-16.
- Implementation (DEV-003): `backend/rl/episode.py` (`StepOutcome`,
  `TerminationReason`, `TransitionResult`, `make_transition`). Step limits of a
  simulation are not modelled there.
- Implementation notes (DEV-006) [PROP]: the TD target of `backend/rl/q_learning.py` is
  `y = r` for a terminal step (SESSION_COMPLETED, PATIENT_QUIT) and
  `y = r + gamma * max_{a' in M(s')} Q(s', a')` for CONTINUE and for truncated steps
  (SAFETY_STOP). The runner (`backend/training/runner.py`) passes `terminal` and
  `truncated` from `TransitionResult`, and `next_mask = None` for a terminal step. No safety
  stopping rule exists, so truncation is exercised only through the `safety_stop_rule` test
  hook. Q-16 stays Open: switching to "terminal" is a flag change in the runner.
- Sets per session: not specified anywhere. [SIM] value to be chosen in
  simulation; real use [APPROVAL].
- R-11: the Q-table persists per patient [REQ, interpreted: Spec §4.5, NFR5].
  Whether difficulty carries over between sessions is open [APPROVAL] (Q-5).
- Web-agent option D-052 (**Proposed**, INT-001 note): with
  `run_episode_model_b(..., continue_across_sessions=True)` the last learning step of a
  COMPLETED session is not terminal; it bootstraps (truncated) from the state after the
  last set, because the next session continues from that level (D-051). This changes the
  D-023 terminal semantics for the web agent only; quitting stays terminal. Limitation:
  the bootstrap state (difficulty, level of the last set) is not exactly the next
  session's first decision state (level of a fresh set 1), so the target approximates
  the continuation value (AUD-002 S-1).

## 9. Performance observations

Required metrics: target accuracy, movement quality, completion time, completion
status [REQ: Spec §4.3.3, FR4]; quit detection [REQ: §4.10 test 5]. Units,
per-set aggregation and the movement-quality definition are unspecified
[APPROVAL]. Pain is not in the spec's metric list; Tsiakas observes pain (Tsiakas
§4.2, pp.3-4) [EVID]; the interviewee uses a 0-10 pain scale (interview line 40).
Whether the system may ask for a pain rating is [APPROVAL].

DEV-004 [SIM]: the simulator's `SetObservation` (`backend/simulation/patient.py`)
provides, per set: required and completed repetitions, completion status, early
termination (patient quit), target accuracy (fraction of repetitions inside the zone),
mean target error, a movement-quality proxy in [0, 1] and completion time. Accuracy,
quality and error are `None` when no repetition was performed. These definitions are
simulation proxies, not approved metric definitions [APPROVAL]. Fatigue is never in the
observation; it is in `LatentSnapshot` only (not observable, not part of Model A).

## 10. Reward requirements (analysis only, no final reward defined)

- [REQ: Spec §4.4.3, EQ9, Fig. 4]: reward = Accuracy + Movement Quality + Time +
  Completion - Quit Penalty. Sign rules: too easy gives r near 0, optimal gives
  r > 0, too hard gives r < 0. Component definitions are [APPROVAL].
- EQ9 is an unweighted sum with qualitative components. Accuracy and Movement
  Quality rewards are non-monotonic ("accurate but effortful" is best), which
  needs an effort signal the spec does not define [PROP, analysis]. Weights,
  scales and functions are [APPROVAL] (Q-4).
- Tsiakas' reward differs: 10 on success, -100 on quit, e^level * N(time; 3, 2)
  otherwise (Tsiakas §4.4, p.4) [EVID]. The spec's reward is the project's own
  design.
- Circularity risk: the simulator must not be shaped so that a particular reward or
  policy succeeds [PROP].

### Experimental reward (DEV-005) [PROP] / [SIM]

Code: `backend/reward/` (D-034, Proposed). Every weight and threshold below is a
simulation placeholder: not clinical, not approved [SIM], [APPROVAL]. The reward is
computed from the observation of the set that follows the decision (the action after
set t sets the difficulty of set t+1, so the reward of step t uses set t+1) and the step
outcome. Notation: R required repetitions, m completed, A target accuracy, Q movement
quality, T completion time.

    s_acc = A (0 if missing)         s_q = Q (0 if missing)         s_comp = m / R
    s_time = 0 if m = 0; else tau = T / m: 1 if tau <= tau_ok, 0 if tau >= tau_max,
             (tau_max - tau) / (tau_max - tau_ok) in between
    total = fsum(w_a s_acc, w_q s_q, w_t s_time, w_c s_comp,
                 b [SESSION_COMPLETED], challenge, -P [PATIENT_QUIT])

[SIM] example: w_a = w_q = w_t = w_c = b = 1 (EQ9 is unweighted), P = 5 (more than the sum
of the four weights, so every quit step is negative), tau_ok = 4 s, tau_max = 12 s per
repetition. The mean target error in degrees is not used: it depends on the zone
geometry (`EXERCISE_GEOMETRY.md` §7, rule 3); the accuracy fraction is unit-free.

| Outcome | Requires | Quit penalty | Session bonus | Episode semantics |
|---------|----------|--------------|---------------|-------------------|
| CONTINUE | completed, no early termination | 0 | 0 | not terminal |
| SESSION_COMPLETED | completed, no early termination | 0 | b | terminal |
| PATIENT_QUIT | early termination | P | 0 | terminal |
| SAFETY_STOP | any consistent observation | 0 | 0 | truncated (D-030, Q-16) |

Mapping from `TransitionResult`: (CONTINUE, none) to CONTINUE; (SESSION_COMPLETED, none)
to SESSION_COMPLETED; (EARLY_TERMINATION, PATIENT_QUIT) to PATIENT_QUIT;
(EARLY_TERMINATION, SAFETY_STOP) to SAFETY_STOP. The reward never permits or forbids
an action. Missing data scores 0 and is named; invalid data raises (never clamped).

Optional challenge term (EXPERIMENTAL, OFF by default): `challenge = weight * g(A)`, with
g = 1 inside a band [band_low, band_high] and falling linearly to 0 over `ramp` outside
it. [SIM] placeholders: weight 1, band [0.6, 0.9], ramp 0.3. Risks: the band is a target
success rate, which is a difficulty target that is not approved; with the term ON the
reward penalises accuracy above the band, against "accurate does not mean too easy"; the
agent can reach the band by shrinking the zone instead of through therapeutic load;
tuning band and weight on the simulator is circular; multiplicative gating was rejected
(it sends an accurate set to about 0).

Conformance with the spec sign rules (default configuration): optimal gives r > 0 for
completed sets (yes); too hard gives r < 0 only on a patient quit (a completed hard set
scores at least w_c > 0); **too easy gives r near 0 is not implemented**: it needs an
approved reference (an effort signal, a success band or a level; Q-4, A-13, P-16).

Opt-in reward options of the web agent (D-050, **Proposed**; INT-001 note, defaults
unchanged): `ChallengeShapingConfig.floor` in [-1, 0] lets the challenge score go
negative below the band ("too hard"), `ramp_high` sets a separate ramp above it ("too
easy"), and `RewardConfig.change_cost` >= 0 is subtracted on every step whose EXECUTED
action is not KEEP (`reward_for_step(..., difficulty_changed=)`). Since INT-001 (AUD-002
B-01) the Model A runner, the frozen evaluation and the Model B runner all pass
`difficulty_changed`. The web agent's "spec" reward uses floor -1, ramp_high 0.1, change
cost 0.25 and accuracy weight 0; all [SIM]. Experimental reward strategies C1-C4 (D-063,
D-064, Proposed) sit next to the default and are not used unless selected.

Easy-bias (measured, descriptive, `experiments/reward_curves.py`, RESEARCH_NOTES §8): on
the simulator the default reward is highest at the easiest demo setting for all six
profiles. This is the Spec §4.8 III risk made concrete and must be read together with any
later learning result.

## 11. Cold start

Initial difficulty, Q initialisation and the epsilon schedule are missing from
the spec [REQ gap]. Tsiakas: every session starts from the same start state with
all features zero; epsilon starts at 0.9 and decreases by 0.01% after each
successful session; Q and Model are initialised for all (s, a) (Tsiakas §6, p.6;
Fig. 2, p.3) [EVID]. Clinician input: progression should be controlled and not
start at too high an intensity; post-surgical protocols apply (interview lines
10, 30). Proposal: initial difficulty is an explicit input (clinician-set in real
use, configured in simulation) [PROP]/[SIM]. High exploration (such as 0.9) on
real patients only behind the safety layer [APPROVAL] (Q-8).

## 12. Safety layer

- The spec justifies single-step actions as "gradual and safe" (§4.4.2, §4.4.4)
  [REQ] but defines **no** independent safety layer, pain input or hard limits. The
  independent layer is a project rule (CLAUDE.md §3, D-010) [PROP].
- Tsiakas handles safety inside the learned policy (lower difficulty on pain, ask
  for a pain report) and via the large quit penalty (Tsiakas §4.3-4.4, p.4)
  [EVID]. This contrasts with a hard-constraint layer.
- Clinician statements, not validated thresholds [APPROVAL]: gradual progression
  matters most, skipping it is "the most serious mistake" (interview line 13);
  imprecise angles "can't harm as much as they can fail to help" (line 14); pain
  3-4 acceptable, 7-8 means reduce intensity (line 40); stop when very painful
  (line 48).
- Interface shape for DEV-003 (D-026) [PROP]/[SIM]:

      a_exec = Gate(s, a_proposed, context)   with   Permitted(s, context) ⊆ Valid(s)

  A `SafetyConstraint` protocol returns `permitted_actions(state, context)` as a
  non-empty frozenset; the gate returns a record (proposed action, executed
  action, overridden flag, reason) with a fixed documented fallback (KEEP if
  permitted). Deterministic, configurable, contains no clinical values; the default
  only enforces level bounds. Example constraint: per-dimension maximum levels
  [SIM]. It does not live in `backend.rl`. Whether the agent learns from the
  proposed or executed action is open (Q-6).

**Implementation (DEV-003).** New package `backend/safety/` (imports only
`backend.core`): `constraints.py` has `SafetyContext` (`completed_sets`; since
INT-001 also the optional `last_target_accuracy`, see below),
the `SafetyConstraint` protocol and the example `LevelRangeConstraint`
(SIMULATION-ONLY, not a clinical limit); `gate.py` has `SafetyGate`,
`SafetyDecision`, `FALLBACK_ACTION` (KEEP) and `SafetyConfigurationError`.
Rules [PROP]: permitted = valid ∩ every constraint; every constraint must permit
KEEP, otherwise the gate raises (fail closed); an invalid proposal raises
`InvalidActionError` (an agent bug); a valid but not permitted proposal is replaced
by KEEP and the rejecting constraint names are recorded. Forcing a decrease or
stopping a session from the gate is deferred and needs clinical approval.

**Accuracy-based direction guards (D-048, D-055, Proposed; INT-001 note).**
`SafetyContext` has an optional `last_target_accuracy` (the observable hit rate of the set
just played; None = not provided, and the guards then permit everything).
`NoHarderAfterLowAccuracyConstraint(0.6)` removes every harder action after a set below
the threshold; `NoEasierAfterHighAccuracyConstraint(0.9)` removes every easier action
after a set at or above it; KEEP always stays permitted. Thresholds are [SIM], equal to
the Model B levels, not clinical. Since INT-001 (AUD-002 B-02) all runners (Model A
`run_episode`, frozen `run_policy_episode`, Model B) pass the accuracy, so a guarded gate
is never silently inert; `greedy_path` takes optional accuracies. Under Model A the mask
of a guarded gate then depends on the last accuracy, which is not in the Model A state.
Under Model B with guard thresholds equal to the performance thresholds the mask is a
function of (d, p) only when the accuracy is not None; since ALG-001 (D-071, Proposed)
the Python Model B runner raises `ValueError` for a completed set without an accuracy.

## 13. Learning algorithms

- Q-Learning update (EQ1) [REQ]:

      Q(s,a) <- Q(s,a) + alpha * [ r + gamma * max_a' Q(s',a') - Q(s,a) ]

  alpha = 0.1, gamma = 0.9, epsilon-greedy, planning after each real interaction
  [REQ: Spec §3.3, §4.5, EQ15, EQ17]. N = 100 planning updates per real update
  [REQ, Fig. 4 only, not in the text]. The epsilon schedule is not specified.
- Dyna-Q: update the model `M(s,a) <- (r, s')`, then N planning updates on
  previously visited (s, a) pairs (Tsiakas §3, p.3) [EVID]. Tsiakas Fig. 2 assumes
  a deterministic environment (p.3) [EVID]. Tsiakas: gamma = 0.9, N = 100, epsilon
  greedy with decay, 30 000 simulated interactions, evaluated by quits and average
  discounted reward per 1000 sessions (Tsiakas §6, pp.6-7) [EVID].
- **No learning-rate value was found in Tsiakas.** Spec §4.5 cites Tsiakas for the
  configuration paragraph, but alpha = 0.1 is the spec's own value [REQ], not
  verified evidence (Q-15).
- Patient outcomes are stochastic and non-stationary, so a deterministic
  last-outcome model can mislead planning; 100 planning updates per real step may
  amplify model error when real sets are few [PROP, analysis, for the later Dyna-Q
  task]. Under Model A, the learned model's useful content is mainly the reward
  and termination distribution, since difficulty transitions are deterministic [PROP].
- Evaluation in a computer simulation (learning, adaptation, convergence)
  [REQ: Spec §4.10].
- Implementation notes (DEV-006, tabular Q-Learning) [PROP, D-035..D-038]:
  - Masked max: `V(s') = max_{a' in M(s')} Q(s', a')`. `M(s')` is a boolean mask built by the
    runner; invalid or forbidden actions never enter a target and are never selected.
    Default mask = the actions permitted by the safety gate (`MaskMode.PERMITTED`); the
    experimental `MaskMode.VALID` uses all valid actions and lets the gate override.
  - Executed action: the update uses the action the gate executed and the reward of the
    set it produced; the proposed action and the override reasons are only logged (Q-6
    stays Open, see below). Under Model A this keeps `s' = f(s, a_executed)` deterministic.
  - Exploration: epsilon-greedy with a fixed draw order (one uniform draw always, then one
    index draw), random tie-break among maximisers, `epsilon_k = max(eps_min, eps0 * d^k)`
    with k = successful sessions so far. Tsiakas "decrease by 0.01%" is read as `d = 0.9999`
    [EVID, interpreted]; the subtractive reading `eps - 0.0001` is the alternative (Q-15).
  - Hand example of the update, verified exactly by `tests/test_q_learning.py`:
    `RESEARCH_NOTES.md` §9.
  - Non-Markov termination (§6 R-1): the same `(s, a)` is a CONTINUE step at set t < N and
    a terminal SESSION_COMPLETED step (with the bonus) at set N; the set index is not in
    Model A, so Q-Learning averages over that mix. Documented, not fixed.
- Implementation notes (DEV-007, Dyna-Q) [PROP, D-039, `backend/rl/dyna_q.py`]:
  - `DynaQAgent` subclasses the Q-Learning agent and overrides only `learn`: direct update,
    then `Model(s, a) <- (r, s', mask of s', terminal, truncated)`, then n planning updates
    that call the inherited `update` on a stored outcome (same TD rules and masks).
  - Baseline model: last observation (Tsiakas Fig. 2, deterministic environment); option:
    all outcomes (empirical distribution). Under Model A `s'` is exact, the model error is in
    the reward and the terminal flag (RESEARCH_NOTES §10).
  - Planning samples uniformly from observed pairs with the separate planning stream of
    `make_streams`; unobserved pairs keep exactly Q0. With n = 0 the agent equals Q-Learning
    exactly, at agent level and runner level. n = 100 is an experimental value, not an optimum.
- Convergence assumptions (ALG-002, D-079 Proposed; full analysis in
  `workflow/tasks/ALG-002/IMPLEMENTATION.md`, transferred to `ALGORITHM_AUDIT.md` Part 2):
  - The tabular convergence result needs (A1) a finite stationary MDP with bounded reward variance,
    (A2) every permitted pair updated infinitely often, (A3) Robbins–Monro step sizes per pair, (A4)
    γ < 1. Its source is not in `references/`; Kaelbling, Littman & Moore (1996), listed in the
    specification, is only the candidate source (citation to be verified by the owner).
  - α = 0.1 is constant, so (A3) fails: deterministic MDPs still converge (measured on E1, error
    < 1e-11), stochastic ones only to a neighbourhood whose width scales like √α (measured on E2/E3).
  - ε_k = 0.9·0.9999^k sums to 9000, so the schedule is not GLIE; the app's constant 0.05 explores
    forever but is not greedy in the limit. Q-Learning is off-policy, so only (A2) matters for Q*.
  - The simulator and the app violate (A1) in the state the agent sees (D-068). No theoretical
    convergence claim is made for them; only empirical stability is reported.

## 14. Open questions

Status: Open / Partly answered by spec / Answered by spec.

| ID | Question | Status |
|----|----------|--------|
| Q-1 | Number of levels and physical values per dimension (clinical input). | Open |
| Q-2 | Should the state contain recent performance, or difficulty only? | Partly answered by spec (EQ8 is difficulty only; Spec §4.4.1 wording is inconsistent) |
| Q-3 | Model B: proxy, measurement, discretisation; is Model B approved? | Open |
| Q-4 | Reward function definition and weights. | Partly answered by spec (EQ9 components and sign rules; no definitions or weights) |
| Q-5 | Episode definition; Q-table per patient across sessions? | Partly answered by spec (session episode, Fig. 4; carry-over of difficulty open) |
| Q-6 | Learn from proposed or executed action when safety overrides. | Open (DEV-006 implements "executed" as the planned stance, D-037; the proposed action is logged; advisor question A-5) |
| Q-7 | Safety rules and source of pain/discomfort input. | Open (spec defines no safety layer) |
| Q-8 | Initial difficulty and Q-table initialisation. | Open |
| Q-9 | Is set-end adaptation confirmed by the spec? | Open (spec ambiguous, §2) |
| Q-10 | Evaluation metrics and baselines. | Partly answered by spec (§4.9 success metrics, §4.10 tests; baselines open). DEV-008 proposes simulation baselines (fixed difficulty, a rule baseline) and metrics for the synthetic experiments (D-040 to D-044, Proposed, `EXPERIMENTS.md`); the clinical metrics and success targets stay open |
| Q-11 | Meaning of target angle: clock position or anatomical angle, plane of motion, unit. See `EXERCISE_GEOMETRY.md` §2-§6 and Q-17, Q-18, Q-21. | Open |
| Q-12 | Unit of target zone size (degrees, pixels, cm) or spatial radius. See `EXERCISE_GEOMETRY.md` §5 (D1) and Q-19. | Open |
| Q-13 | Repetitions per set or per session. | Open |
| Q-14 | Which specification file is authoritative (DR-1, D-020). | Open (human decision; no substantive difference found) |
| Q-15 | Source of alpha = 0.1 and the epsilon schedule. | Open |
| Q-16 | Safety stop: terminal or truncated for bootstrapping? | Open (proposal: truncated, §8 R-2; DEV-006 bootstraps on truncation, flag-only change) |
| Q-17 | Clock reference frame: patient frame or screen frame; mirrored display; which side is 3 o'clock for each arm (affects Spec §4.10 test 1). | Open |
| Q-18 | Clock centre: shoulder of the moving arm (Fig. 3), chest or midline (interview line 44), or a fixed screen point. | Open |
| Q-19 | Target zone: an area around a target point (2-D, for example a fraction of arm length) or an angular tolerance (1-D, degrees)? Refines Q-12. | Open |
| Q-20 | Repetition completion rule: hand inside the zone (for how long?), return to a start pose? | Open |
| Q-21 | Shoulder angle definition for FR2: which vectors (upper arm or shoulder to wrist, versus trunk or vertical), which plane, which landmarks (FR2 names no trunk landmark). | Open |
