# ALG-002: Plan (Algorithmic validation, Phase 2: Q-Learning correctness and validation)

Author: Planner · Revision: 1 · Date: 2026-12-20

Scope reminder (binding, `workflow/tasks/ALG-002/TASK.md`):
- Phase 2 only. Pure tabular Q-Learning, no planning (Dyna-Q comparisons and model questions are Phase 3).
- No change to the production MDP, the reward, the learning defaults (α, γ, ε schedules, Q0, n) or any
  [SIM]/clinical threshold.
- Do not regenerate or overwrite `docs/js/model/dyna_q_prior.json`, `docs/js/model/model_a.js` or
  `docs/tests/golden/*`.
- Experiments are opt-in modules under `experiments/`, writing only to `results/alg002/` (git-ignored by
  `.gitignore` l.66 `results/*`).
- Dependencies: numpy, pytest and the standard library only (node is used only where it is already
  used, with a skip when missing).
- Items that need a human decision are marked **[APPROVAL]**. Proposed decisions start at **D-075**
  (the last entry of `docs/DECISIONS.md` is D-074, l.1055).

Line numbers refer to the working tree as read on 2026-12-20. The Developer re-verifies every reference
before copying it into IMPLEMENTATION.md (AC-1).

Spec citation convention: "Spec §4.x (l.N)" = `references/extracted/final_project_official.txt`
(extraction of `FINAL PROJECT.docx`, the primary source named in TASK.md). Equations EQn =
`references/extracted/final_project_official_equations.txt`. Older ALG-001 documents use the numbering of
`project_specification.txt` (§3.x = official §4.x). I cannot check whether the extraction is up to date
with the .docx (no shell).

---

## 1. Inputs reviewed

| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/ALG-002/TASK.md` | yes | Binding scope, four questions, restrictions |
| `CLAUDE.md` | yes | `AMIT.md`, `AGENTS.md` not re-read (unchanged rules, per ALG-001 plan) |
| `references/extracted/final_project_official.txt` | yes | §4.4 (l.99-141), §4.5 (l.143-156), §4.9 (l.196-202), §4.10 (l.203-225) |
| `references/extracted/final_project_official_equations.txt` | yes | EQ1 (l.5), EQ15 α=0.1 (l.29), EQ17 γ=0.9 (l.35). The plain-text extraction drops the equation values; the equations file holds them |
| `references/extracted/tsiakas_2015.txt` | §6 only | l.337-375: ε0 = 0.9, decreased "by 0.01%" after each successful session, N = 100, 30 000 interactions, γ = 0.9. No α |
| `ALGORITHM_AUDIT.md` | yes | Part 1 (§1.1-§1.9). Contains Orchestrator placeholders `PHASE1_STATUS`, `PHASE1_REVIEW` |
| `workflow/tasks/ALG-001/PLAN.md` | headings + §1-§2 | Structure reused |
| `workflow/tasks/ALG-001/IMPLEMENTATION.md` | headings | Results are summarised in ALGORITHM_AUDIT Part 1 |
| `workflow/tasks/ALG-001A/REVIEW.md` | yes | R-1..R-12, T3 (prior coverage, state 27, ≤ 90°), T5 (Python = JS bit-for-bit) |
| `docs/MDP_DESIGN.md` | §13 | Learning algorithms (l.451-501) |
| `docs/DECISIONS.md` | D-035..D-042, D-052..D-056, D-068..D-074 | Next free ID D-075 |
| `docs/WEB_AGENT_EVALUATION.md` | yes | Metric IV interpreted, 0.68 vs target 0.9; advanced 0.01 appropriate |
| `docs/EXPERIMENTS.md` | §1-§5, §8.2-§8.4, §8.7-§10 | DEV-008: ε ≈ 0.88 after 300 sessions; Q-Learning greedy path = KEEP in 9-10/10 replicates in 5/6 profiles |
| `backend/rl/q_learning.py` | yes (all) | |
| `backend/rl/episode.py` | yes (all) | |
| `backend/training/runner.py`, `model_b_runner.py`, `evaluation.py` | yes (all) | |
| `backend/training/baselines.py` | signatures only | `RuleBasedPolicy`, `simulation_example_rule_config` (D-041) |
| `scripts/pretrain_web_agent.py` | yes (all) | |
| `scripts/evaluate_web_agent.py` | l.1-175 | Metric definitions l.16-23, l.123-133 |
| `docs/js/rl.js`, `docs/js/learner.js` | yes (all) | `docs/js/main.js` l.307-326 (agent loading) |
| `docs/js/model/model_a.js` | grep l.118-126 | learning settings |
| `experiments/svg_plot.py`, `experiments/analysis.py` | signatures; `bootstrap_ci` l.289-307 | Reuse for plots and CIs |
| `tests/test_q_learning.py` | l.1-125 + test names | H1-H7 hand example exists; do not duplicate |
| `tests/test_reference_mdp_learning.py` | l.1-250 + test names | R1-R4 (Phase 1); `_r2_tolerance` formula l.195-204 |
| Existing reproducibility/frozen tests | names only | `tests/test_training_runner.py:440`, `tests/test_evaluation_protocol.py:199, 255`, `tests/test_dyna_q.py:413`, `tests/test_int001_compat.py:95` |

## 2. Requirements

| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| RQ-1 | Q-Learning update Q(s,a) ← Q(s,a) + α[r + γ max_{a′} Q(s′,a′) − Q(s,a)] | Spec §4.4 / EQ1 (equations l.5) | Approved (spec) |
| RQ-2 | α = 0.1 | Spec §4.5 (l.145-147), EQ15 (l.29) | Approved (spec). No α in Tsiakas (MDP_DESIGN §13 l.465-467) |
| RQ-3 | γ = 0.9 | Spec §4.5 (l.148-150), EQ17 (l.35); Tsiakas §6 (l.375) | Approved (spec) |
| RQ-4 | ε-greedy exploration (no schedule in the spec) | Spec §4.5 (l.151) | Approved (spec) as a mechanism; schedule D-038 Proposed (Tsiakas l.344-351 interpreted) |
| RQ-5 | Simulation evaluation of learning, adaptation to performance and convergence to a stable policy | Spec §4.10 (l.206) | Approved (spec) |
| RQ-6 | Success metric IV: appropriate adjustment in ≥ 90 % of cases where a change is required | Spec §4.9 IV (l.201) | Approved (spec) as a target; operational definition interpreted (`scripts/evaluate_web_agent.py` l.19-23), not approved |
| RQ-7 | Functional test 3: repeated misses → difficulty decreases | Spec §4.10 table (l.217-219) | Approved (spec) |
| RQ-8 | Terminal target y = r; truncated bootstraps | TASK.md item 1; D-023, D-030, D-037 | Owner brief; the decisions are Proposed |
| RQ-9 | Masked selection and bootstrap over the gate-permitted set | D-037 | Proposed (current baseline) |
| RQ-10 | Random tie-break in selection, lowest index in reporting/evaluation; three seeded streams | D-038, D-040 | Proposed (current baseline) |
| RQ-11 | Model B, D-048/D-055 guards, D-050 reward, D-051 courses, D-052 continuing, D-056 ensemble prior | D-047..D-056 | Proposed (current baseline) |
| RQ-12 | Do not claim convergence without checking visits, Robbins–Monro, stationarity | TASK.md item 3 | Owner brief |
| RQ-13 | Usefulness judged by independent outcome metrics, not the agent's own return | TASK.md item 4; D-042 | Owner brief; D-042 Proposed |
| RQ-14 | Fixes of confirmed bugs with regression tests that fail on the old code | TASK.md item 5 | Owner brief |
| RQ-15 | Documentation in ALGORITHM_AUDIT.md Part 2 with equations, examples, plots, results | TASK.md item 6 | Owner brief (see ownership note, §10 risk K-1, Q-6) |

## 3. Q-Learning as implemented (Python and JS)

Phase 1 already established, and this plan cites rather than repeats: Python and JS learn bit-identical
Q-tables on scripted sessions with planning 0 (ALG-001A T5); the masked TD target and the terminal /
truncated / D-052 rows of ALGORITHM_AUDIT §1.2 are implemented as specified (`tests/test_mdp_episode_semantics.py`);
reference MDPs R1-R4 are learned correctly (`tests/test_reference_mdp_learning.py`, AUDIT §1.6).

Notation: M(s) = boolean mask of the allowed actions of s (gate-permitted by default). k = decay count.

### 3.1 Update rule and TD target

| Aspect | Python | JS | Notes |
|---|---|---|---|
| Target | `td_target`: y = r if terminal; else r + γ·max_{a′∈M(s′)} Q(s′,a′) (`backend/rl/q_learning.py:306-340`) | `tdTarget` (`docs/js/rl.js:72-80`) | Same expression order: `reward + discount * next_value` / `r + gamma * v` |
| Update | Q ← old + α·(y − old), returns δ = y − old (`q_learning.py:342-368`) | `update` (`rl.js:83-90`) | Same order of operations, so bit-identical results are expected |
| Counters | `learn` = `update` + `update_counts[s,a] += 1` + `real_steps += 1` (`q_learning.py:370-384`); `update` counts nothing (used by Dyna-Q planning) | `learn` increments `realSteps`, then model + planning (`rl.js:93-101`) | JS has no per-pair update counts |
| Input validation | reward finite real, flags bool, terminal∧truncated → ValueError, index ranges, mask dtype/shape/non-empty (`q_learning.py:232-255, 322-336`) | terminal∧truncated → Error, mask length / non-empty (`rl.js:43-46, 73`); no index or reward check before the update | JS relies on the non-finite check after the update (`rl.js:87`) |
| Non-finite result | `FloatingPointError`, entry left unchanged (`q_learning.py:365-367`) | `Error`, entry unchanged (`rl.js:87`) | |
| Action legality | The agent does not check that `a ∈ M(s)` (by design, D-035); the runners pass the EXECUTED action, which the gate guarantees (`runner.py:320-323, 357-365`) | Same; `SessionLearner` passes `executed.index` (`learner.js:144-147, 125`) | |

### 3.2 Masks

| Aspect | Python | JS |
|---|---|---|
| Selection mask | `selection_mask` → `_state_mask`: `gate.permitted_actions` (PERMITTED, default) or `valid_actions` (VALID, experimental); KEEP must be in the mask (`runner.py:242-271`) | `permittedMask(difficulty, accuracy)` = valid ∧ ¬(D-048 ∧ harder) ∧ ¬(D-055 ∧ easier) (`learner.js:55-59`) |
| Bootstrap mask | Mask of s′ with the context of the next decision (`runner.py:351-355`; `model_b_runner.py:153-157`); None for a terminal step | `permittedMask(p.nextDifficulty, obs.targetAccuracy)` or null if terminal (`learner.js:124`) |
| Masked max | `self._q[next_state][next_mask].max()` (`q_learning.py:338`) | loop with `m && row[a] > v` (`rl.js:77-78`) |
| Training vs run-time gate | Pre-training: level bounds only (`scripts/pretrain_web_agent.py:207`, `guard=False`); evaluation and app: both guards (`pretrain_web_agent.py:244-247`, `learner.js:55-59`) | F-8 / R-7 |

### 3.3 Exploration (ε schedule) and selection

| Aspect | Python | JS |
|---|---|---|
| Schedule | `EpsilonSchedule.value(k) = max(ε_min, ε0·d^k)`, computed from k (no drift) (`q_learning.py:66-98`) | ε passed per call; app constant `onlineEpsilon` = 0.05 (`docs/js/model/model_a.js:124`, `learner.js:107, 141`) |
| Defaults | `spec_example_config`: ε0 = 0.9, d = 0.9999, ε_min = 0 (`q_learning.py:125-141`) [EVID, interpreted from Tsiakas l.344-351; D-038] | 0.05 constant [SIM] (D-047) |
| Decay trigger | After a SESSION_COMPLETED episode (default) or every episode (`runner.py:62-66, 392-396`; first-set quit decays only with EVERY_EPISODE, l.303-306); Model B the same, never when `learn=False` (`model_b_runner.py:111-114, 192-196`) | none |
| Draw order | u = rng.random() always; if u < ε: uniform over allowed (greedy included); else argmax over allowed, uniform draw only on exact ties (`q_learning.py:259-283`) | same structure with `this.random()` (`rl.js:51-60`) |
| Tie-break, selection | Random among exact maximisers (`row == best_value`, l.277-283) | random among `row[a] === best` (`rl.js:57-59`) |
| Tie-break, reporting / frozen evaluation | `greedy_action`: lowest allowed index (`q_learning.py:285-290`); `greedy_policy` with −inf for forbidden (l.292-302); used by `GreedyAgentPolicy` (`backend/training/evaluation.py:88-103`) and `run_episode_model_b(learn=False)` (`model_b_runner.py:125-130`) | `greedyAction`: strict `>` → lowest index (`rl.js:63-69`); the app itself acts with `selectAction` (random ties) |
| Probability of the greedy action | 1 − ε + ε/|M(s)| (exploration includes the greedy action) | same |

### 3.4 Initialisation and indexing

| Aspect | Python | JS |
|---|---|---|
| Q0 | `np.full((n_states, n_actions), initial_q)`, default 0.0 (`q_learning.py:168`); never-updated entries keep Q0 exactly | `fill(o.initialQ ?? 0)` or a copy of the given table (`rl.js:35`); `initialQ` 0.0 (`model_a.js:121`) |
| App start | — | per arm: the prior Q (`learner.js:78-83`), empty model |
| State index | Model A (a·n_zone + z)·n_reps + r (`backend/rl/spaces.py:98-104`, per ALG-001A §1.2); Model B 3·index_A + p (`backend/rl/model_b.py:39-52`) | `stateIndex` (`docs/js/difficulty.js:69-71`), `stateIndexB` (`learner.js:40`) |
| Action index | 7 actions, fixed order KEEP=0 (`backend/core/actions.py:18-45`) | `ACTIONS` order exported from Python |

### 3.5 Seeds and reproducibility

| Aspect | Implementation |
|---|---|
| Streams | `make_streams(seed)` = `SeedSequence(seed).spawn(3)` → patient, exploration, planning (`runner.py:212-228`; D-038) |
| Experiments | `seed_sequence(master, family, *keys)` with families TRAIN 0, EVAL 1, CHECKPOINT 2, BOOTSTRAP 3 (`evaluation.py:54-58, 195-209`; D-040) |
| Pre-training | module global `SEED` (`pretrain_web_agent.py:66`), reassigned inside `_train_b_with_seed` (l.205-206) and `build_prior` (l.285-286); ensemble in 2 worker processes (l.217-218) |
| App | `random` defaults to `Math.random` (`rl.js:34`); unseeded by design |
| Existing tests | same seed → identical logs/Q (`tests/test_training_runner.py:440`, `tests/test_dyna_q.py:413`, `tests/test_q_learning.py:413`); chunked = continuous (`tests/test_evaluation_protocol.py:255`) |

### 3.6 Persistence

| Aspect | Python | JS |
|---|---|---|
| Save | Only `q_table` (a copy) and `update_counts`; no save of ε decay count, real steps or generator state. The prior export rounds Q to 6 decimals (`pretrain_web_agent.py:321-322`) | `toJSON`: Q rounded to 1e-6 (`rl.js:130`), model rows `[s, a, r, s2, maskBits, flags]`, counters (`rl.js:126-138`) |
| Load | `load_q_table(values)`: shape and finiteness checked, update counts KEPT (`q_learning.py:202-210`) | `fromJSON` rebuilds Q and model without finiteness checks (`rl.js:140-152`); `makeAgent` uses the saved agent only if `saved.q.length === 180·7`, otherwise silently a fresh copy of the prior (`learner.js:78-83`) |
| Ensemble | mean of 5 Q-tables (`pretrain_web_agent.py:226`), counts summed (l.227) | — |

### 3.7 Training vs evaluation separation; resets

| Aspect | Implementation |
|---|---|
| Training | `run_episode` / `run_training` (`runner.py:282-449`); `run_episode_model_b(learn=True)` |
| Frozen evaluation | `run_policy_episode` (no learn, no decay, `StepRecord.epsilon = 0.0`; `evaluation.py:106-192`); `run_episode_model_b(learn=False)` (greedy, no learn, no decay) |
| Persistence across calls | The agent object carries Q, counts, decay count across `run_training` calls; logs report per-run differences (`runner.py:433-449`) |
| Pre-training loop | One agent for all courses; new patients per course (`pretrain_web_agent.py:174-192`) |
| App | Saved agent restored per arm (`learner.js:78-80`; `main.js:315-321`); load failure → learns from the prior but does not overwrite (`main.js:318-321`) |

### 3.8 Numerical behaviour

| Aspect | Implementation |
|---|---|
| Arithmetic | Python floats for target and update (`float(...)` at `q_learning.py:338, 361`), so no numpy overflow warning path; table float64 |
| Bound | For α ∈ (0, 1], every Q stays in I = [min(Q0, r_min, r_min/(1−γ)), max(Q0, r_max, r_max/(1−γ))] (convex-combination argument, §5.10). Spec reward per-step range [−6.25, 5.0] (ALG-001A §1.1) → I = [−62.5, 50] for Q0 = 0. Prior range [−5.295, 38.206] (ALG-001A T3) |
| Overflow | Raises (Python `FloatingPointError`, JS `Error`); the entry is not written |

## 4. Candidate defects and risks (each confirmed or refuted by a test or a measurement)

Labels as in ALGORITHM_AUDIT: IMPLEMENTATION BUG, MODELLING LIMITATION, DOC INCONSISTENCY. "Expected" is
the Planner's prediction from reading the code; the Developer must report the actual outcome, including
when it contradicts the prediction.

| ID | Candidate | Where | How it is decided | Expected |
|---|---|---|---|---|
| C-1 | Bellman target or update wrong in some corner (self-loop s′ = s, Q0 ≠ 0, α = 1, γ = 0 or 1, negative rewards, terminal with a mask given, truncated) | `q_learning.py:306-368`, `rl.js:72-90` | §5.1 hand calculations, §5.2 oracle differential (Python and JS) | Refuted |
| C-2 | Forbidden entries influence a target or get selected | `q_learning.py:259-302, 338`; `rl.js:51-80` | §5.4 | Refuted (Phase 1 already showed the contrast at H5; extend to random masks) |
| C-3 (R-7a) | Untrained permitted pairs and exact ties at decision states. State 27 = ((0,2,1), LOW): the guarded mask permits only KEEP and DECREASE_REPS, both Q = 0 in the prior. Frozen evaluation (`greedy_action`, lowest index) picks KEEP; the app (`selectAction`, ε = 0.05) picks 50/50 between them when exploiting | prior; `q_learning.py:285-290`; `rl.js:51-69` | §5.6 test on the committed prior (read-only) in Python and JS; tie/untrained share measured in every Phase 2 frozen evaluation (§7) | Confirmed as documented behaviour (D-038), not a bug: frozen evaluation ≠ deployed policy at ties. Severity minor while such states are unvisited (ALG-001A: 0 visits in 7188 decisions) |
| C-4 (R-7b) | The lowest-index tie-break makes untrained states look like "learned KEEP". DEV-008 reports the Q-Learning greedy path stays KEEP in 9-10/10 replicates (EXPERIMENTS §8.3) after 300 sessions with ε ≈ 0.88 (§8.4). Part of that may be untrained ties, not learned preference | `evaluation.py:88-103`; EXPERIMENTS §8.3 | §7 metric "tied/untrained decision share"; one DEV-008-like run (Model A, 300 sessions) measured in E-U0 | Partly confirmed (prediction only); if confirmed → DOC finding for EXPERIMENTS §8.3/§9 interpretation (wording only, numbers unchanged) |
| C-5 | Geometric ε decay gives finite total exploration: Σ_k 0.9·0.9999^k = 0.9/(1 − 0.9999) = 9000 per decision position, so the "infinite exploration" part of GLIE fails in the limit; decay only after completed sessions couples exploration to the patient's success (profiles that quit keep ε high longer; in the mixture all share one ε) | `q_learning.py:92-98`; `runner.py:392-396` | Closed-form computation in the audit; measured ε at each checkpoint (§7) | Confirmed, MODELLING LIMITATION / DOC (no convergence claim may rest on GLIE) |
| C-6 | Constant α = 0.1 violates Robbins–Monro (Σα² = ∞), so with stochastic targets Q fluctuates in a neighbourhood of a fixed point | `q_learning.py:364` | Reference E2/E3 (§6) with an oracle-only decreasing-α contrast | Confirmed, MODELLING LIMITATION (by design, spec value) |
| C-7 | Maximisation bias: max over noisy estimates biases Q upward | `q_learning.py:338` | Signed error on E2/E3 (§6) | Confirmed (descriptive), size measured |
| C-8 | Python persistence is partial: ε decay count, real steps and generator states are not saved; `load_q_table` keeps stale update counts. Resuming training from a loaded table would restart ε at ε0 (an accidental exploration reset) | `q_learning.py:202-210` | §5.8 characterisation tests | Confirmed as a limitation; no current caller resumes training (pre-training never reloads, D-056 averaging only evaluates) → DOC, Proposed D-078 item (a) |
| C-9 | JS save rounds Q to 1e-6 on every save; rounding may create exact ties or flip a greedy choice | `rl.js:130` | §5.8 node round trip + count of near-ties (< 1e-6) among permitted actions in the committed prior | Refuted or negligible (prediction); report the counts |
| C-10 | JS `makeAgent` silently replaces a saved agent whose Q length ≠ 1260 by a fresh prior copy (a silent reset of a patient's learning); `fromJSON` does not validate values (`Float64Array.from([null])` gives 0, NaN stays NaN) | `learner.js:78-83`; `rl.js:140-152` | §5.8 node tests characterise the behaviour | Confirmed as robustness gaps. Fixing changes the app → [APPROVAL], Proposed D-078 item (b); no JS change in this task without approval |
| C-11 | `scripts/pretrain_web_agent.py` reassigns the module global `SEED` (l.205-206, l.285-286): correct today, but a call order such as `_train_b_with_seed(11)` then `pretrain("A")` in one process silently uses seed 11 (CLAUDE.md §5: no global mutable state) | `pretrain_web_agent.py` | §5.9 characterisation test with monkeypatched tiny budgets | Confirmed as a hazard, not a bug in the shipped run. Refactor deferred (D-079 Proposed): it touches the script that generates the prior, and byte-identity cannot be checked without regenerating it |
| C-12 | Averaging Q-tables (D-056) mixes Q0 = 0 into pairs that some seeds never updated, shrinking them toward Q0; with mostly positive Q (≈ 35 under D-052) a rarely tried action looks worse → a conservative bias | `pretrain_web_agent.py:226` | E-R12c (§7.6) with Phase 2's own pure-QL seeds: per-seed vs mean-table policies | Not a Q-Learning update defect; measured for QL here, root cause for the Dyna-Q prior → ALG-003E |
| C-13 | Training/inference gate mismatch (F-8): trained without guards, run with guards | `pretrain_web_agent.py:207, 244-247` | Every Phase 2 Model B arm evaluated under both gates (§7) | Quantified, MODELLING LIMITATION (known) |
| C-14 | Accidental resets: Q, counts or ε reset between `run_training` calls, courses, or by evaluation | `runner.py:416-449`; `pretrain_web_agent.py:174-192`; `model_b_runner.py:125-130` | §5.9 | Refuted (prediction) |
| C-15 | Exact float equality for ties: values equal "by symmetry" may differ by one ulp, so a random tie-break silently becomes a deterministic preference | `q_learning.py:277-278` | Reference E1 has designed exact ties; report whether VI and the learner produce exact or ulp-level ties | Benign; documented |
| C-16 (R-12) | The frozen guarded prior never chooses an angle above 90° (7188 decisions, all profiles incl. advanced) | ALG-001A T3 | §4.1 below | See §4.1 |

### 4.1 R-12: is it a Q-Learning issue?

**What R-12 requires mechanically.** To play above 90° the frozen greedy policy must choose INCREASE_ANGLE
at angle level 2 in a state where it is permitted, i.e. p ∈ {MEDIUM, HIGH} (p = LOW forbids harder actions
under D-048). R-12 therefore means: at every visited angle-2 state with p ∈ {MEDIUM, HIGH}, Q(s, INCREASE_ANGLE)
< max_{a∈M(s)} Q(s, a). The selection code itself cannot cause this unless the update or the masked max
were wrong, which Phase 1 (T5, R1-R4) and §5 test directly.

**Candidate causes, none of them in the Q-Learning update:**
1. The reward: D-054 already found that advanced patients succeed at nearly every level, so their accuracy
   stays above the band, the challenge term is ≈ 0 and the change cost 0.25 penalises every move
   (DECISIONS l.736-737). Then not going above 90° can be reward-optimal (Phase 4).
2. Latent patient mixture (R-4/H7): one Q-table for six profiles; harder actions risk quits (−5 and, under
   D-052, the loss of ≈ 35 of continuation value, ALG-001A T3) for fatigue-prone profiles.
3. The D-056 Q-table average (C-12).
4. Dyna-Q with a LAST_OBSERVATION model on stochastic outcomes (AUDIT §1.6, R2), and the finite training
   (ε ≈ 0.06 at the end; D-053: longer training is even more conservative).
5. Training without guards, run with guards (C-13).

**Assessment.** R-12 is a policy-quality observation about the shipped prior (Dyna-Q, n = 100, ensemble,
mixture, spec reward). It is a Q-Learning issue only if pure Q-Learning, given a reward under which going
above 90° is better for a profile, still fails to learn it with adequate coverage. Phase 2 provides the
discriminating evidence; full root-causing of the evaluation numbers belongs to ALG-003E.

**Phase 2 measurements (§7.6):**
- E-R12a: reward-optimal fixed difficulty per profile under the spec reward (Monte Carlo of KEEP at each of
  the 60 difficulties). Tells whether any angle above 90° is reward-better than the best angle ≤ 90° for
  advanced.
- E-R12b: pure Q-Learning, Model B, trained on `advanced` only vs the six-profile mixture; share of adapted
  sets above 90° in frozen evaluation (both gates).
- E-R12c: per-seed QL tables vs their mean (C-12).
- E-R12d: read-only analysis of the committed prior at the visited angle-2 states: Q(INCREASE_ANGLE) − max,
  update counts, and V at the angle-3 successors.

**Pre-registered classification rule** (written before any run):
- (i) E-R12a: no angle-3/4 cell beats the best angle ≤ 2 cell for advanced (bootstrap CI of the difference
  not > 0) → R-12 is consistent with the reward → "reward/Phase 4", not Q-Learning.
- (ii) E-R12a shows a higher angle is reward-better (CI > 0) AND E-R12b single-profile QL goes above 90° in
  ≥ 3/5 seeds → Q-Learning can learn it; R-12 is attributed to mixture/ensemble/planning → "ALG-003E".
- (iii) E-R12a shows a higher angle is reward-better AND single-profile QL does not go above 90° in ≥ 3/5
  seeds → investigate Q-Learning coverage/exploration within Phase 2 (report pair coverage of the
  INCREASE_ANGLE pairs at angle 2) before any conclusion; "undetermined" if unresolved.

## 5. Test plan (new files under `tests/`, never `tests/review/`)

Rules for every new test: fixed seeds; properties or exact hand values, not fragile learned values; no
warnings (warnings are errors); total added runtime of the default suite ≤ 60 s (the Developer measures
and reports it); node tests skip with a reason when `shutil.which("node")` is None (precedent:
`tests/review/test_alg001a_independent.py:138`). Existing coverage is cited, not duplicated: H1-H7
(`tests/test_q_learning.py:43-119`), draw order (`:391`), same-seed selection (`:413`), Q bounds on a toy
MDP (`:330`), R1-R4, frozen evaluation (`tests/test_evaluation_protocol.py:199`), chunked training (`:255`).

Proposed files (the Developer may merge or rename; list the final names in IMPLEMENTATION.md):

| File | Content |
|---|---|
| `tests/test_alg002_bellman_oracle.py` | §5.1-§5.4, §5.10 |
| `tests/test_alg002_exploration_ties.py` | §5.5-§5.6 |
| `tests/test_alg002_persistence_resets.py` | §5.7 (Python), §5.8 (Python part), §5.9, §5.11 |
| `tests/test_alg002_js_q_learning.py` + `tests/js/alg002_rl_checks.mjs` | JS parts of §5.2, §5.5, §5.6, §5.8, §5.10 (node, skip if missing) |
| `tests/test_alg002_reference_experiment.py` | §6 environments, value iteration, metrics, quick mode |
| `tests/test_alg002_usefulness_experiment.py` | §7 metric functions, sanity checks, quick mode |

### 5.1 Hand-computed single updates and sequences

All values below were computed by hand by the Planner; the Developer re-derives them in the test
docstrings. They use non-default α, γ and Q0 so that a hard-coded default cannot pass.

**HC-1** (2 states × 3 actions, Q0 = 1.0, α = 0.5, γ = 0.5; M(0) = [T, F, F], M(1) = [T, F, T]). All
numbers are dyadic, so exact equality (`==`) is required.

| Step | (s, a, r, s′, kind) | V(s′) used | y | δ | new Q(s, a) | Contrast |
|---|---|---|---|---|---|---|
| U1 | (0, 0, −2, 1, continue) | max(Q[1,0], Q[1,2]) = 1 | −1.5 | −2.5 | −0.25 | |
| U2 | (1, 2, 4, 0, terminal) | none | 4 | 3 | 2.5 | |
| U3 | (1, 0, 1, 0, continue) | Q[0,0] = −0.25 (masked) | 0.875 | −0.125 | 0.9375 | unmasked max would read 1.0 → y = 1.5, Q = 1.25 |
| U4 | (0, 0, 0, 1, truncated) | max(0.9375, 2.5) = 2.5 | 1.25 | 1.5 | 0.5 | as terminal: y = 0, Q = −0.125 |
| U5 | (1, 2, 4, 0, terminal) | none | 4 | 1.5 | 3.25 | |

Final table [[0.5, 1.0, 1.0], [0.9375, 1.0, 3.25]]; the three never-updated entries are exactly Q0 = 1.0;
exactly one entry changes per update; returned δ values [−2.5, 3, −0.125, 1.5, 1.5]. Run the same
sequence through `update` (no counters) and `learn` (counts [[2,0,0],[1,0,2]], real_steps 5).

**HC-2** (self-loop, s′ = s; 1 state, 1 action, Q0 = 0, α = 0.1, γ = 0.9, r = 1, continue):
Q_{k+1} = 0.1 + 0.99·Q_k, closed form Q_k = 10·(1 − 0.99^k): Q_1 = 0.1, Q_2 = 0.199, Q_3 = 0.29701,
Q_100 = 6.33967659… (0.99^100 = 0.366032341…), Q* = 10 = r/(1−γ). Check k = 1..2000 against the closed
form (abs 1e-10). Shows that the update reads its own entry before writing and the contraction factor
1 − α(1 − γ) = 0.99.

**HC-3** (terminal only, Q0 = 0, α = 0.1, r = 5): Q_k = r·(1 − 0.9^k): 0.5, 0.95, …, Q_10 = 3.2566077995…

**HC-4** (online order dependence; A → B continue with r = 0, B terminal with r = 1; α = 0.1, γ = 0.9,
Q0 = 0, single-action masks): order (B, A) gives Q_B = 0.1, Q_A = 0.009; order (A, B) gives Q_A = 0,
Q_B = 0.1. Confirms the update uses the current table (online), not a batch copy.

**HC-5** (α = 1, γ = 0): Q(s, a) = r of the last update exactly (replacement), for every kind.

**HC-6** (terminal with a mask given): `td_target(r, s′, any_mask, terminal=True)` returns r and does not
validate the mask (Python returns before `_check_mask`, `q_learning.py:332-333`; JS `rl.js:74`).
Characterise; not a defect.

### 5.2 Independent oracle (differential test)

- Oracle = a pure-Python implementation (lists of floats, no import from `backend.rl`) of
  y = r if terminal else r + γ·max over the mask of Q[s′], and Q[s][a] = old + α·(y − old), returning δ.
  It lives in the experiment module (§6, `oracle_update`) so the reference experiment can replay with it,
  and it must not share code with `QLearningAgent`. The Reviewer writes a second, independent oracle.
- Configurations (α, γ, Q0): (0.1, 0.9, 0), (0.5, 0.5, 1.0), (1.0, 0.0, −3.0), (0.1, 1.0, 0.0). For
  γ = 1 the terminal share is ≥ 0.2 so values stay bounded.
- Random sequences of 10 000 transitions per configuration: 7 states × 5 actions, a fixed random mask
  per state with index 0 always allowed, s′ uniform (self-loops included), r uniform in [−10, 10],
  kinds continue 0.6 / terminal 0.2 / truncated 0.2; terminal steps pass `None`.
- Assert: every returned δ and every Q entry is bit-equal (`==`) between `QLearningAgent.update` and the
  oracle. The operation order is identical, so exact equality is expected; any mismatch is a finding,
  not a reason to add a tolerance.
- JS: the same first configuration (2000 transitions) through `DynaQAgent` with `planningSteps: 0` via
  node; transfer by JSON (shortest round-trip repr in both languages, so doubles are exact). Assert
  bit-equality with the oracle.

### 5.3 Terminal vs truncated vs continue

- Per kind, on the same (s, a, r, s′, mask): continue and truncated give the same target; terminal gives r.
  Python and JS.
- `terminal=True, truncated=True` → error (Python `ValueError`, JS `Error`); `next_mask=None` with
  continue/truncated → `ValueError` / `Error` (existing Python test `:281`; add JS).
- Runner level is covered by Phase 1 (`tests/test_mdp_episode_semantics.py`); cite it.

### 5.4 Masks

- Property (1000 random masks, seeded): `select_action` never returns a masked-out index for ε ∈ {0, 0.3,
  1} (extends `tests/test_q_learning.py:360` to forbidden entries holding the largest Q value).
- A forbidden entry set to +1e6 never enters a target (contrast with the unmasked max), and is never
  updated through the runners (`update_counts` of forbidden pairs stay 0 after 200 Model B sessions with
  the guarded gate; forbidden here = never permitted in any context reached).
- Single-action mask: selection returns that action for every ε; target uses that entry.
- Empty mask: `ValueError` (Python), `Error` (JS).

### 5.5 ε statistics and schedule (seeded bounds fixed in advance)

- Selection frequencies: state with k = 4 allowed actions and a unique greedy action; n = 40 000 draws
  per ε ∈ {0.05, 0.3, 0.9}, seed fixed per ε. P(greedy) = 1 − ε + ε/k, P(other allowed) = ε/k.
  Assert |count − n·p| ≤ 5·sqrt(n·p·(1 − p)) for each action and a χ² goodness-of-fit statistic below the
  critical value at α = 1e-4 (`experiments.mdp_validation.chi_square_critical`, stdlib). ε = 0: never a
  non-greedy action; ε = 1: uniform over the allowed set (χ²).
- JS: `explored` rate of `selectAction` within the same 5σ bound (seeded PRNG written in the .mjs helper).
- Schedule: `value(k)` for k ∈ {0, 1, 300, 30 000} equals max(ε_min, 0.9·0.9999^k) within 1e-15
  relative; documented values 0.9·0.9999^300 ≈ 0.8734 and 0.9·0.9999^30000 ≈ 0.0448.
- Decay trigger (runner level, scripted patients): completed session → +1; quit in a later set → 0;
  first-set quit → 0 (default) / +1 (EVERY_EPISODE); `run_episode_model_b(learn=False)` → 0. Check
  `tests/test_training_runner.py` and `tests/test_model_b.py` first; add only missing cases.

### 5.6 Tie-breaking distribution

- ε = 0, 5 actions, mask allowing 4, three allowed maximisers and one FORBIDDEN entry equal to the
  maximum: n = 30 000 draws; each tied allowed action ≈ 1/3 (5σ binomial and χ²), others and the forbidden
  one 0. `greedy_action` returns the lowest tied allowed index; JS `greedyAction` the same; JS
  `selectAction` (ε = 0, seeded) ≈ 1/3 each.
- C-3 on the committed prior (read-only, `docs/js/model/dyna_q_prior.json`): state 27 = index_B of
  ((0,2,1), LOW); the guarded mask (LOW accuracy) is exactly {KEEP, DECREASE_REPS}; both entries are 0.0
  exactly; Python `greedy_action` → KEEP; Python `select_action` with ε = 0 → each ≈ 1/2 over 10 000
  draws; JS `greedyAction` → KEEP; JS `selectAction` (ε = 0, seeded) ≈ 1/2 each. Also count, over all
  180 states with their guarded masks, the states whose maximum is an exact tie and those whose top two
  values differ by less than 1e-6 (C-9); record the numbers (assert only what is structural: state 27 is
  a tie).

### 5.7 Reproducibility

- Model B pure QL (`QLearningAgent` through `run_episode_model_b`, guarded and unguarded gates, D-052 on):
  same seed → identical Q, counts and logs; another seed → different (unless already covered; check
  `tests/test_model_b.py`).
- Both new experiment modules, quick mode: two runs with the same seed are byte-identical except the timing
  file; another seed changes the results; with `--workers 1` and `--workers 2` the outputs are identical.

### 5.8 Persistence round trip

- Python: train a small agent (Model A runner, 50 sessions, fixed seed) → `json.dumps(q.tolist())` →
  `json.loads` → `load_q_table` into a fresh agent → bit-identical table and identical `greedy_policy`.
  `load_q_table` rejects a wrong shape, NaN and ±inf; it keeps `update_counts`, `decay_count` and
  `real_steps` unchanged (characterises C-8; assert the current behaviour and name it in the docstring).
- Prior format: rounding to 6 decimals changes every entry by ≤ 5e-7 (assert); count greedy-action changes
  under all-valid masks on the trained small agent (record).
- JS (node): `toJSON` → `JSON.stringify` → `JSON.parse` → `fromJSON`: Q within 5e-7; model pair order,
  r, s2, masks, flags and counters exact; a second round trip is idempotent (deep-equal). C-10:
  `makeAgent(saved_with_wrong_length, prior)` returns a table equal to the prior (characterised);
  `fromJSON` with a `null` and a `NaN` entry yields 0 and NaN respectively (characterised). These tests pin
  current behaviour; changing it needs D-078 approval.

### 5.9 No accidental resets

- Model B: k sessions in one loop equal two loops of k/2 with a frozen `learn=False` evaluation in between
  (Q, counts, decay count, real steps and the exploration generator's `bit_generator.state`).
- `run_episode_model_b(learn=False)` and `evaluate_policy` leave Q, counts, decay count, real steps and the
  generator state unchanged (cite `tests/test_evaluation_protocol.py:199` and `tests/test_int001_compat.py:95`
  for what is covered; add the missing Model B cases).
- Pre-training loop: load `scripts/pretrain_web_agent.py` with `importlib` into a private module object
  (as `scripts/evaluate_web_agent.py:70-75` does), monkeypatch `SESSIONS_PER_PROFILE = 40`,
  `COURSE_SESSIONS = 20`, `PLANNING_STEPS = 0`; call `pretrain("B", guard=False)`: `stats["realSteps"]`
  = `update_counts.sum()` = the number of learning steps (no reset across courses); two calls with the same
  `SEED` give identical tables. C-11: show that `_train_b_with_seed(11)` changes the module's `SEED`, so a
  following `pretrain("A")` in the same process uses seed 11 (characterises the hazard). Nothing is written
  to disk; the committed prior is never touched.
- JS: `makeAgent(saved, prior)` with a valid saved agent restores Q (within rounding), model and counters.

### 5.10 Numerical stability

- Invariant interval (§3.8): L = min(Q0, r_min, r_min/(1−γ)), U = max(Q0, r_max, r_max/(1−γ)).
  Proof sketch for the docstring: continue/truncated y ∈ [r_min + γL, r_max + γU] ⊂ [L, U] because
  L ≤ r_min/(1−γ) and U ≥ r_max/(1−γ); terminal y = r ∈ [L, U]; the update is a convex combination for
  α ∈ (0, 1]. Test: 200 000 random updates (all kinds, r ∈ [−6.25, 5.0], γ = 0.9, Q0 ∈ {0, +100, −100}):
  every entry ∈ [L, U] at every 1000-step check; no NaN/inf.
- The committed prior lies in [−62.5, 50] (spec reward range [−6.25, 5.0] from ALG-001A §1.1; the test
  recomputes r_min and r_max from the reward configuration if it can do so exactly, else cites ALG-001A).
- Large rewards: r = 1e300 self-loop, 100 updates → finite. r = 1.7e308 self-loop: update 1 gives
  1.7e307; update 2 overflows the target → `FloatingPointError`, entry still 1.7e307, no warning. JS
  throws at the same step.
- Long simulator run: Model B QL, 2000 mixture sessions → all Q finite and in [−62.5, 50].

### 5.11 Training vs evaluation separation

- The tied/untrained decision share (§7.3) is computed by a pure function from (Q, counts, mask, chosen
  action); unit-test it on a hand-made table: tie, untrained chosen pair, trained unique maximum.

## 6. Pre-registered reference-environment experiment

Module: `experiments/q_learning_validation.py` (opt-in; never run by pytest except in `--quick` mode into
`tmp_path`). Output: `results/alg002/reference/`. Everything in this section, including the environments,
budgets, conditions and acceptance rules, is fixed before the first learning run. After any learning run,
no environment, budget, threshold or condition may change; a failure is reported and investigated.

### 6.1 Convergence assumptions (to be stated in the audit, and checked per setting)

Standard result for tabular Q-Learning (the theorem usually attributed to Watkins and Dayan, 1992; this
source is NOT in `references/` and was not verified by the Planner, see decision Q-3 in §11). Q_t → Q* with
probability 1 if:
- (A1) the MDP is finite and stationary, with bounded reward variance;
- (A2) every permitted (s, a) is updated infinitely often;
- (A3) the per-pair step sizes satisfy Robbins–Monro: Σ_t α_t(s,a) = ∞ and Σ_t α_t(s,a)² < ∞;
- (A4) γ < 1 (or every policy terminates).

Q-Learning is off-policy: the behaviour policy only has to provide (A2). GLIE (greedy in the limit with
infinite exploration) is what makes the *behaviour* policy itself converge to greedy-optimal, and is needed
for on-policy methods; it is not required for Q_t → Q*.

Consequences for this project (the Developer writes them into the audit with the numbers):
1. **Constant α = 0.1 violates (A3)** (Σα² = ∞).
   - Deterministic MDP: constant α ∈ (0, 1] still converges to Q* under (A2). Each update shrinks the
     error of its entry by a factor ≤ 1 − α(1 − γ) = 0.99 per full sweep (HC-2 shows the factor).
   - Stochastic MDP: Q_t does not converge pointwise. It keeps fluctuating around a fixed point (it
     converges at best in distribution, to a neighbourhood whose width scales like √α). Example: for a
     terminal pair with target variance σ², the stationary mean is E[r] and the variance α·σ²/(2 − α)
     (≈ 0.053·σ², sd ≈ 0.23·σ at α = 0.1).
   - "Convergence in expectation" holds only where the target is linear in Q (terminal pairs, or a fixed
     policy). Through the max operator the mean is biased upward (C-7).
2. **Training ε_k = 0.9·0.9999^k** goes to 0 (greedy in the limit), but Σ_k ε_k = 9000 is finite. So
   there is almost surely a finite number of exploratory choices (Borel–Cantelli): infinite exploration,
   and therefore (A2), is not guaranteed. GLIE fails. In practice training stops at 30 000 sessions with
   ε ≈ 0.045-0.064 (prior stats).
3. **App ε = 0.05 constant**: infinite exploration, but not greedy in the limit. This is irrelevant for
   Q* (off-policy), but the behaviour stays 5 % random by design.
4. **Simulator and app violate (A1)** (POMDP, time-dependent, non-stationary: D-068, ALGORITHM_AUDIT §1.4).
   There is no Q* of the true process. Tabular QL converges at best to a visitation-dependent fixed point.
   **No theoretical convergence claim may be made for the simulator or the app**; only empirical stability
   (policy change between checkpoints, seed agreement) is reported.
5. The reference environments below satisfy (A1) and (A4) by construction. (A2) is measured (coverage).
   (A3) is violated on purpose (production α), and an oracle-only decreasing-α variant shows the
   difference.

### 6.2 Environments (definitions fixed here)

Common: α = 0.1, γ = 0.9 (production values) unless a condition says otherwise; `QLearningAgent` with
`EpsilonSchedule` (production classes); masks passed exactly as the runners do. "Decision pairs" = permitted
pairs of states that can be decision states; all error, agreement and coverage metrics use only these.

**E1, deterministic lattice (mirrors the difficulty lattice and the quit risk).**
- States (x, y), x ∈ {0, 1, 2, 3}, y ∈ {0, 1, 2}, index 3x + y (12 states).
- Actions: 0 KEEP, 1 X+, 2 X−, 3 Y+, 4 Y−. Valid if the result stays in range. Extra guard: Y− is
  forbidden at (2, 2).
- Decision states: x ≤ 2 (9 states).
- Transition s′ = move(s, a). Entering x′ = 3 is a TERMINAL "quit" with r = −2. Otherwise
  r = u(s′) − 0.1·[a ≠ KEEP], with u(x, y) = 1 − 0.25|x − 2| − 0.25|y − 1|.
- Episodes start uniformly over the decision states and are cut after H = 10 steps. The cut is TRUNCATED
  (bootstrap), a time limit only.
- Hand-derived optimum (the test checks VI against it, abs 1e-9):
  - V*(2,1) = 10 (KEEP);
  - V*(1,1) = V*(2,0) = 9.9;
  - V*(1,0) = V*(0,1) = V*(1,2) = 9.56;
  - V*(2,2) = V*(0,0) = V*(0,2) = 9.004.
- Designed exact ties (equivalent optimal actions):
  - (1,0): {X+, Y+};
  - (0,0): {X+, Y+};
  - (0,2): {X+, Y−}.
- The guard matters at (2,2): π* = X− with Q* = 9.004; if Y− were allowed, Q* would be 9.9.
- Smallest non-zero action gap ≈ 0.150 at (2,2) (X− 9.004 vs KEEP 8.8536).
- Q0 levels: 0; optimistic 10 = r_max/(1 − γ); pessimistic −20 = r_min/(1 − γ).

**E2, stochastic lattice (project-like: risk of quitting near capacity, slips, reward noise).**
- Same states, actions, masks and decision states as E1.
- A move (a ≠ KEEP) slips with probability 0.2: s′ = s, r = u(s) − 0.1.
- Any step whose resulting state has x′ = 2 quits with probability 0.05 (terminal, r = −2). Entering
  x′ = 3 quits with probability 1.
- A non-quit reward gets ±0.5 noise (fair coin).
- H = 10, truncated.
- Q0 levels: 0; optimistic 15 = (1 + 0.5)/(1 − γ); pessimistic −20.
- E2 is **descriptive only**. Its action gaps are expected to be small relative to the noise of constant-α
  Q-Learning, which is exactly what it is meant to show.

**E3, small stochastic MDP with a large gap (acceptance environment for stochastic correctness).**
- 3 states × 2 actions, all permitted, reward noise ±0.5.
- Rows (P(next = 0, 1, 2), mean r):
  - (0,0): [0.8, 0.2, 0], 1.0
  - (0,1): [0.1, 0.2, 0.7], 0.0
  - (1,0): [0.5, 0.5, 0], 0.2
  - (1,1): [0, 0.3, 0.7], 1.5
  - (2,0): [0.6, 0.2, 0.2], 2.0
  - (2,1): terminal with probability 0.5 and r = −1, otherwise next = 2 with mean r 0.5.
- Episodes start uniformly, are cut after 50 steps (truncated), and restart after a terminal.
- **Pre-registration rule:** before any learning run the Developer computes Q*, the minimum action gap g
  and the bound B (below). If g < 2B, E3's mean rewards are changed (only then, and only before any
  learning run) until g ≥ 2B, and the final definition is recorded in IMPLEMENTATION.md.
- Neighbourhood bound: B = 4·α·sd_y / sqrt(1 − (1 − α(1 − γ))²), with sd_y the largest exact target
  standard deviation under Q*. This is the same formula as Phase 1's `_r2_tolerance`
  (`tests/test_reference_mdp_learning.py:195-204`).

Phase 1's R1-R4 are cited, not re-run.

### 6.3 Conditions (behaviour × Q0), 10 seeds each

| Condition | Behaviour | Q0 | Envs |
|---|---|---|---|
| GEN-0 / GEN-opt / GEN-pess | generative sampling: a permitted decision pair uniformly per step, one sampled outcome | 0 / opt / pess | E1, E2 (GEN-0 also E3) |
| EPS0.1-0 / -opt / -pess | episodes, constant ε = 0.1 | 0 / opt / pess | E1, E2 (EPS0.1-0 also E3) |
| EPS1-0 | episodes, ε = 1 (uniform behaviour) | 0 | E1, E2 |
| SCHED-0 | episodes, project schedule 0.9·0.9999^k, k = episodes so far | 0 | E1, E2 |
| FAST-0 | episodes, 0.9·0.999^k | 0 | E1, E2 |
| ORACLE-RM (descriptive) | oracle only, α_n = n(s,a)^−0.8 (Robbins–Monro), EPS1 behaviour | 0 | E2 |
| ORACLE-TRUNC-AS-TERMINAL (descriptive) | oracle only, the H-cut treated as terminal | 0 | E1 (EPS1) |

- Steps T = 100 000 real updates per run; checkpoint every 1000 steps.
- Seeds 0..9, generators `SeedSequence(master, spawn_key=(2002, env_index, condition_index, seed))`
  (2002 tags ALG-002 and keeps the streams disjoint from DEV-008).
- Runs: 9 conditions × 2 envs × 10 + 2 × 10 (E3) + 20 (oracle variants) = 220.
- Estimated ≈ 3 s per run (pilot-timed by the Developer).
- **Budget ≤ 10 min** with `--workers 2`.
- Pre-registered reduction order if the pilot projects more:
  1. E3 T → 50 000;
  2. SCHED/FAST T → 60 000.
- Never fewer than 10 seeds; never a shorter GEN budget.

### 6.4 Metrics (per checkpoint)

- `max_err` = max over decision pairs of |Q − Q*|; `mean_err` = mean over the same pairs; `signed_err` =
  mean of (Q − Q*) (C-7).
- Opt(s) = {a ∈ M(s): Q*(s, a) ≥ V*(s) − 1e-9}.
- `agreement` = share of decision states with `greedy_action(s, M(s)) ∈ Opt(s)` (equivalent optimal
  actions count as agreement).
- `agreement_set` = share of decision states where every exact maximiser of Q(s, ·) lies in Opt(s).
- `value_loss` = max over states of V*(s) − Q*(s, π(s)).
- `coverage_1`, `coverage_10` = share of decision pairs with update count ≥ 1 and ≥ 10.
- `conv_step` = first checkpoint after which `max_err` ≤ tol at every later checkpoint (tol = 1e-3 for E1,
  B for E3; descriptive for E2 with tol = B_E2). Otherwise "censored".
- `policy_conv_step` = first checkpoint after which `agreement` = 1 at every later checkpoint.

### 6.5 Acceptance rules (fixed now)

| ID | Rule |
|---|---|
| RA-1 | E1, GEN-0/opt/pess: `max_err` < 1e-6 at T and `agreement` = 1 in 10/10 seeds. Budget argument: E1 has 35 decision pairs (9 KEEP + 9 X+ + 6 X− + 6 Y+ + 5 Y−), so ≈ 2860 updates per pair. Near the fixed point the slowest mode is a self-loop pair, whose error shrinks by 1 − α(1 − γ) = 0.99 per own update (HC-2): 0.99^2860·20 ≈ 7e-12. Phase 1 R1 reached < 1e-6 with ≈ 4000 updates per pair. The worst-case coupon-collector bound is looser; the rule stays as written |
| RA-2 | E1, EPS1-0 and EPS0.1-0: `agreement` = 1 at T in 10/10 seeds; EPS1-0 also `max_err` < 1e-2 in 10/10 (episode-driven coverage is uneven; Phase 1 R1 needed 62 000-67 500 steps for 1e-3 with 15 pairs). `conv_step` at tol 1e-3 is reported descriptively |
| RA-3 | E3, GEN-0 and EPS0.1-0: `agreement` = 1 and `max_err` ≤ B at T in ≥ 9/10 seeds |
| RA-4 | For seed 0 of every production condition, replaying the logged transitions with `oracle_update` reproduces the final Q-table bit for bit |
| RA-5 | E1, GEN: per seed, max |Q_T(opt) − Q_T(pess)| < 2e-6 (initialisation is forgotten) |

Descriptive only: all E2 results, SCHED/FAST/EPS0.1 with optimistic or pessimistic Q0, convergence steps,
coverage curves, signed bias, ORACLE-RM vs constant α, the truncation-as-terminal bias.

### 6.6 Outputs and plots (stdlib SVG via `experiments/svg_plot.py`)

- Files: `config.json`, `curves.csv` (env, condition, seed, step, all metrics), `final.csv`,
  `acceptance.csv` (RA rows: pass/fail with values), `summary.md`, `timing.csv` (the only
  non-deterministic file).
- Plots, per environment:
  - log10 `max_err` and `mean_err` vs step: median over seeds, with min and max as dashed lines, one
    panel per condition group;
  - `agreement` vs step;
  - `coverage_1` / `coverage_10` vs step;
  - Q0 comparison (GEN and EPS0.1);
  - ε comparison (EPS1, EPS0.1, SCHED, FAST);
  - E2 ORACLE-RM vs constant α;
  - signed error at T (bars).
- Plot log10 values explicitly if `svg_plot` has no log axis, and label the axis accordingly.

### 6.7 Public interface (proposal; the Developer may adjust names and records the final ones)

```python
@dataclass(frozen=True)
class Outcome: probability: float; reward: float; noise: float; next_state: int; terminal: bool
@dataclass(frozen=True)
class TabularEnv: name: str; masks: np.ndarray; decision_states: tuple[int, ...]
                  outcomes: Mapping[tuple[int, int], tuple[Outcome, ...]]; horizon: int
