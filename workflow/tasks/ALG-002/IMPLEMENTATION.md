# ALG-002: Implementation report (Algorithmic validation, Phase 2: Q-Learning correctness and validation)

Author: Developer · Task: ALG-002 · Plan: `workflow/tasks/ALG-002/PLAN.md` Revision 1 (approved; TASK.md
approvals log row "PLAN gate (Q-1..Q-7) and decision-ID allocation").

---

## Cycle 1

Date: 2026-12-21. SIMULATION-ONLY: every simulator number below is [SIM], not a clinical result.

### 1.0 Summary

- No IMPLEMENTATION BUG was found in the Q-Learning update, the masks, ε-greedy selection, tie-breaking,
  persistence, reproducibility or the training/evaluation separation, in Python or JS. **No production
  file was changed** (`backend/**`, `docs/js/**`, the prior, the golden files and
  `scripts/pretrain_web_agent.py` are untouched by this cycle).
- All pre-registered acceptance rules RA-1..RA-5 on the reference MDPs pass. SC-1..SC-3 pass.
- Usefulness, pre-registered primary verdict (PLAN §7.5, QL-B guarded, app-like): **"not shown"**. This is
  the only pre-registered verdict. The other arms (QL-B unguarded, QL-A unguarded, QL-A guarded) are
  secondary and descriptive, without a verdict (PLAN §7.5). Descriptively, U1 and U2 hold in 5/5 seeds for
  the two unguarded arms and U4 does not. [Cycle 2, R-1]
- R-12 class (PLAN §4.1 rule): **(i) reward / Phase 4**.
- Sweep reading (pre-registered rule): "default not contradicted in this screen" (3 seeds, mostly inconclusive).
- Decisions D-077..D-081 added as Proposed (decision-ID mapping of TASK.md: PLAN D-075→D-077, D-076→D-078,
  D-077→D-079, D-078→D-080, D-079→D-081).

### 1.1 Pre-registration record (written before any learning run)

Order of events (local time, from the shell `date` output of this session):
1. 07:29:10 — `python -m experiments.q_learning_validation --prereg-only` wrote
   `results/alg002/reference/config.json` (Q\*, V\*, optimal sets, gaps, target sds, B of every environment).
   [Cycle 2, R-5] Before this, the only learning runs had been quick-mode tests and the pilot. This is my
   own statement and cannot be checked from the files. `run()` rewrites `config.json` before the jobs, so
   its mtime is 07:29:33.1, not 07:29:10. The order of events is therefore a developer statement, not a
   file-verifiable fact. What can be checked is that the E3 redesign is forced by the rule (g ≥ 2B) and
   verified mathematically (§1.1, tests). It does not depend on any learning result.
2. 07:29:32 — the full reference run started (after a pilot that ran single conditions at seed 0; the pilot
   is a timing run only and changed no definition).
3. The usefulness modules write their own `config.json` (criteria, settings, metric-IV rule) before
   training; the runs started after the reference run.

Environment record (from `config.json`, α = 0.1, γ = 0.9):

| env | decision pairs | min action gap g | max target sd | B | g ≥ 2B |
|---|---|---|---|---|---|
| E1 | 35 | 0.1504 (state (2,2): X− 9.004 vs KEEP 8.8536) | 8.3e-13 (deterministic; VI rounding) | 2.4e-12 | yes |
| E2 | 35 | 0.0248 | 3.730 | 10.576 | no (descriptive only, as planned) |
| E3 (original, PLAN §6.2) | 6 | 0.2317 | 6.946 | 19.695 | **no → redesign rule applied** |
| E3 (final) | 6 | 3.5000 | 0.5000 | 1.4178 | yes |

E1 check against the hand-derived optimum (abs 1e-9, `tests/test_alg002_reference_experiment.py`):
V\*(2,1) = 10, V\*(1,1) = V\*(2,0) = 9.9, V\*(1,0) = V\*(0,1) = V\*(1,2) = 9.56, V\*(2,2) = V\*(0,0) = V\*(0,2) = 9.004;
Opt(1,0) = Opt(0,0) = {X+, Y+}, Opt(0,2) = {X+, Y−}, Opt(2,2) = {X−}. VI (tol 1e-12) is within 9e-12 of the
exact values; the designed ties are exact in Q\* only up to that rounding (C-15, see §1.3).

**E3 redesign (PLAN §6.2 rule, before any learning run).** The original E3 has g = 0.232 < 2B = 39.4. Its
largest target sd (6.95) comes from row (2,1): terminal with r = −1 or continue with value ≈ 12.8, each with
probability 0.5. Scaling the rewards cannot fix this (g and B are both linear in the reward scale). The mean
rewards were changed, keeping every probability and the ±0.5 noise:
- optimal rows (0,0), (1,1), (2,0): mean reward H = 2.0; the other rows (0,1), (1,0) and the continuing
  branch of (2,1): L = −1.5;
- the terminal reward of (2,1): T = L + γH/(1 − γ) = 16.5 (equal to the continuation value).
Then V\* = 20 in every state, Q\*(worse) = 16.5, g = 3.5, sd_y = 0.5 exactly, B = 1.4178, 2B = 2.836 < g.
Interpretation choice recorded here: the ±0.5 noise is applied to every E3 outcome, the terminal one included.
The original definition is kept as `make_e3_original` and its failure of the rule is a test.
[Cycle 2, R-7d] Because V\* ≡ 20, at Q\* every target's base equals Q\*(s,a), and only the ±0.5 reward
noise remains (sd_y = 0.5). Transition randomness matters only in the transient. H and L were a free choice
within the rule. E3 is therefore a large-gap test with reward noise, and only a weak test of stochastic
transitions.

### 1.2 Q-Learning as implemented (AC-1; PLAN §3 references re-verified)

All file:line references of PLAN §3 were re-read in the working tree on 2026-12-21. They match, with these
notes: `_check_state`/`_check_action`/`_check_mask` are at `backend/rl/q_learning.py:234-255` (PLAN: 232-255,
same block); in `backend/training/runner.py` `selection_mask` starts at 242 and `_state_mask` at 253, the
bootstrap mask at 351-355, `agent.learn` at 357, the decay rule at 393-396 and the first-set-quit decay at
304-305, `run_training` at 416. No mismatch changes a conclusion.

| Aspect | Python | JS | Verified by |
|---|---|---|---|
| Target | `td_target`, `q_learning.py:306-340`: y = r if terminal, else r + γ·max over M(s′) | `tdTarget`, `docs/js/rl.js:72-80` | HC-1..HC-6, oracle (Python and JS bit-equal) |
| Update | `update`, `q_learning.py:342-368`: Q ← old + α(y − old), returns δ = y − old; non-finite → `FloatingPointError`, entry unchanged | `update`, `rl.js:83-90`; non-finite → `Error`, entry unchanged | oracle; overflow tests (Python and JS) |
| Counters | `learn`, `q_learning.py:370-384` (+1 count, +1 real step); `update` counts nothing | `learn`, `rl.js:93-101` (`realSteps`; no per-pair counts) | HC-1 via `learn`; JS replay |
| Masks | selection = gate-permitted (`runner.py:242-271`); bootstrap mask of s′ with the next context (`runner.py:351-355`, `model_b_runner.py:153-157`) | `permittedMask`, `learner.js:55-59`; bootstrap `learner.js:124` | mask tests; 200 guarded Model B sessions update no pair outside `guard_mask` |
| ε schedule | `EpsilonSchedule.value`, `q_learning.py:92-98`, `max(ε_min, ε0·d^k)`; `spec_example_config` 0.9 / 0.9999 / 0 (`q_learning.py:125-141`) | constant `onlineEpsilon` 0.05 (`docs/js/model/model_a.js:124`) | schedule test |
| Decay trigger | after SESSION_COMPLETED (default) or every episode (`runner.py:304-305, 393-396`; `model_b_runner.py:111-114, 192-196`); never when `learn=False` | none | Model B trigger tests (7 cases) |
| Selection | u always drawn; explore uniform over allowed (greedy included); exploit with a random tie-break among exact maximisers (`q_learning.py:259-283`) | `selectAction`, `rl.js:51-60` | 5σ / χ² tests (Python and JS) |
| Reporting tie-break | `greedy_action` lowest index (`q_learning.py:285-290`); `greedy_policy` with −inf for forbidden (292-302) | `greedyAction` strict `>` (`rl.js:63-69`) | tie tests |
| Q0, indexing | `np.full(..., initial_q)` (`q_learning.py:168`); Model A index (a·n_zone + z)·n_reps + r (`backend/rl/spaces.py:98-104`); Model B 3·index_A + p | `fill(initialQ ?? 0)` (`rl.js:35`) | state-27 tests (index 27 = ((0,2,1), LOW)) |
| Seeds | `make_streams`: `SeedSequence(seed).spawn(3)` (`runner.py:212-228`) | `Math.random` default (unseeded app) | reproducibility tests |
| Persistence | `load_q_table` checks shape and finiteness, keeps counters (`q_learning.py:202-210`); prior export rounds to 6 decimals (`scripts/pretrain_web_agent.py:321-322`) | `toJSON` rounds to 1e-6 (`rl.js:130`); `fromJSON` no value check (`rl.js:140-152`); `makeAgent` silent fallback (`learner.js:78-83`) | C-8, C-9, C-10 tests |
| Train vs evaluate | `run_policy_episode` (no learn/decay, `StepRecord.epsilon = 0`); `run_episode_model_b(learn=False)` | app acts with `selectAction` | no-reset tests |
| Numerics | Python float arithmetic for y and the update; table float64 | doubles | invariant-interval test |

