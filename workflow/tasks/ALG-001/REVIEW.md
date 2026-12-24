# ALG-001: Review

Author: Reviewer

## Cycle 1: 2026-12-20

### Scope reviewed
- Records: `TASK.md` (approvals log and its reconciliation row), `PLAN.md` rev 1 (§9, §12 AC-1..AC-17,
  §15), `IMPLEMENTATION.md` Cycle 1 (Part I spec, Part II report), `workflow/tasks/ALG-001A/REVIEW.md`.
- New code and tests, read in full: `experiments/mdp_validation.py`, `tests/test_mdp_model_a.py`,
  `tests/test_mdp_model_b.py`, `tests/test_mdp_reference_kernel.py`, `tests/test_mdp_markov_property.py`,
  `tests/test_mdp_episode_semantics.py`, `tests/test_reference_mdp_learning.py`,
  `tests/test_mdp_python_js_consistency.py`.
- Production diff: `backend/training/model_b_runner.py` (D-071 `_require_accuracy_of_completed_set`,
  l.60-70, called at l.115 and l.137; docstrings F-10/F-21), docstrings in `backend/core/difficulty.py`
  (F-19), `backend/rl/episode.py` (F-20), `backend/training/evaluation.py` (F-18); `docs/js/reward.js`
  (comment only, l.57-62, verified with `git diff HEAD -- docs/js/reward.js`).
- Docs: `docs/MDP_DESIGN.md` §6, §7 (ALG-001 validation note), §12; `docs/DECISIONS.md` (F-24 note,
  D-068..D-074).
- Simulator source for the independent derivation: `backend/simulation/patient.py` l.142-255,
  `backend/simulation/profiles.py`.