def make_e1() -> TabularEnv; def make_e2() -> TabularEnv; def make_e3() -> TabularEnv
def value_iteration(env: TabularEnv, gamma: float, tol: float = 1e-12) -> np.ndarray
def optimal_sets(q_star: np.ndarray, masks: np.ndarray, tol: float = 1e-9) -> tuple[frozenset[int], ...]
def neighbourhood_bound(env: TabularEnv, q_star: np.ndarray, alpha: float, gamma: float) -> float
def oracle_update(q: list[list[float]], s: int, a: int, r: float, s2: int, mask2: Sequence[bool] | None,
                  terminal: bool, truncated: bool, alpha: float, gamma: float) -> float
def run_condition(env: TabularEnv, condition: Condition, seed: int, steps: int, every: int) -> RunResult
def main(argv: Sequence[str] | None = None) -> int   # --seed --out-dir --quick --workers --no-svg
```

`oracle_update` and `value_iteration` must not import `backend.rl`. The value iteration uses the same
masked max and terminal rule as the target (a truncated cut is not an environment outcome).

## 7. "Does it learn useful policies under the project's simulator?" (pre-registered)

Module: `experiments/q_learning_usefulness.py`, with three entry points or subcommands: `curve` (§7.1-§7.5),
`r12` (§7.6) and `sweep` (§8). It writes only to `results/alg002/{usefulness,r12,sweep}/`. It covers pure
Q-Learning only (`QLearningAgent`, no planning). Dyna-Q appears only as the read-only committed prior in
E-R12d; no Dyna-Q comparison is made (Phase 3).

Everything [SIM]: the profiles, the reward and the thresholds are simulation settings, not clinical
values. The 0.6 and 0.9 used below are the existing Model B / guard / rule thresholds
(`simulation_example_performance_config()`), not new numbers.

### 7.1 Arms

| Arm | Agent / policy | Training protocol | Frozen evaluation gates |
|---|---|---|---|
| QL-B | `QLearningAgent(spec_example_config())`, Model B (180 states) | As `pretrain("B")` but planning 0: six profiles round robin, courses of 20 sessions with new patients per course, D-051 start levels, D-052 on, spec reward, level-bounds-only gate | guarded (app-like, D-048 + D-055) AND unguarded (as trained) |
| QL-A | `QLearningAgent(spec_example_config())`, Model A (60 states) | As `pretrain("A")` but planning 0 (courses, terminal sessions, spec reward incl. change cost, `guard=False`) | unguarded (as trained); guarded reported as secondary |
| fixed_start | `FixedPolicy` (D-041) | none | both |
| rule | `RuleBasedPolicy(simulation_example_rule_config())` (D-041) | none | both |
| random | uniform over the selection mask, own generator per seed (a small `EvaluationPolicy` in the module) | none | both |

The settings come from `scripts/pretrain_web_agent.py` (`training_config`, `reward_config`, `make_gate`,
`final_state`, `COURSE_SESSIONS`, `CONTINUE_ACROSS_SESSIONS`), loaded with `importlib` as
`scripts/evaluate_web_agent.py:70-75` does, so the reward and protocol cannot drift. A test asserts that
the reward configuration used equals `reward_config()`. Nothing in the script is changed or run beyond
these helpers.

### 7.2 Learning curve and evaluation protocol

- Training budgets (checkpoints of one run per seed): {0, 600, 3000, 9000, 30 000} sessions. These are
  multiples of one round robin of courses (6 × 20 = 120). 30 000 equals the prior's per-seed budget.
- At each checkpoint the policy is frozen (`greedy_action`; `run_episode_model_b(learn=False)` for QL-B,
  `run_policy_episode(GreedyAgentPolicy)` for QL-A).
- Seeds: 5 training seeds, keyed by `SeedSequence(master, spawn_key=(2002, FAMILY_TRAIN, arm, seed))` →
  `make_streams`.
- Evaluation patients: fresh `SyntheticPatient` per course, generator
  `SeedSequence(master, spawn_key=(2002, FAMILY_EVAL, profile_index, course))`. These are the same for
  every arm, seed and checkpoint (paired; DEV-004 R-2 limit: exact pairing for set 1 only).
- Evaluation size: 15 courses × 20 sessions = 300 sessions per profile at budget 30 000; 6 courses = 120
  sessions per profile at the intermediate budgets.
- Sanity checks (pre-registered, must pass):
  - SC-1: QL-B and QL-A at budget 0 (all Q = 0, lowest-index ties → KEEP) give the same executed
    actions, observations, rewards and outcomes as `fixed_start` under the same gate. State indices
    differ between Model A and Model B.
  - SC-2: no override in any frozen evaluation (PERMITTED masks).
  - SC-3: training real steps = sum of update counts.

### 7.3 Outcome metrics (independent of the agent's return), per arm × seed × checkpoint × gate × profile

- `completion`: share of sessions that end SESSION_COMPLETED. First-set quits count as not completed;
  `first_set_quit` and `quit` are reported separately.
- **Change needed at decision t:** accuracy of set t < 0.6 → easier needed; ≥ 0.9 → harder needed. This
  is the interpretation in `scripts/evaluate_web_agent.py:19-23, 123-133` (not approved, RQ-6).
  - `appropriate_all`: share executed in the needed direction (comparable with WEB_AGENT_EVALUATION).
  - `appropriate_feasible`: the same, restricted to decisions where at least one action in the needed
    direction is in the selection mask (a change that the level bounds or a guard make impossible is
    not counted as a miss).
  - `wrong_direction`: share executed in the opposite direction. Under the guarded gate this is 0 by
    construction (D-048/D-055), so it is informative only under the unguarded gate; state this next to
    every value.
- `band_time`: share of adapted sets (sets 2..N that were played) whose accuracy is in [0.6, 0.9). A quit
  set (accuracy None or partial) counts as outside the band.
- Difficulty reached:
  - `D_mean`: difficulty index D (EXPERIMENTS §5) over adapted sets;
  - `above90`: share of adapted sets with angle level ≥ 3 (> 90°), directly for R-12;
  - `final_D` and `final_angle`: the level at the end of each 20-session course.
- `tied_untrained` (QL arms, C-3/C-4): share of frozen decisions where the chosen action ties exactly with
  another permitted action, or has update count 0 (reported separately and together).
- Learner state: `pairs_updated` (permitted pairs with count ≥ 1, and ≥ 10), Q min/max, ε at the
  checkpoint, `policy_change` (share of the 180 / 60 states whose greedy action under the all-valid mask
  changed since the previous checkpoint).
- Training-phase completion per block of 600 sessions (descriptive; behaviour is exploratory).
- E-U0 (C-4 check, cheap): one DEV-008-like configuration. QL-A, default reward, level-bounds gate,
  single sessions from (2,1,1), 300 episodes, 6 profiles × 5 seeds. Report the share of the 4 greedy-path
  decisions (`greedy_path`) that are ties or untrained.

### 7.4 Statistics

- Unit of analysis: the training seed (n = 5).
- Per cell: mean, sd, and a 95 % percentile bootstrap CI of the mean (2000 resamples,
  `experiments.analysis.bootstrap_ci`, generator keyed under FAMILY_BOOTSTRAP with the 2002 tag).
- Paired differences: QL − baseline per seed on the same evaluation patients. Deterministic baselines have
  one value per profile; `random` is paired by seed.
- Verdict per difference: `positive` (CI > 0), `negative` (CI < 0), otherwise `inconclusive` (D-042
  rule).
- With n = 5, percentile CIs are coarse and there is no multiple-comparison correction. State both in
  every output.

### 7.5 Pre-registered usefulness criteria (fixed before any run; comparative only, no clinical threshold)

Evaluated for QL-B under the guarded gate at budget 30 000, pooled over profiles unless stated:

| ID | Criterion |
|---|---|
| U1 | vs random: `completion` and `band_time` both `positive` |
| U2 | learning: budget 30 000 vs budget 0 (= fixed_start, SC-1): `completion` `positive`, or (`completion` not `negative` and `band_time` `positive`) |
| U3 | no profile is harmed: per profile, `completion` vs fixed_start is not `negative` |
| U4 | personalisation: `D_mean(advanced) − D_mean(limited)` `positive` (paired by seed) |
| U5 | descriptive: `appropriate_feasible` vs rule and the spec target 0.9 (the rule scores high by construction, WEB_AGENT_EVALUATION finding 3); `above90` for advanced (R-12) |

- **Verdict:** "learns a useful policy under this simulator" if U1 ∧ U2 ∧ U3 ∧ U4; "partly useful" if U1 ∧ U2
  but not both U3 and U4; "not shown" otherwise.
- The same table is reported for QL-A (unguarded) and for QL-B unguarded, without a separate verdict.

### 7.6 R-12 diagnostics (`r12`)

- **E-R12a, reward-optimal fixed difficulty.**
  - For each profile and each of the 60 difficulties d: KEEP-only courses starting at d (3 courses × 20
    sessions), spec reward, level-bounds gate. Guards are irrelevant to KEEP.
  - Metrics: mean step reward over adapted sets, discounted session return, completion.
  - Reported per profile: the best cell; best angle ≤ 2 vs best angle ≥ 3, with the difference and a
    course-level bootstrap CI.
  - Caveat: this ignores the transition path and the D-052 continuation; it is a proxy for where an
    optimal agent would want to settle.
- **E-R12b, single profile vs mixture.** QL-B trained on `advanced` only (courses, D-052, unguarded), 5 seeds
  × 9000 sessions. Frozen evaluation on advanced (300 sessions, both gates). Report `above90` and the
  coverage and Q-values of the INCREASE_ANGLE pairs at angle level 2 for p ∈ {MEDIUM, HIGH}. Compare with
  QL-B (mixture) at 9000 sessions.
- **E-R12c, ensemble averaging (C-12).** The mean of the five QL-B tables at 30 000 sessions → frozen
  evaluation (both gates, all profiles). Compare `above90`, `D_mean`, `tied_untrained` and completion with
  the per-seed values. Also report the number of pairs updated in some but not all seeds.
- **E-R12d, committed prior (read-only).**
  - Replay the frozen guarded prior: seed 2027 as in ALG-001A, 6 profiles × 15 patients × 20 sessions.
  - For every visited angle-2 state with p ∈ {MEDIUM, HIGH}: Q(INCREASE_ANGLE) − max, the summed update
    counts, and the guarded V of the angle-3 successors for each p.
  - The prior file is opened read-only and never written.
- Apply the §4.1 classification rule and report the class: reward / ALG-003E / undetermined.

### 7.7 Compute budget (`curve` + `r12` ≤ about 20 minutes)

Session counts (training + evaluation):

| Part | Sessions |
|---|---|
| QL-B training | 5 × 30 000 = 150 000 |
| QL-A training | 5 × 30 000 = 150 000 |
| Checkpoint evaluations | ≈ 70 000 (intermediate: 4 checkpoints × 3 evaluations × 6 profiles × 120 × 5; final: 3 × 6 × 300 × 5) |
| Baselines | ≈ 25 000 |
| E-U0 | 9000 |
| E-R12a | 21 600 |
| E-R12b | 45 000 + 3000 |
| E-R12c / d | ≈ 5400 |
| **Total** | **≈ 480 000** |

- At 1-2 ms per session that is 8-16 min with one process; `--workers 2` (process pool, results
  independent of the worker count) halves it.
- The Developer times a 1000-session pilot first and records it.
- Pre-registered reduction order if the projection exceeds 20 min:
  1. QL-A budget → 9000;
  2. intermediate evaluations → 60 sessions per profile;
  3. E-R12a → 2 courses per cell;
  4. E-R12b → 6000 sessions.
- Never fewer than 5 seeds, never a QL-B final budget below 30 000, never fewer than 300 final
  evaluation sessions per profile.
- `--quick` (for tests): 2 profiles, 2 seeds, budgets {0, 120, 240}, 1 course per evaluation.

## 8. Hyperparameter justification and sensitivity sweep (defaults unchanged)

### 8.1 What justifies the current values

| Parameter | Value | Source | What can and cannot be claimed |
|---|---|---|---|
| α | 0.1 | Spec EQ15 (equations l.29), §4.5 text l.145-147 ("gradually incorporate new experiences while maintaining relative stability"). Not in Tsiakas (MDP_DESIGN §13 l.465-467) | A specification requirement, not an optimum. Effective memory ≈ 1/α = 10 updates per pair. Noise floor ∝ √α (§6.1). Per real update in the app, without planning, the prior keeps weight 0.9 per update (ALG-001A T4) |
| γ | 0.9 | Spec EQ17 (l.35), §4.5 l.148-150; Tsiakas §6 l.375 | Effective horizon 1/(1 − γ) = 10 decisions. Under D-052 that is 2.5 sessions; within a terminal Model A session (≤ 4 decisions) the weight of the last step is 0.9³ = 0.729. Q scale ≈ r̄/(1 − γ) ≈ 35 under D-052 (R4, ALG-001A T3) |
| ε (training) | 0.9·0.9999^k, k = completed sessions | Tsiakas §6 l.344-351 ("decrease … by 0.01 %" read multiplicatively; the subtractive reading is the alternative, D-038, Q-15) | Values: ≈ 0.873 after 300 sessions (DEV-008: training stays exploratory), ≈ 0.045 after 30 000 completed sessions. Σε finite → not GLIE (C-5) |
| ε (app) | 0.05 constant | D-047 [SIM] | Not from the spec or Tsiakas; a design choice |
| Q0 | 0 | `spec_example_config` | Neutral. Combined with the lowest-index tie-break, it makes untrained states look like KEEP (C-4) |

### 8.2 Sensitivity sweep (`sweep`, descriptive screening; no default is changed whatever the result)

- Base: QL-B, the §7.1 protocol, budget 9000 sessions, 3 seeds, frozen guarded evaluation with 6 courses ×
  20 sessions per profile, and the §7.3 metrics. The default setting is re-run inside the sweep with the
  sweep's own budget.
- One-at-a-time variations around the default (10 alternatives):
  - α ∈ {0.05, 0.2, 0.5};
  - γ ∈ {0.5, 0.99};
  - ε ∈ {constant 0.05 (the app), constant 0.2, 0.9·0.999^k};
  - Q0 ∈ {+50 (= 5.0/(1 − 0.9), optimistic), −62.5 (= −6.25/(1 − 0.9), pessimistic)}.
- Cost: 11 settings × 3 seeds × (9000 + 720) ≈ 321 000 sessions. With `--workers 2` the target is ≤ 10
  min after the pilot. Pre-registered reduction: budget 9000 → 5000, then 3 → 2 courses of evaluation.
  Never fewer than 3 seeds.
- Pre-registered reading:
  - "Default not contradicted" if no alternative is `positive` vs the default on ≥ 2 of {completion,
    band_time, appropriate_feasible} without being `negative` on any of them (paired by seed).
  - Otherwise: "alternative X dominates in this screen, to be investigated". This is not a
    recommendation to change the spec value.
  - With 3 seeds, most cells are expected to be inconclusive; say so.
- Also report Q range and the number of untrained permitted pairs per setting (numerical stability, C-4).

## 9. Design and implementation steps

1. Re-verify every file:line of §3 and write the "Q-Learning as implemented" tables into IMPLEMENTATION.md.
2. Write the tests of §5 (fast suite) and the node helper. Run them and record each candidate C-1..C-15
   as confirmed or refuted with its evidence.
3. If a test confirms an IMPLEMENTATION BUG, apply the fix rule (§9.2).
4. Implement `experiments/q_learning_validation.py`. Compute Q*, gaps and B for E1-E3 BEFORE any learning
   run and record them (E3 redesign only at this point, §6.2). Time a pilot, apply the reduction order if
   needed, run the full experiment once with `--seed 2026`, and report every RA row (pass/fail with
   values).
5. Implement `experiments/q_learning_usefulness.py` (`curve`, `r12`, `sweep`). Pilot timing, then one
   full run of each with `--seed 2026`. Report SC-1..SC-3, U1..U5 with the verdict, the R-12 class and
   the sweep reading.
6. Write the Part 2 draft for ALGORITHM_AUDIT.md inside IMPLEMENTATION.md, the Proposed decisions D-075..D-079,
   the doc updates and the learning material. Run the full suite and the node tests.

### 9.1 Files to create or change

| Path | Change | Owner |
|---|---|---|
| `experiments/q_learning_validation.py` | new: reference environments, value iteration, oracle, runs, metrics, CLI, SVG | Developer |
| `experiments/q_learning_usefulness.py` | new: `curve`, `r12`, `sweep` | Developer |
| `tests/test_alg002_bellman_oracle.py`, `tests/test_alg002_exploration_ties.py`, `tests/test_alg002_persistence_resets.py`, `tests/test_alg002_js_q_learning.py`, `tests/test_alg002_reference_experiment.py`, `tests/test_alg002_usefulness_experiment.py`, `tests/js/alg002_rl_checks.mjs` | new | Developer |
| `backend/rl/q_learning.py`, `backend/rl/episode.py`, `backend/training/*.py` | only for a confirmed bug under §9.2 | Developer |
| `docs/DECISIONS.md` | append D-075..D-079 as Proposed (§11) | Developer (status changes: Orchestrator) |
| `docs/MDP_DESIGN.md` §13 | short note: convergence assumptions and what holds where (§6.1), pointer to ALGORITHM_AUDIT Part 2 | Developer |
| `docs/RESEARCH_NOTES.md` | Phase 2 findings and limitations | Developer |
| `docs/EXPERIMENTS.md` | interpretation note only if C-4 is confirmed (no number changes) | Developer |
| `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md` (incl. the list of new untracked files for the porcelain test), Hebrew learning note on Q-Learning validation | update | Developer |
| `workflow/tasks/ALG-002/IMPLEMENTATION.md` | Cycle 1 report + "Part 2 draft for ALGORITHM_AUDIT.md" | Developer |
| `ALGORITHM_AUDIT.md` | Part 2: transferred from the draft | **Orchestrator** (not in the Developer's ownership list, CLAUDE.md §10; see Q-6) |
| `docs/js/**`, `docs/js/model/*`, `docs/tests/golden/*`, `scripts/pretrain_web_agent.py` | **no change** (JS changes only after Q-4 approval) | — |

### 9.2 Fix rule for confirmed bugs

- A confirmed IMPLEMENTATION BUG in Python (`backend/**`) may be fixed in this task if all of these hold
  (D-071 precedent):
  - a regression test fails on the old code (show the failing output in IMPLEMENTATION.md);
  - default outputs are unchanged, compared byte for byte for the affected CLI or experiment;
  - the prior, `model_a.js` and the golden files are not touched;
  - a Proposed decision entry is added.
- Anything that would change a default output, the prior, the JS app or persisted data: STOP. Write a
  Proposed decision marked [APPROVAL], leave the code as is, and pin the current behaviour with a
  characterisation test.

## 10. Risks and dependencies

| ID | Risk | Mitigation |
|---|---|---|
| K-1 | `ALGORITHM_AUDIT.md` (root) is not in the Developer's or Reviewer's write list; the hook may block it | The Developer drafts Part 2 in IMPLEMENTATION.md; the Orchestrator transfers it (Q-6). Phase 1 placeholders `PHASE1_STATUS` / `PHASE1_REVIEW` belong to the Orchestrator |
| K-2 | Runtime overrun | Pilot timing and the pre-registered reduction orders (§6.3, §7.7, §8.2); `--workers 2` |
| K-3 | An RA rule fails for exploration or budget reasons rather than a bug | RA-4 (exact oracle replay) separates implementation errors from learning dynamics. Report the failure; never change budgets or environments afterwards |
| K-4 | Evaluation pairing is exact for set 1 only (DEV-004 R-2) | State it in every output |
| K-5 | 5 (and 3) seeds give coarse CIs | State it; verdicts are descriptive |
| K-6 | Loading `scripts/pretrain_web_agent.py` with importlib executes its top-level imports | Never call `main`/`build_prior`; no file is written; reuse only helpers and constants (precedent `evaluate_web_agent.py:70-75`) |
| K-7 | node not installed | JS tests skip with a reason; the Developer reports whether they ran |
| K-8 | The porcelain test `tests/review/test_edu002_doc001_independent.py` fails while new files are not named in `learning/CURRENT_STATE.md` | Update CURRENT_STATE with every new path |
| K-9 | Windows process pools use spawn | Worker functions top-level and picklable; `if __name__ == "__main__"`; results independent of the worker count (tested) |
| K-10 | The temptation to tune on results (sweep, R-12) | §8.2 is descriptive; defaults are fixed by the spec and the task |
| K-11 | Exact-equality tie detection misses ulp-level near-ties | Report near-ties (< 1e-6) separately (C-9, C-15) |
| K-12 | Phase 1 review status: ALGORITHM_AUDIT shows `PHASE1_STATUS` placeholders | Phase 2 cites Part 1 sections only; if Phase 1 review changes a cited fact, the Orchestrator re-issues the handoff |
| K-13 | Rewards are [SIM]; "useful" holds only for this simulator | Every output carries the simulation-only caveat |

## 11. Decisions required (human approval)

Proposed decision entries to add to `docs/DECISIONS.md`, all **Proposed**:
- **D-075:** pre-registration of the Phase 2 experiments (§6, §7, §8): environments, budgets, conditions,
  RA-1..RA-5, the metric definitions (`appropriate_feasible`, `band_time`, `above90`,
  `tied_untrained`), U1..U5 and the §4.1 classification rule.
- **D-076:** every frozen evaluation reports the tied/untrained decision share. The lowest-index
  tie-break of frozen evaluation stays unchanged; the difference from the app's random tie-break is
  documented.
- **D-077:** convergence-claim policy (§6.1): no theoretical convergence claim for the simulator or the
  app; constant α → neighbourhood only; geometric ε is not GLIE.
- **D-078:** persistence robustness proposals: (a) Python: a resumable agent state (decay count, counters,
  generator state) only if resuming is ever needed; (b) JS: explicit validation and no silent fallback in
  `makeAgent` / `fromJSON`; (c) JS: keep or drop the 1e-6 rounding. Evidence from C-8, C-9, C-10. Not
  implemented.
- **D-079:** refactor the module-global `SEED` in `scripts/pretrain_web_agent.py` into explicit parameters.
  Deferred: it touches the prior-generating script (C-11).

| ID | Question | Options | Planner recommendation | Type |
|---|---|---|---|---|
| Q-1 [APPROVAL] | Approve the pre-registration D-075 (U1..U5, RA-1..RA-5, the R-12 rule) before the experiments run? | approve as written / amend before any run | Approve before step 4 of §9. The tests (§5) do not depend on it | mathematical / methodological |
| Q-2 [APPROVAL] | Operational definition of spec metric IV: `appropriate_all` (existing) or `appropriate_feasible` as primary? | all / feasible / both | Report both; use `feasible` in U5. Neither is claimed as the approved spec definition (RQ-6, needs the advisor) | clinical / methodological |
| Q-3 [APPROVAL] | Citation for the convergence theorem (§6.1): no source is in `references/` | owner supplies a source (e.g. the spec's own bibliography entry Kaelbling et al. 1996, spec l.228, or a textbook) / the audit says "standard result, citation pending" | "citation pending" until the owner provides a source. Nothing is cited that is not in `references/` or provided by the owner | academic |
| Q-4 [APPROVAL] | JS robustness (C-10) and rounding (C-9): change the app? | no change / validate and fail loudly / store full precision | No change in ALG-002. Decide after the evidence (D-078). An app change also touches persisted patient data | architectural |
| Q-5 | Fix rule §9.2 (Python fixes allowed when outputs are unchanged; otherwise stop) | as written / stricter | As written (D-071 precedent) | process |
| Q-6 | Who writes `ALGORITHM_AUDIT.md` Part 2? | Orchestrator transfers the Developer's draft / extend the Developer's ownership | Orchestrator transfers (no hook change) | process |
| Q-7 | `--workers 2` process pool in the experiments (stdlib `concurrent.futures`) | allow / single process | Allow (no new dependency; precedent `pretrain_web_agent.py:215-218`) | engineering |

No clinical threshold, difficulty value or Model B approval is decided or implied here. All thresholds
used are existing [SIM] values.

## 12. Acceptance criteria and the four questions

### 12.1 Acceptance criteria

**Audit and tests**
- **AC-1** IMPLEMENTATION.md contains the "Q-Learning as implemented" tables (§3.1-§3.8) for Python and JS
  with re-verified file:line references; every mismatch with this plan is noted.
- **AC-2** The hand calculations HC-1..HC-6 pass: dyadic values exactly (`==`), closed forms within 1e-10.
  The same HC-1 sequence passes through `update` and `learn` with the stated counters.
- **AC-3** The oracle differential passes in 4 configurations × 10 000 transitions: every δ and Q entry is
  bit-equal (Python), and bit-equal for the JS agent with planning 0 (node; skip reported if node is
  missing).
- **AC-4** Terminal vs truncated vs continue (§5.3) and masks (§5.4) are tested in Python and JS,
  including a forbidden entry holding the largest value.
- **AC-5** ε statistics, the schedule values and the decay triggers (§5.5) pass with the pre-set bounds:
  5σ binomial and χ² at α = 1e-4.
- **AC-6** The tie-breaking distribution (§5.6) passes. The state-27 analysis of the committed prior is
  tested in Python and JS, and the tie / near-tie counts over all 180 states are recorded.
- **AC-7** Persistence (§5.8): the Python round trip is bit-exact; `load_q_table` behaviour is
  characterised; the JS round trip is within 5e-7 and idempotent; the C-10 behaviour is characterised.
- **AC-8** Reproducibility (§5.7): same seed → identical, other seed → different, for the Model B QL loop
  and both experiment modules (byte-identical except timing, independent of the worker count).
- **AC-9** Numerical stability (§5.10): the invariant interval holds over 200 000 random updates; overflow
  raises and leaves the entry unchanged; the committed prior lies in [−62.5, 50]; no warnings.
- **AC-10** No accidental resets (§5.9): loop equivalence with a frozen evaluation in between;
  generator state unchanged by frozen evaluation; pre-training loop counters consistent; JS restore.
- **AC-11** Each candidate C-1..C-16 is labelled confirmed or refuted (or "undetermined", with the reason)
  with its evidence. Confirmed bugs are handled by §9.2: a regression test that fails on the old code is
  shown, and unchanged default outputs are shown.

**Reference experiment**
- **AC-12** The reference experiment runs as pre-registered (§6) and writes `results/alg002/reference/`
  with the SVG plots. Every RA row is reported pass/fail with its values. The E3 definition, Q*, g and B
  are recorded before the learning runs. Runtime is recorded.
- **AC-13** The convergence-assumption section (§6.1) is written with the numbers. It says which of
  (A1)-(A4) and GLIE hold for the reference environments, the simulator and the app. No theoretical
  convergence claim is made for the simulator or the app.

**Simulator experiments**
- **AC-14** The usefulness experiment runs as pre-registered (§7):
  - all six profiles, 5 seeds, bootstrap CIs;
  - SC-1..SC-3 pass;
  - U1..U5 are reported with the verdict;
  - QL-A and QL-B are under both gates where specified;
  - `curve` + `r12` measured runtime ≤ about 20 min, or the reduction steps applied are listed.
- **AC-15** R-12 is classified by the §4.1 rule using E-R12a..d, with the evidence. The hand-off of the
  root cause to ALG-003E or Phase 4 is stated.
- **AC-16** R-7 is resolved: C-3 and C-4 are confirmed or refuted, and `tied_untrained` is reported for
  every frozen QL evaluation.
- **AC-17** The sensitivity sweep runs as pre-registered (§8.2) and is read with the pre-registered rule.
  No default changed.

**Scope, documentation and suite**
- **AC-18** Scope (checked with `git diff --stat` and `git status`):
  - no change to `docs/js/**`, `docs/js/model/*`, `docs/tests/golden/*`, `scripts/pretrain_web_agent.py`,
    the reward, the MDP, the learning defaults or any threshold;
  - experiment outputs only under `results/alg002/`.
- **AC-19** D-075..D-079 are added to `docs/DECISIONS.md` as Proposed. MDP_DESIGN §13, RESEARCH_NOTES and
  the learning files are updated, and CURRENT_STATE names every new file.
- **AC-20** IMPLEMENTATION.md contains the Part 2 draft for ALGORITHM_AUDIT.md: equations, the numerical
  examples HC-1..HC-4, plot paths, actual results (no selective reporting: failed rules included), and the
  answers to §12.2.
- **AC-21** `.venv/Scripts/python.exe -m pytest` passes in full and `node docs/tests/logic.test.mjs`
  passes. The added fast tests take ≤ 60 s (measured). The experiments are not run by the default suite
  except in `--quick` mode.

### 12.2 The four questions Phase 2 must answer (and where the evidence comes from)

| Question | Evidence | Answer format |
|---|---|---|
| Does the Q-Learning implementation learn correctly? | RA-1..RA-5, AC-2..AC-10, Phase 1 R1-R4 | Yes/no per setting, with the failing rows if any |
| Are the Bellman updates correct? | HC-1..HC-6, the oracle differential (Python and JS bit-equality), terminal/truncated/mask tests | Yes/no; the list of confirmed defects |
| Does it recover the known optimal policy? | RA-1..RA-3 agreement (ties counted), value loss, E2 descriptive, and the limits of §6.1 | Where yes (deterministic, large-gap stochastic) and where only approximately (small gap + constant α) |
| Are the current hyperparameters justified? | §8.1 sources, the sweep reading, E2/E3 noise floor, the ε analysis (C-5) | "Specified, not optimised; not contradicted / contradicted in this screen", with the limits |

The usefulness question (TASK item 4) is answered separately with the U1..U5 verdict and the R-12 class.

## 13. Test strategy summary

- Developer tests: §5 (fast, under `tests/`), the quick modes of both experiment modules, and the node
  helper under `tests/js/`.
- Independent reviewer tests (`tests/review/test_alg002_independent.py` and helpers): the Reviewer's OWN
  oracle and value iteration (not importing the Developer's experiment module for the computation under
  test); independent hand calculations (different from HC-1..HC-6); recomputation of RA-1/RA-3 on at least
  2 seeds; recomputation of SC-1, U4 and of one E-R12a cell from raw logs; JS bit-equality on a fresh random
  sequence; re-checking the R-12 classification against the rule.
- Parallel test design: allowed. The Developer owns `tests/` except `tests/review/`; the Reviewer owns
  `tests/review/**` and REVIEW.md. No shared files.

## 14. Deferred (out of scope)

- Dyna-Q: planning, the LAST_OBSERVATION vs ALL_OUTCOMES models, the online overwrite of the prior (R-6),
  Dyna-Q vs Q-Learning comparisons → Phase 3 (ALG-003).
- Full root cause of R-12 and of the prior's evaluation numbers (ensemble, planning, mixture) → ALG-003E.
- Reward redesign, including the easy-bias, the challenge weight and the change cost → Phase 4. Simulator
  redesign → Phase 5.
- Training with the guard mask (a remedy for R-7/F-8), the set index in the state (D-069), fatigue proxies
  (D-070).
- Regenerating the prior, the course-boundary fix (D-073), the runner-level golden trace (D-074).
- JS changes (D-078) and the `SEED` refactor (D-079) until approved.
- A Robbins–Monro or count-based α in production code (oracle-only demonstration here); a count-weighted
  ensemble.
- Evaluation of the online app learner (ε = 0.05, n = 100) → Phase 3.

## 15. Developer handoff prompt

```
Task ID: ALG-002 (Algorithmic validation, Phase 2: Q-Learning correctness and validation), Cycle 1.

Input files:
- workflow/tasks/ALG-002/TASK.md (binding) and workflow/tasks/ALG-002/PLAN.md (this plan; sections 3-12).
- references/extracted/final_project_official.txt §4.4, §4.5, §4.9 IV, §4.10;
  references/extracted/final_project_official_equations.txt (EQ1, EQ15, EQ17);
  references/extracted/tsiakas_2015.txt §6.
- ALGORITHM_AUDIT.md Part 1; workflow/tasks/ALG-001A/REVIEW.md (R-7, R-12, T3-T5).
- backend/rl/q_learning.py, backend/rl/episode.py, backend/training/{runner,model_b_runner,evaluation,baselines}.py,
  scripts/pretrain_web_agent.py, scripts/evaluate_web_agent.py, docs/js/{rl,learner}.js, docs/js/model/model_a.js,
  experiments/{svg_plot,analysis,mdp_validation}.py.
- tests/test_q_learning.py and tests/test_reference_mdp_learning.py (cite, do not duplicate).

Approved decisions: the specification values α = 0.1 and γ = 0.9 (EQ15, EQ17). Everything else in the
current baseline (D-035..D-042, D-047..D-056, D-068..D-074) is Proposed and must stay as implemented.
Before running the experiments of PLAN §6-§8 (step 4 onward), check that the Orchestrator has recorded
the answer to Q-1 (pre-registration D-075) in TASK.md; the tests of §5 do not depend on it.

Expected outputs:
- New tests (PLAN §5, §9.1) under tests/ and tests/js/ (never tests/review/).
- experiments/q_learning_validation.py and experiments/q_learning_usefulness.py (opt-in; --quick, --seed,
  --out-dir, --workers, --no-svg), writing only to results/alg002/{reference,usefulness,r12,sweep}/.
- One full run of each with --seed 2026 (after a timed pilot), all outputs and runtimes recorded.
- docs/DECISIONS.md: D-075..D-079 appended as Proposed (PLAN §11). docs/MDP_DESIGN.md §13 note,
  docs/RESEARCH_NOTES.md findings, docs/EXPERIMENTS.md note only if C-4 is confirmed (numbers unchanged).
- learning/DEVELOPMENT_JOURNAL.md entry, learning/CURRENT_STATE.md (name every new untracked file), a
  Hebrew learning note on Q-Learning validation.
- workflow/tasks/ALG-002/IMPLEMENTATION.md, "Cycle 1":
  (a) the §3 tables re-verified;
  (b) C-1..C-16 outcomes;
  (c) RA, SC and U results and the R-12 class;
  (d) the sweep reading;
  (e) the AC mapping;
  (f) "Part 2 draft for ALGORITHM_AUDIT.md" (equations, HC examples, plots, actual results, answers to
      the four questions; failed rules included);
  (g) test results and git status.
  Do NOT edit ALGORITHM_AUDIT.md itself (not in your ownership; the Orchestrator transfers the draft).

Scope restrictions:
- Pure Q-Learning only (no planning, no Dyna-Q comparison).
- No change to the reward, the MDP, the learning defaults (α, γ, ε schedules, Q0, n), any [SIM] or
  clinical threshold, docs/js/**, docs/js/model/dyna_q_prior.json, docs/js/model/model_a.js,
  docs/tests/golden/* or scripts/pretrain_web_agent.py. Do not regenerate the prior.
- numpy, pytest and the stdlib only; node only where tests already use it, with a skip when missing.
- No live Firebase. Git is read-only: no commit, no push.
- Do not weaken existing tests. Do not tune any value after seeing results. Do not report selectively.
- Bug fixes only under PLAN §9.2. A change that needs approval → Proposed decision + characterisation test.

Acceptance criteria: AC-1 .. AC-21 in PLAN §12.1; answer the four questions of PLAN §12.2.

Instructions:
1. Re-verify the file:line references of PLAN §3 first, and note every difference.
2. Write and run the §5 tests before the experiments. HC-1 values are exact (dyadic); keep `==`. For the
   oracle differential, any mismatch is a finding: do not add tolerances.
3. Compute Q*, the action gaps and B for E1-E3 BEFORE any learning run. Check E1 against the hand values of
   PLAN §6.2. Apply the E3 redesign rule only then, and record it.
4. Time a pilot. Apply the pre-registered reduction orders if needed and list them. Seeds never go below
   the stated minimum.
5. Report every RA/SC/U row, including failures. If an RA fails, first check RA-4 (exact oracle replay) to
   separate an implementation defect from learning dynamics.
6. Run `.venv/Scripts/python.exe -m pytest` and `node docs/tests/logic.test.mjs`. Report the counts and
   the added runtime.
7. End with: files changed, dependencies (none new), test results, git status, decisions, open questions,
   limitations.
```

## 16. Reviewer handoff prompt

```
Task ID: ALG-002 (Algorithmic validation, Phase 2: Q-Learning correctness and validation), review Cycle 1.

Input files: workflow/tasks/ALG-002/{TASK,PLAN,IMPLEMENTATION}.md; the files changed by the Developer
(git status / git diff); references/extracted/final_project_official.txt §4.4, §4.5, §4.9 IV, §4.10 and the
equations file; ALGORITHM_AUDIT.md Part 1; workflow/tasks/ALG-001A/REVIEW.md;
backend/rl/q_learning.py, backend/training/{runner,model_b_runner,evaluation}.py, docs/js/{rl,learner}.js,
scripts/pretrain_web_agent.py; results/alg002/** produced by the Developer (regenerate what you check).

Approved decisions: α = 0.1, γ = 0.9 (spec EQ15, EQ17). Everything else is Proposed; D-075 (the
pre-registration) as recorded by the Orchestrator in TASK.md.

Expected outputs: tests/review/test_alg002_independent.py (plus helpers under tests/review/) and
workflow/tasks/ALG-002/REVIEW.md, "Cycle 1", with the verdict APPROVED / CHANGES_REQUIRED / BLOCKED.

Scope restrictions: write only tests/review/** and REVIEW.md. Git read-only. Do not change production code,
docs or the Developer's tests. No live Firebase.

Acceptance criteria: verify AC-1 .. AC-21 of PLAN §12.1 one by one (PASS/FAIL with evidence), and judge the
answers to the four questions of PLAN §12.2 for mathematical soundness.

Instructions (independent mathematical review):
1. Write your OWN Q-Learning oracle and value iteration (do not import the Developer's experiment module for
   the computation under test). Check bit-equality with QLearningAgent and the JS agent (planning 0) on a
   fresh random sequence of your choice, and use your own hand calculations (different from HC-1..HC-6).
2. Re-derive the E1 optimum (PLAN §6.2), recompute Q*, g and B for E3, and confirm that the definitions were
   fixed before the learning runs (IMPLEMENTATION.md order and timestamps).
3. Re-run RA-1 and RA-3 for at least 2 seeds yourself and compare with the Developer's numbers.
4. Check the convergence statements (§6.1, AC-13). Constant α must not be presented as Robbins–Monro, and
   geometric ε not as GLIE. There must be no theoretical convergence claim for the simulator or the app,
   and no citation of a source that is not in references/ or provided by the owner.
5. Recompute SC-1, U4 and one E-R12a cell from raw logs. Check that the R-12 class follows the
   pre-registered rule of PLAN §4.1 and that nothing was tuned after results.
6. Check C-3 (state 27) on the committed prior in Python and JS, and that `tied_untrained` is reported for
   every frozen QL evaluation.
7. Check scope (AC-18) with git status / git diff: no change to the protected files, defaults or thresholds.
8. Run `.venv/Scripts/python.exe -m pytest` (full) and `node docs/tests/logic.test.mjs`; report the counts.
9. List findings with severity and label (IMPLEMENTATION BUG / MODELLING LIMITATION / DOC INCONSISTENCY),
   and name the new files for learning/CURRENT_STATE.md (porcelain test).
```

## 17. Revision history

| Revision | Date | Author | Change |
|---|---|---|---|
| 1 | 2026-12-20 | Planner | Initial plan |