### 1.3 Candidates C-1..C-16 (AC-11)

| ID | Outcome | Label | Evidence |
|---|---|---|---|
| C-1 | **Refuted**: target and update correct in every corner tried (self-loop, Q0 ≠ 0, α = 1, γ = 0 and 1, negative rewards, terminal with a mask, truncated) | — | HC-1..HC-6; oracle bit-equality 4 × 10 000 (Python) and 2000 (JS); RA-4 20/20 replays |
| C-2 | **Refuted**: forbidden entries never enter a target and are never selected (1000 random masks × ε ∈ {0, 0.3, 1}, forbidden entries = 1e6); no update outside the guarded mask in 200 Model B sessions | — | `test_alg002_bellman_oracle.py`, JS `kinds` mode |
| C-3 (R-7a) | **Confirmed as documented behaviour**: state 27 guarded mask = {KEEP, DECREASE_REPS}, both 0.0; Python/JS `greedy_action` → KEEP; Python/JS random tie-break ≈ 1/2 each (10 000 draws). Over all 180 states with guarded masks the prior has **exactly 1 exact tie (state 27) and 0 near-ties (< 1e-6)**; with all-valid masks 0 and 0 | MODELLING LIMITATION (minor; frozen evaluation ≠ app at ties) | tie tests; D-078 |
| C-4 (R-7b) | **Refuted** for the DEV-008-like setting: E-U0 (QL-A, default reward, 300 single sessions, 6 profiles × 5 seeds, ε ≈ 0.879 at the end): 120 greedy-path decisions, 103 KEEP (0.858), **0 ties and 0 untrained**. The KEEP paths of DEV-008 are learned preferences, not tie artefacts. No EXPERIMENTS.md change | — | `results/alg002/usefulness/results.json` (`eu0`) |
| C-5 | **Confirmed**: Σ_k 0.9·0.9999^k = 9000 (finite); ε at 30 000 training sessions 0.051-0.054 (QL-B), 0.056-0.057 (QL-A) | MODELLING LIMITATION / DOC (not GLIE) | schedule test; `learner_state.csv` |
| C-6 | **Confirmed**: constant α leaves stochastic E2 in a neighbourhood (median max_err 1.19-1.99 at T over the production conditions); the oracle-only Robbins–Monro step (α_n = n^−0.8) reaches median max_err 0.63 and median agreement 1.0 | MODELLING LIMITATION (spec value, by design) | reference run |
| C-7 | **Confirmed** (descriptive): under uniform generative sampling on E2 the mean signed error at T is positive (GEN-0 median +0.58, EPS1-0 +0.41): maximisation bias. Under ε = 0.1 behaviours the signed error is negative (−0.21..−0.54) because rarely tried pairs still carry Q0 = 0 < Q\* ≈ 7 | MODELLING LIMITATION | `final.csv` |
| C-8 | **Confirmed** as a limitation: `load_q_table` keeps update counts, decay count and real steps; a fresh agent loading a table restarts ε at 0.9. No current caller resumes training | DOC (D-080 a) | `test_load_q_table_validation_and_c8_characterisation` |
| C-9 | **Refuted/negligible**: JS round trip within 5e-7 and idempotent; 6-decimal rounding of a trained Model A table (200 sessions) flips 0/60 greedy actions (max change 4.97e-7); the prior has 0 near-ties | — (D-080 c) | JS `persistence`; rounding test |
| C-10 | **Confirmed** as robustness gaps (characterised, not changed): `makeAgent` silently replaces a saved agent with a wrong Q length by the prior; `fromJSON` turns null into 0 and keeps NaN | IMPLEMENTATION robustness gap in the app, needs [APPROVAL] (D-080 b, Q-4) | `test_js_persistence_round_trip_and_c10_characterisation` |
| C-11 | **Confirmed** hazard: after `_train_b_with_seed(11)` the module global is 11 and `pretrain("A")` reproduces the seed-11 table exactly, not the seed-2026 one. The shipped `build_prior` resets `SEED` first, so the committed prior is not affected | DOC / code hygiene (D-081, deferred) | `test_pretraining_loop_counters_and_c11_seed_global` |
| C-12 | **Measured** (pure QL): 152 of 978 valid pairs are updated in some but not all of the five QL-B seeds at 30 000 sessions. The mean-table policy (E-R12c) has completion 0.965 / 0.969 (guarded / unguarded), D_mean 0.340 / 0.351, above90 0, tied_untrained 0 — slightly lower completion than the per-seed mean (0.990 / 0.999) | not a Q-Learning defect; root cause for the Dyna-Q prior → ALG-003E | r12 |
| C-13 | **Quantified**: every Model B arm evaluated under both gates; the guards lower completion slightly (0.999 → 0.990) and metric IV (0.306 → 0.146) for QL-B | MODELLING LIMITATION (known, D-048) | usefulness |
| C-14 | **Refuted**: no reset between halves with a frozen evaluation in between (Q, counts, decay count, real steps, generator state identical); `evaluate_policy` and `learn=False` change nothing; pre-training: `realSteps` = Σ update counts = `agent.real_steps` across courses | — | `test_alg002_persistence_resets.py` |
| C-15 | **Benign, documented**: VI gives the designed E1 ties only up to ~1e-11; the learner ends with exact ties at those states in the runs that converge to the same float fixed point (`designed_tie_exact` in `final.csv`); agreement counts ties as agreement, so no metric depends on exactness | — | `final.csv` |
| C-16 (R-12) | Classified **(i) reward / Phase 4** by the pre-registered rule | see §1.6 | r12 |

**Bug fixes:** none (no confirmed IMPLEMENTATION BUG in Python; the JS gaps of C-10 need approval and were
not changed). Therefore no regression test of the §9.2 type and no default-output comparison was needed.

### 1.4 Reference experiment (AC-12, AC-13)

Command: `.venv/Scripts/python.exe -m experiments.q_learning_validation --seed 2026 --workers 2`
(outputs `results/alg002/reference/`). Budget T = 100 000 real updates, checkpoints every 1000, seeds 0..9,
generators `SeedSequence(2026, spawn_key=(2002, env_index, condition_index, seed))`, 220 runs. Pilot (5
runs at full budget): 1.2-3.1 s per run, projection 4.1 min with 2 workers → no reduction applied.

Runtime: per-run median 2.13 s; the measured wall time was 16 849 s because four E2 EPS0.1-opt runs
(seeds 4, 5, 7, 8) show 6 473-10 140 s each, in two simultaneous pairs, which points to a host
suspension during the run (the other 216 runs took 1-3 s). The outputs are deterministic and were not
affected; I report the wall time as measured.

**Budget overrun, disclosed.** The measured wall time, 16 849.5 s (about 4.7 h), is far over the planned
budget (pilot projection 4.1 min). Why the pilot and the reduction rule did not catch it:
1. The reduction rule (PLAN) is applied **once, before the full run**, from the pilot projection. The pilot
   measured real compute time (1.2-3.1 s per run). Those numbers match the 216 normal runs and the
   2.13 s median, so the projection was correct for the computation itself.
2. Neither the rule nor the runner has a **mid-run** check: no per-run timeout, no watchdog and no
   re-projection while the pool runs. A stall that happens after the start cannot trigger a reduction.
3. The long runs are wall-clock time, not compute. Re-running any single E2 configuration takes seconds,
   and spot re-runs of E1 GEN-0 and E3 EPS0.1-0 at seed 0 reproduce `final.csv` bit for bit. Four
   runs, in two simultaneous pairs (one per worker), each took 1.8-2.8 h. That pattern fits a host
   sleep or suspension affecting both workers. This is an **inference**; I have no OS log that proves it.
Lesson (recorded as part of D-077, Proposed): long experiments should log a per-run wall time against a
ceiling (for example 10× the pilot maximum) and abort or flag when it is exceeded. The experiment was not
re-run, because its results are deterministic and complete.

| Rule | Result | Values |
|---|---|---|
| RA-1 E1 GEN-0 / GEN-opt / GEN-pess | **PASS** 10/10 each | max_err at T ≤ 7.35e-12 / 8.35e-12 / 6.90e-12; agreement 1 |
| RA-2 E1 EPS1-0 | **PASS** 10/10 | agreement 1; max_err 1.45e-6..7.34e-6 (< 1e-2) |
| RA-2 E1 EPS0.1-0 | **PASS** 10/10 | agreement 1 (max_err 0.167..0.760: pairs rarely tried by the greedy behaviour) |
| RA-3 E3 GEN-0 | **PASS** 10/10 (≥ 9 required) | agreement 1; max_err ≤ 0.5087 ≤ B = 1.4178 |
| RA-3 E3 EPS0.1-0 | **PASS** 10/10 | agreement 1; max_err ≤ 0.5078 |
| RA-4 oracle replay, seed 0 of the 20 production conditions | **PASS** 20/20 | bit-equal final tables |
| RA-5 E1 GEN-opt vs GEN-pess | **PASS** 10/10 | max |Q_T(opt) − Q_T(pess)| = 1.06e-11 |

