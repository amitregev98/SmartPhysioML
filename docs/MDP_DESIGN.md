# MDP Design (Model A original, Model B experimental)

**Status:** reviewed in RES-002 (2026-12-04). Nothing here is implemented yet.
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
NotebookLM §7. It stays experimental and is not implemented in this milestone.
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
  gives s; (d, delta) replaces i_d by i_d + delta [PROP, analysis]. The
  stochastic part of P(s' | s, a) is only whether the episode ends; performance
  enters through the reward, not the state.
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
  remedies (set index in the state, Model B) are [APPROVAL] and are not implemented.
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
- Sets per session: not specified anywhere. [SIM] value to be chosen in
  simulation; real use [APPROVAL].
- R-11: the Q-table persists per patient [REQ, interpreted: Spec §4.5, NFR5].
  Whether difficulty carries over between sessions is open [APPROVAL] (Q-5).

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
`backend.core`): `constraints.py` has `SafetyContext` (only `completed_sets`),
the `SafetyConstraint` protocol and the example `LevelRangeConstraint`
(SIMULATION-ONLY, not a clinical limit); `gate.py` has `SafetyGate`,
`SafetyDecision`, `FALLBACK_ACTION` (KEEP) and `SafetyConfigurationError`.
Rules [PROP]: permitted = valid ∩ every constraint; every constraint must permit
KEEP, otherwise the gate raises (fail closed); an invalid proposal raises
`InvalidActionError` (an agent bug); a valid but not permitted proposal is replaced
by KEEP and the rejecting constraint names are recorded. Forcing a decrease or
stopping a session from the gate is deferred and needs clinical approval.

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

## 14. Open questions

Status: Open / Partly answered by spec / Answered by spec.

| ID | Question | Status |
|----|----------|--------|
| Q-1 | Number of levels and physical values per dimension (clinical input). | Open |
| Q-2 | Should the state contain recent performance, or difficulty only? | Partly answered by spec (EQ8 is difficulty only; Spec §4.4.1 wording is inconsistent) |
| Q-3 | Model B: proxy, measurement, discretisation; is Model B approved? | Open |
| Q-4 | Reward function definition and weights. | Partly answered by spec (EQ9 components and sign rules; no definitions or weights) |
| Q-5 | Episode definition; Q-table per patient across sessions? | Partly answered by spec (session episode, Fig. 4; carry-over of difficulty open) |
| Q-6 | Learn from proposed or executed action when safety overrides. | Open |
| Q-7 | Safety rules and source of pain/discomfort input. | Open (spec defines no safety layer) |
| Q-8 | Initial difficulty and Q-table initialisation. | Open |
| Q-9 | Is set-end adaptation confirmed by the spec? | Open (spec ambiguous, §2) |
| Q-10 | Evaluation metrics and baselines. | Partly answered by spec (§4.9 success metrics, §4.10 tests; baselines open) |
| Q-11 | Meaning of target angle: clock position or anatomical angle, plane of motion, unit. | Open |
| Q-12 | Unit of target zone size (degrees, pixels, cm) or spatial radius. | Open |
| Q-13 | Repetitions per set or per session. | Open |
| Q-14 | Which specification file is authoritative (DR-1, D-020). | Open (human decision; no substantive difference found) |
| Q-15 | Source of alpha = 0.1 and the epsilon schedule. | Open |
| Q-16 | Safety stop: terminal or truncated for bootstrapping? | Open (proposal: truncated, §8 R-2) |
