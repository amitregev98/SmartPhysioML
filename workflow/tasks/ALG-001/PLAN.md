# ALG-001: Plan (Algorithmic validation, Phase 1: MDP validation)

Author: Planner · Revision: 1 · Date: 2026-12-20

Scope reminder: Phase 1 only. Nothing in this plan changes the production MDP, the reward, the
learning rules, the clinical/[SIM] thresholds or the committed web model files. Every modelling
alternative is an isolated, opt-in experiment or a **Proposed** decision (D-068 onward).
Items that need a human decision are marked **[APPROVAL]**.

Line numbers below refer to the working tree as read on 2026-12-20 (INT-001 baseline). The
Developer must re-verify each reference before copying it into IMPLEMENTATION.md (AC-1).

Spec citation convention: "Spec §3.x" is the numbering of `references/extracted/project_specification.txt`
(the extraction of the primary source `references/project_specification.docx`); `docs/MDP_DESIGN.md`
uses the official numbering, where official §4.x = this §3.x (MDP_DESIGN §0). Line numbers "(l.N)"
are lines of the extracted text. Equations EQn are from `references/extracted/project_specification_equations.txt`.

---

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/ALG-001/TASK.md` | yes | Scope, restrictions, D-068 is the next free ID |
| `CLAUDE.md`, `AMIT.md` | yes | AGENTS.md not re-read in detail (Codex port of the same rules, per AMIT.md §2) |
| `docs/MDP_DESIGN.md` | yes | §4-§13 are the current design statements; several INT-001 notes |
| `docs/DECISIONS.md` | partly | Summary table l.20-67 and full sections D-046..D-056 (l.533-764) |
| `docs/RESEARCH_NOTES.md` | partly | §6 simulator formulas (l.103-221), §7 limitations, §10 Dyna-Q model (l.411-491) |
| `docs/REWARD_RESEARCH.md` | partly | §7 Markov property and history-dependent rewards (l.386-409) |
| `docs/EXPERIMENTS.md` | headings only | Not needed in detail for Phase 1 (learning studies are later phases) |
| `docs/WEB_AGENT_EVALUATION.md`, `docs/EXERCISE_GEOMETRY.md` | not read | Not needed for the MDP reconstruction; geometry questions Q-11..Q-21 stay open |
| `references/extracted/project_specification.txt` | yes | §3.4-§3.10 (l.96-221). Extraction present; I cannot check whether it is up to date with the .docx (no shell) |
| `references/extracted/project_specification_equations.txt` | yes | EQ1, EQ8, EQ9, EQ10, EQ15, EQ17 |
| `references/notebooklm_mdp_research.txt` | partly | §4 Markov analysis, §7 fatigue proposals: **proposals only**, not evidence |
| `backend/core/{difficulty,actions,transitions,performance}.py` | yes | |
| `backend/rl/{spaces,model_b,episode,q_learning,dyna_q}.py` | yes | |
| `backend/safety/{constraints,gate}.py` | yes | |
| `backend/reward/set_reward.py`, `backend/training/reward_dispatch.py` | yes | `strategies.py` not read (opt-in D-064, out of scope) |
| `backend/simulation/{patient,profiles}.py` | yes | |
| `backend/training/{runner,model_b_runner,evaluation}.py` | yes | `baselines.py` not read in detail |
| `scripts/pretrain_web_agent.py` | yes | |
| `docs/js/{rl,learner,reward,difficulty,session}.js`, `docs/js/model/model_a.js` (grep) | yes | `main.js` l.280-326 only |
| `docs/tests/logic.test.mjs` | test names only | No runner-level golden trace exists (see §6, F-12) |
| `workflow/tasks/ALG-001A/` | not read | Parallel independent analysis; the Orchestrator reconciles |

## 2. Requirements

| ID | Requirement | Source (file, section) | Status |
|----|-------------|------------------------|--------|
| RQ-1 | The adaptation task is formulated as an MDP (states, actions, rewards, transitions) | Spec §3.4 (l.96-99) | Approved (spec) |
| RQ-2 | State = (target_angle, target_zone_size, repetitions_level) | Spec §3.4.1 (l.100-107), EQ8 | Approved (spec); Model A, D-007 Preliminary |
| RQ-3 | Each action changes one dimension by one level, or keeps | Spec §3.4.2 (l.108-111), §3.4.4 (l.133-136) | Approved (spec); D-009 Preliminary |
| RQ-4 | Reward = Accuracy + Movement Quality + Time + Completion - Quit Penalty; too easy ~ 0, fitting > 0, too hard < 0 | Spec §3.4.3 (l.112-122), EQ9 | Approved (spec) as structure; weights/definitions open (Q-4) |
| RQ-5 | Transition model T = P(s' given s, a) | Spec §3.4.4 (l.123-132), EQ10 | Approved (spec) |
| RQ-6 | alpha = 0.1, gamma = 0.9, epsilon-greedy, planning steps after each real interaction | Spec §3.5 (l.140-151), EQ15, EQ17 | Approved (spec) |
| RQ-7 | Personalised adaptation per user | Spec NFR5 (l.176-177), §3.5 (l.150) | Approved (spec) |
| RQ-8 | Functional tests 3-5: decrease after repeated misses; detect completion; detect the Quit State and terminate | Spec §3.10 (l.213-221) | Approved (spec) |
| RQ-9 | Sim-to-real gap: fatigue, pain, day-to-day variability | Spec §3.8 II (l.188) | Approved (spec, as an acknowledged challenge) |
| RQ-10 | Simulation evaluation of learning, adaptation and convergence | Spec §3.10 (l.202) | Approved (spec) |
| RQ-11 | Adaptation at the end of each set | D-006 | Preliminary |
| RQ-12 | Safety gate independent of the agent, always final | CLAUDE.md §3, D-010 | Preliminary |
| RQ-13 | Model B experimental, pending academic approval | D-008, D-047 | Proposed |
| RQ-14 | D-048/D-055 accuracy guards, D-050 change cost and challenge, D-052 completed session not terminal, D-056 ensemble prior | DECISIONS l.606-764 | Proposed (treated as the current baseline per TASK.md) |
| RQ-15 | Phase 1 outputs: MDP reconstruction, Markov analysis, transition validation, mathematical tests, bug fixes with regression tests, specification draft, explicit answers to four questions | TASK.md l.12-36 | Owner brief |
| RQ-16 | No silent change of MDP/reward/learning/thresholds; experimental alternatives isolated and opt-in | TASK.md l.63-74 | Owner brief |

Notes on the spec:
- Spec §3.4.1 calls the state "the user's current condition" (l.101) but EQ8 holds only exercise
  parameters (MDP_DESIGN §4, Q-2). This tension is the root of the Markov question.
- Spec §3.4.4 says transitions "are determined according to the user's performance ... and the reward"
  (l.134). That mixes policy and dynamics (D-022, MDP_DESIGN §6). The plan keeps the code's reading:
  P(s' given s, a) of the difficulty part is deterministic; the patient's response is stochastic.
- Spec §3.4.1 says repetitions are required "during the exercise session" (l.106); the code adapts
  per set (Q-13 open).

## 3. MDP reconstruction (as implemented)

This section is the factual baseline the Developer must verify, complete and copy into
IMPLEMENTATION.md (§6 outline). Notation: N = sets per session, t = decision index (decision t is
taken after set t, t = 1..N-1), o_t = observation of set t, d_t = difficulty of set t.

### 3.1 Two models and their purpose

| | Model A | Model B |
|---|---|---|
| Purpose | The spec's state (EQ8). Research baseline for Q-Learning/Dyna-Q on the simulator (DEV-006..DEV-008), comparison policy in the pre-training script; the difficulty representation shared with the app (`model_a.js`) and the rule-baseline fallback (`adapt.js`) | Closed-loop per-patient adaptation: the first decision can react to how the patient did. Motivation: the frozen Model A policy is open-loop, the same path for every profile (D-047 context, DECISIONS l.563-565) |
| Status | D-007 Preliminary | D-008/D-047 **Proposed**, not approved |
| Used in | `backend/training/runner.py` `run_episode` (l.282-397), `evaluation.py` `run_policy_episode` (l.106-192), `experiments/*`, `pretrain_web_agent.py` model "A" (comparison only, l.186) | `backend/training/model_b_runner.py` (l.54-173), `scripts/pretrain_web_agent.py` (prior, l.147-229), web app `docs/js/learner.js` (l.106-163) |

### 3.2 State space S

Model A: s = (i_angle, i_zone, i_reps), i_d in {0..n_d-1}.
- Types: `DifficultyState` `backend/core/difficulty.py` l.66-97; dimension order `DIMENSIONS` l.36-40;
  level values `simulation_example_config` l.253-263 [SIM]: angles (30, 60, 90, 120, 150) deg,
  tolerances (5, 10, 15) deg, repetitions (3, 5, 7, 10).
- Encoding: index(a, z, r) = (a * n_zone + z) * n_reps + r, `backend/rl/spaces.py` l.98-104;
  inverse l.106-112. |S_A| = 5 * 3 * 4 = 60. JS: `docs/js/difficulty.js` l.69-71 (same formula).
- Harder direction: angle +1, zone -1, reps +1, `difficulty.py` l.45-51 (Spec §3.4.4 l.134-135).

Model B: s = (s_A, p), p in {LOW=0, MEDIUM=1, HIGH=2}.
- p = level of the target accuracy of the set just played: LOW if A < 0.6 or A is None, MEDIUM if
  0.6 <= A < 0.9, HIGH if A >= 0.9. `backend/core/performance.py` l.19-24, l.49-51 ([SIM] thresholds),
  l.54-70. JS `learner.js` l.33-38.
- Encoding: index_B = index_A * 3 + p, `backend/rl/model_b.py` l.39-43, inverse l.45-52. |S_B| = 180.
  JS `learner.js` l.40.
- Note: p is observed, never chosen; actions change only s_A (`model_b.py` l.9-10).

### 3.3 Action space A and masks

- A = {KEEP=0, INCREASE_ANGLE=1, DECREASE_ANGLE=2, INCREASE_ZONE=3, DECREASE_ZONE=4, INCREASE_REPS=5,
  DECREASE_REPS=6}, `backend/core/actions.py` l.18-31; effects l.35-45; `difficulty_direction` l.60-71
  (INCREASE_ZONE is easier, D-024).
- Valid(s) = actions keeping every level in range; KEEP always valid. `backend/core/transitions.py`
  l.24-43. Sum over the 60 states of |Valid(s)| = 326 (MDP_DESIGN §5), so the Model A pair count is 326
  and the Model B pair count 978 (= 326 * 3, to be verified by test).
- Permitted(s, context) = Valid(s) intersected with every constraint, `backend/safety/gate.py` l.64-69;
  KEEP must be permitted by every constraint (fail closed) l.57-61.
- Selection/bootstrap mask M(s): `MaskMode.PERMITTED` (default) or `VALID`, `runner.py` l.55-59,
  l.253-271. The agent only sees the boolean mask (`q_learning.py` l.6-12).

### 3.4 Transition model P(s' given s, a)

Deterministic difficulty part (both models): d_{t+1} = f(d_t, a_exec), `transitions.py` l.46-58;
a_exec = Gate(d_t, a_prop, context), `gate.py` l.71-89 (KEEP fallback l.19). Learning uses a_exec
(D-037; `runner.py` l.357-365, `model_b_runner.py` l.134-143). So for the executed action the
difficulty transition is a deterministic function; with `MaskMode.PERMITTED` a_prop = a_exec always.

Stochastic part:
- Model A: s' = f(s, a) exactly. The only randomness the agent sees is in the reward and in whether
  the step ends the episode (quit). P(s' given s, a) as a kernel over S is degenerate (one successor
  per pair), plus the terminal event.
- Model B: s' = (f(s_A, a), p'), p' = level(A_{t+1}) where A_{t+1} is the accuracy of set t+1 played at
  f(s_A, a) (`model_b_runner.py` l.111-127). Each (s, a) has at most 3 successor states (plus the
  terminal event). The kernel P(p' given s, a) is induced by the simulator (or the real patient).
- Simulator kernel (`backend/simulation/patient.py` l.142-255; formulas RESEARCH_NOTES §6.1):
  given the session capacity C_n and the fatigue at set start F, each repetition k draws u_k, z_e, z_q,
  z_t (l.188-191); quit if u_k < q_k(F_k, theta) (l.201-205); hit if |aim + sigma(1+nu F_k) z_e - theta|
  <= tau (l.208-213); F_{k+1} = min(1, F_k + phi d_k) (l.225), deterministic. Between sets
  F <- (1 - rho) F (l.178-179). At session start F = 0 and C_n = (A0 + g n) exp(sigma_day delta_n)
  (l.146-155). Consequence used in §4 and §8: **given C_n and that every earlier set of the session
  was completed, F is a deterministic function of the difficulty history**, and the outcome of a set
  is a Poisson-binomial number of hits times a product of per-repetition survival probabilities. This
  gives an exact, numpy-only reference kernel for tests (§8.3).

### 3.5 Reward R

The reward of decision t is computed from the observation o_{t+1} of the set the action produced,
the step outcome and whether the executed action changed the difficulty:
r_t = g(o_{t+1}, outcome_t, [a_exec != KEEP]), `backend/reward/set_reward.py` l.342-434 (total
l.416-420), dispatch `backend/training/reward_dispatch.py` l.43-66.

    s_acc = A, s_q = Q, s_comp = m/R, s_time = piecewise-linear in T/m (l.267-278)
    r = w_a s_acc + w_q s_q + w_t s_time + w_c s_comp + b[COMPLETED] + w_ch g_ch(A) - P[QUIT] - c[changed]

- Simulation default (`simulation_example_reward_config`, l.437-453) [SIM]: all weights 1, b = 1,
  P = 5, challenge OFF, c = 0.
- Web agent "spec" reward (`pretrain_web_agent.py` l.117-133; `model_a.js` l.135) [SIM]: w_a = 0,
  challenge band [0.6, 0.9], ramp 0.3, floor -1, ramp_high 0.1, weight 1, c = 0.25 (D-050).
- As an MDP function: R(s, a, s') = E[g(o') given s, a, s', hidden state]. Under Model A, R depends on
  hidden C_n, F and the set index (bonus only at set N). Under Model B, p' is a function of o'.A, so R
  and s' are coupled through the same observation; R still depends on the continuous A, Q, T beyond p'.
- The opt-in reward strategies C1-C4 (D-064) are out of scope; C2 carries a history reference that is
  not in the state (REWARD_RESEARCH §7). Mention only.

### 3.6 Discount and learning constants

gamma = 0.9 per decision step (one set), EQ17; alpha = 0.1, EQ15; `q_learning.py` l.125-141. Q0 = 0.
Training epsilon: 0.9 * 0.9999^k, k = completed sessions (l.139; Tsiakas reading, Q-15). App epsilon:
constant 0.05 (`model_a.js` l.124; D-047 item 4). Planning n = 100, LAST_OBSERVATION model
(`pretrain_web_agent.py` l.70, l.167; `model_a.js` l.122). Under D-052 the same gamma is applied across
the session boundary (days between sessions), a modelling choice to document.

### 3.7 Initial-state distribution

| Context | s_1 (difficulty) | First decision state | Source |
|---|---|---|---|
| Model A research runs | deterministic INITIAL_LEVELS = (2, 1, 1) = 90 deg, +-10 deg, 5 reps [SIM] | s_1 (set 1 is played without a decision) | `experiments/train_agent.py` l.64-65; `runner.py` l.299-306 |
| Model B runner | same | (s_1, p_1), p_1 random from set 1 | `model_b_runner.py` l.86-93 |
| Frozen evaluation (DEV-008) | fresh patient at the initial state every session | as above | `evaluation.py` l.124-131, l.212-237 |
| Pre-training (D-051 courses) | session k of a 20-session course starts at the final state of session k-1; a new patient every 20 sessions starts at (2,1,1) | (s_k, p_1 of that session) | `pretrain_web_agent.py` l.97-99, l.174-192 |
| Web app | first session per arm at `initialLevels` (`model_a.js` l.84); later sessions at the saved per-arm difficulty (`normalizeState` falls back to the initial state) | as Model B | `difficulty.js` l.35, l.66; `main.js` l.298, l.321 |

A quit in set 1 gives no decision and no learning (`runner.py` l.303-306; `model_b_runner.py` l.89-92;
`learner.js` l.160-162 with no pending decision).

### 3.8 Terminal conditions and episode boundaries

Decision t uses set t+1 to classify (`episode.py` l.100-133; precedence safety stop, quit, completed,
continue l.123-131):

| Outcome | terminal | truncated | Model A runner | Model B runner, D-052 off | Model B runner, D-052 on (pre-training, app) |
|---|---|---|---|---|---|
| CONTINUE | no | no | bootstrap | bootstrap | bootstrap |
| SESSION_COMPLETED (t+1 = N) | yes | no | y = r | y = r | **bootstrap** from (f(s_A,a), p_N) with its mask; logged as terminal (`model_b_runner.py` l.128-143, l.160) |
| PATIENT_QUIT | yes | no | y = r (penalty P) | y = r | y = r |
| SAFETY_STOP | no | yes | bootstrap (test hook only, `runner.py` l.289-294) | never produced (`safety_stop=False`, l.121) | never produced |

- The TD target: y = r if terminal, else r + gamma max over M(s') of Q(s', a'), `q_learning.py`
  l.306-340; JS `rl.js` l.72-80.
- Dyna-Q stores (r, s', M(s'), terminal, truncated), None mask for terminal, `dyna_q.py` l.141-157;
  JS `rl.js` l.93-101.
- App: `SessionLearner._learnPending` l.117-128 sets terminal = (COMPLETED or QUIT) and not continues,
  truncated = continues; ending the session between sets is PATIENT_QUIT with a 0-repetition
  observation of the next set (`session.js` l.73-92); ending after the last set is completion.
- D-052 approximation (documented, AUD-002 S-1): the bootstrap state (d_end, p_N) is not the next
  session's first decision state (d_end, p_1 of a fresh set with F = 0).
- Pre-training course boundary: the last session of each 20-session course also bootstraps although
  the patient is replaced (§6, F-9).

### 3.9 Safety constraints and the action set

- Level bounds always (Valid). Optional `LevelRangeConstraint` [SIM] (`constraints.py` l.68-103) is
  not used by the web agent.
- D-048 `NoHarderAfterLowAccuracyConstraint(0.6)` (l.106-130) and D-055
  `NoEasierAfterHighAccuracyConstraint(0.9)` (l.133-157); None accuracy permits everything (l.127-129,
  l.154-156). Context field `last_target_accuracy` (l.40-53).
- Where they are active: app (`learner.js` l.50-59, always); Model B pre-training **off**
  (`pretrain_web_agent.py` l.207 `guard=False`), Model B frozen evaluation on (l.244-247); Model A
  research runs: default gate without guards (D-044).
- Under Model B with equal thresholds (guard 0.6 = medium_from, guard 0.9 = high_from), the mask is a
  function of (s_A, p) whenever the accuracy is not None (`model_b_runner.py` docstring l.14-16). Under
  Model A a guarded mask depends on the last accuracy, which is not in the state (MDP_DESIGN l.411-412).

## 4. Markov-property analysis plan

Definition used: the process is Markov in a state representation X if
P(X_{t+1}, r_t, end_t given X_t, a_t, history) = P(X_{t+1}, r_t, end_t given X_t, a_t) for every history.
Under X = full simulator latent state (C_n, F, set index j, difficulty, patient parameters, session
index n) the simulator is Markov by construction (§3.4: each set depends only on these and fresh i.i.d.
draws). The question is whether X = Model A state or Model B state is sufficient.

### 4.1 Hidden variables that really exist in this implementation

"Affects P / R given the observable state" is the hypothesis to be confirmed by the listed test or
measurement. "Exact" means it can be shown analytically with the reference kernel of §7.2 (tests §8.3) (no
sampling); "MC" means a seeded Monte Carlo measurement with a statistical tolerance; "Exp" means a
descriptive, opt-in experiment whose numbers go to IMPLEMENTATION.md with command and seed.

| # | Variable (where) | Exists in | Hypothesis: affects P(s' / end) or R given Model A? given Model B? | Test / measurement design |
|---|---|---|---|---|
| H-1 | Set index j / `completed_sets` (`patient.py` l.176-179; `episode.py` l.128-131) | sim, app | **Yes, both.** (a) Termination type: the same (s, a) is CONTINUE at t < N-1 and SESSION_COMPLETED (bonus b) at t = N-1; (b) fatigue accumulates with j. Model B does not contain j either | Exact: P(quit at set j given constant difficulty, all earlier sets completed) for j = 2..5 differs (fatigue_sensitive variant with sigma_day = 0). MC agreement with the simulator. Deterministic: reward bonus present only at the last decision (`make_transition` table) |
| H-2 | Within-session fatigue F (`patient.py` l.124, l.178-180, l.225) | sim (real patients: unobserved analogue) | **Yes, both.** F depends on the difficulty history of the session (demand of earlier sets), not only on the current difficulty; it changes quit probability, hit probability (noise grows with nu F), quality, time | Exact: two difficulty histories that reach the same s_A at the same j (e.g. easy-then-KEEP vs hard-then-decrease) give different exact P(quit) and P(p') at the next set. Model B: the same (s_A, p) with different F gives different P(quit) (p does not identify F when sigma_day = 0, because F is deterministic given completion and hits do not change F) |
| H-3 | Session capacity C_n (day-to-day factor exp(sigma_day delta_n)) (`patient.py` l.146-155) | sim, app (day-to-day variability, Spec §3.8 II) | **Yes for Model A** (C_n shifts all outcomes in the session). **Partly for Model B**: p_t is evidence about C_n, but one discretised set is not a sufficient statistic; the history p_1..p_t carries more information | MC/Exp: for the `variable` profile (sigma_day = 0.15) at a difficulty with mixed outcomes, estimate P(p_{t+1} given s_A, p_t, KEEP) split by p_{t-1}; report the difference with a bootstrap CI. Optional exact version: integrate over delta with Gauss-Hermite nodes (`numpy.polynomial.hermite_e.hermegauss`) to obtain the belief-dependent kernel |
| H-4 | Patient profile parameters (A0, sigma, phi, rho, kappa, s_star, lam ...) (`profiles.py` l.92-146) | sim; app (patient traits) | **Pre-training: yes for both models.** One Q-table is trained on six profiles in round robin (`pretrain_web_agent.py` l.174-192), so the profile is a hidden, episode-constant parameter (a hidden-parameter / mixture POMDP). **Model A research runs with one profile per agent**: constant, so not a violation within a run. **App**: one table per arm, so the patient is fixed but unknown at the prior | Exp: per-profile empirical P(p' given s, KEEP) at a few difficulties shows that the pooled kernel the prior learns is a mixture. Exact for sigma_day = 0 variants: kernels differ by profile at the same s |
| H-5 | Exogenous improvement g n (session index n) (`patient.py` l.148) | sim (`gradually_improving`, g = 5) ; app (recovery) | **Non-stationarity**, both models: the kernel changes with n. Within a 20-session course C grows by up to 95 deg for A0 = 70 | Exact: kernel at n = 0 vs n = 19 for `gradually_improving` with sigma_day = 0 |
| H-6 | Continuous last accuracy A_t fed to the guards (`runner.py` l.311-314; `model_b_runner.py` l.94-99; `learner.js` l.139) | sim, app | **Model A + guarded gate: yes** (the mask M(s) and hence the bootstrap max and the executed action depend on A_t, not in s). **Model B with equal thresholds: no** (mask is a function of (s_A, p)), except the unreachable None case (H-10) and any configuration where thresholds differ | Deterministic exhaustive test over all 180 states and an accuracy grid including every k/R (§8.2) |
| H-7 | Random noise draws u, z_e, z_q, z_t | sim | Not a violation: i.i.d., they are the stochastic part of P and R | None needed; cite draw order (`patient.py` l.24-29, l.188-191) |
| H-8 | Cross-session state | sim: none except n and the carried-over difficulty (F reset l.155, new C_n); app: difficulty and Q-table persist per arm, real recovery unknown | D-052: the bootstrap target uses (d_end, p_N) as if the session continued with fatigue; the next real decision state has F = 0 and a new C_n. **Aliasing at the session boundary** | Exact: P(p' and quit given (d, p), F = (1-rho) F_end) vs F = 0 at the same d |
| H-9 | Previous action / whether the difficulty just changed | sim, app | Not hidden for the change cost: c depends on a_t itself (`set_reward.py` l.414). Previous difficulty matters only through F (H-2) | Covered by H-2 |
| H-10 | Accuracy None at a decision point | sim/app: unreachable (a completed set has m = R >= 1; `patient.py` l.235-241; `learner.js` l.166-177) | If reached (a custom `SessionPatient` reporting a completed set with accuracy None, which `reward_for_step` accepts, `set_reward.py` l.380-381), Model B maps it to LOW while the guards permit everything: the mask is then not a function of (s_A, p) | Property test: in both runners every decision-time accuracy is not None for every profile (seeded runs). Edge-case test with a stub patient documents the aliasing (F-6) |
| H-11 | C2 reward reference (opt-in strategy) | sim, opt-in only | Yes (designed history dependence, REWARD_RESEARCH §7) | Out of scope; mention only |

Variables of the owner's generic list that do **not** exist in this implementation:
- **Pain/discomfort**: not in the simulator (RESEARCH_NOTES §6.5), not measured by the app, not in
  `SafetyContext` (`constraints.py` l.36-38). Real patients have it (Spec §3.8 II): an unmodelled
  sim-to-real factor, not testable in Phase 1.
- **Recovery between sessions** as a variable: the simulator resets F to 0 at every session start
  (`patient.py` l.155). Only the exogenous g n trend exists (H-5).
- **Consecutive successes/failures as a causal variable**: the simulator has no motivation or
  learning-within-session effect (RESEARCH_NOTES §6.5). Their history matters only as **evidence**
  about hidden C_n and F (belief-state information, H-2, H-3), not causally.
- **Previous performance / previous difficulty as causal variables**: only through F (H-2).

### 4.2 Measurement designs (Phase 1)

M-1 (Exact, test): set-index and difficulty-history dependence. Reference kernel of §7.2 on profile
variants with `session_variability_sd = 0` (built with `dataclasses.replace`, test-only, [SIM]).
Assert analytically derived inequalities with a margin (for example between P(quit at j = 5) and
P(quit at j = 2) for a fatigue_sensitive variant at a difficulty the Developer selects and documents). The
margin must be derived from the exact numbers, printed in the test's assertion message, and must not
be tuned on a simulator run.

M-2 (MC, test): simulator agreement with M-1. For each chosen (profile variant, difficulty, j), run
n >= 4000 seeded sessions with KEEP at fixed difficulty; compare empirical conditional frequencies with
the exact probabilities: |p_hat - p| <= 4 sqrt(p(1-p)/n) + 1e-9, and a chi-square statistic over
{quit, LOW, MEDIUM, HIGH} below the df = 3 critical value at alpha = 1e-4 (about 21.11 from standard
tables; the Developer must verify the constant without scipy and document how, e.g. by numerically
inverting the closed-form df = 3 survival function with `math.erfc` and `math.exp`; for df = 2 the
closed form is -2 ln(alpha) = 18.42). Categories with expected count < 5 are merged or excluded and
the choice is stated.

M-3 (Exp, script): history dependence beyond p in Model B (H-3) and profile mixing (H-4), with
bootstrap CIs (numpy, keyed generators). Descriptive only; no pass/fail test.

M-4 (Exact, test): session-boundary aliasing of D-052 (H-8).

M-5 (Deterministic, test): mask dependence (H-6, H-10).

### 4.3 Preliminary classification (to be confirmed or revised by the evidence)

| Context | Model A | Model B |
|---|---|---|
| Simulator, single profile, g = 0 (most DEV-008 runs) | POMDP with a time-inhomogeneous (set-index-dependent) termination and reward. Difficulty transition deterministic and Markov; the reward/termination process is not Markov in s | POMDP, less aliased: p is informative about C_n but not about F or j. Time-inhomogeneous for the same reason as Model A |
| Simulator, pre-training (six profiles, one table, courses) | Hidden-parameter POMDP (profile) + non-stationary (g n for `gradually_improving`) + boundary aliasing of D-052 | Same; p partly identifies the profile |
| Web app (one table per arm, real patient) | (Model A is not learned in the app; the rule baseline is a fallback) | POMDP and non-stationary (recovery, learning, day-to-day variation, pain, measurement noise); the prior was learned on a different environment (sim-to-real) and with a different mask (no guards) |

Conclusion the Developer must state with evidence: neither state is Markov for the environment it is
used in; tabular Q-Learning on these states learns the fixed point of an aliased process that depends
on the behaviour policy's visitation distribution (REWARD_RESEARCH §7, RESEARCH_NOTES §10.4). This is a
**modelling / research limitation**, not an implementation bug, unless a test shows the code does not
do what the design documents say.

## 5. Transition-model validation plan

Each item names what is checked, how, and the expected result. "Exists?" asks the Developer to search
the current suite first (`tests/test_transitions.py`, `test_spaces.py`, `test_actions.py`,
`test_episode.py`, `test_model_b.py`, `test_low_accuracy_guard.py`, `test_dyna_q.py`,
`test_web_model_export.py`) and to add only what is missing, citing the existing test otherwise.

### 5.1 Normalisation (where probabilities exist)

| Object | Check | Method |
|---|---|---|
| Reference kernel of a set (§8.3) | P(quit) + P(LOW, done) + P(MEDIUM, done) + P(HIGH, done) = 1 within 1e-12 for every (profile variant, difficulty, F, C) on a grid; every entry in [0, 1] | Exact, test |
| Poisson-binomial hit distribution | sums to 1, length R + 1, mean = sum of h_k | Exact, test |
| Empirical Model B kernel P_hat(s' given s, a) from runner logs | each row with n > 0 sums to 1 (checks the counting code); support of each row is within {(f(s_A, a), p): p in 0..2} | Test on a short seeded run of `run_episode_model_b` |
| Dyna-Q ALL_OUTCOMES model | implied distribution count_i / total sums to 1; planning draw frequencies match counts (existing `test_all_outcomes_draws_follow_the_stored_counts`, cite) | Existing + one normalisation assertion if missing |
| Dyna-Q LAST_OBSERVATION | degenerate distribution: exactly one stored outcome per observed pair | Existing `test_d3_*` (cite) |
| Epsilon-greedy policy | selection probabilities: epsilon / |M| + (1 - epsilon) [a greedy, unique] sum to 1 over the mask | Optional MC test with tolerance (already implied by existing exploration tests; add only if missing) |

### 5.2 Reachability from the initial states

- Model A: breadth-first search over f with Valid(s) from (2, 1, 1): expected all 60 states reachable;
  minimum number of decisions to each state = L1 distance in level space (graph is the 5x3x4 grid).
  Consequence to document: from (2,1,1) the corner (4,0,3) needs 2+1+2 = 5 decisions, more than the
  N - 1 = 4 decisions of one session, so some states are reachable only across sessions (D-051 courses,
  app) and never within one DEV-008 evaluation session that restarts at (2,1,1). Expected: the states
  at L1 distance > 4 from (2,1,1) are unreachable within a session; the Developer computes the list.
- With the guards (D-048/D-055): KEEP always permitted and at MEDIUM both directions are permitted,
  so reachability is unchanged as a graph property; record this argument.
- Model B: the difficulty part as above; p is stochastic. Measure the empirical support of visited
  (s_A, p) over a seeded pre-training-like run (Exp) and, for sigma_day = 0 variants, compute exactly
  which p' have probability below 1e-12 (H-4). Expected: some (difficulty, p) states are practically
  unreachable for some profiles (e.g. HIGH at 150 deg for A0 = 70, where aim <= 70 and the miss distance
  is about 80 deg with sigma 8). The prior's `updateCounts` (read-only, `dyna_q_prior.json`) gives the
  visited pairs of the shipped prior: report how many of the 978 valid Model B pairs have zero real
  updates (descriptive, AC-9).

### 5.3 Impossible transitions

- Model A/B difficulty part: for every s and every action, a_exec not in Valid(s) never happens; any
  s' with L1 distance > 1 from s never appears in any runner log (property test over seeded runs of
  both runners and the frozen evaluation).
- `apply_action` raises `InvalidActionError` for invalid actions; the gate raises for invalid
  proposals (existing tests; cite).
- Model B: next_state_index // 3 == index_A(f(s_A, a_exec)) for every logged step; p' equals
  level(o'.A) for every logged step (`StepRecord.observation` is logged, `runner.py` l.162).
- Guards: after a set with A < 0.6 no harder action is executed; after A >= 0.9 no easier action (existing
  `test_model_b_runner_never_executes_a_harder_action_after_a_low_set`; add the D-055 mirror for the
  runner if missing).

### 5.4 Boundaries

- Every corner and edge state: |Valid(s)| between 4 and 7; KEEP present; per-dimension +-1 masked
  exactly at the bounds (existing? cite or add).
- Accuracy thresholds: A in {0.6 - ulp, 0.6, 0.9 - ulp, 0.9}, plus every achievable k/R for R in
  {3, 5, 7, 10}: `performance_level`, the D-048 guard and the D-055 guard must agree on which side of
  each threshold A falls (performance uses >= for MEDIUM/HIGH, `performance.py` l.66-69; guards use
  `accuracy >= threshold` to pass / `>= threshold` to fire, `constraints.py` l.128, l.155). Compare
  with exact rational arithmetic: k/R >= 3/5 iff 5k >= 3R; k/R >= 9/10 iff 10k >= 9R (Python
  `fractions.Fraction`, standard library).
- Session boundaries: N = 2 (minimum, one decision that is also the last), N = 5 (default).
- Set 1 quit (no decision), quit in the last set (PATIENT_QUIT wins over completion, `episode.py`
  l.124-131).

### 5.5 Terminal handling

Table-driven test over (runner, D-052 flag, outcome) of §3.8: the flags passed to `agent.learn`
(use a recording agent double), the stored Dyna-Q outcome (terminal / truncated / mask None or not),
the logged `StepRecord.terminal/truncated` and the epsilon-decay rule (`runner.py` l.392-396,
`model_b_runner.py` l.168-172). The expected values are exactly the table of §3.8. The "logged as
terminal while learned as truncated" behaviour under D-052 is documented (`model_b_runner.py` l.73) and
is asserted, not changed.

### 5.6 Information lost by discretisation

Questions and designs:
1. Is the continuous accuracy used by the guards part of the state? Model A: no (H-6). Model B: only
   through p, and with equal thresholds the guard decision is a function of p (test §8.2).
2. Granularity of p depends on the repetitions level (deterministic table to be tested): with
   R = 3, A in {0, 1/3, 2/3, 1}: MEDIUM = {2/3}, HIGH = {1}; R = 5: MEDIUM = {0.6, 0.8}, HIGH = {1};
   R = 7: MEDIUM = {5/7, 6/7}, HIGH = {1}; R = 10: MEDIUM = {0.6, 0.7, 0.8}, HIGH = {0.9, 1}. So HIGH
   means "every repetition hit" except at R = 10. Expected finding (documentation / modelling): the
   meaning of p is not uniform across states; the Developer verifies the table by test.
3. Predictive information lost inside a level (Exp): for chosen (profile, s_A), estimate
   P(p_{t+1} given s_A, p_t, KEEP) separately for A_t in the lower and upper half of MEDIUM (where R
   allows two values), with bootstrap CIs. Report, do not assert.
4. Information discarded by p but present in the observation (Exp, H-2): in the simulator the time
   per repetition is T0 max(1, d)(1 + F) exp(sigma_T z) (`patient.py` l.216-222), so it carries
   fatigue information that p ignores. Measure the correlation between time-per-repetition change
   across sets and the latent F (available in `LatentSnapshot`) per profile. This is evidence for a
   future fatigue proxy (D-070, Proposed), not an implementation item.
5. Movement quality and completion: for non-terminal steps completion is always 1 (a completed set),
   so p and completion add nothing beyond A for those steps; quality = exp(-strain) proxy in the
   simulator vs compensation in the app (D-049): a different quantity on the same scale (sim-to-real,
   document).

### 5.7 Training vs inference consistency (Python <-> JS)

The Developer produces a line-by-line comparison table in IMPLEMENTATION.md (Python file:line, JS
file:line, same / different, consequence). Expected rows (to verify, not to assume):

| Aspect | Python (pre-training) | JS (app) | Expected verdict |
|---|---|---|---|
| State index A and B | `spaces.py` l.98-104, `model_b.py` l.43 | `difficulty.js` l.69-71, `learner.js` l.40 | same (golden-tested) |
| p thresholds, None -> LOW | `performance.py` l.54-70 | `learner.js` l.33-38 | same |
| Valid actions, apply | `transitions.py` | `difficulty.js` l.81-93 | same (golden-tested) |
| Mask during learning | level bounds only (`guard=False`, `pretrain_web_agent.py` l.207) | bounds + D-048 + D-055 (`learner.js` l.55-59, l.124, l.139) | **different by design (D-048 item 3)**: the prior's targets use max over Valid(s'), the app's online targets use max over Permitted(s') <= Valid(s'). Measure on the committed prior: number of the 180 states where the greedy action over Valid differs from the greedy action over Permitted for the p-implied guard (read-only analysis, AC-8) |
| Epsilon | 0.9 * 0.9999^k, decayed after completed sessions | 0.05 constant | different; Q-learning is off-policy so the fixed point does not depend on epsilon in an MDP, but under aliasing (§4.3) it does. Document |
| TD target, terminal/truncated, D-052 | `q_learning.py` l.306-340, `model_b_runner.py` l.128-143 | `rl.js` l.72-80, `learner.js` l.117-128 | same semantics (verify incl. the bootstrap mask of the completed step) |
| Planning | n = 100, LAST_OBSERVATION, uniform over observed pairs | same; model persisted in Firestore; the prior ships no model (app planning starts from the patient's own pairs) | same algorithm, different model content (document) |
| Tie-breaking | random among maximisers (select), lowest index (greedy) | same (`rl.js` l.51-69) | same |
| Reward | `set_reward.py` l.342-434, `math.fsum` | `reward.js` l.75-107, Neumaier summation l.58-66 | same formula; the header claim "exactly the same number" (l.57) is stronger than Neumaier guarantees in general. Verify with a Python port of the JS `fsum` against `math.fsum` on the reward's realistic input domain (F-11) |
| Observation model | simulator (`patient.py`): one reach per repetition, hit if within tolerance; time from the model | app: hit = hold 0.6 s in the zone, miss after 8 s; quality from compensation | different (sim-to-real); document, no test |
| Session end between sets | not produced by the simulator (quits happen inside a set, possibly before the first repetition) | PATIENT_QUIT with 0 repetitions of the next set (`session.js` l.81-87) | equivalent observation (m = 0, A = None); document |
| Course boundary | bootstrap at the end of every completed session incl. the 20th of a course | n/a (the app never replaces the patient) | approximation in pre-training (F-9) |

Python-side tests may read the committed generated files read-only (`docs/js/model/model_a.js`,
`docs/js/model/dyna_q_prior.json`) to check constants (thresholds equal, alpha, gamma, n,
`continueAcrossSessions` equal to `CONTINUE_ACROSS_SESSIONS`, prior shape 180 x 7, finite). Check
`tests/test_web_model_export.py` first and do not duplicate. **Do not regenerate** these files.

## 6. Candidate findings: implementation bugs vs modelling limitations vs documentation inconsistencies

**The Planner has not confirmed any implementation bug.** Reading the code found the documented
design implemented as described; the items below marked "candidate bug" must be confirmed or refuted
by the Developer with a test. A candidate is confirmed only if a test shows the code contradicts an
Approved/Preliminary decision, a Proposed decision it claims to implement, or its own documented
contract. Each finding keeps its ID through review.

### 6.1 Candidate implementation bugs

| ID | Finding | Evidence | Phase 1 action |
|---|---|---|---|
| F-6 | Model B mask aliasing when a **completed** set reports accuracy None: p = LOW (`performance.py` l.59-60) but both guards permit everything (`constraints.py` l.128, l.155). `reward_for_step` accepts m > 0 with A = None (`set_reward.py` l.380-381 only rejects the converse). Unreachable with `SyntheticPatient` (A is None iff m = 0, `patient.py` l.241) and with the app (`learner.js` l.173), so no current run is affected | Code reading | Confirm unreachability with a property test (every decision-time accuracy not None, both runners, all six profiles, seeded). Add an edge-case test with a stub patient that **documents** the aliasing (assert the current behaviour, name it in the test docstring). **No code change**: changing the runner to fail loudly is D-071 [APPROVAL] |
| F-9 | Pre-training course boundary: with `continue_across_sessions=True` the last completed session of every 20-session course bootstraps from (d_end, p_N) although the next session of that patient never happens (a new patient starts at (2,1,1)), contrary to the premise of D-052 ("the next session continues from that level", DECISIONS l.701-702) | `pretrain_web_agent.py` l.174-192, l.183 | Confirm by a test on a small course (e.g. 2 sessions, recording agent double) that the last step of the last session is learned as truncated. **Do not fix in Phase 1**: a fix changes the training data of the shipped prior, which then must be regenerated (out of scope, TASK.md l.54-55). Record as D-073 [APPROVAL]; quantify the share of affected steps (1 completed session in 20 per patient) |
| F-10 | Under D-052 the bootstrapped completed step is logged with `terminal=True, truncated=False` (`model_b_runner.py` l.160-161) while it was learned as truncated. Documented in the docstring (l.73), so not a bug by itself; a bug only if a consumer (e.g. `scripts/evaluate_web_agent.py`, `scripts/check_low_accuracy_guard.py`, `experiments/analysis.py`) uses `StepRecord.terminal/truncated` to reconstruct learning targets or values | Code reading; consumers not read by the Planner | Developer greps the consumers. If one is wrong: fix only if the fix does not change any committed output or default experiment output; otherwise report [APPROVAL]. If none: reclassify as documentation (assert the logging behaviour in the episode-semantics test) |

Fix policy for Phase 1: only confirmed bugs whose fix changes no default behaviour, no committed web
model file and no default experiment output may be fixed directly, each with a regression test that
fails on the old code. Anything else is reported with a proposed decision.

### 6.2 Modelling / research limitations

| ID | Limitation | Evidence | Alternatives (all Proposed, none adopted) | Isolated Phase 1 experiment |
|---|---|---|---|---|
| F-1 | Set index not in the state (termination type and session bonus depend on t; fatigue grows with t) | `episode.py` l.128-131; MDP_DESIGN §6 R-1, §13; RESEARCH_NOTES §10.3-10.4 (Q values near r_bar/(1-gamma)) | (a) augment with t: |S_A| x (N-1) = 240, |S_B| = 720; (b) a binary "last decision" flag (x 2); (c) keep D-052-style bootstrapping and remove the bonus asymmetry (reward change, out of scope); (d) accept and document | **Recommended (small)**: R3 aliasing reference MDP (test, §8.6) proves when a stationary policy on s is suboptimal. **Optional** E-2: opt-in Model A+t runner variant in `experiments/` (not `backend/`), few seeds, two profiles, frozen evaluation; descriptive only, only if time allows and the Orchestrator agrees (DR-2) |
| F-2 | Within-session fatigue F hidden; depends on the difficulty history | `patient.py` l.178-180, l.225; H-2 | (a) set index + previous difficulty (F is a deterministic function of them given completion when sigma_day = 0); (b) observable fatigue proxy from time per repetition (H-2, §5.6 item 4); (c) previous p / previous action as history feature; (d) POMDP treatment (belief over F) | Exact M-1 (test) and the time-per-repetition information measurement (Exp, §5.6 item 4) |
| F-3 | Day-to-day capacity C_n hidden; p_t is not a sufficient statistic | `patient.py` l.146-155; H-3 | (a) two-set history (p_{t-1}, p_t): 540 states; (b) running mean accuracy bin; (c) belief state | M-3 (Exp) |
| F-4 | The shipped prior is one table over six profiles: profile is a hidden parameter, so the prior is a policy for a mixture | `pretrain_web_agent.py` l.174-192 | per-profile priors; profile-identification feature; rely on per-arm online learning (current) | Per-profile kernels (Exp, H-4) |
| F-5 | Model A + accuracy guards: the mask depends on A_t, not in s | `runner.py` l.311-315; MDP_DESIGN l.411-412 | use Model B with equal thresholds (current web agent); do not use guards with Model A | Deterministic test (M-5) |
| F-7 | D-052 bootstrap state differs from the next session's first decision state (F reset, new C_n, fresh p_1) | `model_b_runner.py` l.128-133; AUD-002 S-1; MDP_DESIGN l.258-260 | session-start flag in the state; bootstrap from an estimate of the next session's first state; a separate boundary discount | Exact M-4 (test) |
| F-8 | Training/inference mask mismatch: prior bootstraps over Valid, app over Permitted | `pretrain_web_agent.py` l.89-93, l.207; `learner.js` l.124 | train with guards (D-048 found it unstable across seeds); keep (current) | Read-only analysis of the committed prior (§5.7, AC-8) |
| F-13 | The meaning of p depends on the repetitions level (HIGH = every repetition hit unless R = 10) | §5.6 item 2 | thresholds per R; p from a smoothed accuracy; more levels | Deterministic table test |
| F-14 | Some states are unreachable within one session from (2,1,1) (L1 distance 5); only courses/the app reach them | §5.2 | none needed; affects interpretation of DEV-008 single-session evaluations | BFS test |
| F-15 | Non-stationarity: g n improvement (sim), recovery (app); constant alpha helps, LAST_OBSERVATION replays stale outcomes of rarely visited pairs | `patient.py` l.148; RESEARCH_NOTES §10.2 | model forgetting, sliding windows (Deferred; later phases) | Exact kernel at n = 0 vs n = 19 (test, H-5) |
| F-16 | gamma = 0.9 per set is also applied across the session boundary (days) under D-052 | §3.6 | boundary-specific discount | None (document) |

The production MDP stays unchanged. Each alternative that the Developer documents goes to
`docs/DECISIONS.md` as **Proposed** (D-068 onward, §11).

### 6.3 Documentation inconsistencies (candidates; the Developer verifies each and fixes the ones in files it owns)

| ID | Location | Inconsistency | Action |
|---|---|---|---|
| F-11 | `docs/js/reward.js` l.57 | "Neumaier summation, to get exactly the same number" as `math.fsum`: Neumaier is not correctly rounded in general | Python test that ports the JS `fsum` verbatim and compares with `math.fsum` on (i) the realistic reward input domain (7-8 terms in [-6, 6]) with a seeded generator and (ii) adversarial inputs. If a difference exists anywhere, record it; if one exists on the realistic domain, it is a potential golden-test fragility (report; JS is not changed in Phase 1 without Orchestrator approval) |
| F-12 | `docs/tests/logic.test.mjs` | No golden trace of a full Model B session (Python `run_episode_model_b` vs JS `SessionLearner`); only the agent-level Dyna-Q trace is golden | Test gap, not a doc error. Propose D-074 [APPROVAL] (a new golden file needs Orchestrator approval); Phase 1 substitutes the line-by-line comparison table of §5.7 |
| F-17 | `docs/MDP_DESIGN.md` l.393-394 | "`SafetyContext` (only `completed_sets`)" contradicts l.403-405 (optional `last_target_accuracy`) | Fix the text |
| F-18 | `backend/training/evaluation.py` l.248-250 (`greedy_path` docstring) | "a frozen policy plays this same difficulty sequence in every session" is false when the gate has accuracy guards (the mask depends on the accuracy); the later paragraph covers only the no-accuracy default | Fix the docstring only (no code change) |
| F-19 | `backend/core/difficulty.py` l.13-14 | "Model B ... is experimental and is not implemented here (D-008)" reads as "not implemented"; Model B exists in `performance.py`/`model_b.py` (D-047) | Point to the Model B modules |
| F-20 | `backend/rl/episode.py` l.9-20 | Terminal table does not mention the D-052 exception of the Model B runner | Add a note |
| F-21 | `backend/training/model_b_runner.py` l.14-16 | "with equal thresholds [the mask] is a function of p_t" lacks the "accuracy not None" condition (F-6) | Add the condition |
| F-22 | `docs/MDP_DESIGN.md` §6 l.164-167 | "The stochastic part of P(s' given s, a) is only whether the episode ends" is true for Model A only | Add the Model B kernel statement |
| F-23 | `AMIT.md` §5 | "Only actions permitted by the safety gate can be chosen or bootstrapped" is true at run time; the prior was trained bootstrapping over Valid (F-8) | AMIT.md is Orchestrator-owned: report only |
| F-24 | `docs/DECISIONS.md` D-047 item 2 (l.573-574) | "reward with the challenge term" is superseded by D-050 ("spec" reward) | Add an annotation note (no status change); statuses are Orchestrator-owned |

## 7. Design and implementation steps

1. Verify every file:line reference of §3 against the working tree; correct any that moved.
2. Search the existing suite for each check of §5 and §8; list "already covered by <test>" or "new".
3. Implement the opt-in analysis module `experiments/mdp_validation.py` (§7.2) with the exact
   reference kernel and the measurement functions. Pure functions, numpy + standard library only,
   explicit seeds/generators, no import from `experiments` into `backend` (D-043).
4. Write the new test files of §8 (developer tests only; never `tests/review/`).
5. Run the measurements (M-3, §5.2 support, §5.6 items 3-4, §5.7 prior analysis) through the CLI with
   recorded commands and seeds; outputs under `results/alg001/` (git-ignored, `.gitignore` l.66-67).
6. Confirm or refute F-6, F-9, F-10, F-11; fix only what §6.1's fix policy allows.
7. Fix the documentation inconsistencies in Developer-owned files (F-17..F-22, F-24).
8. Add Proposed decisions D-068 onward to `docs/DECISIONS.md` (§11), update `docs/MDP_DESIGN.md`
   (§6, §7, §8, §12 and a new "ALG-001 validation" note), `docs/RESEARCH_NOTES.md` (findings),
   `docs/ROADMAP.md` if it tracks phases.
9. Write IMPLEMENTATION.md: Cycle 1 section with the MDP specification draft (§9 outline), the
   findings table with final labels, the four answers (§12.2) and the run log.
10. Update `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md` (every `git status --porcelain`
    path, including `ALGORITHM_AUDIT.md` if the Orchestrator has created it by then) and the owner
    learning material in Hebrew (CLAUDE.md §7).
11. Run the full suite with `.venv\Scripts\python.exe -m pytest` (warnings are errors) and
    `node docs\tests\logic.test.mjs` (must stay 76/76; no JS is changed).

### 7.1 Files to create or change

| Path | Change | Owner |
|------|--------|-------|
| `experiments/mdp_validation.py` | New: exact set kernel, Model B empirical kernel, measurement CLI (`--help` side-effect free, `use_utf8_output()`, `--seed`, `--out-dir`) | Developer |
| `tests/test_mdp_model_a.py` | New (§8.1) | Developer |
| `tests/test_mdp_model_b.py` | New (§8.2) | Developer |
| `tests/test_mdp_reference_kernel.py` | New (§8.3) | Developer |
| `tests/test_mdp_markov_property.py` | New (§8.4, §8.5) | Developer |
| `tests/test_mdp_episode_semantics.py` | New (§5.5, F-6, F-9, F-10) | Developer |
| `tests/test_reference_mdp_learning.py` | New (§8.6) | Developer |
| `tests/test_mdp_python_js_consistency.py` | New (§5.7, F-11); reads committed generated files read-only | Developer |
| `tests/test_cli_console_encoding.py` | Only if it enumerates experiment CLIs and requires registration of the new CLI | Developer |
| `backend/training/evaluation.py`, `backend/core/difficulty.py`, `backend/rl/episode.py`, `backend/training/model_b_runner.py` | Docstring fixes only (F-18..F-21); no behaviour change | Developer |
| `docs/MDP_DESIGN.md`, `docs/DECISIONS.md` (new Proposed entries + D-047 annotation), `docs/RESEARCH_NOTES.md`, `docs/ROADMAP.md` | Documentation | Developer |
| `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md`, owner learning material | Documentation | Developer |
| `workflow/tasks/ALG-001/IMPLEMENTATION.md` | Cycle 1 report + MDP specification draft | Developer |
| `tests/review/**`, `workflow/tasks/ALG-001/REVIEW.md` | Independent tests and verdict | Reviewer |
| `ALGORITHM_AUDIT.md` (root) | Written by the Orchestrator from the reports | Orchestrator |

Not changed: any `backend` behaviour, `docs/js/**`, `docs/js/model/*`, `docs/tests/golden/*`,
`scripts/pretrain_web_agent.py` behaviour, default experiment outputs.

### 7.2 Public interface of `experiments/mdp_validation.py` (proposal; the Developer may adjust names)

```python
@dataclass(frozen=True)
class SetOutcomeDistribution:
    quit: float          # P(the set is not completed)
    low: float           # P(completed and level LOW)
    medium: float
    high: float
    fatigue_end: float   # F after the last repetition IF completed (deterministic)
    hit_pmf: np.ndarray  # P(k hits given completed), k = 0..R; sums to 1

def exact_set_outcome(profile: PatientProfile, capacity_deg: float, fatigue_start: float,
                      settings: ExerciseSettings, performance: PerformanceProxyConfig) -> SetOutcomeDistribution: ...

def exact_session_outcomes(profile: PatientProfile, capacity_deg: float,
                           settings_per_set: Sequence[ExerciseSettings],
                           performance: PerformanceProxyConfig) -> tuple[SetOutcomeDistribution, ...]:
    """Set j's distribution conditional on sets 1..j-1 completed; F between sets (1 - rho) F."""

def poisson_binomial_pmf(probabilities: Sequence[float]) -> np.ndarray: ...
def normal_cdf(x: float) -> float:  # 0.5 * (1 + math.erf(x / sqrt(2)))
def empirical_model_b_kernel(logs) -> dict[tuple[int, int], np.ndarray]: ...  # counts per (s_B, a) over 180 next states
```

Formulas the kernel must implement (from `patient.py` l.188-225 and RESEARCH_NOTES §6.1):

    F_1 = fatigue_start;   for k = 1..R:
      A_k = C (1 - kappa F_k);  d_k = theta / A_k;  s_k = max(0, d_k - 1) + F_k
      q_k = min(1, lam max(0, s_k - s_star))                 (quit before repetition k)
      aim_k = min(theta, A_k);  sd_k = sigma (1 + nu F_k);  mu_k = aim_k - theta
      h_k = Phi((tau - mu_k) / sd_k) - Phi((-tau - mu_k) / sd_k)   (hit probability)
      F_{k+1} = min(1, F_k + phi d_k)
    P(completed) = prod_k (1 - q_k);  quit = 1 - P(completed)
    hits given completed ~ PoissonBinomial(h_1..h_R)   (u_k and z_e independent)
    low/medium/high = P(completed) * sum of the pmf over k with level(k / R) = LOW/MEDIUM/HIGH

Edge cases: q_k = 1 (certain quit; later repetitions irrelevant); `capacity_deg` given explicitly
(sigma_day ignored, so tests use `session_variability_sd = 0` variants or pass C directly);
level(k/R) via `performance_level` so the same >= semantics are used. The quit probability is the
probability that the set is not completed (early termination), which in the runner is a PATIENT_QUIT
step for t >= 1 and a first-set quit for set 1.

## 8. Test plan

General rules: pytest + numpy + standard library only; fixed seeds (`numpy.random.default_rng(seed)`
or `make_streams(seed)`); properties, not fragile exact values; warnings are errors (no numpy
RuntimeWarning, use explicit guards); total added runtime target <= 30 s on this machine (report the
measured time). Every statistical tolerance is stated in the test with its derivation. Profile variants
for exact tests are built with `dataclasses.replace(get_profile(name), session_variability_sd=0.0)`
inside the test and are labelled [SIM] test settings.

### 8.1 `tests/test_mdp_model_a.py` (deterministic)

- Exhaustive over 60 states x 7 actions: valid iff the new level is in range; `apply_action` changes
  exactly one coordinate by exactly 1 (or none for KEEP); KEEP valid everywhere; inverse pairs return
  to s; sum of |Valid(s)| = 326; |Valid(s)| = 1 + (number of dimensions not at their upper bound) +
  (number not at their lower bound), so it lies in [4, 7], equals 4 exactly at the 8 corners of the
  5x3x4 grid and 7 exactly at interior states (assert both counts from an independent enumeration).
- Index bijection and row-major order (cite existing tests if present).
- Reachability BFS from (2, 1, 1): all 60 reachable; shortest decision count = L1 distance; the set of
  states with L1 distance > N - 1 = 4 (unreachable within one session) computed and asserted against
  an independent enumeration (F-14).
- Deterministic transition examples (worked, used in the spec): (2,1,1) + INCREASE_ANGLE -> (3,1,1);
  (2,1,1) + INCREASE_ZONE -> (2,2,1) (easier); (0,0,0) + DECREASE_ANGLE -> InvalidActionError; at
  (4,2,3) the valid set is {KEEP, DECREASE_ANGLE, DECREASE_ZONE, DECREASE_REPS}.
- Mask aliasing under Model A with guards (F-5, M-5): for one state s, contexts with A = 0.5, 0.75,
  0.95 give three different permitted sets; the Model A index is the same.

### 8.2 `tests/test_mdp_model_b.py` (deterministic + short seeded runs)

- 180 states, 978 valid (s_B, a) pairs (= 3 x 326); index_B // 3 = index_A, index_B % 3 = p.
- Successor support: in seeded runs of `run_episode_model_b` (all six profiles, a few sessions each,
  both D-052 settings), every logged step has next_state_index // 3 == index_A(f(s_A, a_exec)) and
  next level == level(observation.target_accuracy); the empirical row of each (s_B, a) sums to 1 and is
  supported on at most 3 states (§5.1, §5.3).
- Mask is a function of (s_A, p) (M-5): for all 60 difficulty states and every accuracy in a grid that
  includes 0, 1, the thresholds, the thresholds minus one ulp (`math.nextafter`) and every k/R for
  R in {3, 5, 7, 10}, the guarded permitted set depends on the accuracy only through
  `performance_level(accuracy)`. Negative control: with a guard threshold different from the level
  threshold (e.g. 0.5 vs 0.6, test-only) the property fails for at least one state; assert that
  failure (documents the coupling, D-072).
- Exact boundary semantics: for every R and k, `performance_level(k / R)` equals the level from
  `fractions.Fraction(k, R)` compared with Fraction(3, 5) and Fraction(9, 10); the guards fire exactly
  at the same boundaries.
- Granularity table (F-13): for each R, the set of achievable levels and the accuracies in each level
  equal the table of §5.6 item 2 (computed, not hard-coded as floats: compare Fractions).
- F-6 edge case: a stub `SessionPatient` returning a completed set with `target_accuracy=None` gives
  p = LOW while the guarded mask permits harder actions; asserted and documented as current behaviour.

### 8.3 `tests/test_mdp_reference_kernel.py` (exact + stochastic)

- `normal_cdf`, `poisson_binomial_pmf`: sums to 1 within 1e-12; mean = sum h_k; degenerate cases
  (all h = 0, all h = 1).
- Normalisation of `exact_set_outcome` on a grid (each profile variant, 3 difficulties, F in
  {0, 0.3, 0.9}): quit + low + medium + high = 1 within 1e-12; all in [0, 1].
- Deterministic consequences: P(quit) = 0 when every s_k <= s_star (cross-check with RESEARCH_NOTES
  §6.3 P-4 at 30/15/3); P(HIGH) < 1e-12 for a `limited` variant at 150 deg (impossible transition in
  practice, §5.2). The Developer derives each claim from the formula first and states it in the test.
- Stochastic agreement (MC): for at least three (profile variant, settings, F/C) cases chosen to give
  mixed outcomes, n = 4000 seeded first sets of `SyntheticPatient` (fresh patient per sample, or one
  patient with `start_session` per sample and `sigma_day = 0`): per-category |p_hat - p| <=
  4 sqrt(p (1 - p) / n) + 1e-9 and a chi-square statistic below the df-appropriate critical value at
  alpha = 1e-4 (§4.2 M-2). Also compare the mean hit count given completion with sum h_k.
- Multi-set agreement: `exact_session_outcomes` for KEEP at constant difficulty over 5 sets vs the
  simulator's conditional frequencies (set j given sets 1..j-1 completed), same tolerance rule.

### 8.4 `tests/test_mdp_markov_property.py` (exact first, MC second)

- H-1/H-2 (M-1): exact P(quit) and P(level) at set j for KEEP at constant difficulty differ between
  j = 2 and j = 5 for a fatigue_sensitive variant by more than a margin derived from the exact values.
- H-2 history aliasing (exact): two difficulty histories that reach the same s_A at the same j with
  all sets completed (e.g. [hard, hard, decrease] vs [easy, easy, increase], chosen and justified by
  the Developer) give different exact next-set distributions: Model A aliasing. Because F given
  completion does not depend on the hits, the same (s_A, p) also aliases (Model B aliasing).
- H-5 (exact): `gradually_improving` variant, kernel at n = 0 vs n = 19 differs (non-stationarity).
- H-8 / M-4 (exact): next-set distribution at d with F = (1 - rho) F_end (what D-052 bootstraps from)
  vs F = 0 (the next session's first set) differs for at least one default-configuration state.
- H-10 / F-6: in seeded runs of both runners and the frozen evaluation, every decision-time accuracy
  is not None (all six profiles).
- No test asserts the outcome of a hypothesis that is not mathematically implied (H-3, H-4 history
  and profile-mixing effects are measured by the CLI and reported, not asserted).

### 8.5 Measurements by `experiments/mdp_validation.py` (descriptive; IMPLEMENTATION.md tables)

Each with command line, seed and output path:
1. M-3 history dependence of P(p_{t+1} given s_A, p_t, KEEP) on p_{t-1} for `variable` and
   `intermediate` (bootstrap 95% CIs, keyed generators).
2. Per-profile kernels at 3-5 difficulties (H-4 mixture).
3. Within-MEDIUM sub-bin predictive difference (§5.6 item 3).
4. Correlation of time-per-repetition change with latent F (§5.6 item 4).
5. Prior analysis (read-only `docs/js/model/dyna_q_prior.json`): count of states whose greedy action
   over Valid differs from the greedy action over the p-implied Permitted set; count of the 978 valid
   pairs with zero `updateCounts` (§5.2, §5.7, F-8).
6. Optional E-2 (DR-2): Model A+t runner variant, 3 seeds, `intermediate` and `fatigue_sensitive`,
   frozen evaluation completion and D; clearly labelled descriptive, not a learning study.

### 8.6 `tests/test_reference_mdp_learning.py` (reference MDPs with known optimal solutions)

All reference MDPs are defined inside the test (integers and masks only, like the real agent sees).
Value iteration in the test: Q_{k+1}(s,a) = sum over outcomes of p (r + gamma [not terminal]
max over M(s') of Q_k(s', a')), masked max identical to `td_target`, iterate until max |delta| < 1e-12;
gamma = 0.9 (spec EQ17), alpha = 0.1 (EQ15).

- R1 deterministic, episodic, masked: >= 5 states, 3 actions (KEEP/UP/DOWN-like), at least one
  forbidden action in a non-boundary state (a guard), at least one terminal transition (y = r) and
  one truncated transition (bootstraps; in value iteration it is a continuing transition), a unique
  optimal policy with an action gap >= 0.2 among permitted actions (assert the gap from the VI result).
  (a) Sample-driven: call `QLearningAgent.learn` on uniformly drawn permitted (s, a) pairs (seeded)
  for a fixed budget derived from the contraction rate (state the derivation); assert max |Q - Q*| <
  1e-6 over permitted pairs and `greedy_policy` == pi*.
  (b) Episode-driven with `select_action` at epsilon = 1 (constant schedule) and seeded uniform
  starts: max |Q - Q*| < 1e-3 and greedy policy == pi*.
  (c) Dyna-Q with n in {0, 10}, both model kinds: n = 0 identical to (b) bit for bit (cite the
  existing equivalence tests instead if they already cover it); n = 10 reaches max |Q - Q*| < 1e-3
  with fewer real steps than n = 0 (assert on 3 fixed seeds; if the margin is not robust on all 3,
  report it as descriptive instead of asserting).
  (d) Forbidden entries are never updated (stay Q0) and never selected.
- R2 stochastic rewards and transitions (no terminal ambiguity), unique pi* with action gap >= 1:
  Q-Learning and Dyna-Q ALL_OUTCOMES with epsilon = 1 recover pi* exactly and Q within a tolerance
  derived from the constant-alpha noise (state the derivation, e.g. a multiple of
  sqrt(alpha / (2 - alpha)) times the target standard deviation); LAST_OBSERVATION: assert only
  pi* recovery when the gap is large, and record (not assert) its larger Q error.
- R3 time aliasing (the set-index question, F-1): finite horizon H = 3 decisions, base states
  {0, 1, 2}, reward of the last decision differs (a "completion bonus" depending on s'), chosen so
  that the optimal action at the same base state differs between t = 1 and t = H (assert from VI on
  the augmented (s, t) MDP). Show: (i) any stationary policy on s is suboptimal for some (s, t)
  (enumerate the |A|^|S| stationary deterministic policies, evaluate each exactly on the augmented
  MDP, assert none attains V*); (ii) Q-Learning on the augmented state recovers pi*; (iii) Q-Learning
  on the aliased state (drop t, terminal at t = H): the greedy policy it ends with is stationary, so its
  exact value on the augmented MDP is below V*(s_1, 1) by at least the margin computed in (i). (iii) is
  implied by (i); the test checks it on the actually learned table and does not assume the aliased
  learner converges to a particular policy.
- R4 runner-level known optimum: a stub `SessionPatient` whose observation does not depend on the
  settings (always completed, never quits, fixed A inside the MEDIUM band so that no guard fires, fixed
  Q and T), a test-local `RewardConfig` with `change_cost = 0.25` and **session_completion_bonus = 0**
  (so the per-step reward r0 - c [a != KEEP] does not depend on s or t). Care is needed: with a
  terminal last step (D-023) the learned values of different states differ through the aliased
  terminal/continue mix (F-1), so "KEEP everywhere" is **not** guaranteed for Model A with N = 5.
  Therefore:
  (a) Model A `run_episode` with N = 2 (one decision, always terminal): exact Q*(s, a) = r0 - c [a !=
  KEEP]; assert |Q - Q*| < 1e-6 at every pair updated at least m times (m derived from (1 - alpha)^m)
  and greedy = KEEP at those states.
  (b) Model B `run_episode_model_b` with N = 5 and `continue_across_sessions=True` (every step
  bootstraps, no terminal asymmetry): Q*(s, KEEP) = r0 / (1 - gamma), Q*(s, change) = Q*(s, KEEP) - c
  for every state; train Dyna-Q (n = 100, epsilon = 1) for a fixed number of sessions; assert greedy =
  KEEP at well-visited states and report max |Q - Q*| (assert a tolerance only if the run shows it is
  met with margin on 3 seeds).
  (c) Descriptive only: Model A with N = 5 and the terminal last step; report whether KEEP is greedy
  everywhere and explain any exception through F-1 (this illustrates the aliasing, it is not a pass/fail
  test).
  This validates the runner + reward + agent wiring against a known optimum.

### 8.7 `tests/test_mdp_episode_semantics.py` and `tests/test_mdp_python_js_consistency.py`

- Episode semantics: the §3.8 table, row by row, with a recording agent double: flags passed to
  `learn`, `next_mask is None` iff terminal, Dyna-Q stored outcome, logged flags (F-10), epsilon
  decay rule, first-set quit (no learn), quit at the last set (PATIENT_QUIT), N = 2 boundary, and the
  F-9 course-boundary behaviour of `pretrain` on a reduced configuration (monkeypatch the module
  constants `SESSIONS_PER_PROFILE`, `COURSE_SESSIONS` in the test; do not run the full pre-training).
- Python <-> JS constants (read-only): thresholds of `model_a.js` equal `performance.py` and the
  guard constants of `pretrain_web_agent.py`; alpha, gamma, planning steps, `continueAcrossSessions`;
  prior JSON shape 180 x 7, finite, `stateModel == "B"`, `performanceThresholds` equal. Skip whatever
  `tests/test_web_model_export.py` already checks.
- F-11: Python port of the JS `fsum` (verbatim algorithm) vs `math.fsum` on seeded realistic inputs and
  constructed adversarial inputs; assert the realistic-domain result and record any adversarial
  difference (the test documents, it does not change JS).

Parallel test design: yes. The Developer owns `tests/test_mdp_*.py`, `tests/test_reference_mdp_learning.py`;
the Reviewer writes independent tests only under `tests/review/` (e.g. an independent derivation of the
exact kernel and of value iteration), never editing Developer files.

## 9. Outline of the MDP specification (Developer writes it into IMPLEMENTATION.md)

The Orchestrator copies it into the root `ALGORITHM_AUDIT.md`. Every statement carries a label:
[REQ] spec, [IMPL] code fact with file:line, [SIM] simulation value, [PROP] proposal, [EVID] measured in
ALG-001 (command + seed), [APPROVAL] needs a human decision. Required sections:

1. **Scope and sources.** Spec sections and equations used; code revision (working tree after
   INT-001); what is Model A and Model B and where each is used (§3.1).
2. **Decision epoch and timing.** Set-level decisions; the diagram set 1 -> decision 1 -> set 2 ...
   -> set N; which observation feeds the state, the mask and the reward of each step.
3. **State spaces.** Tables: dimension, levels, [SIM] physical values, harder direction; index
   formulas and inverses for A and B; sizes 60 / 180; valid pairs 326 / 978; p definition with the
   granularity table per R.
4. **Action space.** The 7 actions with effect and difficulty direction; Valid, Permitted and the
   mask; the gate equation a_exec = Gate(s, a_prop, context) with Permitted(s, context) subset of
   Valid(s); KEEP fallback.
5. **Transition model.** Equations:
   - d_{t+1} = f(d_t, a_exec) (deterministic);
   - Model A: P(s' given s, a) = 1[s' = f(s, a)], with P(end given s, a, hidden) separate;
   - Model B: P((d', p') given (d, p), a) = 1[d' = f(d, a)] * P(p' given d', hidden);
   - the simulator kernel: per-repetition q_k, h_k, F recursion, Poisson-binomial hits (§7.2), and
     the between-set and between-session rules.
   Worked transition examples (at least four): a deterministic difficulty move; an invalid move; a
   Model B example with exact probabilities for one profile variant (numbers from the exact kernel,
   with the command that produced them); a quit example; a D-052 bootstrap example.
6. **Reward.** The formula with the two configurations (simulation default, web "spec") as a table;
   the outcome table (bonus, penalty, change cost); R as a function of the next observation.
7. **Episodes, terminal and truncated.** The §3.8 table; TD targets; D-052; first-set quit; the
   course structure of pre-training; the app's session-end semantics.
8. **Initial-state distribution** (§3.7 table).
9. **Discount and learning constants**, including epsilon schedules in training vs the app.
10. **Safety constraints** as action-set restrictions; where each is active (§3.9).
11. **Markov-property analysis.** The hidden-variable table (§4.1) with the final evidence column;
    the classification table (§4.3) with the final verdicts.
12. **Transition-model validation results** (§5): normalisation, reachability (incl. the
    within-session unreachable states), impossible transitions, boundaries, terminal handling,
    discretisation, Python <-> JS table.
13. **Reference-MDP results** (§8.6): what was shown, tolerances.
14. **Assumptions** (numbered, each labelled [SIM]/[PROP]/[APPROVAL]).
15. **Limitations** (F-1..F-16 final wording) and **documentation fixes** made.
16. **Findings table** with the three labels and final status (confirmed / refuted / reclassified).
17. **Answers to the four questions** (§12.2) and **proposed decisions** (D-068 onward).

## 10. Risks and dependencies

- R-1 Over-claiming: statistical measurements on one simulator are not evidence about patients;
  every number must carry its command, seed and "[SIM], descriptive".
- R-2 Fragile tests: tolerances must be derived (exact or 4-sigma); thresholds of "difference"
  tests come from the exact kernel, not from a simulator run.
- R-3 Runtime: Monte Carlo tests can slow the suite; budget <= 30 s added; use the exact kernel
  wherever possible.
- R-4 Scope creep into learning studies (Phase 2+): E-2 is optional and small; no convergence or
  reward studies.
- R-5 Accidental behaviour change: docstring-only edits in `backend/`; the Reviewer checks that the
  backend diff is documentation only (or confirmed-bug fixes allowed by §6.1).
- R-6 Generated files: any change to `docs/js/model/*` or `docs/tests/golden/*` is forbidden without
  Orchestrator approval; `scripts\export_web_model.py --check` must still report up to date.
- R-7 The kernel derivation depends on the simulator's draw order and formulas; if the Developer finds
  a mismatch between `patient.py` and RESEARCH_NOTES §6.1, that is itself a finding (doc or bug).
- R-8 `learning/CURRENT_STATE.md` porcelain test: every new file must be listed or the suite fails.
- R-9 Dependency on ALG-001A: the Orchestrator reconciles; the Developer does not wait for it.
- R-10 The extracted spec text may be stale relative to the .docx; the Planner could not verify
  (no shell). The Orchestrator should regenerate it if the .docx changed.

## 11. Decisions required (human approval)

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| DR-1 / D-068 [APPROVAL] | Adopt the documented classification "Model A and Model B are approximations of a POMDP with a time-inhomogeneous termination/reward and non-stationary sessions; tabular Q-Learning learns a behaviour-dependent fixed point" as the project's official framing (ALGORITHM_AUDIT, defence) | accept / revise after ALG-001A reconciliation | Accept after the evidence of §8 is in | mathematical / academic |
| DR-2 / D-069 [APPROVAL] | Run the optional E-2 set-index experiment in Phase 1? | yes (small, descriptive) / defer to Phase 2 | Defer unless the Orchestrator wants evidence beyond R3; R3 already proves the mechanism | scope |
| DR-3 / D-070 | Record fatigue/history proxies (time-per-repetition trend, previous p, two-set history) as research proposals | record as Proposed / drop | Record as Proposed; no implementation | mathematical / clinical (any fatigue signal is [APPROVAL]) |
| DR-4 / D-071 [APPROVAL] | Model B runner (and app) behaviour for a completed set without accuracy | keep (LOW, guards inactive) / fail loudly / map to a defined level and guard state | Fail loudly in Python (consistent with "invalid data raises", D-034); decide the JS behaviour separately | architectural |
| DR-5 / D-072 | Tie the guard thresholds to the Model B thresholds by an invariant | test-only invariant on the shipped configuration (no behaviour change) / runtime assertion | Test-only now (Phase 1 may add it, it changes nothing); runtime assertion Proposed | architectural |
| DR-6 / D-073 [APPROVAL] | Pre-training course boundary (F-9): make the last session of a course terminal (or bootstrap from the fresh start state) | fix + regenerate prior / keep and document | Keep and document in Phase 1; a fix needs prior regeneration and re-evaluation (later task) | mathematical |
| DR-7 / D-074 [APPROVAL] | Add a runner-level Python -> JS golden session trace (new golden file + node test) | yes / no | Yes in a later task (touches `docs/tests/golden`, Orchestrator approval) | architectural |
| DR-8 [APPROVAL] | Any adoption of a new state representation (set index, fatigue proxy, history) | Phase 2+ academic decision | Not in Phase 1 | academic |

No new clinical threshold is introduced. All existing thresholds (0.6, 0.9, levels, challenge band)
stay [SIM], TBD, requires validation. No new dependency.

## 12. Acceptance criteria and the four questions

### 12.1 Acceptance criteria

- AC-1: IMPLEMENTATION.md contains the MDP specification with all 17 sections of §9; every [IMPL]
  statement has a file:line reference that matches the working tree (the Reviewer spot-checks at least
  15 references).
- AC-2: The hidden-variable table (§4.1) is complete for this implementation, separates variables that
  exist from those only in the generic list, and gives for each a hypothesis, the evidence actually
  obtained (exact / MC / Exp / code reading) and a verdict; the classification (§4.3) is stated per
  model and per context (simulator research, pre-training, app).
- AC-3: `tests/test_mdp_model_a.py` and `tests/test_mdp_model_b.py` implement §8.1-§8.2, including the
  326/978 counts, the BFS reachability with the within-session unreachable set, the exact-rational
  boundary tests, the granularity table, the mask-is-a-function-of-(s_A, p) property with its negative
  control, and the F-6 edge case.
- AC-4: `experiments/mdp_validation.py` implements the exact kernel of §7.2; `tests/test_mdp_reference_kernel.py`
  shows normalisation within 1e-12 and agreement with `SyntheticPatient` within the stated statistical
  tolerances for >= 3 single-set cases and one 5-set KEEP sequence, with fixed seeds.
- AC-5: `tests/test_mdp_markov_property.py` shows exactly (no sampling) the set-index dependence, the
  difficulty-history aliasing for Model A and Model B, the non-stationarity of `gradually_improving`,
  and the D-052 boundary aliasing; and shows by seeded runs that no decision-time accuracy is None.
- AC-6: `tests/test_reference_mdp_learning.py` implements R1-R4: value iteration with the same masked
  max and terminal rule as `td_target`; Q-Learning and Dyna-Q recover pi* and Q* within the stated
  tolerances; forbidden actions are never updated or selected; the R3 aliasing proof; the R4
  runner-level known optimum for Model A and Model B (both D-052 settings).
- AC-7: `tests/test_mdp_episode_semantics.py` checks every row of the §3.8 table for both runners and
  the app-equivalent D-052 setting, first-set quit, last-set quit, N = 2, F-9 and F-10.
- AC-8: The Python <-> JS comparison table (§5.7) is in IMPLEMENTATION.md with file:line on both sides
  and a verdict per row; the constants test passes; the read-only prior analysis (greedy-over-Valid vs
  greedy-over-Permitted counts; zero-update pairs) is reported with its command.
- AC-9: The discretisation analysis (§5.6) is reported: granularity table (tested), mask dependence
  (tested), within-level predictive difference and the time-per-repetition information measurement
  (descriptive, with seeds and CIs).
- AC-10: Every finding F-1..F-24 has a final label (implementation bug / modelling-research
  limitation / documentation inconsistency) and status (confirmed + fixed with a regression test that
  fails on the old code / confirmed + deferred with a Proposed decision / refuted with evidence /
  reclassified).
- AC-11: No production behaviour changed: the backend diff is docstrings only plus fixes allowed by
  §6.1; `docs/js/**`, `docs/js/model/*`, `docs/tests/golden/*` unchanged; `scripts\export_web_model.py
  --check` reports up to date; default experiment outputs unchanged (the Developer states how this was
  checked, e.g. a quick default run compared with the pre-change output).
- AC-12: `docs/DECISIONS.md` gains Proposed entries starting at D-068 (no status changes to existing
  entries; D-065..D-067 untouched); `docs/MDP_DESIGN.md` gains an ALG-001 note and the doc fixes of §6.3.
- AC-13: Every number in IMPLEMENTATION.md comes from a run whose command line and seed are recorded;
  no number is copied from this plan as a result.
- AC-14: The full suite passes with `.venv\Scripts\python.exe -m pytest` (warnings as errors); the
  added tests run in <= 30 s in total (measured and reported); `node docs\tests\logic.test.mjs` still
  passes 76/76.
- AC-15: Only numpy, pytest and the standard library are used; `requirements.txt` and
  `pyproject.toml` unchanged.
- AC-16: `learning/CURRENT_STATE.md` lists every `git status --porcelain` path; a DEVELOPMENT_JOURNAL
  entry exists; the owner learning material (Hebrew) explains the MDP specification and the Markov
  verdict.
- AC-17: IMPLEMENTATION.md answers the four questions of §12.2 explicitly, each answer citing the
  tests and measurements that support it.

### 12.2 The four questions Phase 1 must answer

The Developer answers each in IMPLEMENTATION.md with evidence. The Planner's expected form (hypotheses
to be confirmed or overturned, not answers):

1. **Is the current MDP formulation mathematically appropriate?** Expected: the difficulty dynamics,
   action constraints, safety masking and TD semantics are internally consistent and implemented as
   designed (tests of §8.1-§8.2, §8.6-§8.7); as a model of the patient process, neither state is
   Markov (exact proofs of §8.4), so the formulation is an approximation of a POMDP that is
   time-inhomogeneous and non-stationary. State which requirement-level statements (spec §3.4.4
   "probability of moving from one state to another") hold for which model.
2. **What information is missing?** Expected candidates with evidence of their effect: the set index;
   within-session fatigue (and the difficulty history that determines it); the session's capacity (only
   partly captured by p); the patient type (pre-training mixture); the session boundary under D-052;
   pain (not modelled anywhere).
3. **Can the agent learn an appropriate policy from these states?** Expected: on MDPs that satisfy the
   assumptions, the implementation provably recovers the optimal policy (R1, R2, R4); with the
   aliasing of this problem, a stationary policy on s can be strictly suboptimal (R3) and the learned
   fixed point depends on visitation. Whether the learned policy is "appropriate" for patients is not
   answerable in Phase 1 (later phases; unit tests are not evidence of learning).
4. **What modelling limitations remain?** Expected: F-1..F-5, F-7, F-8, F-13..F-16, plus the
   sim-to-real factors of Spec §3.8 II, with the proposed alternatives and their decision IDs.

## 13. Deferred (out of scope)

- Convergence/learning-curve studies, reward redesign, personalisation experiments (later phases).
- Any change of the production state representation, reward, learning rule or thresholds.
- Regenerating `docs/js/model/*` or `docs/tests/golden/*`; fixing F-9 (needs regeneration).
- The runner-level golden trace (D-074) and any JS change.
- POMDP methods (belief states, recurrent policies), model forgetting, prioritized sweeping.
- A fatigue or pain signal in the app; any clinical threshold.
- Reward strategies C1-C4 (D-064, DEV-009) and the C2 history reference.
- AMIT.md updates (Orchestrator-owned; F-23 is reported).

## 14. Developer handoff prompt

```
Task ID: ALG-001 (Algorithmic validation, Phase 1: MDP validation). Cycle 1.

Input files:
- workflow/tasks/ALG-001/TASK.md and workflow/tasks/ALG-001/PLAN.md (this plan; §3-§12 are binding)
- CLAUDE.md, AMIT.md, docs/MDP_DESIGN.md, docs/DECISIONS.md, docs/RESEARCH_NOTES.md (§6, §10),
  docs/REWARD_RESEARCH.md (§7), references/extracted/project_specification.txt (§3.4-§3.10),
  references/extracted/project_specification_equations.txt
- Code: backend/core, backend/rl, backend/reward/set_reward.py, backend/safety, backend/simulation,
  backend/training, scripts/pretrain_web_agent.py, docs/js/{rl,learner,reward,difficulty,session}.js,
  docs/js/model/model_a.js and dyna_q_prior.json (read-only)
- Existing tests listed in PLAN §5 (search before adding)

Approved decisions: every Approved/Preliminary entry of docs/DECISIONS.md; the Proposed D-047..D-056
are the current baseline and must not be changed (TASK.md "Approved decisions that apply"); alpha 0.1
and gamma 0.9 from the spec; Model B stays experimental. New decisions start at D-068, status Proposed.

Expected outputs:
1. experiments/mdp_validation.py (exact set kernel, empirical Model B kernel, measurement CLI;
   --help without side effects; outputs only under results/alg001/).
2. New tests: tests/test_mdp_model_a.py, test_mdp_model_b.py, test_mdp_reference_kernel.py,
   test_mdp_markov_property.py, test_mdp_episode_semantics.py, test_reference_mdp_learning.py,
   test_mdp_python_js_consistency.py (PLAN §8).
3. Docstring-only fixes F-18..F-21; doc fixes F-17, F-22, F-24; Proposed D-068.. entries; MDP_DESIGN
   ALG-001 note; RESEARCH_NOTES findings.
4. workflow/tasks/ALG-001/IMPLEMENTATION.md "Cycle 1": the MDP specification (PLAN §9, 17 sections),
   the findings table with final labels/status, the Python<->JS table, the measurement results with
   commands and seeds, the four answers, files changed, test results, runtime of the new tests.
5. learning/DEVELOPMENT_JOURNAL.md entry, learning/CURRENT_STATE.md (all porcelain paths), owner
   learning material (Hebrew) on the MDP specification and the Markov verdict.

Scope restrictions:
- Do NOT change the production MDP, reward, learning rules, thresholds, defaults or the research
  methodology. Backend edits are docstrings only, plus fixes of confirmed bugs allowed by PLAN §6.1
  (no default output or committed file changes), each with a regression test that fails on old code.
- Do NOT touch docs/js/**, docs/js/model/*, docs/tests/golden/*, tests/review/**, AMIT.md,
  ALGORITHM_AUDIT.md, workflow status files, approval statuses in DECISIONS.md.
- Do NOT regenerate the prior or run the full pre-training. Optional E-2 only if the Orchestrator
  says so (DR-2).
- Git read-only (no commit, push, stage, branch, stash, reset, clean). No new dependency.
- Do not invent clinical thresholds or references; profile variants are [SIM] test settings.
- Every reported number comes from an actual run with a recorded command and seed.

Acceptance criteria: PLAN §12.1 AC-1..AC-17.

Instructions:
- Start by verifying the file:line references of PLAN §3; fix wrong ones in your spec, not here.
- Build the exact kernel first (PLAN §7.2) and use it to derive every margin and threshold your tests
  assert; never tune a margin on a simulator run.
- Statistical tests: fixed seeds, 4-sigma per-category bounds and a chi-square check (PLAN §4.2 M-2);
  state the derivation in the test.
- For each candidate F-6, F-9, F-10, F-11: confirm or refute with a test; follow the fix policy of
  PLAN §6.1; report anything else as a Proposed decision with [APPROVAL].
- Keep total added test runtime <= 30 s; report the measured time.
- Run .venv\Scripts\python.exe -m pytest (full suite) and node docs\tests\logic.test.mjs before
  reporting; report the exact counts.
- Stop after Cycle 1; do not start Phase 2.
```

## 15. Reviewer handoff prompt

```
Task ID: ALG-001 (Algorithmic validation, Phase 1: MDP validation). Review cycle 1.

Input files:
- workflow/tasks/ALG-001/TASK.md, PLAN.md, IMPLEMENTATION.md (Cycle 1)
- The code and docs listed in PLAN §1; the Developer's new tests and experiments/mdp_validation.py
- git status / git diff (read-only)

Approved decisions: as in TASK.md; D-047..D-056 are the baseline and must be unchanged; new decisions
from D-068 must be Proposed only.

Expected outputs:
- Independent tests under tests/review/ (for example: an independent implementation of the exact set
  kernel from RESEARCH_NOTES §6.1 compared with the Developer's; an independent value iteration for
  R1/R3; mutation checks showing the key tests fail when the code is broken: e.g. swap >= for > in
  performance_level, drop the terminal check in td_target, bootstrap a quit under D-052, apply the
  guard with a different threshold).
- workflow/tasks/ALG-001/REVIEW.md "Cycle 1" with verdict APPROVED / CHANGES_REQUIRED / BLOCKED.

Scope restrictions: write only tests/review/** and REVIEW.md. Git read-only. No new dependency.

Acceptance criteria: PLAN §12.1 AC-1..AC-17, verified independently.

Instructions:
- Spot-check at least 15 file:line references of the specification against the working tree.
- Verify the exact kernel derivation against patient.py line by line (draw order, quit-before-hit,
  fatigue update only for performed repetitions, between-set recovery).
- Check that statistical tolerances are derived, seeds fixed, and no margin was tuned on a run.
- Check that no assertion claims more than the evidence (hypotheses H-3/H-4 are descriptive only).
- Check that the backend diff is docstrings only (or allowed confirmed-bug fixes with regression
  tests that fail on the old code), that docs/js/**, docs/js/model/*, docs/tests/golden/* are
  unchanged, and that scripts\export_web_model.py --check reports up to date.
- Re-run the CLI measurements with the recorded commands and confirm the reported numbers.
- Check every finding F-1..F-24 has a label and status, and that the four questions are answered with
  evidence.
- Check DECISIONS.md: only new Proposed entries from D-068, no status changes.
- Check CURRENT_STATE.md lists every porcelain path (the porcelain test passes).
- Run the full suite (.venv\Scripts\python.exe -m pytest) and node docs\tests\logic.test.mjs.
- Note any disagreement with the parallel analysis in workflow/tasks/ALG-001A/ if it is available,
  for the Orchestrator's reconciliation; do not edit it.
```

---

# Revision 2 (2026-12-20): pre-registered state-representation experiment (ALG-001 Cycle 2)

Author: Planner · Revision: 2 · Date: 2026-12-20. Revision 1 above is kept unchanged.

**Why this revision.** TASK.md approvals log, row "Owner resume brief (after the usage limit)"
(2026-12-20): the owner **supersedes the D-069 deferral** and asks for isolated experiments comparing
the current state with alternatives (set index, fatigue proxy, capacity/profile information,
session-boundary handling) and for measuring policy quality, as ALG-001 Cycle 2 (opt-in only; defaults
and the deployed prior unchanged). The same row names further deliverables (SPEC_IMPLEMENTATION_GAP.md,
root-cause investigation of the 68 % / ~1 % / 86 % evaluation results, profile-parameter audit,
persistence-isolation checks); **they are not planned in this revision** (see R2.12) and need their own
plan section or task record from the Orchestrator.

**Inputs read for this revision:** TASK.md (approvals log l.108-111), IMPLEMENTATION.md Cycle 1 (all),
ALGORITHM_AUDIT.md (Part 1 headings), `references/extracted/final_project_official.txt` §4.4-§4.5
(l.99-156) and §4.9 IV (l.201), `scripts/evaluate_web_agent.py` (metric definitions l.16-23, l.95-140),
`experiments/analysis.py` (bootstrap helpers l.284-383), `experiments/svg_plot.py` (function list),
`experiments/mdp_validation.py` (function list). Primary spec for this program: `FINAL PROJECT.docx`
via `final_project_official.txt` (TASK.md l.111). Its §4.4/§4.5 text matches the older §3.4/§3.5 cited in
revision 1 (same paragraphs; numbering +1).

## R2.1 Cycle 1 review findings (placeholder)

The Cycle 1 reviewer was still running when this revision was written (no `REVIEW.md` yet; TASK.md
status row l.118). The Developer folds its findings into Cycle 2 **before** starting the experiment:

| Review finding ID | Severity | Summary | Cycle 2 action (fix + regression test / doc / rebut with evidence) | Status |
|---|---|---|---|---|
| (to be filled from `workflow/tasks/ALG-001/REVIEW.md`, Cycle 1) | | | | |

Rules: every finding gets a row; earlier findings are never deleted; a fix that touches `backend/` must
keep defaults byte-identical (re-run the Cycle 1 digest check: SHA-256
`5bfd6aceed0e787d654ee37764cfe95671d50104cd963e8df6057f3c9103d849`, IMPLEMENTATION.md Part II). If a
finding invalidates a Cycle 1 result that this experiment relies on (the exact kernel, the runner
semantics, the metric definitions), stop and report before running the experiment.

## R2.2 Question and scope

Question: given the same learner (Dyna-Q, n = 100, LAST_OBSERVATION, alpha 0.1, gamma 0.9, the training
epsilon schedule), reward (web "spec", D-050), safety configuration, training data budget, patients and
seeds, does adding information to the Model B state change the **quality of the learned policy**, as
measured by metrics that do not depend on the agent's reward? Spec anchors: the state should represent
"the user's current condition" (§4.4.1, l.104); appropriate adjustment in at least 90 % of the cases
where a change is required (§4.9 IV, l.201); personalised policy per user (§4.5, l.153).

This is an **isolated, descriptive simulation experiment** [SIM]. It cannot approve a new state
representation: any adoption is a later decision [APPROVAL] (DR-8). It changes no default, no deployed
file (`docs/js/model/*`, `docs/tests/golden/*`) and no production runner behaviour.

## R2.3 Arms (representations and boundary variants)

All arms share: difficulty configuration, start (2, 1, 1), N = 5 sets, the "spec" reward
(`pretrain_web_agent.reward_config()`), training with level bounds only (`guard=False`, as the deployed
prior), D-051 courses of 20 sessions per simulated patient, six profiles in round robin, Dyna-Q settings
as above. Only the state encoder or the session-boundary rule differs.

| Arm | State | |S| | Boundary rule | Deployable? |
|---|---|---|---|---|
| **B0** (control) | Model B: (d, p_t) | 180 | D-052 bootstrap from (d_end, p_N) | yes (= deployed design) |
| **Bt** (a) | (d, p_t, t), t in {1..4} = decision index | 720 | D-052 | yes (t is known to the app) |
| **BF** (b) | (d, p_t, f_t), f_t = fatigue-proxy bin in {0, 1, 2} | 540 | D-052 | yes in principle (time per repetition is measured); bins [SIM] |
| **BH** (c) | (d, p_{t-1}, p_t), p_0 = NONE (4 values) | 720 | D-052 | yes |
| **BO** (d) | (d, p_t, profile id) | 1080 | D-052 | **NO: oracle upper bound only.** The profile is simulator ground truth; no real patient has one. Reported only as "value of perfect patient-type information" |
| **B0-term** (e1) | as B0 | 180 | completed session terminal (`continue_across_sessions=False`, D-023) | yes |
| **B0-true** (e2) | as B0 | 180 | completed session bootstraps from the **true** next-session first decision state (d_end, p_1 of the next session) | yes (the app learns at the next session's first decision) |

D-052 (B0) is the third boundary variant (e0).

Encoder definitions (pre-registered):
- **Bt:** index = 4 * index_B + (t - 1).
- **BF:** proxy z_t = (T_t / m_t) / (T_1 / m_1), the time per performed repetition of set t divided by that
  of set 1 of the same session (z_1 = 1). Observable in the simulator and in the app (time and
  repetitions are recorded; `learner.js` `observationOf` l.166-177). Bins: two cut points c1 < c2 are the
  **tertiles of z_t over decisions t >= 2** in a **calibration run** made before any learning arm is
  trained: the fixed-start policy and the rule baseline (no learning), all six profiles, 2 courses per
  profile, calibration seed family distinct from training and evaluation. f_t = 0 if z_t < c1, 1 if
  c1 <= z_t < c2, 2 otherwise. The cut points are written to `config.json` before training and never
  changed afterwards. They are [SIM] analysis parameters, **not** clinical fatigue thresholds.
  Known confound (document, do not fix): time per repetition also rises with demand, so a harder set
  raises z_t without fatigue (`patient.py` l.216-222, factor max(1, d)).
- **BH:** index = 4 * index_B + h, h = p_{t-1} in {LOW, MEDIUM, HIGH} or 3 = NONE at t = 1.
- **BO:** index = 6 * index_B + profile index in `PROFILE_NAMES` order.
- **B0-true** (e2) learning rule: when a session is COMPLETED, its last transition is held as pending. At
  the next session of the **same simulated patient**: if set 1 is completed, the pending step is learned
  with s' = (d_end, p_1) and the mask of that decision (truncated = True, i.e. bootstrap); if set 1 is
  quit, the pending step is learned as terminal (y = r) (pre-registered choice: there is no next decision
  state). At the end of a course (the patient is replaced, F-9) the pending step is learned as terminal.
  Rationale recorded with the run; alternatives are not run.

Not included (out of scope or not feasible without new data): pain, a belief-state/POMDP learner, a
capacity estimate other than the oracle.

## R2.4 Implementation location (opt-in; defaults byte-identical)

Preferred design, **no backend change**:
- New module `experiments/state_representation.py`:
  - `StateEncoder` protocol: `n_states: int`, `encode(ctx: DecisionContext) -> int`; encoders `ModelBEncoder`,
    `SetIndexEncoder`, `FatigueProxyEncoder(c1, c2)`, `HistoryEncoder`, `OracleProfileEncoder(profile_index)`.
  - `DecisionContext` (frozen): difficulty, level p_t, decision index t, the observations of sets 1..t of
    the current session, the profile index (filled only for the oracle arm; other encoders must not read
    it: enforce by test).
  - `run_episode_encoded(agent, patient, gate, config, performance, encoder, episode, *, learn,
    boundary)` mirroring `backend/training/model_b_runner.run_episode_model_b` step for step, with
    `boundary` in {D052, TERMINAL, TRUE_NEXT}; and a course driver that carries the pending step for
    TRUE_NEXT.
  - Metric functions (R2.6), the calibration of R2.3, the CLI (`--help` side-effect free,
    `use_utf8_output()`, `--seed`, `--replicates`, `--budget`, `--quick`, `--out-dir`, default
    `results/alg001/state_representation`).
- **Equivalence gate (mandatory, before any experiment run):** with `ModelBEncoder` and boundary D052
  (and TERMINAL against `continue_across_sessions=False`), `run_episode_encoded` must reproduce
  `run_episode_model_b` exactly: identical `StepRecord`s, levels, Q-table (bitwise), Dyna-Q model
  contents and generator states, for several seeds, all six profiles, `learn=True` and `learn=False`.
  This protects against a silently diverging copy.
- Fallback (only if the Developer shows the copy cannot be kept equivalent): a keyword-only hook
  `state_encoder=None` in `run_episode_model_b` whose `None` path is the unchanged current code. Then the
  Cycle 1 digest and `scripts\export_web_model.py --check` must be re-run and reported identical. The
  boundary variants stay in `experiments/` in either design.

No new dependency; numpy + standard library; process pool with `concurrent.futures` (2 workers, as
`evaluate_web_agent.py`).

## R2.5 Budget, seeds, data size and compute

- **Training budget equal across arms**, counted in training sessions (each = up to 4 real steps, each
  followed by 100 planning updates). Learning curve at **three nested budgets** from one training run per
  (arm, seed): checkpoints at B_max / 4, B_max / 2 and B_max sessions; the Q-table is copied at each
  checkpoint and evaluated frozen. This accounts for larger state spaces needing more data (720-1080
  states vs 180) at no extra training cost.
- **B_max rule (pre-registered):** the Developer first runs a timing pilot (B0 and BO, one seed, 600
  sessions, plus one evaluation) and sets B_max = the largest multiple of 1200 such that the projected
  total wall time (training + evaluation + calibration + bootstrap, 2 workers) is <= 18 minutes, capped
  at 30,000 (the deployed per-agent budget, D-047/D-056). B_max, the pilot timings and the projection are
  written to `config.json` before the comparison runs and are not changed after seeing results. If
  B_max < 6000 with 5 seeds, report this to the Orchestrator instead of running (the comparison would be
  too under-trained to inform anything).
- **Coverage measure** (because unvisited states keep Q0 = 0 and the greedy tie-break picks the lowest
  index, KEEP, `q_learning.py` l.285-290): for every (arm, seed, budget) report the share of evaluation
  decisions taken in states with zero real updates and the number of distinct states with >= 1 update.
  No fallback policy is added; coverage is part of the interpretation.
- **Seeds:** at least 5 independent training replicates (8 if the pilot projection allows it, decided
  before running): training streams `make_streams(int(SeedSequence(2026, spawn_key=(10, r)).generate_state(1)[0]))`
  for replicate r (family 10 = ALG-001 Cycle 2 training; the Developer records the exact derivation);
  the same replicate seeds for every arm (paired design). Calibration family 11, evaluation family 12,
  bootstrap family 13. Evaluation patients are identical across arms and budgets for a given replicate.
- **Profiles:** all six (`PROFILE_NAMES`).
- **Evaluation per checkpoint:** frozen greedy (`learn=False`), courses as in D-051: 15 new patients x 20
  sessions per profile (300 sessions per profile, as `evaluate_web_agent.py`), twice: **without guards
  (primary**, measures what the representation learned; with guards the wrong-direction metric is 0 by
  construction because the guard thresholds equal the "needed" thresholds) and **with guards (secondary**,
  the deployed configuration). Reference policies evaluated on the same patients: rule baseline (D-041)
  and fixed start (no learning cost).
- **Compute target:** total <= about 20 minutes on this machine, measured and reported (`timing.csv`).
  The `--quick` mode (1 replicate, tiny budget, 1 course per profile) exists only for tests.

## R2.6 Metrics (independent of the agent's reward)

Definitions follow `scripts/evaluate_web_agent.py` l.16-23 and l.123-133 so that numbers are comparable
with D-056; thresholds 0.6 / 0.9 are the [SIM] D-047 thresholds, not clinical values.

| Metric | Definition (per profile, per (arm, replicate, budget, gate)) |
|---|---|
| M1 completion | share of evaluation sessions completed (first-set quits count as not completed) |
| M2 wrong-direction | among decisions where a change was needed (A_t < 0.6: easier needed; A_t >= 0.9: harder needed), share executed in the opposite direction |
| M3 correct change when needed (spec §4.9 IV, interpreted) | among the same decisions, share executed in the needed direction. Reported twice: (i) as in `evaluate_web_agent.py` (all needed decisions; comparable with the 68 % / 86 % figures); (ii) excluding decisions where no permitted action in the needed direction exists (e.g. harder needed at the hardest state) |
| M4 time in challenge band | share of sets played after a decision (sets 2..N, including a quit set; A = None counts as outside) with 0.6 <= A <= 0.9 (the [SIM] challenge band of D-050) |
| M5 difficulty reached | mean difficulty index D (`backend.core.difficulty.difficulty_index`) of sets 2..N, and D of the final state of session 20 of each course |
| M6 (secondary) return under the fixed default reward | mean discounted return (gamma = 0.9) per session, rescored from the logged observations with `simulation_example_reward_config()` (not the training reward), outcome and `difficulty_changed` as in the runner |
| M7 coverage | R2.5 |

"All profiles" values are the mean over the six profiles within a replicate.

## R2.7 Statistics

- Unit of analysis: the training replicate. Per replicate, per metric: the value per profile and the
  all-profile mean.
- Paired differences arm minus B0 per replicate (`experiments.analysis.paired_differences`), percentile
  bootstrap 95 % CI over replicates (`bootstrap_ci`, 10,000 resamples, bootstrap family 13), verdict
  `positive` / `negative` / `inconclusive` (`paired_verdict`). Also each arm's own mean and CI.
- With 5 replicates percentile CIs are coarse; this is stated with every table. No multiple-comparison
  correction is applied; the analysis is descriptive and the number of comparisons is listed.

## R2.8 Pre-registered hypotheses and decision rule

Primary evaluation: largest budget B_max, gate without guards, all-profile mean unless a profile is named.

| ID | Arm vs B0 | Prediction (direction) | Primary metric | Basis |
|---|---|---|---|---|
| HR-1 | Bt | higher completion for fatigue_sensitive | M1 (fatigue_sensitive) | exact set-index dependence, TV 0.614 (IMPLEMENTATION Part I §11); D-048 finding (quits in sets 4-5) |
| HR-2 | BF | higher completion for fatigue_sensitive | M1 (fatigue_sensitive) | time proxy correlates with F (r up to 0.902) |
| HR-3 | BH | higher correct change when needed for the variable profile | M3(i) (variable) | M-3: p_t not sufficient for the variable profile (TV 0.558) |
| HR-4 | BO (oracle) | higher time in band (all profiles) and higher D for advanced | M4 (all); M5 (advanced) secondary | profile kernels differ (TV up to 1.0); advanced ~1 % appropriate (owner brief) |
| HR-5 | B0-true vs B0 (D-052) | no difference for intermediate; a difference for fatigue_sensitive (direction not predicted) | M1 and M5 per profile | boundary TV 0.077 vs 0.644 |
| HR-6 | B0-term vs B0 | lower difficulty reached (all profiles) | M5 (all) | D-052 rationale: terminal gives no value for the level left behind |
| HR-7 (data) | every larger arm | the paired difference to B0 at B_max/4 is not better than at B_max (more data needed for larger spaces); coverage M7 lower at B_max/4 | learning curve of the arm's primary metric; M7 | state-space size |

Guard-rail metrics for every arm: M1 (all) and M2 (all).

Decision rule per hypothesis (applied mechanically by the CLI and written to `hypotheses.csv`):
- **supported**: the CI of the paired difference on the primary metric excludes 0 in the predicted
  direction, AND no guard-rail metric has a `negative` verdict (completion lower or wrong-direction
  higher with CI excluding 0).
- **contradicted**: the CI excludes 0 in the opposite direction.
- **trade-off**: primary supported but a guard-rail is `negative`.
- **inconclusive**: otherwise.
- HR-5: "no difference" is recorded as *consistent* if the intermediate CI contains 0 and has width
  below the CI width of B0 vs B0-term on the same metric (an equivalence statement relative to a
  known-different contrast, not a formal equivalence test); the fatigue_sensitive part is *supported* if
  its CI excludes 0 in either direction.
- HR-7: *supported* if, for the arm, the primary-metric difference at B_max/4 is lower than at B_max (point
  estimates) and M7 coverage increases with budget; descriptive only.
- BO results are never a recommendation to deploy; they bound the value of patient-type information.
- Whatever the verdicts, no representation is adopted in this task: results feed a Proposed decision
  (D-075, R2.10) and the academic decision DR-8.

Reporting rule: every number in IMPLEMENTATION.md Cycle 2 comes from the recorded run (command, seeds,
B_max, git working-tree note); hypotheses are reported with their verdicts even when inconclusive;
exploratory analyses added after seeing results are labelled "exploratory".

## R2.9 Outputs (`results/alg001/state_representation/`, git-ignored)

- `config.json`: the pre-registration snapshot (arms, encoders, cut points c1/c2 with the calibration
  data summary, B_max with pilot timings and projection, seeds and families, evaluation design,
  hypotheses, decision rule), written before training.
- `runs.csv`: one row per (arm, replicate, budget, gate, profile) with M1-M7 and the counts behind each
  ratio (needed decisions, sets in band, sessions).
- `learning_curves.csv`, `summary.csv` (mean and CI per arm/budget/gate/profile), `differences.csv`
  (paired differences vs B0 with CI and verdict), `hypotheses.csv`, `timing.csv`, `calibration.csv`.
- `raw/` JSON per (arm, replicate): checkpoint Q-tables are **not** written (size); the update-count
  coverage summary is.
- SVG plots with `experiments/svg_plot.py` (`line_chart`, `bar_chart`, `write_svg`): learning curve per
  primary metric (one series per arm, CI band over replicates); bar charts per profile at B_max for M1,
  M3(i), M4, M5; coverage vs budget.
- A short `summary.md` table for IMPLEMENTATION.md.

## R2.10 Decisions (new Proposed IDs) and approvals

| ID | Item | Status to record |
|---|---|---|
| D-075 | The ALG-001 Cycle 2 state-representation experiment (design R2.3-R2.8, opt-in module, no default change); results descriptive [SIM] | Proposed (Developer appends) |
| D-076 [APPROVAL] | Only if the Developer must use the fallback hook in `run_episode_model_b` (R2.4) | Proposed; Orchestrator gate before merging the hook |
| DR-8 [APPROVAL] | Adoption of any representation (Bt, BF, BH) or boundary rule | academic decision, not in this task |

D-069 stays in DECISIONS.md with a note "superseded by the owner, 2026-12-20; see D-075" (annotation
only; the status change itself is the Orchestrator's). No clinical threshold is introduced: the
fatigue-proxy cut points and the challenge band are [SIM] analysis parameters.

## R2.11 Tests for Cycle 2 (developer, under `tests/`; target <= 20 s added)

- `tests/test_state_representation.py`:
  - equivalence gate of R2.4 (bitwise, several seeds, six profiles, D-052 on/off, learn on/off);
  - encoders: range [0, n_states), bijection on their product space, B0 equals `ModelBStateSpace.index_of`,
    non-oracle encoders do not read the profile index (a context with the profile index removed or
    poisoned gives the same index);
  - fatigue proxy: z_1 = 1; hand examples; cut-point calibration deterministic for a fixed seed and
    computed only from non-learning policies;
  - TRUE_NEXT boundary: pending step learned at the next session's first decision with s' = (d_end, p_1)
    and truncated; next-session first-set quit gives terminal; course end gives terminal; nothing is
    learned twice (recording agent double);
  - metrics on hand-built logs: needed/correct/wrong counts incl. the infeasible-direction exclusion;
    band membership at 0.6 and 0.9 exactly; default-reward rescoring equals `reward_for_step` totals;
  - checkpoint copies are independent of the continuing agent;
  - CLI: `--help` writes nothing; `--quick --out-dir <tmp_path>` writes every file of R2.9 and valid SVG;
    `--quick` twice with the same seed gives identical CSVs (except `timing.csv`).
- `tests/test_cli_console_encoding.py`: register the new CLI if that test enumerates CLIs.
- Defaults unchanged: `git status` shows no backend change (preferred design) or the digest check of
  R2.1 passes (fallback); `scripts\export_web_model.py --check` up to date.

## R2.12 Out of scope of this revision

The other Cycle 2 deliverables named in the owner resume brief (SPEC_IMPLEMENTATION_GAP.md,
root-cause investigation of 68 % / ~1 % / 86 %, profile-parameter audit, persistence-isolation
checks) are not planned here. The experiment's M3 tables are inputs to the root-cause investigation,
but the investigation needs its own plan. Phase 2 learning studies (convergence, epsilon, planning steps)
are not part of this experiment.

## R2.13 Acceptance criteria (Cycle 2)

- AC-R2-1: Every Cycle 1 review finding has a row in IMPLEMENTATION.md Cycle 2 (R2.1 table) with its
  action and status; fixes have regression tests that fail on the old code.
- AC-R2-2: `experiments/state_representation.py` exists, is opt-in, imports only numpy, the standard
  library, `backend` and `experiments`; no `backend` module imports it.
- AC-R2-3: The equivalence gate passes bitwise (R2.4) and is a committed test.
- AC-R2-4: Defaults byte-identical: no `backend` diff from this cycle except review fixes; if the
  fallback hook is used, the Cycle 1 digest matches and D-076 is recorded; `docs/js/**`,
  `docs/js/model/*`, `docs/tests/golden/*` unchanged; `export_web_model.py --check` up to date.
- AC-R2-5: All seven arms of R2.3 are implemented exactly as pre-registered; the oracle arm is labelled
  "not deployable, upper bound" in code, CSV and every table/plot.
- AC-R2-6: `config.json` (pre-registration snapshot incl. cut points and B_max with pilot timings) is
  written before training; its creation time precedes the training outputs (recorded in `timing.csv`).
- AC-R2-7: Equal training budget per arm; three nested checkpoint budgets; >= 5 independent replicates
  with the same seeds across arms; all six profiles; evaluation with and without guards; rule baseline
  and fixed start on the same patients.
- AC-R2-8: Metrics M1-M7 implemented as defined in R2.6 (with counts) and unit-tested on hand-built
  logs; M3(i) is computed exactly like `evaluate_web_agent.py`.
- AC-R2-9: Bootstrap CIs over replicates and paired differences vs B0 as in R2.7; `hypotheses.csv`
  applies the R2.8 decision rule mechanically.
- AC-R2-10: Total wall time of the full run measured and <= about 20 minutes (or the stop rule of R2.5
  was applied and reported).
- AC-R2-11: All outputs of R2.9 under `results/alg001/state_representation/`, including SVG plots made
  with `experiments/svg_plot.py`; nothing under `results/` is committed.
- AC-R2-12: IMPLEMENTATION.md Cycle 2 reports the command, seeds, B_max, timings, the hypothesis table
  with verdicts, the learning curves and coverage, per-profile tables, and an interpretation that
  separates evidence from speculation; every number comes from the recorded run.
- AC-R2-13: D-075 (and D-076 if used) appended as Proposed; the D-069 annotation added; no status
  changes; no new clinical threshold; no new dependency (`requirements.txt`, `pyproject.toml` unchanged).
- AC-R2-14: The ALGORITHM_AUDIT-ready answers to the four Phase 1 questions are updated with the Cycle 2
  evidence (especially "What information is missing?" and "Can the agent learn an appropriate policy
  from these states?").
- AC-R2-15: Full suite passes (`.venv\Scripts\python.exe -m pytest`, warnings as errors); added tests
  <= 20 s; `node docs\tests\logic.test.mjs` 76/76; pyright not worse than Cycle 1 for files of this task.
- AC-R2-16: `learning/CURRENT_STATE.md` lists every porcelain path; DEVELOPMENT_JOURNAL entry for Cycle 2;
  owner learning material (Hebrew) explains the experiment, the oracle caveat and the results.

## R2.14 Developer handoff prompt (Cycle 2)

```
Task ID: ALG-001, Cycle 2 (state-representation experiment + Cycle 1 review findings).

Input files:
- workflow/tasks/ALG-001/TASK.md (approvals log rows of 2026-12-20, incl. the owner resume brief),
  PLAN.md (revision 1 and "Revision 2"; R2.1-R2.13 are binding), IMPLEMENTATION.md Cycle 1,
  REVIEW.md Cycle 1 (when available)
- ALGORITHM_AUDIT.md Part 1; references/extracted/final_project_official.txt §4.4, §4.5, §4.9 IV
- backend/training/model_b_runner.py, runner.py, evaluation.py; backend/rl/dyna_q.py, q_learning.py,
  model_b.py; backend/core/performance.py, difficulty.py; backend/simulation/*;
  scripts/pretrain_web_agent.py; scripts/evaluate_web_agent.py (metric definitions);
  experiments/analysis.py (bootstrap helpers), experiments/svg_plot.py, experiments/mdp_validation.py

Approved decisions: as in Cycle 1; the owner superseded the D-069 deferral (TASK.md, owner resume
brief). D-047..D-056 remain the baseline and unchanged. New IDs from D-075, Proposed only.

Expected outputs:
1. Cycle 1 review findings folded in (R2.1 table in IMPLEMENTATION.md Cycle 2), with fixes/tests.
2. experiments/state_representation.py (encoders, mirrored runner with boundary variants, course
   driver, calibration, metrics, CLI) and tests/test_state_representation.py (R2.11).
3. The timing pilot, then config.json, then the full run; outputs under
   results/alg001/state_representation/ (R2.9).
4. IMPLEMENTATION.md "Cycle 2": run log (commands, seeds, B_max, timings), hypothesis table with
   verdicts, learning curves, coverage, per-profile tables, interpretation, updated four answers.
5. docs/DECISIONS.md: D-075 (and D-076 only if the fallback hook is used), D-069 annotation;
   docs/RESEARCH_NOTES.md findings; learning docs (journal, CURRENT_STATE, Hebrew material).

Scope restrictions:
- No change to defaults, the production MDP, reward, learning rules, thresholds, the deployed prior,
  docs/js/**, docs/js/model/*, docs/tests/golden/*. Preferred: no backend change at all (R2.4).
- Do not run or regenerate the full pre-training of the prior; the experiment trains its own agents
  in memory only.
- Pre-registration is binding: arms, encoders, calibration procedure, B_max rule, metrics, hypotheses
  and decision rule must not be changed after seeing comparison results; any later analysis is
  labelled exploratory.
- Git read-only; no new dependency; tests only under tests/ (not tests/review/).

Acceptance criteria: PLAN Revision 2, AC-R2-1..AC-R2-16 (and Cycle 1 ACs must stay satisfied).

Instructions:
- Order: review findings -> equivalence gate -> encoders/metrics tests -> calibration -> timing pilot
  and B_max -> config.json -> full run -> report.
- If B_max < 6000 with 5 replicates under the 18-minute projection, stop and report (R2.5).
- Label the oracle arm "not deployable, upper bound" everywhere.
- Run the full suite and node tests before reporting; report exact counts and the experiment's wall time.
- Stop after Cycle 2; do not start Phase 2.
```

## R2.15 Reviewer handoff prompt (Cycle 2)

```
Task ID: ALG-001, review of Cycle 2.

Input files: TASK.md, PLAN.md (Revision 2 binding), IMPLEMENTATION.md Cycles 1-2, REVIEW.md Cycle 1,
experiments/state_representation.py, tests/test_state_representation.py, results/alg001/
state_representation/ (config.json, CSVs, SVGs), git status / git diff (read-only).

Approved decisions: as in Cycle 1; D-069 deferral superseded by the owner; D-075+ Proposed only.

Expected outputs: independent tests under tests/review/ and REVIEW.md "Cycle 2" with verdict
APPROVED / CHANGES_REQUIRED / BLOCKED.

Scope restrictions: write only tests/review/** and REVIEW.md. Git read-only. No new dependency.

Acceptance criteria: AC-R2-1..AC-R2-16, plus the Cycle 1 ACs still hold.

Instructions:
- Verify every Cycle 1 finding has a row and a correct resolution (AC-R2-1).
- Independently re-check the equivalence gate (e.g. your own comparison of run_episode_encoded with
  ModelBEncoder vs run_episode_model_b on new seeds), and mutation-check it (a one-line change in the
  mirrored runner must be caught).
- Check that each encoder matches R2.3 exactly; that non-oracle encoders cannot read the profile; that
  the fatigue cut points come only from the non-learning calibration run and were written before training.
- Check the TRUE_NEXT boundary semantics (pending step, first-set quit, course end) with your own test.
- Recompute at least two metrics from raw logs/CSV counts and one bootstrap CI independently; check that
  M3(i) matches evaluate_web_agent.py's definition and that the primary evaluation is without guards.
- Check budgets are equal across arms, replicates paired, >= 5 seeds, all six profiles, B_max chosen by
  the pre-registered rule from the pilot (timestamps), total wall time reported.
- Check hypotheses.csv follows the R2.8 rule mechanically and that the report does not over-claim
  (inconclusive stays inconclusive; the oracle is never presented as deployable; [SIM] labels).
- Re-run the CLI with the recorded command (or --quick if the full run exceeds your budget) and confirm
  reproducibility.
- Confirm defaults byte-identical (no backend diff, or the digest check if the fallback hook is used),
  docs/js/** and generated files unchanged, export_web_model.py --check up to date.
- Run the full suite and node docs\tests\logic.test.mjs.
```





