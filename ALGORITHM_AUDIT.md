# Algorithm Audit: Adaptive Shoulder Rehabilitation

A cumulative record of the phased validation of the reinforcement-learning system: the MDP, Q-Learning,
Dyna-Q, the reward and the patient simulator. Each phase is added as its own part. Earlier parts are
not rewritten; they are corrected only by notes that say so.

> Research prototype, not a medical device. Every threshold, level, weight and simulator parameter is a
> simulation setting `[SIM]` that requires clinical validation. Results below describe the **simulator**,
> not patients.
>
> Primary specification: `FINAL PROJECT.docx` (text extract `references/extracted/final_project_official.txt`,
> verified identical to a fresh extraction on 2026-12-20). Section numbers §4.x refer to it.

**How to read the evidence.**
- Every number in this document was produced by an actual run: a test in `tests/` or `tests/review/`,
  or a CLI with a recorded seed.
- "Exact" means computed from the closed-form simulator kernel, without sampling.
- "Measured" means estimated from seeded simulation, with the sample size stated.
- Findings are labelled **IMPLEMENTATION BUG**, **MODELLING LIMITATION** or **DOC INCONSISTENCY**.
- Passing unit tests is *not* treated as evidence that the agent learns a useful policy.

| Phase | Topic | Status |
|---|---|---|
| 1 | MDP validation | **complete**: independent review APPROVED (Cycle 2), 2026-12-21 |
| 2 | Q-Learning correctness | **complete**: independent review APPROVED (Cycle 2), 2026-12-22 |
| 3 | Dyna-Q validation and evaluation root causes | **complete**: ALG-003 APPROVED (Cycle 2), ALG-003E APPROVED (Cycle 2), 2026-12-24 |
| 4 | Reward audit | not started: **requires the owner's explicit approval** |
| 5 | Simulator validation | not started |

---

## Merge note: PR #10 (mixed targets, progression rule, new prior), 2026-12-24

PR #10 (`origin/main`, commit `fa64647`) was merged into this branch after Phases 1-3. It adds mixed
targets within a set (D-098; PR #10 called it D-062), a run-time progression rule (D-099; PR #10 called
it D-063) and a retrained prior (`docs/js/model/dyna_q_prior.json`, git blob SHA-256 of the normalised
file `ffa6d50e…`). Both decision IDs were renumbered because this branch already used D-062 and D-063.
**Parts 1-3 below were measured on version 1** (commit `0f1b6f4`: one target angle per set, no
progression rule, the D-056 prior). They were not re-run on version 2. All values remain `[SIM]`.

What still holds after the merge (checked by the test suite on the merged tree):
- The simulator is numerically unchanged with the default `mixed_targets=False` (the DEV-005 digests
  match once the new default field is removed from the `repr`).
- The Q-Learning and Dyna-Q update code is unchanged; the Bellman, reference-MDP and Python/JS
  equivalence tests pass (node: logic 82/82, persistence 14/14, Dyna-Q validation 7/7).
- Persistence and patient/arm isolation (in-memory Firebase fake) pass; C-9 (stored-agent validation)
  is kept together with the progression rule in `docs/js/learner.js`.
- M1 and M2 (structural properties of metric IV) do not depend on the prior: wrong direction is still
  0.00 for every guarded policy in the version-2 table.

What no longer applies, or is unverified, for version 2. Nine checks record version-1 results; before the
version-1 pin (below) they failed on the merged tree:
- The pre-training protocol (`scripts/pretrain_web_agent.py`) now uses mixed targets. Experiments that
  load it (`experiments/q_learning_usefulness.py`, `dyna_validation.py`, `root_causes.py`,
  `state_representation.py`) would now run a different protocol from the one they were pre-registered
  with, and the stored `results/` (git-ignored) no longer reproduce:
  `test_alg002_independent.py::test_sc1_…`, `::test_r12a_…`,
  `test_state_representation.py::test_shared_settings_…`, `::test_equivalence_gate_…`.
- The exact transition kernel of Phase 1 (`experiments/mdp_validation.py`) models one target angle per
  set. It is not the kernel of the mixed-target app
  (`test_dyna_validation_experiment.py::test_exact_pair_target_…`).
- F2-4 / G-B4 (state 27 an untrained tie in the prior) is a fact about the version-1 prior. In the new
  prior state 27 is trained (Q = 7.14) (`test_alg002_exploration_ties.py` ×2,
  `test_alg002_js_q_learning.py::test_js_state_27_…`).
- The ALG-003E reproduction of the web evaluation (§3B) does not apply the progression rule, which the
  version-2 evaluation does (`test_alg003e_root_causes.py::test_original_metric_reproduces_…`).
- Superseded numbers: the web evaluation now reports appropriate 0.81 for the app's agent (advanced 0.38,
  rule 0.85; `docs/WEB_AGENT_EVALUATION.md`, version 2). The "advanced about 1 %" root-cause analysis
  (§3B) explains version 1; its causes (HIGH start, change cost, D-055, σ = 3) still exist in the code,
  but their effect under the progression rule has not been measured. ALG-003 E4 (online learning lowers
  "appropriate"; Q-Learning best; H0 rejected) used the version-1 prior and no progression rule and must
  be re-run before it is quoted for version 2.

**Resolution (owner decision, 2026-12-24; D-100).** Phases 1-3 are kept as **version-1 historical research**
and are not re-run. `experiments/version1.py` pins the research experiments to the version-1 protocol: they load
a private copy of `scripts/pretrain_web_agent.py` with only `MIXED_TARGETS` and `PROGRESSION` set to False, and
read `experiments/historical/v1_dyna_q_prior.json`, a verbatim copy of the prior at commit `0f1b6f4` (SHA-256 of
the LF content `80da7475…`). The nine checks pass again with their original assertions. The app, the default
protocol, Dyna-Q, the planning steps, the reward, the profiles and the deployed prior are unchanged.
`tests/test_version1_pin.py` checks that the pin changes nothing but those two switches, that every research
experiment reads the version-1 prior, that the deployed protocol and prior are version 2, and records the
version-2 fact that state 27 is no longer an untrained tie. Every number in Parts 1-3 is a **version-1** result;
the current (version-2) web-evaluation numbers are in `docs/WEB_AGENT_EVALUATION.md`.

---


# Part 1: MDP Validation (task ALG-001)

**Process.**
- **Planner:** reconstructed the MDP and wrote the validation plan (`workflow/tasks/ALG-001/PLAN.md`).
- **Independent reviewer:** in parallel, analysed the MDP from the code alone and ran seeded measurements
  (`workflow/tasks/ALG-001A/REVIEW.md`, findings R-1..R-12).
- **Developer:** wrote the mathematical tests, the exact-kernel module and the reference MDPs, resolved
  the candidate bugs and fixed the documentation (`workflow/tasks/ALG-001/IMPLEMENTATION.md`).
- **Second independent reviewer:** verified all of it (`workflow/tasks/ALG-001/REVIEW.md`).

## 1.1 Purpose of the two models

| | Model A | Model B |
|---|---|---|
| Origin | FINAL PROJECT §4.4.1, three state variables (EQ8 in the original specification) | D-047 (Proposed), the web agent |
| State | difficulty only | difficulty + performance level of the last set |
| Used by | research runs DEV-006..DEV-008 (`backend/training/runner.py`) | the shipped prior and the app (`backend/training/model_b_runner.py`, `docs/js/learner.js`) |
| Why it exists | baseline required by the spec | a Model A greedy policy is one fixed difficulty sequence per session and cannot react to the patient |

Both models share the actions, the safety gate, the reward function and the TD update rules.

## 1.2 Formal specification

**Decision epoch.** The agent makes one decision after each non-final set (D-006).
- Set 1 is played at the initial difficulty, with no decision.
- After set t (t = 1..N−1), the executed action fixes the difficulty of set t+1.
- The outcome of set t+1 determines the reward and whether the step is terminal.
- N = 5 sets per session `[SIM]`.

**State space.** Difficulty d = (i_angle, i_zone, i_reps):

| Dimension | Levels | Values `[SIM]` | Harder direction |
|---|---|---|---|
| Target angle | 5 | 30°, 60°, 90°, 120°, 150° | up |
| Zone tolerance | 3 | ±5°, ±10°, ±15° | down (smaller zone) |
| Repetitions | 4 | 3, 5, 7, 10 | up |

- Model A: |S_A| = 5·3·4 = **60**, index(d) = (a·3 + z)·4 + r.
- Model B: S_B = S_A × {LOW, MEDIUM, HIGH}, |S_B| = **180**, index_B = 3·index_A + p, where p is the
  performance level of the set just played. Let A = hits / performed repetitions. Then:

  p = LOW if A < 0.6 or A is undefined; p = MEDIUM if 0.6 ≤ A < 0.9; p = HIGH if A ≥ 0.9.

  The thresholds are `[SIM]`. Python and JS use identical formulas.

**Action space.** |A| = 7:
- 0: KEEP
- 1/2: angle ±1
- 3/4: zone ±1 (+1 = larger zone = easier)
- 5/6: repetitions ±1

An action is valid at d if the resulting level stays in range. This gives **326 valid (s, a) pairs in
Model A and 978 in Model B**:
- 8 corner states have 4 valid actions;
- 6 interior states have all 7.

**Transition function.** The difficulty part is deterministic:

  d_{t+1} = f(d_t, a_exec), with a_exec = Gate(d_t, a_proposed, context).

- **Model A:** P(s′ | s, a) = 1[s′ = f(s, a)]. The probability that the episode ends after the step
  depends on the set index and on hidden patient variables, not on (s, a) alone.
- **Model B:** P((d′, p′) | (d, p), a) = 1[d′ = f(d, a)] · P(p′ | d′, h), where
  h = (within-session fatigue F, session capacity C_n, set index t, patient profile). So each (s, a)
  has at most 3 successor states, all with the same difficulty d′.

**Simulator kernel** (`backend/simulation/patient.py`, implemented exactly in
`experiments/mdp_validation.py`).

At session start:
- C_n = (A0 + g·n)·exp(σ_day·δ_n), with δ_n ~ N(0, 1);
- F = 0.

Between sets, fatigue recovers: F ← (1 − ρ)F.

Repetition k, with fatigue F_k before it:
- effective capacity A_k = C_n(1 − κF_k);
- demand d_k = θ/A_k;
- strain s_k = max(0, d_k − 1) + F_k;
- quit probability q_k = min(1, λ·max(0, s_k − s*)).
- If the patient does not quit:
  - the reached angle is e_k ~ N(min(θ, A_k), (σ(1 + νF_k))²), and the repetition is a hit if
    |e_k − θ| ≤ τ;
  - so h_k = Φ((τ − (aim_k − θ))/sd_k) − Φ((−τ − (aim_k − θ))/sd_k);
  - fatigue then grows: F_{k+1} = min(1, F_k + φ·d_k).