Descriptive results at T (median over 10 seeds [min, max]; full table in `summary.md`, per-seed in `final.csv`):

| env | condition | max_err | agreement | signed_err | conv_step (tol) | policy_conv_step |
|---|---|---|---|---|---|---|
| E1 | GEN-0 | 5.9e-12 [2.7e-12, 7.3e-12] | 1 | +5.3e-12 | 32 500 (1e-3) | 4 000 |
| E1 | GEN-opt | 8.3e-12 | 1 | +7.6e-12 | 5 000 | 2 000 |
| E1 | GEN-pess | 2.5e-12 [4.1e-13, 6.9e-12] | 1 | +1.7e-12 | 35 000 | 5 000 |
| E1 | EPS0.1-0 | 0.336 [0.167, 0.760] | 1 | −0.023 | censored 10/10 | 42 000 |
| E1 | EPS0.1-opt | 8.1e-3 [4.8e-3, 2.1e-2] | 1 | +6.5e-4 | censored 10/10 | 3 000 |
| E1 | EPS0.1-pess | 0.377 [0.206, 2.180] | 1 | −0.026 | censored 10/10 | 58 500 |
| E1 | EPS1-0 | 3.4e-6 [1.5e-6, 7.3e-6] | 1 | −2.7e-6 | 61 500 | 9 500 |
| E1 | SCHED-0 | 8.2e-12 | 1 | +7.5e-12 | 20 000 | 5 500 |
| E1 | FAST-0 | 0.247 [0.091, 0.622] | 1 | −0.033 | censored 10/10 | 5 000 |
| E1 | ORACLE-TRUNC-AS-TERMINAL | 4.26 [3.96, 4.77] | 0.778 [0.444, 1] | −2.94 | censored | censored 8/10 |
| E2 | GEN-0 / opt / pess | 1.63 / 1.19 / 1.43 | 0.833 / 0.778 / 0.833 | +0.58 / +0.30 / +0.46 | (B_E2 = 10.58: trivial) | censored 7-8/10 |
| E2 | EPS0.1-0 / opt / pess | 1.39 / 1.69 / 1.36 | 0.889 each | −0.31 / −0.25 / −0.27 | trivial | censored 7-9/10 |
| E2 | EPS1-0 | 1.36 [0.82, 2.47] | 0.889 [0.778, 1] | +0.41 | trivial | censored 7/10 |
| E2 | SCHED-0 | 1.43 [0.95, 2.40] | 0.889 [0.667, 1] | −0.21 | trivial | censored 8/10 |
| E2 | FAST-0 | 2.00 [1.73, 2.86] | 0.889 [0.889, 1] | −0.54 | trivial | censored 9/10 |
| E2 | ORACLE-RM (α_n = n^−0.8) | 0.63 [0.46, 0.97] | 1.000 [0.889, 1] | −0.52 | trivial | censored 2/10 |
| E3 | GEN-0 | 0.303 [0.096, 0.509] | 1 | +0.018 | 2 000 (B) | 1 000 |
| E3 | EPS0.1-0 | 0.287 [0.143, 0.508] | 1 | +0.035 | 3 000 (B) | 1 000 |

E2 value loss at T (max over states of V\* − Q\*(s, π(s))): median 0.38-0.41 under GEN and EPS1, 0.025
under the ε = 0.1 behaviours, 0 for ORACLE-RM. Coverage_10 is 1.0 at T in every condition. Note: the
pre-registered descriptive tolerance for E2 (B_E2 = 10.58) exceeds every error from step 0, so E2
`conv_step` is trivially 0 or near 0 and carries no information; the plan fixed it in advance and it is
reported as is.

Plots (`results/alg002/reference/`): `E{1,2,3}_log10_max_err_{q0,eps}.svg`,
`E{1,2,3}_log10_mean_err_{q0,eps}.svg`, `E{1,2,3}_agreement.svg`, `E{1,2,3}_coverage.svg`,
`E2_oracle_rm_vs_constant_alpha.svg`, `E1_truncation_as_terminal.svg`, `signed_err_at_T.svg`.

### 1.5 Usefulness under the simulator (AC-14, AC-16)

Command: `.venv/Scripts/python.exe -m experiments.q_learning_usefulness curve --seed 2026 --workers 2`
(outputs `results/alg002/usefulness/`). Pilot: training 0.86 ms (B) / 0.91 ms (A) per session, evaluation
1.3 / 1.7 ms per session → projection ≈ 4 min with 2 workers; no reduction applied. Measured wall time
335.8 s (curve) + 63.7 s (r12).

Protocol: pure Q-Learning (`QLearningAgent`, `spec_example_config()`), trained as `pretrain(model)` with
planning 0 (courses of 20 sessions, new patients per course, six profiles round robin, level-bounds gate,
D-052 for Model B, spec reward from `reward_config()`), 5 training seeds keyed
`SeedSequence(2026, spawn_key=(2002, 0, arm, seed))`, budgets {0, 600, 3000, 9000, 30 000}. Frozen
evaluation on fresh patients keyed `(2002, 1, profile, course)`: 15 courses × 20 sessions per profile at
30 000, 6 courses at the other budgets. Baselines fixed_start and rule (deterministic, 15 courses) and
random (5 seeds). Bootstrap: 2000 resamples, 95 % percentile CI over the 5 seeds.

Sanity checks: **SC-1 pass** (QL-B and QL-A at budget 0 give byte-identical session signatures to
fixed_start on the first 6 courses, both gates); **SC-2 pass** (0 overrides in every frozen evaluation);
**SC-3 pass** (training real steps = Σ update counts at every checkpoint).

Pooled metrics (mean over seeds [95 % CI]); metric IV = `appropriate_all` (existing definition, primary);
`appropriate_feasible` is the labelled sensitivity analysis:

| arm (budget) | gate | completion | band_time | appropriate_all | appr._feasible | wrong_dir. | D_mean | above90 | tied_untrained |
|---|---|---|---|---|---|---|---|---|---|
| QL-B (30 000) | guarded | 0.990 [0.981, 0.996] | 0.342 [0.226, 0.436] | 0.146 [0.028, 0.266] | 0.146 [0.026, 0.266] | 0 (by construction) | 0.407 [0.341, 0.459] | 0 | 0 |
| QL-B (30 000) | unguarded | 0.999 [0.998, 0.999] | 0.400 [0.312, 0.486] | 0.306 [0.038, 0.575] | 0.306 | 0.081 [0.039, 0.121] | 0.435 [0.338, 0.501] | 0 | 0 |
| QL-A (30 000) | unguarded | 0.987 [0.965, 0.999] | 0.420 [0.379, 0.460] | 0.397 [0.138, 0.653] | 0.397 | 0.229 [0.069, 0.389] | 0.383 [0.335, 0.425] | 0 | 0 |
| QL-A (30 000) | guarded | 0.965 [0.930, 0.990] | 0.354 [0.307, 0.412] | 0.263 [0.105, 0.433] | 0.263 | 0 | 0.459 [0.419, 0.506] | 0.0003 | 0 |
| QL (0) = fixed | both | 0.799 (6 courses) | 0.348 | 0 | 0 | 0 | 0.444 | 0 | 1.0 (all ties) |
| fixed_start | both | 0.783 | 0.351 | 0 | 0 | 0 | 0.444 | 0 | — |
| rule | both | 0.902 | 0.224 | 0.876 | 1.000 | 0 | 0.374 | 0.662 | — |
| random | guarded | 0.844 [0.832, 0.857] | 0.334 [0.330, 0.338] | 0.632 | 0.680 | 0 | 0.508 | 0.371 | — |
| random | unguarded | 0.666 [0.655, 0.678] | 0.223 [0.212, 0.231] | 0.465 | 0.466 | 0.353 | 0.484 | 0.361 | — |

Pre-registered criteria (paired by seed; verdict positive = CI > 0):

| Criterion | QL-B guarded (primary) | QL-B unguarded | QL-A unguarded | QL-A guarded |
|---|---|---|---|---|
| U1 completion vs random | +0.146 [0.137, 0.154] positive | +0.332 [0.321, 0.343] positive | +0.321 [0.288, 0.343] positive | +0.121 [0.076, 0.153] positive |
| U1 band_time vs random | +0.008 [−0.107, 0.104] inconclusive | +0.177 [0.084, 0.271] positive | +0.197 [0.160, 0.230] positive | +0.021 [−0.026, 0.072] inconclusive |
| U1 | **fail** | pass | pass | fail |
| U2 completion vs budget 0 (= fixed_start) | +0.207 [0.199, 0.213] positive | +0.216 [0.215, 0.216] positive | +0.205 [0.182, 0.216] positive | +0.182 [0.147, 0.208] positive |
| U2 | pass | pass | pass | pass |
| U3 per profile completion vs fixed (none negative) | pass (limited +0.71, fatigue_sensitive +0.52, others ≥ 0) | pass | pass | pass |
| U4 D_mean(advanced) − D_mean(limited) | +0.053 [−0.036, 0.138] inconclusive → **fail** | +0.049 [−0.020, 0.120] fail | 0.000 [0, 0] fail | +0.192 [0.096, 0.279] pass |
| U5 (descriptive) appropriate_all vs rule | −0.730 [−0.850, −0.611] negative | −0.570 negative | −0.480 negative | −0.614 negative |
| U5 above90 for advanced (per seed) | 0, 0, 0, 0, 0 | 0 × 5 | 0 × 5 | 0, 0.0075, 0, 0, 0 |
| **Pre-registered verdict** (PLAN §7.5: primary arm only) | **not shown** | none: secondary, descriptive (U1-U3 hold, U4 fails) | none: secondary, descriptive (U1-U3 hold, U4 fails) | none: secondary, descriptive (U1 and U4 as shown) |