- Specification: the brief now names `FINAL PROJECT.docx` (extract `references/extracted/final_project_official.txt`
  §4.4-4.5, equations file). It agrees with what the spec section relies on: state = (target_angle,
  target_zone_size, repetitions_level) (EQ8), one dimension by one level or keep (§4.4.2), T = P(s' | s, a)
  (§4.4.4), alpha = 0.1 (EQ15), gamma = 0.9 (EQ17), epsilon-greedy and planning steps (§4.5).
- Git used read-only. No production file, Developer test, PLAN or IMPLEMENTATION was edited. All mutation
  checks were in memory (see "Mutation checks"). After the review `git diff HEAD --stat -- backend/` shows
  the same 11 files and line counts as before the review (249 insertions, 37 deletions; model_b_runner.py 67),
  i.e. only the pre-existing INT-001 / ALG-001 Developer changes.

### Mathematical verification (independent)

**State and action spaces.** |S_A| = 60, index (a*3 + z)*4 + r (`backend/rl/spaces.py` l.98-104);
|S_B| = 180, index 3*index_A + p (`backend/rl/model_b.py` l.43, JS `docs/js/learner.js` l.40). Closed form of
the valid pairs: sum_s (1 + sum_d [l_d < n_d - 1] + [l_d > 0]) = 60 + 2 * (4*12 + 2*20 + 3*15) = 326; Model B
3 * 326 = 978. Asserted by my enumeration in `test_valid_pair_counts_from_a_closed_form`. Corners (8 states,
4 actions) and interior (6 states, 7 actions) agree with `tests/test_mdp_model_a.py` l.70-87.

**Transition kernel.** I re-derived the set kernel line by line from `patient.py`:
- draw order: u, z_e, z_q, z_t drawn first for each repetition (l.190-191); quit test `u < q_k` BEFORE the
  repetition (l.205-206), so P(perform k | performed 1..k-1) = 1 - q_k; quit and hit draws independent;
- q_k uses F_k before repetition k, A_k = C(1 - kappa F_k), d_k = theta/A_k, s_k = max(0, d_k - 1) + F_k
  (l.193-205);
- hit iff |aim + sd z_e - theta| <= tau with aim = min(theta, A_k), sd = sigma(1 + nu F_k) (l.207-212);
- F_{k+1} = min(1, F_k + phi d_k) only after a performed repetition (l.224-225), with no random term, so the
  fatigue path is deterministic given completion; hits | completion ~ Poisson-binomial(h_1..h_R);
- recovery F <- (1 - rho)F only for set j > 1 (l.178-179); F = 0 and C_n = (A0 + g n) exp(sigma_day delta) at a
  session start (l.146-155); accuracy = hits / performed (l.241), so a completed set has accuracy k/R.
`experiments/mdp_validation.py` l.169-247 implements exactly this. `_interval_probability` (l.112-116) is
Phi(high) - Phi(low) in both branches (checked algebraically). Gauss-Hermite weights are normalised
(l.255-257). My independent kernel (own erf-based Phi, polynomial convolution, exact-rational level rule)
equals the Developer's to < 1e-12 on all 6 profiles x 60 difficulties x F in {0, 0.35, 0.8}, with identical
F_end. Normalisation: 1 - P(completed) + P(completed) * sum(pmf) = 1 by construction (pmf sums to 1 by the DP).

**Hand example.** intermediate, (2,1,1) = 90 deg / 10 deg / 5 reps, C = 110: s_k = F_k <= 0.1 < s* = 0.5, so
P(quit) = 0; h_1 = P(|Z| <= 2) = erf(sqrt 2) = 0.95450; F_2 = 0.02 * 90/110; P(HIGH) = prod h_k = 0.761895,
the value in IMPLEMENTATION §5 (asserted to 1e-14 against my own loop).

**Cross-check with ALG-001A.** With sigma_day switched on (the full `fatigue_sensitive` profile), the
Developer's quadrature kernel gives, for KEEP at (2,1,1): set 2 [Q .0074, L .0256, M .5265, H .4405],
set 5 [.3769, .2488, .3377, .0365], TV 0.5927. ALG-001A measured empirically (20,000 patients) t=1 vs t=4:
TV 0.594 with set-5 [L .248, M .334, H .036, Q .383]. Intermediate: exact 0.0352 vs ALG-001A 0.036. The
exact kernel and the independent Monte Carlo study agree. The Developer's 0.614 is the sigma_day = 0
variant (consistent). I also checked the quadrature against the simulator WITH day-to-day variability
(`variable`, sigma_day = 0.15, 2 sets), which the Developer's tests do not cover: all 8 category
frequencies are within 4 sigma.

**Reward.** Python `reward_for_step` (`backend/reward/set_reward.py` l.405-419): fsum of 7 terms, then
fsum((total, -change)) if a change cost applies; JS `rewardForStep` (`docs/js/reward.js` l.95-109) uses the
same two-stage summation. The F-11 test models this two-stage form correctly
(`tests/test_mdp_python_js_consistency.py` l.119-126). I verified the counterexample by hand:
[1, 2^-53, 2^-106] -> math.fsum 1 + 2^-52 (exact sum lies above the midpoint), Neumaier 1 (compensation
2^-53 + 2^-106 rounds to 2^-53, then 1 + 2^-53 ties to even).

**gamma, initial distribution, episodes, D-052.** gamma = 0.9 and alpha = 0.1 (`q_learning.py` l.136-141;
`model_a.js` l.119-120; spec EQ15/EQ17). Initial state (2,1,1) (`experiments/train_agent.py` l.65;
`pretrain_web_agent.py` course loop l.174-187). Terminal table: `model_b_runner.py` l.152-166 learns a
SESSION_COMPLETED step as truncated with the guarded mask of (d_N, p_N) only when
`continue_across_sessions`; a quit stays terminal with `next_mask=None`; the log keeps the D-023 marking
(l.184-185). JS `learner.js` l.121-124 matches. `td_target` (`q_learning.py` l.306-340): y = r if terminal,
else r + gamma max over the mask.

**Safety masks.** Permitted = Valid ∩ constraints (`gate.py` l.64), KEEP fallback (l.19). D-048 removes
direction > 0 for accuracy < threshold, D-055 removes direction < 0 for accuracy >= threshold, None permits
all (`constraints.py` l.128-130, l.155-157). With thresholds 0.6/0.9 equal to the level thresholds and every
achievable k/R, the mask is a function of (d, p) (developer test plus its negative control; ALG-001A T1).

**Reference MDPs.** My own value iteration of R1 (rebuilt from its comment, not from the code) equals
`R1_Q` to 1e-9; every R1 state has a unique greedy action with gap > 0.2 (no ties). R3 by hand: optimal from
(s=1, t=1) is DOWN, UP, UP = 0.9 + 0.54 + 2.511 = 3.951; best stationary is UP at 1, DOWN at 2 =
0.1 + 0.54 + 2.511 = 3.151; the optimal action at base state 1 is DOWN, KEEP, UP for t = 1, 2, 3 (each
unique). R2 gap 1.26 vs tolerance 1.43: the Q-error tolerance is loose (larger than the gap), but the policy
is asserted separately, so the test is sound as a policy test. R4(b): with LAST_OBSERVATION exact and
positive Q, Q(s, change) <= r0 - c + gamma * 35 < 35 = Q(s, KEEP) at convergence, so "greedy KEEP where
KEEP was observed" is a correct derived property; the 0.5 tolerance on Q(KEEP) was chosen after runs, as
PLAN §8.6 (b) allows.

### Re-runs of the Developer's numbers
`.venv/Scripts/python.exe -m experiments.mdp_validation --seed 2026 --sessions 4000 --bootstrap 1000 --out-dir <scratchpad>`
(5.9 s). Every number of IMPLEMENTATION §5, §11, §12 (prior) and §13 (R4 descriptive) that I compared was
reproduced exactly: exact examples (e.g. fatigue_sensitive set 2 [.006251, .025048, .524846, .443855],
F_start 0, .23887, .426385, .576334, .698444); M-3 variable 0.5577 [0.4683, 0.6503] / 0.3948 / 0.2659;
within-MEDIUM 0.2736 [0.2394, 0.3363]; time-fatigue r 0.0867 .. 0.902; profile kernel TV 0.5176 .. 1.0;
R4 Model B 322 pairs, max error 0.2253; Model A 13 of 22 not KEEP, Q_KEEP [5.779, 9.069]; prior q range
[-5.295, 38.206], 39 differing states (same list), 978 valid pairs, zero-update pairs [27,0], [27,6], [33,4],
[33,6], [63,0], state 27 untrained.

**F-6 / D-071 default outputs.** Reduced pre-training (Model B, `SESSIONS_PER_PROFILE` 40, courses of 20,
planning 10, guard off and on) run twice in one script: with D-071 active and with it replaced by a no-op
(the pre-ALG-001 behaviour). The validation was called 2111 times in each, and the Q-table + update-count
SHA-256 is identical: `86fb3c69fede8729f438bb440f079bb0af51c104bbf845b28d3847fb32c0baa4` for both.
`scripts/export_web_model.py --check`: "up to date"; `git status --porcelain docs/js/model docs/tests/golden`
is empty.

### Mutation checks
Tool: `tests/review/alg001_mutation_harness.py` (in-memory only; re-executes a module's source with one
replacement before pytest imports the tests). Target: the 7 new ALG-001 test files (control run: 102 passed).

| Mutant | Result on the ALG-001 tests |
|---|---|
| `performance_level` `>=` -> `>` at high_from | caught (3 failed) |
| same at medium_from | caught (5 failed) |
| `td_target` ignores `terminal` | caught (7 failed: R1, R3, R4(a)) |
| `td_target` with gamma 0.85 | caught (6 failed) |
| `td_target` with an UNMASKED max | **survived (102 passed)**; caught by the existing suite (`tests/test_q_learning.py::test_masked_max_ignores_forbidden_entries_even_if_larger` and 4 others, `tests/test_dyna_q.py`) -> R-5 |
| D-048 guard `<` -> `<=` | caught (3 failed) |
| D-071 check is a no-op | caught (2 failed, the regression test) |
| a quit bootstraps under D-052 | caught (2 failed) |
| `continue_across_sessions` ignored | caught (7 failed, incl. F-9 and R4(b)) |
| kernel without between-set recovery | caught (2 failed) |
| kernel aim uses 1.02 C | caught (4 failed, Monte Carlo agreement) |
| kernel strain uses 1.1 F | caught (2 failed) |
| simulator without between-set recovery | caught (1 failed, 5-set chain) |

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | 17 sections present; 50+ file:line references checked (e.g. runner.py l.282, model_b_runner.py l.73/l.111/l.152, train_agent.py l.64-65, difficulty.py l.47/l.255, spaces.py l.98, model_b.py l.43, learner.js l.40/l.55/l.121/l.124, patient.py l.146/l.179/l.201/l.210/l.225/l.241, gate.py l.19/l.64/l.71, set_reward.py l.342/l.437, pretrain l.71/l.85/l.94/l.104/l.117/l.167/l.207, model_a.js l.110/l.115/l.119/l.120/l.124, rl.js l.71, dyna_q.py l.48/l.126, runner.py l.55/l.242): all match the working tree |
| AC-2 | PASS (with R-2, R-3) | IMPLEMENTATION §11 table; classification per model and context |
| AC-3 | PASS | 326/978, BFS + unreachable set, rational boundaries, granularity, mask property + negative control, F-6; mutants caught |
| AC-4 | PASS | kernel equal to my independent derivation (< 1e-12); normalisation; 5 single-set cases + 5-set chain, 4 sigma + chi-square; chi-square helper checked against table values |
| AC-5 | PASS | exact TVs reproduced by my kernel (0.614, 0.44, 0.91, 0.644/0.077); seeded no-None test |
| AC-6 | PASS (with R-1, R-5; deviation 4 documented) | VI equal to mine; R1-R4 tests; Model B without D-052 only descriptive (acknowledged deviation) |
| AC-7 | PASS | every row incl. SAFETY_STOP, first-set quit, last-set quit, N = 2, F-9, F-10; D-052 mutants caught |
| AC-8 | PASS | §12 Python<->JS table; D-072 test; prior analysis reproduced |
| AC-9 | PASS (with R-2) | granularity and mask tests; within-MEDIUM and time-fatigue reproduced |
| AC-10 | PASS | §16: F-1..F-24 all labelled with a status |
| AC-11 | PASS | backend diff: D-071 + docstrings (plus earlier INT-001/QA-002 changes); reward.js comment only; export check up to date; D-071 digest identical (above) |
| AC-12 | PASS (with R-4) | `git diff HEAD --numstat -- docs/DECISIONS.md`: 247 added, 0 deleted; D-068..D-074 all "Status: Proposed"; D-065..D-067 untouched; MDP_DESIGN note and F-17/F-22 fixes present |
| AC-13 | PASS | numbers reproduced with the recorded command and seed |
| AC-14 | PASS | full suite (below); new tests 11.66 s (control run of the harness), budget 30 s; node 76/76 |
| AC-15 | PASS | `experiments/mdp_validation.py` and the tests import numpy, pytest, stdlib and project modules only; requirements/pyproject not in the diff |
| AC-16 | PASS | CURRENT_STATE lists every Developer path (porcelain test fails only on my two new review files); Hebrew journal entry `learning/DEVELOPMENT_JOURNAL.md` l.1168 explains the specification and the Markov verdict |
| AC-17 | PASS (with R-1, R-2, R-6) | §17 answers the four questions with evidence |

Doc fixes: F-17 (`MDP_DESIGN.md` l.426-428 now mentions `last_target_accuracy`), F-18 (`evaluation.py`
l.250-255), F-19 (`difficulty.py` l.13-17), F-20 (`episode.py` l.22-26), F-21 (`model_b_runner.py` docstring:
"AND an accuracy that is not None"), F-22 / R-10 (`MDP_DESIGN.md` l.168-174 and l.214-217), F-24
(`DECISIONS.md` l.978-983, no status change): all present and correct. F-9 (implementation bug relative to
the D-052 premise, deferred as D-073 Proposed, characterisation test correct: course/position arithmetic,
new patient id, initial state; monkeypatches are restored by the fixture), F-10 (refuted as a bug; the
tokenize scan has positive and negative controls), F-11 (confirmed, comment-only fix): classifications
agree with the evidence and with the Orchestrator gate.

### Four Phase 1 answers
Supported by the evidence and honest about limitations: they separate internal consistency (tested) from the
Markov property with respect to the simulator (exact TVs), say that whether the learned policy is
appropriate for patients is not answered, and keep "unit tests are not evidence of learning". They agree
with ALG-001A (no implementation bug; POMDP, time-dependent, non-stationary; D-052 boundary aliasing). Two
statements claim more than the evidence (R-1, R-6) and one generalises a single-difficulty measurement
(R-2); corrections below.

### Independent tests
| Test (`tests/review/test_alg001_independent.py`) | Purpose | Result |
|------|---------|--------|
| `test_thresholds_are_the_rationals_used_here` | ties the [SIM] thresholds to 3/5 and 9/10 | pass |
| `test_developer_kernel_equals_the_independent_kernel_everywhere` [6 profiles] | independent kernel vs Developer, 60 difficulties x 3 fatigues | pass (6) |
| `test_hand_derived_example_intermediate_keep_at_the_start` | hand derivation, IMPLEMENTATION §5 number | pass |
| `test_reported_markov_violation_sizes_from_the_independent_kernel` | §11 exact TVs from my kernel | pass |
| `test_capacity_quadrature_agrees_with_the_simulator_with_day_to_day_variability` | quadrature vs simulator at sigma_day = 0.15 (gap in the Developer tests) | pass |
| `test_valid_pair_counts_from_a_closed_form` | 326 / 978 by formula | pass |
| `test_r1_optimum_is_unique_and_equals_the_developer_value_iteration` | independent VI, no ties | pass |
| `test_r3_numbers_by_hand` | 3.951, 3.151, time-dependent optimal action | pass |
| `test_d071_raises_before_the_agent_learns_from_the_bad_set` | D-071 fires before the bad sample reaches the agent (real_steps = 1) | pass |

My tests also catch the kernel, level and D-071 mutants (kernel_aim_shift 7 failed, kernel_strain_scale 6,
kernel_no_recovery 1, level_strict 6, d071_noop 1).

Pyright fix in ALG-001A reviewer files (reviewer-owned): `tests/review/alg001a_transition_checks.py`
`ScriptedPatient.perform_set` returned an untyped `SimpleNamespace`; it now returns a frozen dataclass
`ScriptedSet(observation: SetObservation)` and the class is annotated (`fractions: Sequence[float]`,
`quit_at: Optional[int]`, `settings: ExerciseSettings`). Behaviour unchanged: `test_alg001a_independent.py`
10 passed; `alg001a_transition_checks.py` T5 still reports actions equal and max |Q_py - Q_js| = 0.00e+00 in
all 6 scenarios. No suppression comment added.

### Test run
- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` (with my two new files present):
  ```
  FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
  AssertionError: ['tests/review/alg001_mutation_harness.py', 'tests/review/test_alg001_independent.py']
  1 failed, 2538 passed in 128.88s (0:02:08)
  ```
  The only failure is the porcelain test naming my two new review files; `learning/CURRENT_STATE.md`
  must list them (Orchestrator). Before my files were added: `2525 passed in 57.41s` (matches the Developer).
- `node docs/tests/logic.test.mjs`: `All 76 tests passed`.
- `.venv/Scripts/python.exe -m pyright`: before my fix `14 errors`; after it `10 errors, 0 warnings, 0 informations`,
  all in `scripts/` (check_low_accuracy_guard.py 1, evaluate_web_agent.py 2, experiment_challenge_weight.py 6,
  export_web_model.py 1), pre-existing; 0 in tests/review and 0 in ALG-001 files.

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `tests/test_reference_mdp_learning.py` l.306-323; IMPLEMENTATION §13 and §17 Q3 | `test_r3_q_learning_on_the_aliased_state_ends_with_a_suboptimal_policy` is a tautology: `learned <= best_stationary` holds for ANY stationary policy (best_stationary is the max over all of them) and the second clause is the same inequality rearranged. It cannot fail for any learner, so "Q-Learning on the aliased state is suboptimal (seeds 1-3)" is evidenced only by the enumeration test (i), not by learning. | open |
| R-2 | minor | IMPLEMENTATION §11 row "Session capacity C_n" and §16 F-3 | "small for intermediate (0.021..0.064)" generalises from the single max-entropy difficulty (2,0,0) and mixes the within-MEDIUM value (0.0214, at (2,0,1)) with M-3 values (0.047-0.064). ALG-001A measured for intermediate at (3,2,3): previous-level TV 0.227-0.327 and C_n TV up to 0.474 (all p 0.0033). Also, the plug-in TV is biased upward, so TVs around 0.05 with bootstrap CIs above 0 are not evidence of an effect. | open |
| R-3 | minor | IMPLEMENTATION §11 row "D-052 boundary", §16 F-7; `docs/MDP_DESIGN.md` §7 note | The hypothesis text ("the bootstrap state is not the next session's first state") is ALG-001A's quantity (p_N vs p_1', TV 0.605 / 0.068). The exact 0.644 / 0.077 measures something else: the next set at the carried fatigue (1 - rho)F_end vs a fresh set at F = 0, sigma_day = 0 (correctly described in the test docstring, `test_mdp_markov_property.py` l.110-112). Both show the aliasing; the text should say which is which. | open |
| R-4 | minor | `docs/DECISIONS.md` l.1037 (D-072), l.1025 (D-071) | The Orchestrator requires D-068..D-074 without approval words. D-072 says "The Orchestrator's Phase 1 gate approved the test-only form"; D-071 "Phase 1 gate allowed the change". The status itself is Proposed everywhere. | open |
| R-5 | minor (test strength, no correction required) | `tests/test_reference_mdp_learning.py` R1-R4 | An unmasked-max `td_target` survives all 102 ALG-001 tests, because forbidden entries are never above the permitted maximum (Q0 = 0 with positive Q*, or Q0 = -7.5). The property is covered by the existing suite (5 failures in `test_q_learning.py` / `test_dyna_q.py`), so AC-6 holds suite-wide. Optional: an R1 variant with Q0 above Q* would make the reference MDP discriminate it. | open (optional) |
| R-6 | minor | `docs/DECISIONS.md` D-068 "Decision (proposal)"; `docs/MDP_DESIGN.md` §7 classification bullet; IMPLEMENTATION §17 | "tabular Q-Learning and Dyna-Q learn a fixed point that depends on the visitation" is stated as fact. Convergence on aliased states is expected only for a fixed behaviour policy; with epsilon-greedy changing the behaviour (and online Dyna-Q) neither convergence nor a fixed point was shown in Phase 1 (R3/R4 do not test it). | open |
| R-7 | info | IMPLEMENTATION Part I | The primary specification is now `FINAL PROJECT.docx` (`references/extracted/final_project_official.txt`). The content used by the spec section agrees (EQ8 state, §4.4.2 actions, §4.4.4 T, EQ15/EQ17 alpha/gamma), but section references written against the old spec (e.g. "spec §3.4.4" in PLAN, "§3.8 II") should be re-pointed when the Orchestrator writes `ALGORITHM_AUDIT.md`. | open (Orchestrator) |
| R-8 | info (process) | reviewer | I once used `sed -i` (Bash) to fix two anchor strings in my own new file `tests/review/alg001_mutation_harness.py`, against the "no Bash writes" rule; all other edits used Write/Edit. Disclosed for the record. | n/a |

No implementation bug was found beyond the Developer's F-6 (fixed) and F-9 (deferred). No contradiction with
ALG-001A on the classification or on any measured number; the exact kernel reproduces ALG-001A's empirical
set-index TV (0.5927 vs 0.594) once sigma_day is included.

### Verdict
`CHANGES_REQUIRED`

All 17 acceptance criteria pass on substance, the mathematics checks out independently, and no production
behaviour changed. The required corrections are wording and evidence-strength fixes (R-1..R-4, R-6) in files
that feed `ALGORITHM_AUDIT.md` and the project defence; they need no new measurements.

### Correction instructions for the Developer
1. **R-1** `tests/test_reference_mdp_learning.py` l.306-323 and IMPLEMENTATION §13/§17: either (a) replace the
   tautological assertion by a learner-specific one (for example: run the augmented and the aliased agents on
   the same seeded episodes and assert that the augmented greedy value equals V*(1, 1) = 3.951 while the
   aliased greedy policy's exact value is < V*(1, 1) - 0.5, AND that the aliased greedy policy is not the
   augmented optimal policy at some t), or (b) keep the test but rename/re-document it as a corollary of (i)
   and change the IMPLEMENTATION wording to "a stationary policy is strictly suboptimal (enumeration)". Do
   not weaken test (i). Expected: no statement claims that learning was shown suboptimal unless a test can fail.
2. **R-2** IMPLEMENTATION §11 (C_n row) and §16 F-3: state the difficulty of each number (variable at (3,2,0),
   intermediate and fatigue_sensitive at (2,0,0), within-MEDIUM at (3,2,1)/(2,0,1)); remove "0.021" from the
   M-3 range or label it as the within-MEDIUM measurement; add ALG-001A's intermediate values at (3,2,3)
   (previous level 0.227-0.327, C_n up to 0.474) and conclude "small at the max-entropy difficulty, large near
   capacity"; add one sentence that small TVs (about 0.05) are within the upward bias of the plug-in estimator.
3. **R-3** IMPLEMENTATION §11 (D-052 row), §16 F-7, and the `docs/MDP_DESIGN.md` §7 note: describe the exact
   quantity (next set at carried fatigue vs a fresh session's first set, sigma_day = 0) and cite ALG-001A's
   p_N vs p_1' measurement (0.605 fatigue_sensitive, 0.068-0.110 others) as the direct test of the bootstrap
   state.
4. **R-4** `docs/DECISIONS.md` D-071 and D-072: rephrase without approval words, e.g. "Status: Proposed.
   Phase 1 handling recorded in TASK.md approvals log: implemented as a test-only check; a runtime assertion
   remains a proposal." Keep the status Proposed; append-only edits within the ALG-001 entries.
5. **R-6** `docs/DECISIONS.md` D-068, `docs/MDP_DESIGN.md` §7 classification bullet and IMPLEMENTATION §17:
   replace "learn a fixed point that depends on the visitation" by a hedged statement, e.g. "on aliased
   states, tabular TD learning can at best reach a fixed point that depends on the visitation distribution
   (for a fixed behaviour policy); convergence under changing epsilon-greedy behaviour was not studied in
   Phase 1 (Phase 2)".
6. Optional (R-5): add an R1 variant with an initial Q above Q* so the reference MDP discriminates a masked
   from an unmasked max.
7. After the edits, rerun the full suite, node and pyright, and report the counts in IMPLEMENTATION Cycle 2.

### New reviewer files (for `learning/CURRENT_STATE.md`, porcelain test)
- `tests/review/test_alg001_independent.py` (14 tests)
- `tests/review/alg001_mutation_harness.py` (tool, not collected by pytest)
- `workflow/tasks/ALG-001/REVIEW.md` (inside the already listed untracked `workflow/tasks/ALG-001/`)
- Modified (already listed): `tests/review/alg001a_transition_checks.py` (typing fix)

---

## Cycle 2: 2026-12-21 (final verification)

### Scope reviewed
- `IMPLEMENTATION.md` Cycle 2 (l.475-836), `PLAN.md` Revision 2 (R2.3-R2.13, AC-R2-1..AC-R2-16).
- Corrections: `tests/test_reference_mdp_learning.py` (new R3 paired test l.332-361, R1 optimistic-Q0 test
  l.147-160), `docs/DECISIONS.md` (ALG-001 intro, D-068, D-071, D-072, D-075), `docs/MDP_DESIGN.md` §7 note
  (l.225-245), Part I rows of IMPLEMENTATION (l.187, l.190, l.255, l.293, l.297, l.326).
- Experiment: `experiments/state_representation.py` (encoders l.177-300, `run_episode_encoded` l.369-481,
  `train_arm` l.506-558, metrics l.599-675, `compare`/`decide`/`hypothesis_rows` l.880-975, budget rule
  l.979-1004), `tests/test_state_representation.py`, and the recorded outputs in
  `results/alg001/state_representation/` (`config.json`, `timing.csv`, `runs.csv`, `differences.csv`,
  `hypotheses.csv`, SVGs, `summary.md`). The full 19-minute run was not repeated.
- Git read-only. No production, Developer-test, PLAN or IMPLEMENTATION file edited. Mutations in memory only.
  `git diff HEAD --stat -- backend/` is unchanged since Cycle 1 (11 files, 249 insertions, 37 deletions).
  The modified `docs/js` files are the same set as before ALG-001 (`decisions.js`, `export.js`, `main.js`,
  `progress.js`, `reward.js`; `session.js` untracked); `docs/js/model` and `docs/tests/golden` are clean and
  `scripts/export_web_model.py --check` reports "up to date".

### Earlier findings
| ID | Status now | Evidence |
|----|-----------|----------|
| R-1 | resolved | New test `test_r3_same_episodes_augmented_learner_reaches_v_star_aliased_learner_cannot` (seeds 1-3). In-memory mutations of the test (module source re-executed with one change), result for seeds 1/2/3: control pass/pass/pass; augmented learner loses t -> FAIL/FAIL/FAIL; aliased learner given t -> FAIL/FAIL/FAIL; 30 instead of 3000 episodes -> FAIL/pass/FAIL. So clauses (a) and (b)/(c) depend on what was learned and can fail. Wording "strictly suboptimal (enumeration)" in Part I l.255 |
| R-2 | resolved | Part I l.187 and F-3 l.293 give the difficulty of every number, label the within-MEDIUM value, cite ALG-001A (3,2,3) and the plug-in bias |
| R-3 | resolved | Part I l.190, F-7 l.297, `MDP_DESIGN.md` l.231-238 separate the carried-vs-fresh exact TV from ALG-001A's p_N vs p_1' test |
| R-4 | resolved | D-071 l.1026 and D-072 l.1039 read "Phase 1 handling recorded in the TASK.md approvals log"; no approval wording in D-068..D-075 (grep for approv/allowed/accepted after l.985 finds only the generic intro sentence "Status changes belong to the Orchestrator after human approval" and "needs clinical approval"/"needs Orchestrator approval" as requirements) |
| R-5 | resolved | `test_r1_optimistic_initial_q_needs_the_masked_max`; the unmasked-max mutant (`alg001_mutation_harness.py td_unmasked_max`) now fails it, also `td_ignores_terminal` and `td_wrong_discount` |
| R-6 | resolved | D-068 l.1001-1004, `MDP_DESIGN.md` l.240-243, Part I l.326: hedged (fixed behaviour policy only; convergence not studied) |
| R-7 | resolved | Cycle 2 uses `final_project_official.txt` §4.x numbering (IMPLEMENTATION l.479-482) |
| R-8 | n/a | reviewer process note |

### DECISIONS.md (process breach: Developer's Bash-script edit)
`git diff HEAD --numstat -- docs/DECISIONS.md`: **268 added, 0 deleted**; `git diff HEAD` contains no removed
line. So against HEAD the file is additions-only; the Bash-script rewordings touched only ALG-001's own,
uncommitted entries. Statuses: D-068, D-070, D-071, D-072, D-073, D-074, D-075 **Proposed**; D-069
**Superseded (Orchestrator, 2026-12-20)** with the pointer to D-075 (as PLAN R2.10 asks). D-065..D-067 are
untouched. The breach is disclosed in IMPLEMENTATION Cycle 2, deviation 1; I found no unintended change.

### State-representation experiment

**Equivalence gate (B0).** `tests/test_state_representation.py::test_equivalence_gate_with_the_production_model_b_runner`
(6 profiles x {D-052, terminal}; logs, levels, Q, counts, epsilon, Dyna-Q model and generator states) and
`test_equivalence_gate_train_arm_b0_equals_the_pretraining_agent` pass. Mutation of the mirrored runner
(in memory): D-052 bootstrap disabled -> caught; reward scaled by 1.0000001 in `learn` -> caught (bitwise
check is effective). Metric mutants: M3 counting "not opposite" as correct -> caught; band lower bound
`<` instead of `<=` -> caught.

**Pre-registration and budget.** `config.json` mtime 21:14:12.497 (after `calibration.csv` 21:14:06, pilot
6.28 s); every training/evaluation output is from 21:33:00-21:33:02; `timing.csv` logs "config.json written"
at 21:14:12 before "training and evaluation". Recomputed projection from the recorded pilot inputs (BO's
slower 0.0020077 s/session used for all arms, conservative): B = 26,400 -> 1071.9 s <= 1080 s; B = 27,600 ->
1114.1 s > 1080 s. So B_max = 26,400 is exactly the pre-registered rule; checkpoints 6,600/13,200/26,400.
5 replicates (8 "if the projection allows" was read as "only if the cap 30,000 is reached with 8"; recorded
before running). Actual 1136.5 s exceeded the projection by 64.6 s; disclosed, rule not changed afterwards
(AC-R2-10 "about 20 min" met).

**Metrics vs `scripts/evaluate_web_agent.py`.** M3(i)/M2: same needed rule (accuracy None or < 0.6 -> easier;
>= 0.9 -> harder), same accuracy (set t before decision t), same direction test
(`state_representation.py` l.599-605, l.634-642 vs `evaluate_web_agent.py` l.123-133). M5 = mean
`difficulty_index(step.next_state)` as there. M1 completion as `_completed`. M4 per R2.6 (sets 2..N incl. a
quit set, None outside). Evaluation patients `default_rng([eval_seed, profile, course])` are identical across
arms (paired). Every per-profile ratio in `runs.csv` equals its stored counts (1380 rows, 0 mismatches for
M1, M2, M3(i), M3(ii), M4, M5); the "all" rows are the mean over profiles as R2.6 defines.

**Oracle label.** `arm_label("BO")` = "BO (oracle: not deployable, upper bound)" in `config.json`, every CSV,
`summary.md` and all 9 SVGs (grep finds "oracle" in each); `test_oracle_needs_the_profile_and_is_labelled_not_deployable`;
`profile_index` is passed only for BO (`train_arm` l.546) and non-oracle encoders ignore it (test l.181).

**Hypothesis verdicts recomputed from `runs.csv`** (B_max, without guards; my own bootstrap, seed 123,
10,000 resamples): HR-1 mean -0.040666, CI [-0.209, 0.109] (CSV -0.040667 [-0.207, 0.102]) -> inconclusive;
HR-3 +0.069033 [-0.104, 0.342] -> inconclusive (guard-rail negative, but the rule makes that matter only if the
primary is supported); HR-4 +0.129408 [0.047, 0.191] -> supported (guard-rails: ΔM1 positive, ΔM2
inconclusive); HR-4 secondary +0.333194 [0.182, 0.474]; HR-6 -0.10651 [-0.166, -0.050] with the guard-rail
ΔM1 -0.066778 [-0.131, -0.007] -> trade-off. HR-5: consistent for M5 (width 0.2559 < 0.2734), inconclusive for
M1 (width 0.0907 >= 0.0093). HR-7 from the notes: Bt -0.2100 -> -0.0407 and BF -0.0307 -> +0.0167 supported;
BH 0.2745 -> 0.0690 and BO 0.1460 -> 0.1294 not supported; coverage grows in all four. `decide()` and the
guard-rail test (`m1.ci_high < 0 or m2.ci_low > 0`) implement R2.8 as written. Every arm, both gates, all
three budgets, all six profiles and all 9 hypothesis rows (including the inconclusive and "not supported"
ones) are reported; no cherry-picking found.

**Bootstrap CIs.** Percentile bootstrap of the mean of 5 paired replicate differences, 10,000 resamples, as
pre-registered (R2.7) and labelled "coarse". The implementation is correct (my independent bootstrap gives
the same intervals to about 0.007). See R-9 for its sensitivity at n = 5.

**Determinism spot check.** `--quick` run twice into the scratchpad: `runs.csv`, `differences.csv`,
`hypotheses.csv`, `summary.csv`, `learning_curves.csv`, `calibration.csv`, `config.json` byte-identical.

**Deviation 3 (boundary convention of Bt/BF/BH).** At the D-052 boundary the bootstrap state keeps the last
set's observation components (p_N, z_N, p_{N-1}) and sets t = 1 (`run_episode_encoded` l.445-446). This is a
hybrid: the observation part follows D-052's "as if continuing", while t follows "next session, decision 1"
(there is no t = 5 code). For BH it gives a state (h = p_{N-1}) that never occurs at a real decision 1
(h = NONE there). The choice is reasonable (D-052 itself is an approximation, and B0 is unaffected),
applied equally across replicates, and disclosed in `config.json` ("boundary_convention"), the module
docstring and IMPLEMENTATION (l.516-520, deviation 3). It is an interpretation caveat for HR-1/HR-3, not an
error (R-10).

### Acceptance criteria (Cycle 2)
| AC | Result | Evidence |
|----|--------|----------|
| AC-R2-1 | PASS | table A; R-1 and R-5 tests fail on broken code (mutations above) |
| AC-R2-2 | PASS | module imports numpy, stdlib, `backend`, `experiments`; nothing in `backend` imports it |
| AC-R2-3 | PASS | equivalence tests pass and catch runner mutants |
| AC-R2-4 | PASS | backend diff unchanged since Cycle 1; export check up to date; model/golden clean |
| AC-R2-5 | PASS | 7 arms as R2.3 (encoders l.196-300 match the index formulas; TRUE_NEXT pending rules tested); oracle labelled everywhere |
| AC-R2-6 | PASS | `config.json` 21:14:12 before training outputs (timestamps above) |
| AC-R2-7 | PASS | equal budget, 3 nested checkpoints, 5 paired replicates, 6 profiles, both gates, both references |
| AC-R2-8 | PASS | metric definitions match; counts in `runs.csv`; hand-log tests |
| AC-R2-9 | PASS (see R-9) | paired percentile bootstrap; `hypotheses.csv` reproduced |
| AC-R2-10 | PASS (disclosed overrun) | 1136.5 s, about 19 min |
| AC-R2-11 | PASS | all R2.9 outputs present under `results/alg001/state_representation/` (git-ignored) |
| AC-R2-12 | PASS | command, seeds, B_max, timings, hypothesis table, curves, coverage, per-profile tables; evidence vs speculation separated |
| AC-R2-13 | PASS | D-075 Proposed, D-076 unused, D-069 annotated; no dependency or clinical threshold |
| AC-R2-14 | PASS | updated four answers (IMPLEMENTATION l.724-754) |
| AC-R2-15 | PASS | full suite, node, pyright below |
| AC-R2-16 | PASS | porcelain test passes; journal / CODE_MAP / CURRENT_STATE updated |

Cycle 1 ACs still hold (no regression; all Cycle 1 tests pass).

### Test run
- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` (run alone, after all checks):
  `2579 passed in 131.36s (0:02:11)`. (A first run in parallel with my mutation scripts had 1 failure,
  `tests/test_cli_console_encoding.py::test_script_help_works_on_a_legacy_code_page_and_writes_nothing[extract_docx_text.py]`,
  because my concurrent processes changed files in the project during its "writes nothing" snapshot; the
  file alone then gave `19 passed`, and the sequential full run above is clean.)
- `node docs/tests/logic.test.mjs`: `All 76 tests passed`.
- `.venv/Scripts/python.exe -m pyright`: `10 errors, 0 warnings, 0 informations` (the same pre-existing errors in `scripts/`).

### Findings (Cycle 2)
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-9 | minor (non-blocking; for the Orchestrator's audit text) | IMPLEMENTATION Cycle 2 interpretation l.690-722; `hypotheses.csv` | With n = 5 the percentile bootstrap under-covers. A Student-t interval (t_{0.975,4} = 2.776) on the same paired differences (computed from `runs.csv`) keeps HR-4 [+0.012, +0.246], HR-4 secondary [+0.103, +0.564], HR-6 primary [-0.201, -0.012], BO ΔM1 [+0.0005, +0.043] and Bt-with-guards ΔM3(i) [+0.030, +0.314] away from 0. It puts 0 inside the HR-6 guard-rail B0-term ΔM1 [-0.167, +0.034] (so HR-6 would read "supported" instead of "trade-off"), inside BH ΔM1 [-0.015, +0.001], and inside the ΔM5 of Bt [-0.142, +0.028], BF [-0.003, +0.098] and BH [-0.001, +0.115]. The verdicts follow the pre-registered rule correctly, but these "CI excludes 0" statements depend on the interval method. | open (note) |
| R-10 | info | `experiments/state_representation.py` l.445-446; deviation 3 | The D-052 bootstrap state of Bt/BF/BH is a hybrid (observation part "as if continuing", t = 1). It is reasonable and disclosed; alternatives were not run, so it is a caveat for HR-1/HR-3. | open (note) |
| R-11 | info (process) | `docs/DECISIONS.md` | The Developer edited DECISIONS.md with a Bash script. The result is additions-only against HEAD, statuses are correct, and the breach is disclosed. | closed |

### Verdict
`APPROVED`

All Cycle 1 findings that needed correction (R-1..R-4, R-6) are resolved, and the optional R-5 is done. Every
AC-R2 criterion passes. The experiment follows its pre-registration: config written first, budget rule applied
as written, metrics as `evaluate_web_agent.py`, oracle labelled, verdicts reproducible from the CSVs, and
every arm and hypothesis reported. R-9 and R-10 do not block. I recommend that `ALGORITHM_AUDIT.md`
(Orchestrator) carry one sentence for R-9: "with 5 replicates several intervals, including the HR-6 guard-rail
and the ΔM5 of Bt, BF and BH, are sensitive to the interval method (a t-interval contains 0); read them as
indicative."

### New reviewer files in Cycle 2
None. (Cycle 1 files remain: `tests/review/test_alg001_independent.py`, `tests/review/alg001_mutation_harness.py`.)
Temporary outputs of the `--quick` determinism check were written only to the session scratchpad, outside the
project.