So:
- P(set completed) = ∏_k (1 − q_k);
- given completion, the number of hits is Poisson-binomial(h_1..h_R);
- the day-to-day variable δ is integrated with 80-node Gauss–Hermite quadrature.

**Reward** (`backend/reward/set_reward.py`). The reward depends on the observation of the set played
*after* the action:

  R = w_a·A + w_q·Q + w_t·s_time + w_c·m/R + b·[completed] + w_ch·g(A) − P·[quit] − c·[a_exec ≠ KEEP]

where:
- Q is movement quality;
- s_time is the time score;
- m/R is the fraction of repetitions performed;
- g(A) is the optimal-challenge term (D-050).

| Term | Simulation default | Web "spec" reward (D-050) |
|---|---|---|
| w_a (accuracy) | 1 | 0 |
| w_q, w_t, w_c | 1, 1, 1 | 1, 1, 1 |
| b (session completed) | 1 | 1 |
| P (quit penalty) | 5 | 5 |
| challenge g(A) | off | weight 1, band [0.6, 0.9], ramp 0.3, floor −1, ramp_high 0.1 |
| change cost c | 0 | 0.25 |

All weights are `[SIM]`. A safety stop carries no penalty.

**Discount and learning constants.**
- α = 0.1 and γ = 0.9 (FINAL PROJECT §4.5; the values sit in the document's equation objects EQ15/EQ17). γ is applied per set.
- Training ε_k = max(ε_min, 0.9·0.9999^k); in the app ε is constant at 0.05 `[SIM]`.
- Dyna-Q uses n = 100 planning steps and a last-observation model.

**Initial-state distribution.**

| Context | Initial difficulty | Initial p |
|---|---|---|
| Model A research runs | (2,1,1) every session | — |
| Model B: first session of a course / new arm in the app | (2,1,1) | p of set 1 (stochastic) |
| Model B: later sessions, and the app | the level the previous session ended at (D-051) | p of set 1 |

**Terminal conditions and episode boundaries.**

| Outcome of the step into set t+1 | terminal | truncated | TD target y |
|---|---|---|---|
| Continue (t+1 < N, no quit) | no | no | r + γ·max_{a′∈M(s′)} Q(s′, a′) |
| Session completed (t+1 = N), default (D-023) | yes | no | r |
| Session completed with D-052 (pre-training and app) | learned as truncated | — | r + γ·max_{a′∈M(s′)} Q(s′, a′) |
| Patient quit | yes | no | r (includes −P) |
| Safety stop (test hook only) | no | yes | r + γ·max_{a′∈M(s′)} Q(s′, a′) |

- If the patient quits in set 1, there is no decision and no learning step.
- Pre-training plays courses of 20 sessions per simulated patient.

**Safety constraints as action-set restrictions.**
- Permitted(d, ctx) = Valid(d) ∩ (every active constraint).
- KEEP is always permitted (fail-closed).
- A valid proposal that is not permitted is replaced by KEEP.
- Both selection and bootstrapping use M(s) = Permitted.

| Constraint | Removes | Active in |
|---|---|---|
| Level bounds | moves out of range | everywhere |
| D-048 (A < 0.6) | harder actions | app and evaluation; not in pre-training |
| D-055 (A ≥ 0.9) | easier actions | app and evaluation; not in pre-training |

Because the guard thresholds equal the Model B thresholds (a test-only check, D-072), the guarded mask
is a function of (d, p).

## 1.3 Transition examples (exact)

1. f((2,1,1), INCREASE_ANGLE) = (3,1,1); f((2,1,1), KEEP) = (2,1,1).
2. INCREASE_ANGLE at angle level 4 is invalid: `apply_action` raises `InvalidActionError`. The gate
   raises for an invalid proposal; it never silently corrects it.
3. Model B, KEEP at (2,1,1) (90°, ±10°, 5 repetitions), δ = 0, with all earlier sets completed.
   Outcome probabilities in the order [QUIT, LOW, MEDIUM, HIGH]:

| Profile | Set 1 | Set 5 |
|---|---|---|
| intermediate | [0, .0014, .2367, .7619] | [0, .0033, .3087, .6880] |
| fatigue_sensitive | [0, .0041, .3340, .6620] | [.3883, .2569, .3304, .0243] |
| limited | [.0842, .9081, .0077, ≈0] | [.2894, .7065, .0041, ≈0] |

   For fatigue_sensitive, the same state and action at set 5 has a 39 % quit probability, against 0 %
   at set 1. This is the central Markov violation (§1.4).
4. Quit: the step is terminal and the reward includes −5; the target is y = r.
5. D-052: the step that completes the session bootstraps from (d_N, p_N), the *last* state of this
   session.

## 1.4 Markov-property analysis

The difficulty transition is deterministic and Markov. The question is whether the **outcome** (reward,
termination, next p) is determined by (s, a). Only variables that exist in this implementation were
tested. The table uses total-variation distance (TV) between outcome distributions for the same
(s, a) under different hidden conditions.

| Hidden variable | Exists in | Evidence | Verdict |
|---|---|---|---|
| Set index t | runners (terminal rule, completion bonus); simulator, through fatigue | exact TV 0.614 between set 2 and set 5, (2,1,1), KEEP, fatigue_sensitive. At the same Model B state, reward(t=4) − reward(t=3) = +0.78 to +1.10 (ALG-001A, measured) | **violation** (A and B) |
| Within-session fatigue F | simulator | exact TV 0.44 between an easy and a hard difficulty history at the same (d, KEEP). Time per repetition is a partial proxy: Pearson r from 0.087 (advanced) to 0.902 (fatigue_sensitive) | **violation**; partly observable through time |
| Previous difficulty / history | simulator, through F | as above | **violation**, through F |
| Previous performance | Model B observes the last level only | measured: the previous level changes the outcome distribution in 53 of 76 Model B keys, TV up to 0.567 (ALG-001A) | **violation**, one-step memory only |
| Session capacity C_n | simulator (σ_day) | measured at one difficulty (2,1,1), conditioning on p of set 2: TV 0.558 given p = LOW for the variable profile, 0.021–0.064 for intermediate. Near capacity ALG-001A measured 0.23–0.47 for intermediate at (3,2,3). Small plug-in TV estimates are biased upward | **violation**, strongest near capacity and for high-variability profiles |
| Long-term improvement | simulator (gradually_improving) | exact TV 0.91 between session 0 and session 19 | **non-stationary** |
| Patient profile | pre-training mixture of six profiles | exact TV of the KEEP kernel between profiles: 0.518 up to 1.0 | **hidden parameter** |
| D-052 session boundary | Model B runner and app | Direct test (ALG-001A, measured): the bootstrap state's level p_N against the next session's first level p_1′ gives TV 0.605 for fatigue_sensitive and 0.068–0.110 for the other profiles. A related exact quantity: the outcome of the next set with carried fatigue against fresh fatigue (σ_day = 0) differs by TV 0.644 for fatigue_sensitive and 0.077 for intermediate | **aliasing** at the boundary |
| Accuracy undefined at a decision | Model B mask (F-6) | never occurs in seeded runs of every runner and profile; now rejected (D-071) | resolved |
| Pain / discomfort | not modelled | no variable in the code | outside the model |
| Recovery between sessions | not modelled; each session starts with F = 0 | code reading | outside the model |
| Consecutive successes/failures | not a variable; partly captured by F and C_n | covered by the rows above | — |

**Where the approximation is good and where it breaks** (ALG-001A, measured):
- At easy settings, the outcome barely depends on history (TV ≤ 0.03).
- Near the patient's capacity and for fatigue-prone profiles it breaks down (TV 0.2–0.6).

**Classification.**

| | Simulator research | Pre-training | Real app |
|---|---|---|---|
| Model A | POMDP; time-dependent termination and bonus; non-stationary across sessions for improving profiles | not used for the shipped prior | not used |
| Model B | POMDP with less hidden information (p is one noisy observation of F and C_n); time-dependent; aliasing at the D-052 boundary | as research, plus the hidden profile mixture | POMDP and non-stationary (the patient changes; the policy also changes as it learns online) |

The framing "an approximation of a partially observable, time-dependent and non-stationary process" is
recorded as **D-068 (Proposed)**. The production model was not changed.

## 1.5 Transition-model validation

| Check | Result | Evidence |
|---|---|---|
| Probability normalisation of the exact kernel | Σ = 1 within 10⁻¹², every profile and setting | `tests/test_mdp_reference_kernel.py` |
| Exact kernel vs the simulator | 5 single-set cases (seeds 101–105, 4000 samples each) and a 5-set chain (seed 106): every category within 4σ; χ² test at α = 10⁻⁴ passes | same |
| Valid pairs | 326 (A), 978 (B) | `tests/test_mdp_model_a.py`, `tests/test_mdp_model_b.py` |
| Reachability | every state reachable; graph distance = L1 distance. From (2,1,1), four corner states ((0,0,3), (0,2,3), (4,0,3), (4,2,3)) cannot be reached within one session (4 decisions). The guards do not change reachability | `tests/test_mdp_model_a.py` |
| Impossible transitions | Model B successors observed only at d′ = f(d, a) | `tests/test_mdp_model_b.py` |
| Boundaries | exact rational accuracy boundaries k/R per repetition level; thresholds 0.6 and 0.9 tested one ulp on each side | same |
| Terminal handling | every row of the §1.2 table, both runners, first-set quit, quit at set 3 and set 5, N = 2, the flags stored by Dyna-Q | `tests/test_mdp_episode_semantics.py` |
| Discretisation granularity | with 3 repetitions: LOW {0, 1/3}, MEDIUM {2/3}, HIGH {1}. With 5 or 7: HIGH only when every repetition hits. With 10: HIGH at 9/10 and 10/10. The meaning of "HIGH" therefore depends on the repetition level | `tests/test_mdp_model_b.py` |
| Training vs inference (Python ↔ JS) | identical state index, performance level, guard thresholds, permitted mask, TD target, D-052 flags, α and γ. The reward formula is the same; the summation agrees on 50,000 realistic vectors | `tests/test_mdp_python_js_consistency.py`; ALG-001A `tests/review/alg001a_session_crosscheck.mjs` |
| Intended differences | ε decays in training and is constant 0.05 in the app. The prior was trained **without** the accuracy guards, but the app runs **with** them | F-8 |

**Committed prior** (`docs/js/model/dyna_q_prior.json`, read-only analysis):
- Q-values lie in [−5.295, 38.206].
- The greedy action over all valid actions differs from the greedy action over the guard-permitted
  actions in **39 of 180 states**.
- **Five valid pairs were never updated**. In state 27 ((0,2,1), LOW) every action the app permits is
  untrained (Q = 0), so the app's choice there is decided by a tie between untrained values.

## 1.6 Reference MDPs with known optimal solutions

`tests/test_reference_mdp_learning.py` solves each MDP by value iteration in the test, using the same
masked max and terminal rule as the project's `td_target`. It then runs the project's Q-Learning and
Dyna-Q classes on it.

| MDP | Design | Result |
|---|---|---|
| R1 | deterministic, 6 states, masks, one terminal and one truncated pair, action gap 0.375 | Q-Learning: max\|Q − Q*\| < 10⁻⁶ when trained on (s, a) samples directly, < 10⁻³ when trained episode by episode. Forbidden entries are never updated. Dyna-Q with n = 0 equals Q-Learning bit for bit. Dyna-Q with n = 10 reaches 10⁻³ in about 1,300–1,450 real steps, against about 62,000–67,500 for Q-Learning (3 seeds) |
| R2 | stochastic, 3 states × 2 actions | Optimal policy recovered by all three. Q error (seed 1): Q-Learning 0.512; Dyna-Q with an all-outcomes model 0.282; Dyna-Q with the project's **last-observation** model 1.244 (policy still correct). The last-observation model is biased on a stochastic MDP |
| R3 | time aliasing, horizon 3 | V*(start) = 3.951; the best policy that ignores time reaches 3.151 (enumeration). On the same seeded episodes, Q-Learning with t in the state reaches exactly 3.951, while the aliased learner reaches 2.872 and its Q-row differs from Q* by 0.91–2.03 at every t (seeds 1–3; the test can fail). **Aliasing provably costs return** |
| R4 | runner-level, constant patient, known r₀ = 3.5 | Model B with D-052: greedy KEEP and Q(KEEP) = 35 ± 0.5 = r₀/(1 − γ) (seeds 1–3). Model A with a terminal last step: 13 of 22 well-visited states are not greedy KEEP, because the mix of terminal and non-terminal steps is averaged over the hidden set index |

## 1.7 Findings, corrections and decisions

**Implementation bugs**

| ID | Finding | Action |
|---|---|---|
| F-6 | A completed set reported with no accuracy gives p = LOW but switches the guards off, so the mask stops being a function of the state. Latent: no current run reaches it | **Fixed** (D-071): `run_episode_model_b` raises `ValueError`. Regression test fails on the old code. Default outputs byte-identical |
| F-9 | In pre-training, the last session of each 20-session course still bootstraps (D-052), although that simulated patient never plays again | **Deferred** (D-073, Proposed). Fixing it changes the shipped prior; behaviour pinned by a characterisation test |

**Modelling limitations** (documented; production model unchanged)

| ID | Limitation |
|---|---|
| F-1 / R-2 | set index hidden in both models, yet it decides termination and the completion bonus |
| F-2 | within-session fatigue hidden |
| F-3 | day-to-day capacity hidden |
| F-4 / R-4 | patient profile hidden; the prior averages six profiles |
| F-5 / R-8 | in Model A with guards, the permitted actions depend on an accuracy Model A does not observe (no current run uses this combination) |
| F-7 / R-5 | the D-052 bootstrap uses the last state of the session, not the next session's first decision state, and the next session's first-set reward is never credited |
| F-8 / R-7 | the prior is trained without the guards and runs with them; 5 untrained pairs, one state with no trained permitted action |
| F-13 | the meaning of the performance level depends on the repetition level |
| F-14 | four corner states cannot be reached within one session |
| F-15 / R-9 | non-stationary across sessions for improving patients |
| F-16 | γ = 0.9 per set is also applied across the gap between days (D-052) |
| R-6 | in the app, online Dyna-Q starts with an empty model and plans 100 steps per real step, so after one step only 0.9¹⁰¹ ≈ 2.4·10⁻⁵ of the prior's value for that (s, a) remains. One session changes a greedy action in 57 of 180 sessions (9 of 180 without planning). *Carried to Phase 3* |
| R-12 | the frozen guarded prior never chooses an angle above 90° for any profile, including advanced (7,188 decisions). *Carried to Phases 2 and 4* |

**Documentation inconsistencies fixed:**
- F-10 (logged flag vs learned flag under D-052);
- F-11 (the `reward.js` comment claimed exact equality with `math.fsum`);
- F-17..F-22 and F-24 (`docs/MDP_DESIGN.md`, docstrings, the D-047 annotation);
- R-10 (MDP_DESIGN now states that Model B is still partially observable and gives its transition);
- F-23 (`AMIT.md` §5, by the Orchestrator).

**Decisions recorded as Proposed** (`docs/DECISIONS.md`):
- D-068: POMDP / time-dependent / non-stationary framing.
- D-069: the set-index learning experiment is deferred.
- D-070: fatigue and history proxies are research proposals only.
- D-071: input validation (applied).
- D-072: a test-only check that the guard thresholds equal the Model B thresholds.
- D-073: the course-boundary fix (needs a regenerated prior).
- D-074: a committed Python→JS golden session trace.
- D-075: the pre-registered state-representation experiment (§1.8).
- D-069 (do not run that experiment) is marked *Superseded* by the owner's resume brief.

**Alternatives for the modelling limitations** (none adopted; a change of state representation is an
academic decision that needs approval):
- add the set index to the state, which R3 shows is sufficient for time aliasing;
- add a fatigue proxy (time per repetition, r up to 0.902);
- add a two-set performance history;
- add a patient-type or capacity estimate;
- treat the problem explicitly as a POMDP with a belief state.

## 1.8 Experiment: does extra state information improve the policy? (Cycle 2, D-075)

**Design.** Pre-registered in `workflow/tasks/ALG-001/PLAN.md` Revision 2 and run once, on 2026-12-20
from 21:14 to 21:33, with `.venv\Scripts\python.exe -m experiments.state_representation`.

All arms share:
- the same learner and default spec reward;
- the same pre-training protocol: courses of 20 sessions over the six profiles, Dyna-Q n = 100;
- the same budget: B_max = 26,400 sessions per arm, fixed by a pilot rule before training;
- the same 5 independent training seeds.

Only the state or the session-end rule changes. Each policy is frozen and evaluated on the same 300
patients per profile. The primary evaluation runs **without** the accuracy guards, because with them
wrong-direction moves are zero by construction. A guarded evaluation is the secondary result.

The arms:

| Arm | State / rule | States |
|---|---|---|
| B0 (control) | current Model B | 180 |
| Bt | + set index | 720 |
| BF | + fatigue proxy: time per repetition relative to set 1, 3 bins with cut points 1.0458 / 1.1604 from a non-learning calibration run | 540 |
| BH | + previous set's performance level | 720 |
| BO | + true patient profile (**oracle: not deployable, upper bound only**) | 1080 |
| B0-term | completed session treated as terminal (no D-052) | 180 |
| B0-true | last step bootstraps from the real first state of the next session | 180 |

The developer's equivalence test confirmed, bit for bit, that the experiment's copy of the runner
reproduces `run_episode_model_b` before anything ran. Coverage was nearly complete: the share of
evaluation decisions that reached an unvisited state was ≤ 0.0006.

**Results**, all profiles, largest budget, evaluated without guards (means over 5 seeds):

| Arm | Completion | Wrong direction | Correct change when needed (M3) | Sets in the 60–90 % band (M4) | Difficulty reached (0–1) |
|---|---|---|---|---|---|
| B0 | 0.977 | 0.228 | 0.364 | 0.498 | 0.482 |
| Bt | 0.968 | 0.214 | 0.323 | 0.470 | 0.425 |
| BF | 0.980 | 0.201 | 0.373 | 0.459 | 0.529 |
| BH | 0.970 | 0.191 | 0.428 | 0.465 | 0.538 |
| BO (oracle) | 0.998 | 0.129 | 0.183 | 0.628 | 0.569 |
| B0-term | 0.910 | 0.312 | 0.593 | 0.308 | 0.375 |
| B0-true | 0.935 | 0.197 | 0.471 | 0.464 | 0.494 |
| rule baseline | 0.908 | 0.000 | 0.856 | 0.289 | 0.368 |
| fixed start level | 0.780 | 0.000 | 0.000 | 0.336 | 0.444 |

**Pre-registered hypotheses.** Each is a paired difference against B0, with a bootstrap 95 % CI over seeds.

| Hypothesis | Arm | Metric (profile) | Difference [95 % CI] | Verdict |
|---|---|---|---|---|
| HR-1 | Bt | completion (fatigue_sensitive) | −0.041 [−0.207, 0.102] | inconclusive |
| HR-2 | BF | completion (fatigue_sensitive) | +0.017 [−0.024, 0.061] | inconclusive |
| HR-3 | BH | M3 (variable) | +0.069 [−0.104, 0.335] | inconclusive |
| HR-4 | BO | band, all | +0.129 [0.047, 0.191] | supported |
| HR-4 secondary | BO | difficulty (advanced) | +0.333 [0.182, 0.474] | supported |
| HR-5 | B0-true | completion (intermediate / fatigue_sensitive) | −0.041 [−0.088, 0.003] / −0.162 [−0.410, 0.079] | inconclusive / inconclusive |
| HR-6 | B0-term | difficulty, all | −0.107 [−0.169, −0.050] | trade-off (completion also falls, −0.067) |
| HR-7 | larger states | learning curve at 6,600 / 13,200 / 26,400 | — | supported for Bt and BF; not for BH and BO |

**What this shows.**
- **No deployable addition improved the policy.** The set index, the fatigue proxy and the
  previous-level history each left their primary metric inconclusive.
  - The set index lowered the difficulty reached.
  - The fatigue proxy and the history raised difficulty, but gained nothing in completion or time in
    band.
- **Being "missing for the Markov property" did not make a variable "useful to the tabular learner" at
  this budget.**
- **Only perfect knowledge of the patient type helped.** It raised completion, time in band (+0.129)
  and, for advanced patients, difficulty (+0.333). A real system does not have this information.
  It suggests that **patient-level personalisation**, not within-session features, is where the
  remaining value lies. This bears on Phase 3: online learning per patient.
- **The session boundary matters.** Treating a completed session as terminal is clearly worse than
  D-052: easier, less completion, less time in band. The theoretically more exact next-session
  bootstrap was not distinguishable from D-052.
- **The two notions of "appropriate" disagree.**
  - The rule baseline scores highest on M3 (0.856), the operational reading of the spec's §4.9 IV
    metric, but lowest of the learners and the rule on time in the challenge band (0.289).
  - The oracle scores lowest on M3 (0.183) but highest in the band (0.628).
  - M3 rewards moving whenever the 0.6/0.9 rule says so, and the rule baseline *is* that rule.

  This is analysed causally in the root-cause investigation (Part 3).
- **Limitations of this experiment:**
  - only 5 replicates, so the CIs are wide;
  - one training run per replicate;
  - learning curves that do not rise steadily for Bt and BH;
  - the budget was limited by compute (26,400 sessions, against 30,000 for the deployed prior);
  - the run took 18.9 minutes, 6 % over the pilot projection, and the rule was not changed afterwards.

  - **Interval method (reviewer R-9):** with 5 replicates, several intervals depend on the interval
    method. A Student-t interval contains 0 for the HR-6 completion guard rail (which would turn HR-6 from
    *trade-off* into *supported*), for BH's completion change and for the difficulty changes of Bt, BF and
    BH. HR-4 and the primary HR-6 effect survive both methods. Read the other effects as indicative.
  - **Session-boundary caveat (reviewer R-10):** at a D-052 boundary the Bt, BF and BH arms bootstrap from
    the last set's observations with decision index 1. For BH this is a state that never occurs at a real
    first decision. The choice is disclosed in the config; it affects how HR-1 and HR-3 should be read.

  All results are `[SIM]`. **No representation is adopted** (DR-8, an academic decision).

## 1.9 Answers to the Phase 1 questions

**Is our current MDP formulation mathematically appropriate?**
- *As a formal object, yes.* The state and action spaces, the deterministic difficulty transition, the
  safety masks and the TD semantics (terminal, truncated, D-052) are internally consistent, implemented
  as specified, and identical in Python and JavaScript.
- *As a model of the simulated patient, it is an approximation.* Neither Model A nor Model B satisfies
  the Markov property: the same state and action produce different outcome distributions depending on
  the set index, fatigue, capacity and patient type (exact TV up to 0.614 within a profile, up to 1.0
  between profiles). The problem behaves as a **partially observable, time-dependent and non-stationary**
  process (D-068).
- The approximation is good at easy settings and poor near the patient's capacity, which is exactly
  where difficulty decisions matter.

**What information is missing?**
1. the set index (position within the session);
2. within-session fatigue and the difficulty history that drives it (time per repetition is a partial proxy);
3. the day's capacity;
4. the patient type (in the pre-training mixture);
5. in the app, pain, recovery between sessions and time since the last session (none of these are modelled).

Model B adds a one-step performance observation, which reduces but does not remove the missing information. Cycle 2 supplied some of it to the learner (§1.8). The set index, a fatigue proxy and a two-set history gave **no measured improvement**; only oracle patient-type information did.

**Can the agent learn an appropriate policy from these states?**
- *Where the assumptions hold, yes.* The project's Q-Learning and Dyna-Q recover the known optimal policy
  on deterministic and stochastic reference MDPs (R1, R2, R4).
- *Under this problem's aliasing, only partly.*
  - A policy that ignores the set index can be strictly suboptimal (R3).
  - Model A can only learn one fixed difficulty sequence per session.
  - Model B can react to the last set, but it averages over patient types, set positions and fatigue.
- *On the simulator:*
  - Without guards, the learned Model B policy completes more sessions than the rule baseline
    (0.977 vs 0.908) and spends more sets in the challenge band (0.498 vs 0.289).
  - It changes difficulty in the direction the 0.6/0.9 rule calls for in only 36 % of such decisions
    (rule baseline 86 %, spec target 90 %).
  - Extra state information did not close that gap (§1.8).
- Whether the learned policies are *good for patients* is not answered. It needs clinical validation.

**What modelling limitations remain?**
- the hidden-state limitations F-1..F-5, F-7, F-13..F-16;
- the training/run-time guard mismatch F-8;
- the deferred course-boundary bug F-9;
- the online overwrite of the prior R-6 (Phase 3);
- the absence of pain and recovery from the simulator.
- the disagreement between the spec's adjustment metric (M3) and time in the challenge band (M4) about
  what "appropriate" means.

All quantitative statements hold for this simulator only.

## 1.10 How to reproduce

```powershell
.venv\Scripts\python.exe -m pytest -q tests\test_mdp_model_a.py tests\test_mdp_model_b.py tests\test_mdp_reference_kernel.py tests\test_mdp_markov_property.py tests\test_mdp_episode_semantics.py tests\test_reference_mdp_learning.py tests\test_mdp_python_js_consistency.py
.venv\Scripts\python.exe -m experiments.mdp_validation --seed 2026 --sessions 4000 --bootstrap 1000   # writes results\alg001\
.venv\Scripts\python.exe -m experiments.state_representation   # about 19 minutes; writes results\alg001\state_representation\
.venv\Scripts\python.exe -I tests\review\alg001a_markov_experiments.py     # ALG-001A measurements (about 1 minute)
.venv\Scripts\python.exe -I tests\review\alg001a_transition_checks.py      # needs node
```

## 1.11 Independent review

`workflow/tasks/ALG-001/REVIEW.md`:
- **Cycle 1 was CHANGES_REQUIRED**, for wording and evidence strength only.
- **Cycle 2 is APPROVED.** The reviewer independently:
  - re-derived the transition kernel (agreement to 10⁻¹² over 6 profiles × 60 difficulties × 3 fatigue
    values) and the 326/978 valid-pair counts;
  - re-solved R1 and R3;
  - reproduced every Cycle 1 number by re-running `experiments.mdp_validation`;
  - confirmed the F-6 fix leaves the training output byte-identical;
  - caught 12 of 13 production mutants with the new tests (the 13th is caught by the existing suite);
  - confirmed that the new R3 test fails under three mutations;
  - for the experiment, confirmed that the configuration was written before training and that the budget
    rule was applied exactly; recomputed the hypothesis verdicts with its own bootstrap; and confirmed
    deterministic re-runs, consistent metric definitions and that nothing was selectively reported.

Final runs:

| Check | Result |
|---|---|
| `pytest` (full suite) | 2579 passed |
| `node docs\tests\logic.test.mjs` | 76/76 passed |
| `pyright` | 10 errors, all from before this work, all in `scripts/` |

`docs/js/model/*` (the deployed prior) and `docs/tests/golden/*` are unchanged.


---

# Part 2: Q-Learning Correctness and Validation (task ALG-002)

**Process:**
- the Planner produced `workflow/tasks/ALG-002/PLAN.md`;
- the Developer ran Cycles 1–2 (`IMPLEMENTATION.md`);
- an Independent Reviewer ran Cycles 1–2 (`REVIEW.md`), including its own oracle and value iteration.

Reference environments are synthetic MDPs. Simulator results are `[SIM]`.

## 2.1 The update under audit

FINAL PROJECT §4.4–4.5, with α = 0.1 and γ = 0.9:

    y = r                                          (terminal step: patient quit, or session end without D-052)
    y = r + γ · max_{a′ ∈ M(s′)} Q(s′, a′)          (continuing or truncated step)
    Q(s, a) ← Q(s, a) + α · (y − Q(s, a))

- **Masked max.** M(s′) is the set of actions the safety gate permits in s′ (D-037).
- **Action selection.** ε-greedy over M(s), with ties broken at random.
- **Frozen evaluation and reporting** take the lowest maximising index (D-038).
- **Exploration rate.** In training, ε_k = 0.9·0.9999^k, where k counts completed sessions. In the app,
  ε is fixed at 0.05.
- **Initial values.** Q₀ = 0.
- **Code.** Python `backend/rl/q_learning.py`; JavaScript `docs/js/rl.js`.

## 2.2 Hand-worked examples

All examples below are verified by tests with exact equality.

**HC-1.** 2 states × 3 actions, Q₀ = 1, α = γ = 0.5, M(0) = {0}, M(1) = {0, 2}:

| Step | (s, a, r, s′, kind) | V(s′) | y | new Q(s, a) |
|---|---|---|---|---|
| U1 | (0, 0, −2, 1, continue) | max(1, 1) = 1 | −1.5 | −0.25 |
| U2 | (1, 2, 4, 0, terminal) | — | 4 | 2.5 |
| U3 | (1, 0, 1, 0, continue) | Q[0,0] = −0.25 (masked; an unmasked max would read 1) | 0.875 | 0.9375 |
| U4 | (0, 0, 0, 1, truncated) | max(0.9375, 2.5) = 2.5 (a terminal target would give y = 0) | 1.25 | 0.5 |
| U5 | (1, 2, 4, 0, terminal) | — | 4 | 3.25 |

**HC-2, self-loop.** r = 1, α = 0.1, γ = 0.9. Then Q_{k+1} = 0.1 + 0.99·Q_k, so Q_k = 10(1 − 0.99^k).
This gives Q₁₀₀ = 6.33967659 and Q* = 10. For this self-loop the error shrinks by 1 − α(1 − γ) = 0.99
per update.

In general a single update only guarantees

  |e′(s,a)| ≤ (1 − α)|e(s,a)| + αγ‖e‖∞,

so the error of one entry can grow. The 0.99 factor bounds the worst-case error over a full sweep in
which every pair is updated.

**HC-3, terminal.** r = 5, so Q_k = 5(1 − 0.9^k).

**HC-4, update order matters online.** A → B (continue, r = 0), then B terminal with r = 1:

| Order | Q_B | Q_A |
|---|---|---|
| (B, A) | 0.1 | 0.009 |
| (A, B) | 0.1 | 0 |

## 2.3 Independent verification of the implementation

| Check | Result |
|---|---|
| Bellman update against an independent oracle (pure Python lists, no project import) | Bit-equal, in every TD error and every table entry. Developer: 4 (α, γ, Q₀) settings × 10,000 random transitions. Reviewer, with its own oracle: 3 settings × 6,000 transitions with a fresh random mask per transition |
| JavaScript agent (planning 0) | Bit-equal to the oracle: 2,000 transitions (developer) and 3,000 (reviewer) |
| Terminal vs truncated | Terminal targets are r only; truncated targets bootstrap (Python and JS) |
| Action masking | Forbidden entries holding the largest value (10⁶) are never selected and never enter a target. 200 guarded Model B sessions update no pair outside the mask |
| ε-greedy | P(greedy) = 1 − ε + ε/\|M\| and P(other) = ε/\|M\| within 5σ, χ² passes for ε ∈ {0.05, 0.3, 0.9, 1} in both languages. Exact ties are broken uniformly |
| Persistence | Python JSON round trip is bit-exact. JS round trip is within 5·10⁻⁷ (the app rounds to 10⁻⁶) and idempotent; the rounding never flips a greedy action |
| No accidental resets | Training in two halves with a frozen evaluation between them equals one continuous run: same Q-table, counts, decay counter, step count and random-generator state |
| Numerical stability | For α ∈ (0, 1], every update is a convex combination, so Q stays in [min(Q₀, r_min, r_min/(1−γ)), max(Q₀, r_max, r_max/(1−γ))]. Checked over 600,000 random updates. The committed prior lies in [−5.29, 38.21] ⊂ [−62.5, 50]. Overflow raises and leaves the entry unchanged |
| Reproducibility | Same seed gives the same result. A reference run (seed 4) that stalled re-ran in about 5 s and reproduced the recorded output (reviewer) |

**No implementation bug was found in Q-Learning**, in Python or JavaScript.

## 2.4 Convergence: which assumptions hold

The standard tabular convergence result requires:
- **(A1)** a finite, stationary MDP;
- **(A2)** every permitted pair updated infinitely often;
- **(A3)** Robbins–Monro step sizes, Σα = ∞ and Σα² < ∞;
- **(A4)** γ < 1.

No source for this theorem is in `references/`. Kaelbling, Littman & Moore (1996), listed in FINAL
PROJECT's references, is a *candidate* source, **to be verified by the owner**.

| Assumption | Deterministic reference E1 | Stochastic references E2/E3 | Simulator | App |
|---|---|---|---|---|
| (A1) finite, stationary | holds | holds | **fails** (POMDP, time-dependent; Part 1) | **fails** |
| (A2) every pair visited | measured: yes | measured: yes | no: 40–91 of 978 valid pairs unvisited after 30,000 sessions | no |
| (A3) Robbins–Monro | **fails** (α is constant) | **fails** | fails | fails |
| (A4) γ < 1 | 0.9 | 0.9 | 0.9 | 0.9 |
| GLIE | no (Σε = 9000) | no | no | no (ε = 0.05 forever) |

**Consequences** (measured):
1. **Deterministic MDP.** With a constant α it still converges if every pair is visited. E1 reaches
   max|Q − Q*| < 10⁻¹¹. Under ε = 0.1 exploration from Q₀ = 0 or a pessimistic Q₀, and under the fast
   schedule, it finds the optimal *policy* but not Q* within the budget (max error 0.09–2.18). From an
   optimistic Q₀ the error is 0.005–0.021.
2. **Stochastic MDP.** Q does not converge pointwise. It fluctuates in a neighbourhood whose width scales
   with √α. On E2, small action gaps (down to 0.025) are buried in this noise, so the greedy policy is
   right in only 78–89 % of states. A Robbins–Monro step size (an oracle-only control) reaches 100 %.
3. **Maximisation bias.** Mean signed error of +0.30 to +0.58 on E2.
4. **Treating a time-limit cut as terminal** biases Q by −2.94 on E1. This is why truncation must
   bootstrap, as implemented.

   The reviewer's fixed-point prediction is −3.46. The gap to the measured −2.94 is consistent with
   maximisation bias.
5. **No convergence claim is made for the simulator or the app.** Only empirical stability is reported.
   After 9,000 → 30,000 sessions, the greedy policy still changes in 9–14 % of Model B states and in
   38–48 % of Model A states.

## 2.5 Reference-environment results

Pre-registered, seed 2026, 220 runs, 10 seeds per condition. Plots are in `results/alg002/reference/`.

| Rule | Environment | Result |
|---|---|---|
| RA-1 | E1, generative sampling, Q₀ ∈ {0, optimistic, pessimistic} | PASS 3 × 10/10, max error ≤ 8.4·10⁻¹² |
| RA-2 | E1, episodic ε = 1 and ε = 0.1 | PASS, policy agreement 10/10. ε = 1: max error ≤ 7.3·10⁻⁶ |
| RA-3 | E3 (stochastic, large action gap) | PASS 10/10 and 10/10, max error ≤ 0.509 ≤ the bound B = 1.418 |
| RA-4 | all | PASS 20/20: replaying the logged transitions through the oracle reproduces the final table bit for bit |
| RA-5 | E1, optimistic vs pessimistic Q₀ | PASS: the initial values are forgotten (difference 1.06·10⁻¹¹) |

**Caveat on E3.** E3 was redesigned before any learning run, as the plan's own rule required. After the
redesign V* = 20 in every state, so at Q* only the ±0.5 reward noise remains. E3 is therefore a weak test
of stochastic *transitions*.

**Budget overrun.** The reference run took 16,849.5 s (about 4.7 h) against a 4.1-minute projection. Four
runs stalled, in two pairs, for identical lengths of time. Re-run alone, one of them took about 5 s and
reproduced its result. A suspended host is the plausible explanation.

The pre-run budget rule cannot catch a stall that starts after the run begins, so a per-run watchdog is
proposed (D-077).

## 2.6 Does pure Q-Learning learn useful policies on the simulator?

**Setup.**
- Learner: pure Q-Learning, planning 0.
- Training: the app's pre-training protocol (courses of 20 sessions over the six profiles), with D-052
  and the spec reward.
- Seeds and budgets: 5 seeds; budgets 0, 600, 3,000, 9,000 and 30,000 sessions.
- Evaluation: frozen policies on fresh patients.
- Baselines: fixed start level, the rule baseline and random.

| Policy (30,000 sessions) | Gate | Completion | Sets in band | Metric IV (existing definition) | Wrong direction | Mean difficulty |
|---|---|---|---|---|---|---|
| QL-B (primary, app-like) | guarded | 0.990 [0.981, 0.996] | 0.342 [0.226, 0.436] | 0.146 [0.028, 0.266] | 0 (by construction) | 0.407 |
| QL-B | unguarded | 0.999 | 0.400 | 0.306 | 0.081 | 0.435 |
| QL-A | unguarded | 0.987 | 0.420 | 0.397 | 0.229 | 0.383 |
| fixed start level | — | 0.783 | 0.351 | 0 | 0 | 0.444 |
| rule baseline | — | 0.902 | 0.224 | 0.876 | 0 | 0.374 |
| random | guarded | 0.844 | 0.334 | 0.632 | 0 | 0.508 |

**Pre-registered primary verdict (QL-B, guarded, as in the app): usefulness is *not shown*.**
- It learns to keep patients completing sessions: 0.99 against 0.78 at a fixed level, with the CI clear
  of 0.
- It does **not** improve time in the challenge band over random (U1).
- It does **not** significantly personalise difficulty between advanced and limited patients (U4).
- It scores 0.146 on metric IV, against the spec target of 0.9.

The unguarded arms are secondary and descriptive only, with no verdict. They improve completion and band
time over random in 5 of 5 seeds, but still do not personalise. Model A cannot personalise by construction:
its frozen policy is one fixed path.

**Why the agent never goes above 90° (R-12).** By the pre-registered rule this is class (i), reward
(Phase 4), but on **weak evidence**:
- For advanced patients the best fixed difficulty above 90° is not reliably better in reward:
  +0.009 per step, CI [−0.044, 0.048]. With 3 courses this interval is just the range of three
  differences.
- The reward looks roughly *indifferent* to going above 90°, not opposed to it. The overall best cell for
  advanced, (3,0,3), is above 90°.
- Pure Q-Learning trained on advanced patients alone goes above 90° in only 1 of 5 seeds.

Conclusion: R-12 needs no Q-Learning defect to be explained, but a Q-Learning contribution is not excluded.

## 2.7 Hyperparameters

| Parameter | Value | Source | Assessment |
|---|---|---|---|
| α | 0.1 | FINAL PROJECT §4.5 | Specified, not optimised. Memory of about 10 updates per pair; the noise floor scales with √α; not Robbins–Monro |
| γ | 0.9 | FINAL PROJECT §4.5 | Specified. Horizon of about 10 decisions (about 2.5 sessions under D-052) |
| ε (training) | 0.9·0.9999^k | Tsiakas et al. 2015, interpreted (D-038) | About 0.05 after 30,000 sessions; not GLIE |
| ε (app) | 0.05 | D-047 `[SIM]` | Design choice |
| Q₀ | 0 | configuration | Neutral; the initial values are forgotten (RA-5) |

**Sensitivity screen.** QL-B, 9,000 sessions, 3 seeds, one setting changed at a time. The reading is
*"default not contradicted in this screen"*:
- no alternative is better on two outcome metrics;
- α = 0.05, constant ε = 0.05, γ = 0.99, faster ε decay and both non-zero Q₀ are worse on at least one.

With 3 seeds, "better" or "worse" only means that all 3 seeds agree in sign. Default completion is
already 0.992, so there is little room for any alternative to improve it.

Longer training lowers metric IV (0.391 at 9,000 sessions, 0.146 at 30,000). Under this reward, the policy
becomes more conservative as it trains.

## 2.8 Findings

| ID | Finding | Label |
|---|---|---|
| F2-1 | A constant α is not Robbins–Monro; on stochastic MDPs Q only reaches a neighbourhood of Q* (E2 policy 78–89 % right) | MODELLING LIMITATION (by design) |
| F2-2 | The ε schedules are not GLIE | MODELLING LIMITATION / RESEARCH ASSUMPTION |
| F2-3 | No source for the convergence theorem in `references/` | DOC INCONSISTENCY (citation pending) |
| F2-4 | At exact ties, frozen evaluation (lowest index) differs from the app (random). This happens in one state of the prior (27), which evaluation never visits | MODELLING LIMITATION |
| F2-5 | Python `load_q_table` keeps stale counters; there is no resumable training state | RESEARCH ASSUMPTION (no caller resumes) |
| F2-6 | JS `makeAgent` silently falls back to the prior when a stored agent has the wrong length; `fromJSON` accepts null/NaN | MODELLING LIMITATION: a robustness gap in the app, Proposed fix D-080 (examined further in Part 3) |
| F2-7 | Module-global `SEED` in the pre-training script | implementation hazard, not a bug in the shipped run (D-081) |
| F2-8 | Maximisation bias of +0.3 to +0.6 on E2 | MODELLING LIMITATION |
| F2-9 | Pure Q-Learning under the guarded gate does not meet the pre-registered usefulness criteria | MODELLING LIMITATION (reward, simulator or state; not an implementation error) |
| F2-10 | R-12 is attributed to the reward on weak evidence | RESEARCH ASSUMPTION (Phase 4) |
| F2-11 | The Model A policy still changes in 38–48 % of states between 9,000 and 30,000 sessions | MODELLING LIMITATION |

Decisions D-077 to D-081 are recorded as Proposed:
- D-077: pre-registration and the run watchdog;
- D-078: reporting the share of tied or untrained decisions;
- D-079: the convergence-claim policy;
- D-080: persistence robustness;
- D-081: the seed refactor.

## 2.9 Answers to the Phase 2 questions

**Does our Q-Learning implementation learn correctly?** Yes, within the tested budgets.
- **Deterministic reference:** it reaches Q* (error < 10⁻¹¹).
- **ε = 0.1 exploration from Q₀ = 0 or a pessimistic Q₀, and the fast schedule:** it reaches the optimal
  policy but not Q* within the budget.
- **Stochastic references:** it finds the optimal policy when action gaps are large (E3). With tiny gaps
  it is only approximately right (E2), as the constant-α theory predicts.

**Are the Bellman updates correct?** Yes. The evidence:
- hand calculations HC-1 to HC-6;
- bit-for-bit equality with two independent oracles (the developer's and the reviewer's) in Python and
  JavaScript;
- tests of terminal versus truncated targets and of masking.

**Does it recover the known optimal policy?**
- **Yes** on the deterministic environment (agreement 1 in every condition) and on E3 (10/10).
- **Approximately** on E2: median agreement 0.78–0.89, median value loss ≤ 0.41, per-seed maximum 0.81.

**Are the current hyperparameters justified?**
- α and γ are **specification values, not optimised**. The screen did not contradict them, and it does
  not prove they are optimal.
- ε and Q₀ are interpreted design choices.
- No convergence claim may rest on them: the ε schedule is not GLIE and the constant α is not
  Robbins–Monro.

**Does pure Q-Learning learn useful policies on the simulator?** **Not shown** (the pre-registered
primary verdict).
- It reliably learns to keep sessions completable.
- It does not improve time in the challenge band and does not personalise difficulty.
- It reaches 0.146 on metric IV, against the 0.9 target.

The algorithm is correct. What it learns is limited by the reward, the state information and the
simulator, which Part 3 (root causes) and Phases 4–5 address.

## 2.10 How to reproduce

```powershell
.venv\Scripts\python.exe -m pytest -q tests\test_alg002_bellman_oracle.py tests\test_alg002_exploration_ties.py tests\test_alg002_persistence_resets.py tests\test_alg002_js_q_learning.py
.venv\Scripts\python.exe -m experiments.q_learning_validation --seed 2026 --workers 2       # reference MDPs; minutes on an awake machine
.venv\Scripts\python.exe -m experiments.q_learning_usefulness curve --seed 2026 --workers 2  # about 6 min
.venv\Scripts\python.exe -m experiments.q_learning_usefulness r12 --seed 2026 --workers 2    # about 1 min
.venv\Scripts\python.exe -m experiments.q_learning_usefulness sweep --seed 2026 --workers 2  # about 4 min
```

## 2.11 Independent review

The review is in `workflow/tasks/ALG-002/REVIEW.md`.
- **Cycle 1: CHANGES_REQUIRED.** All findings were about text. The two major ones were overclaiming: the
  headline "partly useful", and "R-12 is not a Q-Learning issue".
- **Cycle 2: APPROVED.**

What the reviewer did independently:
- re-derived HC-1 to HC-6 by hand;
- built its own oracle, bit-equal to the Python agent (3 settings × 6,000 transitions with random masks)
  and to the JS agent (3,000 transitions);
- ran its own value iteration, which reproduces every recorded Q*, and confirmed that the E3 redesign was
  forced;
- re-ran RA-1 and RA-3, which reproduced bit for bit;
- recomputed U1–U4 and the verdicts from the raw CSVs;
- re-ran a stalled seed, which took about 5 s;
- confirmed that `docs/DECISIONS.md` only gained text (additions only), and that neither `backend/`,
  `docs/js/`, the prior nor the golden files changed in Phase 2.

The Orchestrator's final full-suite run is recorded at the end of Part 3.


---

# Part 3: Dyna-Q Validation and Evaluation Root Causes (tasks ALG-003, ALG-003E)

## 3A. Dyna-Q validation (task ALG-003)

Phase 3 asks five questions about Dyna-Q (FINAL PROJECT §4.5, §4.10):
1. Is the implementation correct?
2. Does planning improve learning?
3. Which planning budget works best in each condition?
4. Does model bias harm the learned policy?
5. Does Dyna-Q beat Q-Learning under fair conditions?

**How the work was done:**
- Candidate defects C-1..C-16 were each decided by a test.
- Persistence tests P-1..P-13 and PY-1..PY-3 were run.
- A pre-registered experiment was run: pilot E0, then E1–E8, master seed 2026.
- Budgets n ∈ {0, 1, 5, 10, 20, 50, 100} were compared for:
  - Q-Learning (n = 0);
  - the current last-observation Dyna-Q ("last");
  - an experimental empirical-distribution Dyna-Q ("emp", `experiments/empirical_dyna.py`, isolated from the default model).

**Every number below is a simulation result `[SIM]`; nothing here is clinical.** The full report is
`workflow/tasks/ALG-003/IMPLEMENTATION.md`, Cycles 1–2. The pre-registration is
`workflow/tasks/ALG-003/PLAN.md` §4.3, and `results/alg003/config.json` was written before any training.

### 3A.1 The implementation under audit

One real step (s, a, r, s′, M(s′), flags) runs three stages, in the same order in Python
(`backend/rl/dyna_q.py`) and JS (`docs/js/rl.js`):
1. **Direct update:** Q(s,a) ← Q(s,a) + α(y − Q(s,a)), where y = r if the step is terminal and y = r + γ·max_{a′∈M(s′)} Q(s′,a′) otherwise.
2. **Model update:** Model(s,a) ← (r, s′, a copy of M(s′), terminal, truncated). The last-observation model overwrites the stored outcome.
3. **Planning, n times:** draw an observed pair uniformly and apply the same TD update.

Designed differences between Python and JS:
- JS uses one random source for exploration and planning, so n shifts the exploration sequence (C-8).
- The all-outcomes model exists only in Python.
- JS rounds Q to 10⁻⁶ when it persists it.

A Python model loaded into JS replays the same Q sequence within 10⁻¹².

### 3A.2 Correctness: candidate defects

| ID | Verdict | Label |
|---|---|---|
| C-1 | **Confirmed (behaviour, not a code error).** After one real step the old value keeps weight (1−α)^(1+K), with K ~ Bin(n, 1/m); this holds exactly (to 10⁻¹²). In the app's first step (empty model, m = 1, n = 100) the prior keeps 0.9¹⁰¹ = 2.39·10⁻⁵ of its value for that pair | MODELLING LIMITATION (= Part 1 R-6) |
| C-2 | Refuted: planning uses the stored mask, which is not aliased. Under the F-8 gate mismatch two masks can occur for one outcome; this is harmless for "last" and made the mask part of the empirical model's key (N-1) | MODELLING LIMITATION (F-8) |
| C-3, C-4 | Characterised: uniform draw counts (χ² passes); effective step α_eff(n, m) = 1 − (1−α)(1−α/m)^n (table below) | MODELLING LIMITATION |
| C-5 | Refuted: Dyna-Q with n = 0 is bit-identical to Q-Learning at runner level (6 profiles × 3 seeds, both gates) | — |
| C-6 | Refuted: terminal outcomes replay with y = r; truncated outcomes bootstrap | — |
| C-7 | **Confirmed:** the last-observation model predicts a point mass. Its TV to the exact kernel equals 1 − Σp² (mean 0.56) and does not shrink with data | MODELLING LIMITATION |
| C-8 | Characterised: in JS, n shifts the exploration sequence; Python's streams are independent | intended difference |
| C-9 | **Confirmed and fixed.** A stored agent with a NaN, Infinity or text Q value, or an invalid model row, was accepted. The session then threw, and the corrupt document was overwritten. Fixed in `docs/js/learner.js` (`storedAgentProblem`): such an agent is rejected, the session runs the existing rule-baseline fallback and the document is kept. All 480 agents that real sessions store are still accepted (reviewer) | **IMPLEMENTATION BUG, fixed** (D-087 Proposed). Deviation: the planner's option (a) was a fallback to the prior in memory |
| C-10 | Characterised, not fixed: a stored Q of the wrong length silently falls back to the prior, and the document is overwritten at session end. DR-3 allowed a fix; it was left open deliberately | IMPLEMENTATION BUG, reported; owner decision (D-080 (b)) |
| C-11 | Characterised: continuation after save and restore stays within 10⁻⁶ | — |
| C-12 | Characterised, **not shown to be unreachable**. `saveAgent` and `saveSession` write under the uid signed in *at save time*. Logout calls `stopAll`, but the `onAuth` handler does not. An auth change that is not a logout (for example another tab signing in a different user) could write patient A's agent and session record into patient B's documents. Not reproduced in a browser | PROPOSED IMPROVEMENT, open |
| C-13 | Confirmed: the prior has no model, so every online learner starts with an empty model | RESEARCH ASSUMPTION (options in D-084) |
| C-14, C-15 | Refuted: unobserved pairs keep the prior exactly; planning never draws from the exploration stream | — |
| C-16 | Documented: sampling is uniform over pairs, not state-then-action as in Sutton & Barto | RESEARCH ASSUMPTION |

α_eff(n, m) for α = 0.1 (fixed target):

| m \ n | 0 | 1 | 5 | 10 | 20 | 50 | 100 |
|---|---|---|---|---|---|---|---|
| 1 | 0.100 | 0.190 | 0.469 | 0.686 | 0.891 | 0.995 | 1.000 |
| 2 | 0.100 | 0.145 | 0.304 | 0.461 | 0.677 | 0.931 | 0.995 |
| 5 | 0.100 | 0.118 | 0.186 | 0.265 | 0.399 | 0.672 | 0.881 |
| 10 | 0.100 | 0.109 | 0.144 | 0.186 | 0.264 | 0.455 | 0.671 |
| 50 | 0.100 | 0.102 | 0.109 | 0.118 | 0.135 | 0.186 | 0.263 |
| 200 | 0.100 | 0.100 | 0.102 | 0.104 | 0.109 | 0.122 | 0.144 |

With few observed pairs, which is the start of every online session, and n = 100, Q follows the last
stored target almost completely.

### 3A.3 Experiment results

Values are the mean with a 95 % bootstrap CI.

**E1, reference MDPs** (5 seeds; RMS |Q − Q*|):
- **ENV-D (deterministic), T = 1000 real steps:**
  - Q-Learning 5.43; last n5 0.19; last n ≥ 50 at the numerical floor (n = 50 and 100 tie within 10⁻⁹).
  - Planning strongly helps (H1 supported).
- **ENV-S (stochastic), T = 3000:**
  - Q-Learning 0.305; last n10 0.92, n50 1.45, n100 1.40; emp n10 0.20, n100 0.23.
  - The last-observation model makes Q **worse** than no planning (H2 supported). The empirical model does not.
- **ENV-C (the environment changes):**
  - last n50 adapts in 25 steps vs 360 for Q-Learning.
  - The empirical model **never** adapts (5/5 seeds), because it does not forget.

**E2, pre-training on the six profiles** (10 seeds, ≤ 10,000 real steps, frozen guarded evaluation,
pooled):

| Learner | Completion | Appropriate (metric IV, original) |
|---|---|---|
| Q-Learning | 0.936 [0.884, 0.977] | 0.157 [0.085, 0.230] |
| last n1 / n5 / n10 | 0.956 / 0.987 / 0.983 | 0.122 / 0.129 / 0.169 |
| last n20 / n50 / n100 | 0.901 / 0.896 / 0.931 | 0.284 / 0.325 / 0.257 |
| emp n1 / n5 / n10 | 0.969 / 0.978 / 0.989 | 0.139 / 0.065 / 0.214 |
| emp n20 / n50 / n100 | 0.978 / 0.971 / 0.963 | 0.215 / 0.307 / 0.171 |

- Small n raises completion and large n raises "appropriate", and the effect differs by profile: on
  limited "appropriate" *falls* with n.
- No n is favourable on ≥ 4 of 6 profiles, so H3 is **inconclusive at every n**.
- E2 is a reduced pre-training. It does not reproduce the deployed prior.

**E4, online learning from the deployed prior, as in the app** (30 patients × 6 profiles × 20 sessions):

| Metric at session 20 | Q-Learning | last n1 | last n10 | last n100 (app) | last n100, model reset | emp n10 | emp n100 |
|---|---|---|---|---|---|---|---|
| completion | 0.996 [0.993, 0.999] | 0.994 | 0.993 | 0.979 [0.969, 0.988] | 0.977 | 0.994 | 0.988 |
| appropriate | 0.668 [0.627, 0.708] | 0.631 | 0.477 | 0.476 [0.448, 0.505] | 0.555 | 0.510 | 0.469 |
| prior retained on visited states | 0.907 | 0.826 | 0.711 | 0.683 | 0.632 | 0.740 | 0.732 |
| greedy-action flips | 1.39 | 2.53 | 4.81 | 6.29 | 7.73 | 4.28 | 4.66 |

- Every learner's online "appropriate" is at or below Q-Learning's; n ≥ 5 lowers it by 0.16–0.24.
- Advanced is the one profile where n = 100 is favourable (0.179 vs 0.111).
- Every learner's frozen policy after 20 sessions is *worse* than the prior on "appropriate", Q-Learning included
  (−0.111; n = 100: −0.366 [−0.423, −0.313]) (N-6, a Phase 4/5 input).
- Resetting the model each session is favourable to persisting it at n = 100 (+0.079 [+0.056, +0.102] appropriate).

**E3, a patient who changes profile at session 20:**
- Adapting from limited to advanced takes 9–13 sessions for every learner.
- From advanced to limited, the ranking is **conditional on adapting**: 2–6 of 20 patients never adapt, and the number
  varies by budget.
- H7 ("larger n adapts faster") is inconclusive.

**E5, one outlier session:**
- The disturbance of Q grows monotonically with n: Spearman ρ = 1.0 on untrained bases (H8 supported).
- Quit-type outlier: ‖ΔQ‖∞ is 3.96 for Q-Learning vs 37.7 for last n100.
- Its imprint persists after 5 normal sessions.

**E6, model error against the exact kernel:**

| Mean TV at N observations | 1 | 5 | 20 | 100 | 1000 |
|---|---|---|---|---|---|
| empirical | 0.525 | 0.245 | 0.122 | 0.057 | 0.012 |
| last observation | 0.525 | 0.541 | 0.603 | 0.612 | 0.535 |

**E7, safety:** 0 actions outside the permitted set and 0 guard violations in every guarded run.

**E8, cost:** 0.39 ms (Q-Learning) to 2.5 ms (last n100) per training step.

### 3A.4 Pre-registered hypotheses and the verdict on n = 100

| Hypothesis | Verdict |
|---|---|
| H1 planning helps on the deterministic reference | **supported** |
| H2 the last-observation model hurts on the stochastic reference | **supported** |
| H3 planning improves the simulator policy (E2) | inconclusive at every n |
| H4 Dyna-Q beats Q-Learning fairly (budget selected on seeds 1–5, confirmed on 6–10) | inconclusive (completion +0.078 [+0.016, +0.148], appropriate −0.056 [−0.176, +0.066]) |
| H5 the empirical model improves on last-observation | inconclusive everywhere |
| H6 online planning erodes the prior | **confirmed** (small over all 180 states; on visited states 0.864 vs 0.979 at session 1) |
| H7 larger n adapts faster after a change | inconclusive |
| H8 larger n is more outlier-sensitive | **supported** |
| **H0 "n = 100 is justified"** | **REJECTED**, by condition (c): H6 confirmed, and online last n100 improves on the prior in neither primary metric. Conditions (a) and (b) do not hold |

**Analysis bug found in review.** Cycle 1 compared verdict labels that did not match, so branches (a) and (b) of the
rule could never fire. This was fixed with a regression test. Re-analysing the same raw data (`--reanalyse`, no
retraining) left every verdict identical.

All comparisons are descriptive. No correction for multiple comparisons was applied.

**Best budget.** No single budget wins across conditions, and **n = 100 is the single best in none**:

| Condition | Best |
|---|---|
| ENV-D | n ≥ 50 |
| ENV-C adaptation (last) | n = 50 |
| E2 completion | n = 5–10 |
| E2 appropriate | n = 20–100, point best 50 |
| E4 online, appropriate and prior retention | **n = 0 only** |
| E4 online completion | n ≤ 10 |

### 3A.5 Persistence and isolation

The Firebase Emulator is not installed, so there was no firebase CLI or `firebase.json`, and installing it would need
approval. The real `docs/js/data.js` was therefore run against an in-memory fake that maps only the three pinned
Firebase URLs. **Live Firebase data was not touched.**

| Property | Result |
|---|---|
| Patients are isolated, and the two arms are isolated (P-3, P-4) | pass |
| The cached prior is never modified (P-5) | pass |
| The model persists across sessions (P-6) | pass |
| Round trip and continuation within 10⁻⁶ (P-1, P-2) | pass |
| A read failure learns from the prior without overwriting the document (P-7) | pass |
| A full model is 36,967 bytes, below the 1 MiB limit (P-10) | pass |
| The rules restrict agent writes to the owner (P-13) | pass, as a check of the rules text only |
| A corrupt stored agent (P-8) | fixed (C-9) |
| A stored Q of the wrong length (C-10) | open |
| Uid captured at save time (C-12) | open |

The fake does not reproduce security rules, latency, offline caching or quotas.

### 3A.6 Answers to the Phase 3 questions

1. **Is the Dyna-Q implementation correct?** **Yes, within the tested properties.**
   - The order of the three stages, the TD target, the masks, the terminal/truncated handling and the planning
     population are correct.
   - n = 0 equals Q-Learning bit for bit.
   - Python and JS agree.
   - One persistence bug was fixed (C-9) and one reported (C-10).
   - The overwrite of the prior is a modelling limitation of an empty model with n = 100, not a coding error.
2. **Does planning improve learning?**
   - On a deterministic MDP, strongly.
   - On a stochastic MDP the last-observation model makes it worse.
   - In simulated pre-training: not shown.
   - **In online learning from the prior, as in the app, planning makes it worse.**
3. **Best budget:** none overall (table above). n = 100 is not justified by this evidence.
4. **Does model bias harm the policy?**
   - Yes for the last-observation model in stochastic settings (H2, E6, E5).
   - The empirical model removes the one-step bias, but on the simulator it is not better (H5). It cannot adapt to
     change, because it never forgets.
   - Model bias does not by itself explain the online loss: emp n100 loses about as much as last n100.
5. **Does Dyna-Q beat Q-Learning under fair conditions?**
   - **No evidence that it does on the simulator.** H4 is inconclusive, and the online E4 results favour Q-Learning on
     every primary metric.
   - It does beat Q-Learning on the deterministic reference.

**Nothing deployed was changed:** n, the model type and the prior (SHA-256 `521d8da0…8518`) are all as before. Changing
any of them is a separate default-change decision for the owner (D-086). The only production change is the C-9
validation fix in `docs/js/learner.js`, together with the service-worker cache bump (v3 → v4).

### 3A.7 Disclosure and reproduction

**Run history:**
- **Run 1 (2026-12-23):** crashed in E5 on the empirical key collision N-1. It was fixed with a regression test, then
  rerun from scratch with the pre-registration unchanged; `config.json` differs only in its timestamp.
- **Run 2 (2026-12-24 12:43–13:26):** 2538 s against a 35-minute hard stop, with about 447 s of Windows standby while on
  battery.
  - The Orchestrator **waived** the overrun, because the results are deterministic and reproduced from `raw.pkl`.
  - The watchdog flagged 0 jobs.

**Other deviations:**
- The pilot's reductions were applied: the optional E2 long cell was dropped, and E1 used 5 seeds instead of 10.
- E6 uses a 4000-session Monte Carlo instead of 10⁵ draws.
- The developer used `sed -i` twice. This was disclosed and is harmless.

**Decisions:** D-082..D-087 are recorded as Proposed:
- D-082: the protocol;
- D-083: the empirical model;
- D-084: the online-overwrite options;
- D-085: the Firebase fake;
- D-086: the H0 verdict and best-budget table;
- D-087: the C-9 fix.

```powershell
.venv\Scripts\python.exe -m experiments.dyna_validation --pilot --seed 2026 --out-dir results\alg003 --workers 2
.venv\Scripts\python.exe -m experiments.dyna_validation --seed 2026 --out-dir results\alg003 --workers 2   # about 35-45 min
.venv\Scripts\python.exe -m experiments.dyna_validation --reanalyse --out-dir results\alg003              # rebuilds outputs from raw.pkl
node docs\tests\persistence.test.mjs ; node docs\tests\dyna_validation.test.mjs
```

## 3B. Why the evaluation reports 68 % / ~1 % / 86 % (task ALG-003E)

FINAL PROJECT §4.9 IV sets a target: in at least 90 % of the cases where performance indicates that a
change is needed, the system selects an appropriate difficulty change. `docs/WEB_AGENT_EVALUATION.md`
reports three figures for the deployed agent: about 68 % overall, about 1 % for advanced patients and
about 100 % completion. The rule baseline scores 86 % on the same metric.

ALG-003E was pre-registered and its reproduction gate passed:
- all 84 published cells reproduce to 2 decimals;
- the five retrained ensemble members average to the committed prior within 5·10⁻⁷;
- the prior's SHA-256 is unchanged.

**No implementation bug was found.** The independent review approved it in Cycle 2.

Full report: `docs/EVALUATION_ROOT_CAUSES.md`. Profile audit: `docs/PROFILE_AUDIT.md`.

### 3B.1 The metric as implemented

At every logged decision, with A = accuracy of the set just played (`scripts/evaluate_web_agent.py`):
- *needed easier* if A < 0.6;
- *needed harder* if A ≥ 0.9;
- *appropriate* if the executed action moves in the needed direction;
- *wrong* if it moves the opposite way.

The same thresholds and comparison operators define three other things:
- the rule baseline (D-041);
- both safety guards (D-048, D-055);
- the Model B performance level.

### 3B.2 Propositions, each proved and checked against the data

The proofs are in the report. The reviewer re-checked each one independently.
- **M1 (rule identity).** For the rule baseline, appropriate = 1 − infeasible/needed, and wrong = 0.
  A needed decision is *infeasible* only at the two grid corners: the hardest (150°, ±5°, 10 reps) and
  the easiest. The identity holds in 60 of 60 cells and in 450 of 450 courses (reviewer). The rule
  therefore scores 1.00 on every profile that never reaches a corner. Its 86 % is (5 × 1.00 + 0.14)/6:
  for advanced patients, 87 % of the needed decisions sit at the hardest corner, where no harder move
  exists.
- **M2.** Under the guards, *every* policy has wrong = 0 by construction. The published 0 % is not learned.
- **M3.** A fixed level always scores 0.
- **M5 (room bound).** A course's appropriate share is bounded by how far the start level is from the
  hardest corner (5 moves), plus the policy's own easier moves. For the **five evaluated policies**, this
  bound stays below 0.9 in every advanced course. The bound does **not** cap a policy that regains room
  through easier moves at MEDIUM sets: the reviewer's approximation finds a guarded policy near 0.904. The
  ≈ 1 % is therefore *not* explained by a metric ceiling.

### 3B.3 Main results

Original metric; 5 evaluation seeds; cluster-bootstrap 95 % CI.

| Policy | Appropriate, all | Appropriate, advanced | Wrong | Completion | Mean difficulty |
|---|---|---|---|---|---|
| Deployed prior, guarded | 0.688 [0.679, 0.696] | 0.018 [0.011, 0.025] | 0 | 0.997 | 0.438 |
| Deployed prior, unguarded | 0.738 | 0.148 | 0.108 | 0.999 | 0.485 |
| Rule baseline | 0.855 | 0.128 | 0 | 0.910 | 0.369 |
| Fixed start level | 0 | 0 | 0 | 0.780 | 0.444 |
| R* (constructed reference policy, **not deployable**) | 0.906 | 0.440 | 0 | 0.921 | 0.336 |

### 3B.4 Contribution of each candidate cause

| Cause | Evidence | Effect | Label |
|---|---|---|---|
| **Metric definition** | M1, M2, M5 | The metric measures agreement with the 0.6/0.9 threshold rule, so on five profiles the rule hits 1.00 by construction. Wrong = 0 is structural. It is not a measure of adaptation quality | MODELLING LIMITATION; the operational definition is an advisor question |
| **Simulator assumptions** | counterfactual: advanced with σ = 5 instead of 3 | advanced appropriate +0.774 [0.750, 0.798]: the decisive simulator value | RESEARCH ASSUMPTION |
| **Safety constraints** | guards off minus on, at evaluation | all +0.050, advanced +0.130. D-055 alone produces the whole advanced drop: the unguarded greedy action is "easier" in 88.5 % of advanced decisions | RESEARCH ASSUMPTION |
| **Reward design** | one-step gains at (2,1,1) HIGH for advanced | harder angle −0.253, more repetitions −0.252 (the change cost); only a tighter zone gains (+0.154). No ablation (Phase 4) | MODELLING LIMITATION |
| **State representation** (aliasing across profiles) | update shares | other profiles provide 66 % of the zone-move updates at (2,1,1) and 64–75 % over advanced states; the mixture's one-step zone gain is negative. A plausible contributor, not a demonstrated cause | MODELLING LIMITATION |
| **Ensemble averaging** | the deployed ensemble vs the mean of its members | advanced 0.011 vs 0.105. Descriptive only: one ensemble, members 0.000–0.381, with the mean driven by one seed | MODELLING LIMITATION |
| **Pre-training vs run time** (guards during training) | guarded training minus default | advanced +0.123 from **3 seeds** (the interval is the range of three differences, not a CI). All profiles −0.138 (inconclusive), completion −0.045 | candidate only, not recommended on this evidence |
| **Dyna-Q planning** (n = 0 vs 100) | training arm | appropriate −0.305 [−0.634, 0.023] (no measurable contribution); completion +0.050 [0.019, 0.083] | — |
| **Training budget** | 30,000 vs 15,000 sessions (substitute; the registered contrast was not testable after the stop rule) | +0.051 [−0.079, 0.223], inconclusive | — |
| **Q-Learning updates** | Part 2 | correct; no defect | — |

### 3B.5 Answers

**Does the metric unfairly favour the rule baseline?** **Structurally, yes.**
- On five of the six profiles the rule reaches the metric's maximum by construction (M1), because the
  metric checks agreement with that rule's own thresholds.
- On advanced patients the same metric penalises the rule, through the grid corner.
- The non-deployable reference policy R* (0.906) shows the rule is not an upper bound.
- Across Parts 1–2, the policies with the most time in the challenge band score low on this metric, and
  vice versa.

The project should **not** change the metric to reach 90 %. Its operational definition is an advisor
question (DR-1). Sensitivity variants are reported only next to the original.

**Why do advanced patients score about 1 %?** Several mechanisms compound:
1. Advanced patients are HIGH from the first set (P = 0.995), so almost every decision "needs harder".
2. The reward gives no one-step gain for a harder angle or more repetitions; the change cost makes them
   slightly negative.
3. The state is shared with five other profiles, which supply most of the updates and do not benefit.
4. The D-055 guard removes the "easier" moves the unguarded prior would otherwise make.
5. Averaging five agents dilutes the one member that progressed. This is descriptive only.

Mechanisms 3 and 5 are plausible contributors, not demonstrated causes. The decisive simulator assumption
is the advanced profile's low movement noise, σ = 3.

**Why is completion about 100 %?** The prior stays near the starting level (mean difficulty 0.438), moves
limited and fatigue-sensitive patients easier, and the quit penalty dominates the reward. Completion is
bought at the cost of challenge. Even a fixed level completes 78 %.

### 3B.6 Profile audit

`docs/PROFILE_AUDIT.md` covers 13 parameters × 6 profiles, giving each parameter's role in `patient.py`.
Results of the 15 claim checks:
- **All 78 values are "assumption, no source".** The only quoted sources are design notes, not evidence.
- **fatigue_sensitive** fails its claim "degrades over long sets" at 3 of 60 difficulties (57 of 60 pass;
  the rule required all 60).
- **gradually_improving** reaches 165° by session 19, beyond the "about 8 sessions to intermediate" it was
  designed for.
- **ν and λ** are identical in every profile, so the profile set never tests them.

These are Phase 5 inputs. No value was changed.

### 3B.7 Disclosure and reproduction

- **Stop rule.** The full design projected 2,682.7 s. The pre-registered stop rule was applied in order
  (2,012.6 → 1,948.2 → 1,906.2 → 1,646.7 s), which reduced several contrasts:
  - one ensemble instead of several;
  - single-parameter swaps only;
  - 3 seeds for guarded training;
  - a substitute budget contrast.
- **Wall time.** The run's wall time was 75,735 s because the laptop was suspended for about 20.5 h. The
  per-run watchdog flagged it; the suspension is inferred, not logged. Compute time was about
  1,750–2,000 s, possibly over the 1,800 s cap.
- **Hypotheses.** HR-b, HS-2 and HG-1 failed as pre-registered; HG-2, HQ-1 and HB-1 are inconclusive. All
  are reported unchanged.

```powershell
.venv\Scripts\python.exe -m experiments.root_causes --workers 2   # about 30 min of compute; writes results\alg003e\root_causes\
.venv\Scripts\python.exe -m experiments.profile_audit                 # writes results\alg003e\profiles\
.venv\Scripts\python.exe -m pytest -q tests\test_alg003e_root_causes.py tests\test_alg003e_profile_audit.py
```

Decisions D-090 to D-092 are recorded as Proposed:
- D-090: the design;
- D-091: the metric reporting rule;
- D-092: the profile audit.

## 3C. Independent review and final runs (Part 3)

**ALG-003** (`workflow/tasks/ALG-003/REVIEW.md`):
- **Cycle 1 was CHANGES_REQUIRED.** The blocking finding was the label mismatch in the hypothesis-rule code (R-1).
  Other findings covered reporting qualifications for the best-budget table and a warning (R-2, R-3), and text
  corrections (R-4..R-8). The 42.3-minute wall time (R-7) was waived by the Orchestrator.
- **Cycle 2 is APPROVED**, with no new findings. The reviewer independently:
  - replayed recorded runner courses through its own NumPy Dyna-Q for last, all-outcomes and empirical, and
    matched Q to 10⁻¹²;
  - confirmed that n = 0 equals Q-Learning bit for bit and that the (1−α)^(1+K) identity and its closed-form
    mean hold;
  - confirmed that the empirical model is the maximum-likelihood estimate and that JS and Python plan the same
    sequence;
  - reproduced `hypotheses.json` from `raw.pkl`, including the E4 and H0(c) figures, with its own bootstrap;
  - confirmed that `--reanalyse` leaves its inputs unchanged and changes no verdict;
  - checked that the C-9 fix accepts all 480 stored agents from real sessions, and that the new P-8 test fails
    on the pre-fix code.

**ALG-003E:** APPROVED in Cycle 2 (§3B).

Final runs (reviewer, ALG-003 Cycle 2):

| Check | Result |
|---|---|
| `pytest` (full suite) | 2909 passed, 0 failed |
| `node docs\tests\logic.test.mjs` | 76/76 |
| `node docs\tests\persistence.test.mjs` | 14/14 |
| `node docs\tests\dyna_validation.test.mjs` | 7/7 |
| `pyright` | 10 errors, all from before this work, all in `scripts/` |
| Prior `docs/js/model/dyna_q_prior.json` SHA-256 | `521d8da08ac238d9ca040b2051ffe11150427562d0039d3767ab2f3cf31c8518`, unchanged |