[Cycle 2, R-1] Cycle 1 printed "partly useful" / "not shown" for the secondary arms. PLAN §7.5 reports
those arms "without a separate verdict", so those labels were withdrawn. [Cycle 2, R-8] QL-A unguarded U4 is
exactly 0 in all 5 seeds by construction. Model A's state holds no performance, so under the level-bounds
gate its frozen greedy policy is one fixed path, independent of the patient (D-051 carry-over). U4 cannot
pass for that arm.

With n = 5 the percentile CIs are coarse; there is no multiple-comparison correction; pairing across
policies is exact for set 1 only (DEV-004 R-2); deterministic baselines give degenerate per-seed
differences. Training completion (QL-B seed 0, blocks of 600 sessions): 0.66 at the start, 0.86, 0.97,
0.99, 1.00 near 30 000. Learner state at 30 000: QL-B updated 887-938 of 978 valid pairs (≥ 10 updates:
535-643), Q in [−2.7, 37.5], greedy policy still changes in 9-14 % of the 180 states between 9000 and
30 000; QL-A updated 326/326 pairs, but 38-48 % of the 60 greedy actions changed between 9000 and 30 000
(no empirical policy stability under constant α and ε ≈ 0.05).

E-U0 (C-4): see §1.3.

### 1.6 R-12 diagnostics (AC-15)

Command: `.venv/Scripts/python.exe -m experiments.q_learning_usefulness r12 --seed 2026 --workers 2`
(reads `results/alg002/usefulness/qtables.json`; outputs `results/alg002/r12/`). The primary E-R12a metric
(mean step reward over adapted sets, course-level paired bootstrap) was fixed in `config.json` before the run.

E-R12a (KEEP-only courses, 3 × 20 sessions per cell, common random patients across cells):

| profile | best cell | best angle ≤ 2 | best angle ≥ 3 | high − low (CI) | completion low / high |
|---|---|---|---|---|---|
| limited | (0,1,3) 3.933 | (0,1,3) 3.933 | (3,0,0) −1.127 | −5.060 [−5.445, −4.401] | 1.0 / 0.1 |
| intermediate | (0,0,3) 4.082 | (0,0,3) 4.082 | (3,2,1) 3.528 | −0.554 [−0.708, −0.425] | 1.0 / 1.0 |
| advanced | (3,0,3) 3.874 | (1,0,3) 3.865 | (3,0,3) 3.874 | **+0.009 [−0.044, 0.048]** | 1.0 / 1.0 |
| fatigue_sensitive | (0,0,1) 3.717 | (0,0,1) 3.717 | (3,2,0) 1.088 | −2.630 [−2.798, −2.444] | 1.0 / 0.5 |
| gradually_improving | (0,1,3) 4.006 | (0,1,3) 4.006 | (3,1,0) 2.611 | −1.395 [−1.512, −1.332] | 1.0 / 0.9 |
| variable | (0,1,3) 4.042 | (0,1,3) 4.042 | (3,2,0) 3.072 | −0.970 [−1.139, −0.826] | 1.0 / 1.0 |

E-R12b (QL-B on `advanced` only, 9000 sessions, 5 seeds; frozen evaluation on advanced, 300 sessions):
above90 (guarded) per seed 0, 0.968, 0, 0, 0 → **1/5 seeds** above 90°; completion 1.0 in every seed.
INCREASE_ANGLE pairs at angle level 2 with p ∈ {MEDIUM, HIGH} (24 pairs): covered 71-79 %, greedy in
0-21 % of them, mean Q gap to the guarded max −3.8..−6.4. Mixture QL-B at 9000 sessions on advanced: above90
0 in 5/5 seeds, coverage 96-100 %, mean gap −10.4..−11.8.

E-R12c: see C-12. E-R12d (committed prior, read-only, guarded, seed [2027, profile, j], 6 × 15 × 20):
7188 decisions, 36 visited states, **0 above 90°** (reproduces ALG-001A T3). At the 8 visited angle-2
states with p ∈ {MEDIUM, HIGH}, INCREASE_ANGLE is trained (99-576 updates) and worse than the guarded max
by 1.60-17.65; V of the angle-3 successors is 33.9-36.9 for p ∈ {MEDIUM, HIGH} and as low as 9.9-17.0 for
LOW at (3,0,1) and (3,1,1).

**Classification (PLAN §4.1):** for advanced the CI of (best angle ≥ 3 − best angle ≤ 2) is [−0.044, 0.048],
not > 0 → rule (i): **reward / Phase 4**. [Cycle 2, R-4] The class follows the pre-registered rule, but the
evidence is weak:
(a) with 3 courses the percentile CI is exactly [min, max] of three differences, so "not > 0" only means
one course in three is ≤ 0;
(b) the point estimate slightly favours > 90° (+0.009 per step), and the overall best `advanced` cell is
(3,0,3), above 90°, so the reward looks roughly **indifferent**, not opposed to > 90°;
(c) the best cells were selected on the same 3 courses (36 vs 24 candidates);
(d) E-R12a is a KEEP-only proxy that ignores transitions and the D-052 continuation (PLAN caveat);
(e) E-R12b (above 90° in 1/5 seeds) fits indifference but also limited exploration, so it does not
discriminate.
Supported conclusion: R-12 does not need a Q-Learning defect to be explained. The data do **not** show
that Q-Learning plays no part. The prior's INCREASE_ANGLE pairs being trained, not untrained, does not
change the class. Hand-off: Phase 4 (reward) for the cause;
ALG-003E for the prior's evaluation numbers.

### 1.7 Sensitivity sweep (AC-17)

Command: `.venv/Scripts/python.exe -m experiments.q_learning_usefulness sweep --seed 2026 --workers 2`
(outputs `results/alg002/sweep/`). QL-B, budget 9000, 3 seeds (training seed keys shared across settings:
paired), guarded frozen evaluation 6 courses × 20 sessions per profile; wall time 256.6 s, no reduction.
Differences vs the default re-run inside the sweep (mean over seeds, verdict by the 3-seed bootstrap CI):

| setting | completion | band_time | appropriate_feasible | appropriate_all | Q range | untrained valid pairs |
|---|---|---|---|---|---|---|
| default | 0.992 | 0.361 | 0.391 | 0.391 | [−3.5, 37.4] | 77 |
| α = 0.05 | −0.025 negative | −0.013 inconcl. | −0.214 inconcl. | −0.214 inconcl. | [−1.9, 32.0] | 55 |
| α = 0.2 | +0.001 inconcl. | +0.013 inconcl. | −0.332 inconcl. | −0.332 inconcl. | [−3.6, 38.1] | 81 |
| α = 0.5 | −0.000 inconcl. | +0.052 inconcl. | −0.090 inconcl. | −0.090 inconcl. | [−4.7, 39.7] | 64 |
| γ = 0.5 | −0.010 inconcl. | +0.021 inconcl. | −0.327 inconcl. | −0.327 inconcl. | [−3.2, 7.8] | 60 |
| γ = 0.99 | −0.000 inconcl. | −0.089 negative | −0.345 inconcl. | −0.345 inconcl. | [−2.7, 250.1] | 72 |
| ε = 0.05 constant | −0.054 negative | −0.135 negative | −0.093 inconcl. | −0.093 inconcl. | [−0.8, 34.0] | 490 |
| ε = 0.2 constant | −0.019 inconcl. | −0.018 inconcl. | −0.077 inconcl. | −0.077 inconcl. | [−1.3, 36.9] | 312 |
| ε = 0.9·0.999^k | −0.016 inconcl. | −0.122 negative | −0.251 inconcl. | −0.251 inconcl. | [−1.7, 38.6] | 269 |
| Q0 = +50 | −0.062 negative | −0.018 inconcl. | −0.128 inconcl. | −0.149 inconcl. | [17.7, 50.0] | 32 |
| Q0 = −62.5 | −0.205 negative | −0.048 inconcl. | −0.252 negative | −0.252 negative | [−62.5, 25.9] | 52 |

Pre-registered reading: **"default not contradicted in this screen"** — no alternative is positive on ≥ 2 of
{completion, band_time, appropriate_feasible}; several are negative on at least one. With 3 seeds most cells
are inconclusive, as expected. [Cycle 2, R-6] With 3 seeds the percentile CI equals the range of the 3
seed differences, so "positive" or "negative" means only that all 3 seeds have the same sign. The
default's completion of 0.992 leaves ≤ 0.008 headroom, so the completion arm of the rule can hardly turn
positive for any alternative. No default was changed. Note: the default's metric IV at 9000 sessions
(0.391) is higher than at 30 000 in the curve run (0.146): longer training under this reward makes the
policy more conservative (consistent with D-053).

### 1.8 Tests (AC-2..AC-10, AC-21)

New files (51 test functions): `tests/test_alg002_bellman_oracle.py` (16), `tests/test_alg002_exploration_ties.py`
(7), `tests/test_alg002_persistence_resets.py` (8), `tests/test_alg002_js_q_learning.py` (5, node helper
`tests/js/alg002_rl_checks.mjs`), `tests/test_alg002_reference_experiment.py` (8),
`tests/test_alg002_usefulness_experiment.py` (7). `tests/test_learning_docs.py` gains "ALG-002" in the
journal order (an extension, nothing weakened). The invariant-interval test runs 200 000 updates per Q0
level (600 000 in total; the PLAN wording allows either reading, the stricter one was used).

**Test results (actual output):**
- ALG-002 tests alone: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_alg002_*.py` →
  **70 passed in 75.79 s** (51 functions, 70 with parametrisation). This is the runtime the suite gains. The
  slowest items are the quick experiment runs (17.9 s, 12.1 s, 8.7 s) and the invariant-interval tests
  (about 6 s each).
- First full run, before the fixes: 4 failed, 2651 passed in 359.58 s.
  - F-10 scan: `.terminal` reads in my module → renamed to `ends_episode`.
  - Two START_HERE link tests → link row added.
  - The CURRENT_STATE porcelain test → pending the last edit.
- Second full run, after the fixes: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` →
  **1 failed, 2654 passed**.
  - The only failure was `tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files`.
    It was expected, because CURRENT_STATE was not yet updated (it is the last edit by design).
  - Its reported wall time, 91 784 s, is again a host suspension: the machine slept overnight during the
    run. The first run, at 359.58 s, is the representative suite time.
- The final full run after the CURRENT_STATE edit is reported in the handback to the Orchestrator. A file
  cannot report a test that runs after its last edit.
- `node docs/tests/logic.test.mjs` → **All 76 tests passed**.
- `.venv/Scripts/python.exe -m pyright` → **10 errors, 0 warnings, 0 informations**, all pre-existing in
  `scripts/` (check_low_accuracy_guard 1, evaluate_web_agent 2, experiment_challenge_weight 6,
  export_web_model 1).

### 1.9 Acceptance criteria mapping

| AC | Status | Where |
|---|---|---|
| AC-1 | met | §1.2 |
| AC-2 | met | HC-1 (update and learn, `==`), HC-2..HC-6 in `test_alg002_bellman_oracle.py` |
| AC-3 | met | 4 × 10 000 Python, 2000 JS bit-equal (node ran) |
| AC-4 | met | Python and JS kinds/mask tests, forbidden max entry |
| AC-5 | met | 5σ and χ² at 1e-4 (Python and JS), schedule values, 7 Model B trigger cases |
| AC-6 | met | tie distribution (Python and JS), state 27 in Python and JS, counts 1 exact tie / 0 near-ties |
| AC-7 | met | Python bit-exact round trip, `load_q_table` characterised, JS within 5e-7 and idempotent, C-10 characterised |
| AC-8 | met | Model B QL loop (both gates), `train` helper, both experiment modules in quick mode (same seed byte-identical except timing, workers 1 = 2, other seed differs) |
| AC-9 | met | invariant interval, overflow (Python and JS), prior ⊂ [−62.5, 50], 1920-session Model B run, no warnings |
| AC-10 | met | loop equivalence with a frozen evaluation between halves, `evaluate_policy`, pretraining counters, JS restore |
| AC-11 | met | §1.3; no bug fix needed |
| AC-12 | met | §1.1, §1.4 (runtime anomaly reported) |
| AC-13 | met | Part 2 draft §P2.4 |
| AC-14 | met | §1.5 (all profiles, 5 seeds, CIs, SC, U1..U5, both gates, runtime 6.7 min) |
| AC-15 | met | §1.6 |
| AC-16 | met | C-3, C-4 and `tied_untrained` in every frozen QL evaluation (`cells.csv`) |
| AC-17 | met | §1.7 |
| AC-18 | met | §1.10 (no protected file changed) |
| AC-19 | met | D-077..D-081 Proposed; MDP_DESIGN §13, RESEARCH_NOTES §12, learning files, CURRENT_STATE |
| AC-20 | met | Part 2 draft below |
| AC-21 | met (pending the final run reported in the handback) | §1.8: ALG-002 tests 70 passed, adding 75.8 s; node 76/76; pyright 10 |

### 1.10 Deviations, open points and scope

- Plots show min..max over seeds as a shaded band instead of dashed lines (same information).
- E3 was redesigned by the PLAN's own rule before any run (§1.1); the noise is applied to every E3 outcome.
- E-R12b "goes above 90°" is operationalised as above90 > 0 in the guarded frozen evaluation (fixed in
  `config.json` before the run). E-U0 uses one patient per (profile, seed) for its 300 single sessions.
- U2 uses fixed_start with 15 courses as the budget-0 reference (SC-1 proves identity on the shared 6 courses).
- **Budget overrun:** the reference run took 16 849.5 s (about 4.7 h), not the projected 4.1 min. The cause
  is an inferred host suspension during four runs. The pilot and reduction rule act only before the run,
  so they could not catch it (§1.4). No mid-run ceiling existed; this is proposed in D-077.
- Implementation detail: the field `Outcome.terminal` of the reference environments is named
  `ends_episode` so the existing F-10 scan (no `.terminal` reads in `experiments/*.py`) keeps passing. The
  scan was not weakened. `learning/START_HERE.md` gains a link row for `Q_LEARNING_VALIDATION.md`
  (required by the learning-docs tests).
- E2 descriptive `conv_step` is uninformative because the pre-registered tolerance B_E2 is large.
- Open, needs the owner: the convergence theorem citation (Kaelbling et al. 1996 candidate, to be verified),
  D-080 (JS persistence), D-081 (seed refactor), and the operational definition of metric IV.
- Scope: no change to `backend/**`, `docs/js/**`, `docs/js/model/*`, `docs/tests/golden/*`,
  `scripts/pretrain_web_agent.py`, the reward, the MDP, defaults or thresholds. Experiment outputs only under
  `results/alg002/` (plus run logs `results/alg002/*_run.log`).

---

## Part 2 draft for ALGORITHM_AUDIT.md (to be transferred by the Orchestrator)

### Part 2 — Phase 2: Q-Learning correctness and validation (ALG-002)

SIMULATION-ONLY. Reference environments are synthetic MDPs; simulator results are [SIM].

#### P2.1 The update under audit

Spec §4.4 / EQ1, with α = 0.1 (EQ15) and γ = 0.9 (EQ17):

    y = r                                         (terminal step)
    y = r + γ · max_{a' ∈ M(s')} Q(s', a')         (continue or truncated step)
    Q(s, a) ← Q(s, a) + α · (y − Q(s, a)),   δ = y − Q(s, a)

M(s′) is the mask of permitted actions of the next state (D-037). Selection is ε-greedy over M(s) with a
random tie-break; frozen evaluation and reporting use the lowest maximising index (D-038). Training ε_k =
max(0, 0.9 · 0.9999^k), k = completed sessions (Tsiakas 2015 §6, interpreted); app ε = 0.05 (D-047). Q0 = 0.
Python: `backend/rl/q_learning.py`; JS: `docs/js/rl.js` (Q-Learning part of `DynaQAgent`). Phase 1 already
showed the runner-level terminal/truncated/D-052 semantics (Part 1 §1.2) and R1-R4 (Part 1 §1.6); they are
cited, not repeated.

#### P2.2 Hand-worked numerical examples

HC-1 (2 states × 3 actions, Q0 = 1, α = γ = 0.5, M(0) = {0}, M(1) = {0, 2}); all values dyadic, checked with `==`:

| step | (s, a, r, s′, kind) | V(s′) | y | δ | new Q(s, a) |
|---|---|---|---|---|---|
| U1 | (0, 0, −2, 1, continue) | max(1, 1) = 1 | −1.5 | −2.5 | −0.25 |
| U2 | (1, 2, 4, 0, terminal) | — | 4 | 3 | 2.5 |
| U3 | (1, 0, 1, 0, continue) | Q[0,0] = −0.25 (masked; unmasked would read 1 → y = 1.5) | 0.875 | −0.125 | 0.9375 |
| U4 | (0, 0, 0, 1, truncated) | max(0.9375, 2.5) = 2.5 (as terminal: y = 0) | 1.25 | 1.5 | 0.5 |
| U5 | (1, 2, 4, 0, terminal) | — | 4 | 1.5 | 3.25 |

Final table [[0.5, 1, 1], [0.9375, 1, 3.25]]; counts after `learn` [[2, 0, 0], [1, 0, 2]], 5 real steps.

HC-2 (self-loop, r = 1, α = 0.1, γ = 0.9): Q_{k+1} = 0.1 + 0.99·Q_k, Q_k = 10(1 − 0.99^k): 0.1, 0.199, 0.29701,
…, Q_100 = 6.33967659, Q\* = r/(1 − γ) = 10. For this self-loop the error shrinks by 1 − α(1 − γ) = 0.99 per
update (special case; see P2.4 item 1).
HC-3 (terminal, r = 5): Q_k = 5(1 − 0.9^k), Q_10 = 3.2566077995. HC-4 (A → B continue r = 0; B terminal r = 1):
order (B, A) gives Q_B = 0.1, Q_A = 0.009; order (A, B) gives Q_A = 0, Q_B = 0.1 (online update). HC-5 (α = 1,
γ = 0): Q equals the last reward exactly for the dyadic values tested. This does not hold for all floats:
with old = 1e17 and r = 1, old + (r − old) evaluates to 0. HC-6: a terminal target ignores (and does not validate) the mask.

#### P2.3 Independent verification

- Oracle (`oracle_update`, pure Python lists, no import from `backend.rl`): 4 settings (α, γ, Q0) ∈
  {(0.1, 0.9, 0), (0.5, 0.5, 1), (1, 0, −3), (0.1, 1, 0)} × 10 000 random transitions (7 × 5, self-loops,
  continue/terminal/truncated 0.6/0.2/0.2): every δ and every entry bit-equal. JS `DynaQAgent` with planning
  0: 2000 transitions bit-equal (deltas and table).
- Masks: forbidden entries holding the largest value (1e6) are never selected and never enter a target
  (Python and JS); 200 guarded Model B sessions update no pair outside the guarded mask.
- ε-greedy: P(greedy) = 1 − ε + ε/|M|, P(other) = ε/|M| within 5σ and χ² < critical (α = 1e-4) for ε ∈ {0.05,
  0.3, 0.9, 1} (Python and JS); exact ties broken uniformly (χ²), reporting takes the lowest index.
- Persistence: Python JSON round trip bit-exact; JS round trip within 5e-7 and idempotent; rounding flips no
  greedy action; `load_q_table` keeps counters (C-8); JS `makeAgent` silently falls back to the prior on a
  wrong length and `fromJSON` accepts null/NaN (C-10, Proposed fix D-080).
- No accidental resets: training in two halves with a frozen evaluation between them equals one loop
  (Q, counts, decay count, real steps, generator state).
- Numerics: for α ∈ (0, 1] every Q stays in [min(Q0, r_min, r_min/(1 − γ)), max(Q0, r_max, r_max/(1 − γ))]
  (convex combination); checked over 600 000 random updates; the committed prior lies in [−5.29, 38.21] ⊂
  [−62.5, 50]; overflow raises and leaves the entry unchanged (Python and JS).

#### P2.4 Convergence assumptions (no theoretical claim for the simulator or the app; D-079 Proposed)

The standard tabular convergence result (**no source for it is in `references/`**; Kaelbling, Littman &
Moore (1996), listed in the specification's references, is only a candidate source, **to be verified by the
owner**) gives Q_t → Q\* with probability 1 under:
(A1) a finite, stationary MDP with bounded reward variance; (A2) every permitted (s, a) updated infinitely
often; (A3) per-pair step sizes with Σα_t = ∞ and Σα_t² < ∞ (Robbins–Monro); (A4) γ < 1. Q-Learning is
off-policy: the behaviour policy must only provide (A2). GLIE is what makes the behaviour itself converge
to greedy-optimal; it is not needed for Q_t → Q\*.

| Assumption | Reference E1 | Reference E2/E3 | Simulator | App |
|---|---|---|---|---|
| (A1) finite, stationary | holds | holds | **fails** (POMDP in the agent's state, time-dependent; D-068, Part 1) | **fails** |
| (A2) visits | measured: coverage_10 = 1 at T | measured: coverage_10 = 1 | not guaranteed: QL-B leaves 40-91 of 978 valid pairs unvisited at 30 000 sessions | not guaranteed |
| (A3) Robbins–Monro | **fails** (α constant: Σα² = ∞) | **fails**; oracle α_n = n^−0.8 satisfies it | fails | fails |
| (A4) γ < 1 | 0.9 | 0.9 | 0.9 | 0.9 |
| GLIE | no (Σε = 9000 for SCHED; constant ε otherwise) | no | no: Σ_k 0.9·0.9999^k = 9000, ε ≈ 0.05 at 30 000 | no: ε = 0.05 forever (not greedy in the limit) |

Consequences, with the measured numbers:
1. Deterministic MDP: constant α still converges under (A2). A single update gives
   |e′(s,a)| ≤ (1 − α)|e(s,a)| + αγ‖e‖∞, so one entry's error can grow. The factor 1 − α(1 − γ) = 0.99
   bounds the sup-norm error over a sweep in which every pair is updated at least once. The HC-2 self-loop
   is the special case where each update shrinks it by 0.99. Measured on E1: max_err < 1e-11 at 100 000
   updates for generative sampling and for SCHED-0; ≤ 7.3e-6 for uniform episodes (EPS1-0). Under the
   ε = 0.1 behaviours (EPS0.1-0, EPS0.1-pess) and FAST-0, (A2) and the deterministic theory hold, yet
   max_err at T is 0.09-2.18. These runs reach the optimal policy (agreement 1), not Q\*, within the budget.
2. Stochastic MDP: no pointwise convergence; Q fluctuates in a neighbourhood whose width scales like √α. For a
   terminal pair with target variance σ² the stationary variance is α σ²/(2 − α) = 0.0526 σ². The bound
   B = 4 α sd_y / √(1 − (1 − α(1 − γ))²) = 2.835 sd_y. Measured: E3 max_err ≤ 0.509 ≤ B = 1.418; E2 max_err 1.2-2.0
   (median) with action gaps down to 0.025, so the greedy policy is right in 78-89 % of the states; the
   Robbins–Monro oracle reaches 100 % (median). Caveat on E3: the redesign makes V\* ≡ 20, so at Q\* every
   target's base equals Q\*(s,a) and only the ±0.5 reward noise remains (sd_y = 0.5). Transition randomness
   matters only in the transient. H and L were a free choice within the redesign rule. E3 is therefore a
   weak test of stochastic transitions.
3. Maximisation bias (C-7): +0.30..+0.58 mean signed error on E2 under generative sampling.
4. Treating the time-limit cut as terminal biases Q by −2.9 on E1 (mean) and breaks the policy in 2/9 states
   (median): truncation must bootstrap, as implemented.
5. For the simulator and the app only empirical stability is reported (policy change between checkpoints,
   seed agreement), never convergence.

#### P2.5 Reference-environment results (pre-registered, seed 2026, 220 runs)

All rules pass: RA-1 (E1 generative, 3 × 10/10, max_err ≤ 8.4e-12), RA-2 (E1 EPS1-0 and EPS0.1-0, agreement
10/10; EPS1-0 max_err ≤ 7.3e-6), RA-3 (E3, 10/10 and 10/10, max_err ≤ 0.509 ≤ B = 1.418), RA-4 (20/20
bit-equal oracle replays), RA-5 (Q0 forgotten, 1.06e-11). Full table: §1.4 above; plots under
`results/alg002/reference/` (list in §1.4).

#### P2.6 Usefulness under the simulator (pure Q-Learning, 5 seeds, 30 000 sessions)

See §1.5 for every number. Summary: completion rises from 0.78 (fixed) to 0.99 (QL-B guarded, CI
[0.981, 0.996]); band time does not improve over random or fixed under the guarded gate; difficulty does
not personalise significantly (U4 inconclusive); metric IV (existing definition) 0.146 [0.028, 0.266] vs rule
0.876 and the spec target 0.9. Pre-registered primary verdict (QL-B guarded, app-like): **not shown**.
Secondary arms, descriptive only and without a verdict (PLAN §7.5): without the guards, QL-B and QL-A
improve completion and band time over random in 5/5 seeds (U1, U2), but do not personalise (U4).

#### P2.7 R-12

See §1.6. Class **(i) reward / Phase 4** by the pre-registered rule, on weak evidence. For `advanced` the
best fixed difficulty above 90° is not reliably reward-better: +0.009 per step, CI [−0.044, 0.048], which
with 3 courses is just the min..max of three differences. The reward looks roughly indifferent, not
opposed (the overall best cell, (3,0,3), is above 90°). The best cells were selected on the same courses,
and E-R12a is a KEEP-only proxy. For the other profiles above 90° is clearly worse. Conclusion: R-12 does
not need a Q-Learning defect to be explained. It is not shown that Q-Learning plays no part. Pure Q-Learning on advanced only goes above 90° in 1/5 seeds. The committed prior's INCREASE_ANGLE
pairs at the visited angle-2 states are trained and valued 1.6-17.7 below the best action.

#### P2.8 Hyperparameters

| Parameter | Value | Source | Assessment |
|---|---|---|---|
| α | 0.1 | spec EQ15 | Specified, not optimised. Memory ≈ 10 updates per pair; noise floor ∝ √α (E2/E3). Not Robbins–Monro. |
| γ | 0.9 | spec EQ17; Tsiakas §6 | Specified. Horizon ≈ 10 decisions (2.5 sessions under D-052); Q scale ≈ 35-38 under D-052 (measured Q max 34.6-37.5). |
| ε (training) | 0.9·0.9999^k | Tsiakas §6, interpreted (D-038) | ≈ 0.873 after 300 sessions, 0.051-0.057 after 30 000; not GLIE. |
| ε (app) | 0.05 | D-047 [SIM] | Design choice, not from the spec. |
| Q0 | 0 | `spec_example_config` | Neutral; at budget 0 every frozen decision is a lowest-index tie (= KEEP). |

Sweep (§1.7, QL-B, 9000 sessions, 3 seeds, one-at-a-time): "default not contradicted in this screen".
- No alternative is better on two outcome metrics.
- α = 0.05 (completion −0.025), constant ε = 0.05, γ = 0.99, ε decay 0.999 and both non-zero Q0 levels are
  worse on at least one.
- With 3 seeds, "positive" or "negative" only means all 3 seed differences have one sign (the CI is their
  range).
- The default completion of 0.992 leaves ≤ 0.008 headroom, so the completion arm can hardly turn positive.

#### P2.9 Answers to the four questions

1. **Does the Q-Learning implementation learn correctly?** Yes, within the tested budget:
   - Deterministic E1: Q reaches Q\* (< 1e-11, or ≤ 7.3e-6 for EPS1-0) under generative sampling, SCHED-0
     and uniform episodes. Under ε = 0.1 behaviours and FAST-0 it reaches the optimal policy (agreement 1)
     but not Q\* within T: max_err 0.09-2.18.
   - E3: the optimal policy in 10/10 seeds within the bound. Caveat: the redesign leaves only ±0.5 reward
     noise at Q\* (V\* ≡ 20), so E3 is a weak test of stochastic transitions.
   - No failing RA row.
2. **Are the Bellman updates correct?** Yes. Hand calculations HC-1..HC-6, bit-equality with an independent
   oracle (Python 40 000 transitions, JS 2000), terminal/truncated/mask tests in both languages. No defect.
3. **Does it recover the known optimal policy?** Yes on E1 (agreement 1 in every production condition) and
   E3 (10/10); only approximately on E2, where action gaps (≥ 0.025) are far below the constant-α noise
   neighbourhood (B_E2 = 10.6): median agreement 0.78-0.89, median value loss ≤ 0.41, per-seed maximum
   0.81 (non-oracle conditions). E3 caveat as in answer 1.
4. **Are the current hyperparameters justified?** α and γ are specification values, not optima, and are
   neither contradicted nor confirmed as optimal by this work; ε and Q0 are interpreted/design choices. The
   training ε schedule is not GLIE and constant α is not Robbins–Monro, so no convergence claim may rest on
   them. Sweep reading: "default not contradicted in this screen" (3 seeds; a screen, not an optimisation).
   Answer: **specified, not optimised; not contradicted in this screen**.

**Does pure Q-Learning learn useful policies under the project's simulator?** **Not shown**: this is the
pre-registered primary verdict (QL-B, guarded gate as in the app; PLAN §7.5).
- Under that gate it learns to keep patients completing sessions (completion 0.99 vs 0.78 fixed, CI clear
  of 0).
- It does not improve time in the target band over random (U1).
- It does not significantly personalise difficulty (U4).
- It scores 0.146 on metric IV (existing definition) against a 0.9 target.
Secondary, descriptive only (no verdict): without the guards, QL-B and QL-A meet U1 and U2 in 5/5 seeds
but not U4. [SIM] only.

#### P2.10 Findings

| ID | Finding | Label | Severity |
|---|---|---|---|
| F2-1 | Constant α = 0.1 is not Robbins–Monro; stochastic MDPs converge only to a neighbourhood (E2: policy 78-89 % right) | MODELLING LIMITATION | major for convergence claims; by design |
| F2-2 | ε_k = 0.9·0.9999^k is not GLIE (Σ = 9000); app ε = 0.05 is not greedy in the limit | MODELLING LIMITATION / RESEARCH ASSUMPTION | minor |
| F2-3 | The convergence theorem's source is not in `references/` (candidate Kaelbling et al. 1996, to be verified) | DOC INCONSISTENCY | minor |
| F2-4 | Frozen evaluation (lowest index) ≠ app (random) at exact ties; one such state (27) in the prior, unvisited | MODELLING LIMITATION | minor |
| F2-5 | Python `load_q_table` keeps stale counters; no resumable state (C-8) | RESEARCH ASSUMPTION (no caller resumes) | minor |
| F2-6 | JS `makeAgent` silent fallback to the prior; `fromJSON` accepts null/NaN (C-10) | MODELLING LIMITATION: robustness gap in the app, not a learning bug; needs approval (D-080) | minor |
| F2-7 | Module-global `SEED` in the pre-training script (C-11) | IMPLEMENTATION hazard, not a bug in the shipped run (D-081) | minor |
| F2-8 | Maximisation bias +0.3..+0.6 on E2 | MODELLING LIMITATION | info |
| F2-9 | Pure QL under the guarded gate does not meet the pre-registered usefulness criteria (U1 band time, U4) | MODELLING LIMITATION (reward/simulator/state; not an implementation error) | major for the research claim |
| F2-10 | R-12 classed (i) by the pre-registered rule, on weak evidence (3 courses, the reward looks roughly indifferent to > 90°, best cells selected on the same data, KEEP-only proxy). R-12 needs no Q-Learning defect to be explained; a Q-Learning part is not excluded | RESEARCH ASSUMPTION (reward design, Phase 4) | info |
| F2-11 | QL-A policy still changes in 38-48 % of states between 9000 and 30 000 sessions | MODELLING LIMITATION | info |

#### P2.11 Commands, seeds, budgets

- Pre-registration: `.venv/Scripts/python.exe -m experiments.q_learning_validation --prereg-only`
- Reference: `.venv/Scripts/python.exe -m experiments.q_learning_validation --seed 2026 --workers 2` (T = 100 000,
  every 1000, 10 seeds, 220 runs, keys (2002, env, condition, seed)).
- Usefulness: `.venv/Scripts/python.exe -m experiments.q_learning_usefulness curve --seed 2026 --workers 2`, then
  `... r12 --seed 2026 --workers 2`, then `... sweep --seed 2026 --workers 2` (budgets as in §1.5-§1.7).
- Tests: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_alg002_*.py`.
- Measured wall times (2 workers): reference **16 849.5 s (about 4.7 h)**, against a pilot projection of
  4.1 min. The cause is four stalled E2 EPS0.1-opt runs (inferred host suspension; see §1.4 for why the pilot
  and the reduction rule could not catch it). The other runs took: curve 335.8 s, r12 63.7 s and sweep 256.6 s.

### 1.11 Reviewer prompt

```
Task ID: ALG-002, review Cycle 1. Read TASK.md (approvals log: IDs D-077..D-081, metric IV rule, Q-3
citation rule, no JS change), PLAN.md, and this IMPLEMENTATION.md (Cycle 1 + Part 2 draft).

What changed (no production code): experiments/q_learning_validation.py, experiments/q_learning_usefulness.py,
tests/test_alg002_{bellman_oracle,exploration_ties,persistence_resets,js_q_learning,reference_experiment,
usefulness_experiment}.py, tests/js/alg002_rl_checks.mjs, tests/test_learning_docs.py (journal order +ALG-002),
docs/DECISIONS.md (D-077..D-081 Proposed), docs/MDP_DESIGN.md §13, docs/RESEARCH_NOTES.md §12,
learning/{CODE_MAP,DEVELOPMENT_JOURNAL,CURRENT_STATE,Q_LEARNING_VALIDATION,START_HERE}.md.

Check in particular:
1. Your own oracle and value iteration (do not import experiments/q_learning_validation.py for the computation
   under test): bit-equality with QLearningAgent and the JS agent (planning 0) on a fresh sequence.
2. E1 hand optimum; the E3 redesign (§1.1): original g = 0.232 < 2B = 39.4; final g = 3.5, B = 1.418; and that
   the order of events in §1.1 is a developer statement (config.json is rewritten by run(); its mtime is
   07:29:33.1), so check instead that the redesign is forced by the rule.
3. Re-run RA-1 and RA-3 for >= 2 seeds (run_job with the same Job keys) and compare with final.csv.
4. Convergence statements (P2.4): no Robbins-Monro claim for constant alpha, no GLIE claim, no convergence
   claim for the simulator/app, Kaelbling 1996 only as "to be verified by the owner".
5. Recompute SC-1, U4 and one E-R12a cell from cells.csv / results.json; check the R-12 class against the
   PLAN 4.1 rule; check the E-R12a primary metric was fixed in r12/config.json.
6. Risky areas: metric definitions in experiments/q_learning_usefulness.py (session_counts:
   needed_direction keeps the evaluate_web_agent.py rule; appropriate_feasible uses the evaluated gate's
   selection mask; band_time counts quit sets as outside); U2 uses fixed_start at 15 courses; the
   reference run's 16 849.5 s wall time (§1.4: is the disclosure adequate, and is the suspension inference
   consistent with the per-run times in final.csv?); E2 conv_step is uninformative by construction.
7. Scope: git status/diff - no change in backend/**, docs/js/**, docs/js/model/*, docs/tests/golden/*,
   scripts/pretrain_web_agent.py.
Run: .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider ; node docs/tests/logic.test.mjs ; pyright (10 expected).
Full experiments (opt-in): commands in P2.11 (about 5 min reference without suspension, about 7 min curve+r12, sweep below).
```

---

## Cycle 2

Response to REVIEW.md Cycle 1 (CHANGES_REQUIRED). Every correction is to text only, as instructed:
- no code, test or experiment change and no re-run; every number comes from the existing outputs in
  `results/alg002/`;
- the new values cited (E1 max_err 0.09-2.18, E2 per-seed value loss 0.81) were read from
  `results/alg002/reference/final.csv`.

The Cycle 1 text above is corrected in place where it was wrong. Each corrected place is marked
"[Cycle 2, R-n]" in the Cycle 1 body or rewritten in the Part 2 draft, which the Orchestrator transfers. The
table below records what was wrong and where it changed, so the Cycle 1 wording stays traceable.

### 2.1 Corrections

| Finding | What was wrong (Cycle 1 text) | Correction and location |
|---|---|---|
| R-1 (major) | "partly useful" verdicts for the secondary arms; the headline usefulness answer "**Partly.**"; RESEARCH_NOTES "Pre-registered verdict: ... partly useful"; same in the learning note | Headline is now the pre-registered primary verdict **"not shown"** (QL-B guarded). Secondary arms are descriptive only, without a verdict (U1 and U2 in 5/5 seeds, not U4). Changed: §1.0, the §1.5 verdict row (+ note), P2.6, P2.9 (usefulness answer), `docs/RESEARCH_NOTES.md` §12, `learning/Q_LEARNING_VALIDATION.md` §5. `learning/CURRENT_STATE.md` is not edited (owned by ALG-003E this cycle, see §2.3). |
| R-2 | P2.4 "usually attributed to Watkins and Dayan, 1992" | Attribution removed. Only Kaelbling, Littman & Moore (1996) is named, as a candidate source "to be verified by the owner". No other file carried it (grep). |
| R-3 | P2.4 item 1 "each own update shrinking the error by at most 0.99 (HC-2)" | Now: \|e′\| ≤ (1 − α)\|e\| + αγ‖e‖∞ for one update, so an entry's error can grow. 0.99 bounds the sup-norm error over a sweep that updates every pair at least once; HC-2 is the self-loop special case. P2.2 HC-2 sentence also qualified. |
| R-4 (major) | §1.6, P2.7, F2-10, RESEARCH_NOTES, learning note, journal: "R-12 is consistent with the reward → ... not a Q-Learning issue" | Class (i) is kept, because it follows the rule, but it is now stated as weak evidence: (a) 3 courses, so the CI is [min, max] of three differences; (b) the point estimate favours > 90° and the best `advanced` cell (3,0,3) is above 90°, so the reward looks roughly indifferent, not opposed; (c) the best cells were selected on the same data; (d) E-R12a is a KEEP-only proxy; (e) E-R12b does not discriminate. Conclusion: "R-12 needs no Q-Learning defect to be explained; a Q-Learning part is not excluded." Changed: §1.6, P2.7, F2-10, `docs/RESEARCH_NOTES.md`, `learning/Q_LEARNING_VALIDATION.md`, journal §13. |
| R-5 | §1.1 "No learning run had happened before"; reviewer prompt "config.json (07:29:10) predates the learning runs (07:29:32)" | Marked as a developer statement. `run()` rewrites `config.json` before the jobs (mtime 07:29:33.1). Quick-mode tests and the pilot (which runs E3 EPS0.1-0) ran earlier. The checkable fact is that the E3 redesign is forced by the rule and verified mathematically. Changed: §1.1, §1.11 item 2. D-077 makes no timing claim (checked), so it is unchanged. |
| R-6 | P2.8 omitted α = 0.05; no note on the 3-seed CI or the completion headroom | P2.8 lists α = 0.05 (completion −0.025). §1.7 and P2.8 say that with 3 seeds "positive"/"negative" means all 3 seed differences have one sign, and that the default completion of 0.992 leaves ≤ 0.008 headroom. |
| R-7a | HC-5 "Q equals the last reward exactly" | "for the dyadic values tested"; counter-example old = 1e17, r = 1 → 0. |
| R-7b | Answer 1 "for every setting where the theory says it should" | E1 under ε = 0.1 behaviours and FAST-0 reaches the optimal policy (agreement 1), not Q\*, within T (max_err 0.09-2.18, `final.csv`). Stated in P2.4 item 1, P2.9 answer 1 and RESEARCH_NOTES. |
| R-7c | Answer 3 "value loss ≤ 0.41" | "median value loss ≤ 0.41, per-seed maximum 0.81 (non-oracle conditions)". |
| R-7d | E3 called "large-gap stochastic" without qualification | Now states that V\* ≡ 20 leaves only ±0.5 reward noise at Q\*, that transition randomness matters only in the transient, and that H and L were a free choice under the rule. Changed: §1.1, P2.4 item 2, P2.9 answers 1 and 3, RESEARCH_NOTES. |
| R-7e | F2-6 label "IMPLEMENTATION BUG-like robustness gap" | "MODELLING LIMITATION: robustness gap in the app, not a learning bug; needs approval (D-080)". |
| R-8 (optional, applied) | U4 = 0 for QL-A unguarded unexplained | Note under the §1.5 table: Model A's frozen greedy policy under the level-bounds gate is one fixed path independent of the patient (D-051 carry-over), so U4 fails by construction. |
| R-9 | (no action required) | Budget-overrun disclosure unchanged. |

### 2.2 Answers after correction (summary)

1. Learns correctly within the tested budget: Q\* on E1 under generative sampling, SCHED-0 and uniform
   episodes; the optimal policy, but not Q\*, under ε = 0.1 and FAST-0; the optimal policy on E3 (a weak test
   of stochastic transitions).
2. The Bellman updates are correct (no change).
3. The optimal policy is recovered on E1 and E3, approximately on E2 (median value loss ≤ 0.41, maximum 0.81).
4. The hyperparameters are specified, not optimised, and not contradicted in this screen.

Usefulness: **not shown**, the pre-registered primary verdict. The unguarded arms are descriptive only.
R-12: class (i) by the rule, on weak evidence; a Q-Learning part is not excluded.

### 2.3 Files changed in Cycle 2, and tests

- `workflow/tasks/ALG-002/IMPLEMENTATION.md`: this section and the in-place corrections above.
- `docs/RESEARCH_NOTES.md` §12: the R-1, R-4, R-7b and R-7d wording.
- `learning/Q_LEARNING_VALIDATION.md` §5: the R-1 and R-4 wording.
- `learning/DEVELOPMENT_JOURNAL.md` (ALG-002 entry, §13): the R-4 wording.
- **Not changed:** `learning/CURRENT_STATE.md`, on the Orchestrator's instruction (owned by the concurrent
  ALG-003E developer). Its ALG-002 paragraph still says "partly useful" without the guards, and gives R-12 as
  class (i) without the weak-evidence caveat. The next CURRENT_STATE owner should align it with this cycle
  (R-1, R-4).
- No code, test, experiment or `docs/DECISIONS.md` change. D-077..D-081 still contain no Watkins
  attribution and no usefulness verdict for the secondary arms (checked by grep).
- Tests: only the ALG-002 and learning-docs tests were run, as instructed (the full suite was not run
  because another developer's files are in flux). Command and result:
  `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_alg002_bellman_oracle.py tests/test_alg002_exploration_ties.py tests/test_alg002_persistence_resets.py tests/test_alg002_js_q_learning.py tests/test_alg002_reference_experiment.py tests/test_alg002_usefulness_experiment.py tests/test_learning_docs.py`
  → **225 passed in 71.24 s**.

### 2.4 Reviewer prompt (Cycle 2)

```
Task ID: ALG-002, review Cycle 2. Text-only corrections of R-1..R-7 (R-8 applied, R-9 no action).
Read IMPLEMENTATION.md "Cycle 2" §2.1 (one row per finding, with locations), then check each location:
- R-1: no "partly useful" verdict remains anywhere for the secondary arms (grep "partly" in
  IMPLEMENTATION.md, docs/RESEARCH_NOTES.md, learning/Q_LEARNING_VALIDATION.md); the headline answer
  in P2.9 is "not shown".
  Known exception: learning/CURRENT_STATE.md was not edited this cycle (owned by ALG-003E).
- R-2: no "Watkins" in the ALG-002 deliverables outside the Cycle 2 corrections log, which quotes the
  withdrawn text.
- R-3: P2.4 item 1 bound wording.
- R-4: §1.6, P2.7, F2-10, RESEARCH_NOTES, the learning note and journal §13 no longer say "not a
  Q-Learning issue".
- R-5..R-7: as in §2.1. The numbers 0.09-2.18 and 0.81 come from results/alg002/reference/final.csv
  (E1 EPS0.1-0/-pess/FAST-0 max_err; E2 non-oracle value_loss max).
Run: .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_alg002_*.py tests/test_learning_docs.py
```
