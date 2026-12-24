# ALG-003E: Implementation Report

Author: Developer

## Cycle 1: 2026-12-22 to 2026-12-23

> SIMULATION-ONLY `[SIM]`. No number here is clinical. No default, reward, guard, metric definition,
> profile value, `docs/js/**` file, golden file or prior was changed.

### Changes

| Path | Change | Reason |
|------|--------|--------|
| `experiments/root_causes.py` | new (≈ 1,910 lines) | E0-E8, metric functions, replicated training loop, pre-registration, pilot, stop rule, watchdog, analysis, CLI |
| `experiments/profile_audit.py` | new (≈ 770 lines) | parameter table from `get_profile`, exact-kernel maps, 15 claim checks, the exact one-step reward used by E3, CLI |
| `tests/test_alg003e_root_causes.py` | new (20 test functions) | AC-4, AC-5, M1-M5, sensitivity variants, prior read-only, `--help`, deterministic `--quick` |
| `tests/test_alg003e_profile_audit.py` | new (9 test functions) | AC-13, kernel checks, vectorised set equal to the real simulator, angle invariance, claims |
| `tests/test_cli_console_encoding.py` | `root_causes`, `profile_audit` added to `EXPERIMENT_MODULES` | PLAN §6.2 (the test enumerates CLIs) |
| `docs/EVALUATION_ROOT_CAUSES.md` | new | propositions, results, attribution table, answers (AC-12) |
| `docs/PROFILE_AUDIT.md` | new | 13 × 6 table, claim results, findings (AC-13, AC-14) |
| `docs/WEB_AGENT_EVALUATION.md` | one appended section "Root-cause analysis (ALG-003E)" | AC-15 |
| `docs/RESEARCH_NOTES.md` | one pointer line in §6 (after l.109) | PLAN §6.2 |
| `docs/DECISIONS.md` | D-090, D-091, D-092 appended (Proposed) | AC-16 |
| `learning/CODE_MAP.md` | cards 2.23, 2.24 and two rows in the test map | CLAUDE.md §7 |
| `learning/DEVELOPMENT_JOURNAL.md` | ALG-003E entry (13 subsections) | CLAUDE.md §7 |
| `learning/CURRENT_STATE.md` | ALG-003E update, ALG-002 alignment, porcelain list | CLAUDE.md §7 (last edit) |

Outputs (git-ignored): `results/alg003e/root_causes/` and `results/alg003e/profiles/`.

### Commands, seeds and timings

- `.venv\Scripts\python.exe -m experiments.root_causes --workers 2`. It started 2026-12-22 14:43:58 and
  ended 2026-12-23 11:46:46. `main_seconds` 75,735.0. The machine was suspended for about 20.5 h inside
  two E5 runs (see Deviations). The compute time is about 1,750 s, estimated as the wall time minus the
  suspension. The pilot projection after the stop rule was 1,646.7 s.
- `.venv\Scripts\python.exe -m experiments.profile_audit` (2026-12-22 14:46:50-14:48:54): maps 19.9 s,
  claims 103.9 s, total 123.9 s.
- Seeds (PLAN §4.2), master 2026, `SeedSequence(2026, spawn_key=(family, r))`:
  - training seeds are the deployed 2026, 11, 12, 13 and 14 (family 30 was dropped by stop-rule step 1);
  - evaluation seeds are 77 (primary, key `[77, profile_index, j]`), 2027, 3879131680, 1908262885 and
    3445157469 (family 31);
  - Monte Carlo uses family 32 and the bootstrap uses family 33 (10,000 resamples).

  Families 30-33 were checked as unused by ALG-001 Cycle 2 (10-13), ALG-002 (tag 2002) and the ALG-003
  plan (family 1).
- Pre-registration was written at 2026-12-22T14:43:59 and the pilot was appended at 14:44:11. Both
  happened before any main-run job. The stop rule applied steps (1)-(4) in order, and every reduction is
  recorded in `preregistration.json` under `pilot.reductions`.
- The SHA-256 of `docs/js/model/dyna_q_prior.json` was `521d8da08ac238d9ca040b2051ffe11150427562d0039d3767ab2f3cf31c8518`
  before the run, after it, and again at the end of the cycle.

---

## Part 3 draft: root causes of the evaluation results (for ALGORITHM_AUDIT.md)

> **Cycle 2 note:** the passages corrected after REVIEW Cycle 1 (R-1, R-3..R-8) are replaced by the
> text in "Cycle 2 → Corrected Part 3 passages" at the end of this file. Use those passages when
> transferring Part 3. The lines marked [R-n] below are kept as Cycle 1 history only.

### 3.1 Metric as implemented (file:line)

At each logged decision t = 1..4, A_t is the accuracy of set t (`evaluate_web_agent.py` l.124) and dir is
the direction of the *executed* action (`backend/core/actions.py` l.60-71).

| Metric | Definition | Code |
|---|---|---|
| needed | A is None or A < 0.6 (easier), A ≥ 0.9 (harder) | `scripts/evaluate_web_agent.py` l.126-133 |
| appropriate | (#easier-needed with dir < 0 + #harder-needed with dir > 0) / needed | l.128, l.132, l.137 |
| wrong_direction | (#easier-needed with dir > 0 + #harder-needed with dir < 0) / needed | l.129, l.133, l.138 |
| keep-when-needed | 1 − appropriate − wrong | derived |
| completion | not first-set quit and SESSION_COMPLETED, / 300 | l.121; `pretrain_web_agent._completed` |
| difficulty | mean `difficulty_index(next_state)` | l.122, l.136 |
| "all" | unweighted mean over the six profiles | l.182-193 |

Thresholds: 0.6 = `medium_from`, 0.9 = `high_from` (`backend/core/performance.py` l.49-51). **The None
branch count is 0** (`e0.json` `accuracy_none_total`).

Threshold coupling: metric (l.126, l.130); rule D-041 (`baselines.py` l.87-89, l.119-122); guards D-048 /
D-055 (`constraints.py` l.128, l.155); Model B level (`performance.py` l.66-68). All four use the same
numbers and operators: A ≥ 0.9 means too easy and A < 0.6 means too hard.

### 3.2 Propositions with proofs

A needed decision is infeasible if no valid action exists in the needed direction. On the D-027 grid
that happens only for harder-needed at (4, 0, 3) and easier-needed at (0, 2, 0). The tests derive both
corners from `valid_actions`.

- **M1.** For the rule (plain or guarded gate), appropriate·needed = needed − infeasible and wrong = 0.
  *Proof:* the rule executes the first permitted action of the needed direction. A guard removes harder
  actions only when easier is needed (D-048, A < 0.6), and easier actions only when harder is needed
  (D-055, A ≥ 0.9). So the permitted set in the needed direction equals the valid set. If that set is
  non-empty the move is appropriate; otherwise the rule keeps. ∎ *Measured:* exact in 60 of 60 cells.
- **M2.** Guarded, every policy has wrong = 0. *Proof:* a wrong move is exactly what D-048 and D-055
  remove, and A is never None at a decision. ∎ *Measured:* 0 in every guarded cell, including a seeded
  random policy (test).
- **M3.** fixed_start always keeps, so appropriate = wrong = 0. ∎
- **M4.** The Model A numbers predate the AUD-002 B-01 fix. They are not reproducible and are excluded.
- **M5.** room(d) is the L1 distance to (4, 0, 3), and room(2, 1, 1) = 5. #harder ≤ room_start + #easier,
  so appropriate_course ≤ (room_start + E + appropriate_easier)/needed. ∎ *Measured:* the bound holds in
  2250 of 2250 courses. On advanced it is below 0.9 in every course (maximum: the rule 0.241, the prior
  0.340, R\* 0.625).

### 3.3 Results

E0 passed.
- **E0a:** 84 of 84 published cells (ensemble, rule, fixed; 6 profiles + all; 4 metrics) match to 2
  decimals.
- **E0b:** max |ΔQ| = 4.996e-7 ≤ 5e-7, and 0 of 180 states have a differing greedy guarded action.

Main numbers (original metric; 5 evaluation seeds; cluster-bootstrap 95 % CI):

| Policy | all appropriate | advanced appropriate | wrong | completion | D | SENSITIVITY S1 all |
|---|---|---|---|---|---|---|
| prior guarded (deployed) | 0.688 [0.679, 0.696] | 0.018 [0.011, 0.025] | 0 | 0.997 | 0.438 | 0.688 |
| prior unguarded | 0.738 [0.734, 0.742] | 0.148 [0.137, 0.158] | 0.108 | 0.999 | 0.485 | 0.738 |
| rule | 0.855 [0.853, 0.856] | 0.128 [0.119, 0.138] | 0 | 0.910 | 0.369 | 1.000 |
| fixed_start | 0 | 0 | 0 | 0.780 | 0.444 | 0 |
| R\* (constructed, non-deployable) | 0.906 [0.904, 0.909] | 0.440 [0.425, 0.455] | 0 | 0.921 | 0.336 | 1.000 |

Hypotheses (mechanical rules, `hypotheses.csv`):

| ID | Verdict | Evidence |
|---|---|---|
| HE-1 | holds | — |
| HE-2 | holds | — |
| HE-3 | holds | rule advanced infeasible 0.872; M5 < 0.9 in every course |
| HE-4 | holds | 0.982 joint share, n = 5661 |
| HR-a | holds | max angle gain −0.2455 over 27 cells |
| HR-b | **fails** | holds at (1,1,1) and (2,1,1); fails at (0,1,2) and (2,1,0) |
| HR-c | holds | — |
| HS-1 | holds | σ swap +0.774; A0 swap +0.004 |
| HS-2 | **fails** | part 2 |
| HS-3 | holds | 0.643 |
| HG-1 | **fails** | unguarded appropriate is higher for every profile |
| HG-2 | inconclusive | −0.138 [−0.421, 0.194], 3 seeds |
| HN-1 | holds | single ensemble |
| HN-2 | holds | single ensemble |
| HQ-1 | inconclusive | −0.305 [−0.634, 0.023] |
| HB-1 | inconclusive | 30k − 15k, +0.051 [−0.079, 0.223] |
| HT-1 | cited | — |

Other results:
- **E2:** D-055 alone produces the whole advanced drop. On advanced's guarded trajectory, the unguarded
  greedy action is easier in 88.5 % of decisions.
- **E3:** at (2,1,1) HIGH for advanced, the one-step gains are INCREASE_ANGLE −0.253,
  INCREASE_REPS −0.252 and DECREASE_ZONE +0.154. The update-weighted mixture gain of DECREASE_ZONE there
  is −0.016 to −0.129, and the prior has Q(KEEP) − Q(DECREASE_ZONE) = +0.41. The cross-check passed
  within 4 SE in 3 of 3 cells.
- **E6:** the deployed ensemble vs the mean of its members:
  - all 0.676 vs 0.518;
  - advanced 0.011 vs 0.105;
  - advanced D 0.441 vs 0.602.

  The ensemble greedy differs from the member vote in 38.3 % of states. The Dyna-Q C-12 count is 78
  pairs, 28 of them a member's greedy action but not the ensemble's.
- **E8** is cited from ALG-001 Cycle 2, guarded, all profiles:
  - Bt +0.172 [0.067, 0.242];
  - BO (oracle) −0.007 [−0.177, 0.152];
  - every advanced contrast is inconclusive.
- **ALG-002** is cited, not re-run:
  - E-R12a: advanced high − low +0.009 [−0.044, 0.048];
  - E-R12b: 1 of 5 seeds above 90°;
  - E-R12c: 152 of 978 pairs;
  - E-R12d: 7188 decisions, 0 above 90°.

### 3.4 Per-cause contribution table

| Cause | Experiment / contrast | Δ all appropriate [CI] | Δ advanced appropriate [CI] | Δ completion [CI] | Classification | Label |
|---|---|---|---|---|---|---|
| State representation | E8 cited (ALG-001 Cycle 2), E3/E5 aliasing | Bt +0.172 [0.067, 0.242]; BF, BH, BO inconclusive | all inconclusive | — | aliasing contributes mechanistically (HR-c, HS-3); representation arms mostly no measurable contribution | MODELLING LIMITATION |
| Q-Learning updates | ALG-002 (cited, under review) | — | — | — | no IMPLEMENTATION BUG found; not assessed here | — |
| Dyna-Q planning | E5 Q0 − B0 | −0.305 [−0.634, 0.023] | −0.021 [−0.058, 0.016] | +0.050 [0.019, 0.083] | no measurable contribution on appropriate; contributes to completion | — |
| Reward design | E3 + E-R12a | — | mechanism: no angle or reps gain (−0.25); zone +0.15 alone, < 0 in the mixture | — | mechanism evidence, no ablation (Phase 4) | MODELLING LIMITATION |
| Simulator assumptions | E4 σ 3 → 5 (counterfactual) | — | +0.774 [0.750, 0.798] | 0 | contributes (largest for advanced) | RESEARCH ASSUMPTION |
| Safety constraints | E2 none − both; M2 | +0.050 [0.041, 0.059] | +0.130 [0.116, 0.144] | +0.002 [0.001, 0.002] | contributes; structural for wrong = 0 | RESEARCH ASSUMPTION |
| Metric definition | E1 M1/M5 | rule = 1 − infeasible/needed | advanced ceiling < 0.9 for every policy [R-1: corrected in Cycle 2] | — | structural | MODELLING LIMITATION |
| Ensemble averaging | E6 ensemble − members | +0.158 | −0.094 | +0.051 | descriptive (one ensemble, no CI) | MODELLING LIMITATION |
| Pre-training vs runtime | E5/E7 G-train − B0 | −0.138 [−0.421, 0.194] | +0.123 [0.066, 0.193] | −0.045 [−0.083, −0.002] | advanced contributes; all no measurable contribution; 3 seeds | PROPOSED IMPROVEMENT (candidate only, not adopted) |

### 3.5 Answers

- **Does the metric unfairly favour the rule?** Structurally, yes. On five profiles the rule hits its
  ceiling by construction (M1). wrong = 0 is structural for every guarded policy (M2). On advanced the
  same metric penalises the rule through the grid corner (0.13). R\* (0.906) shows that the rule is not
  an upper bound once trajectories differ. The metric measures agreement with a threshold rule, not
  adaptation quality. **MODELLING LIMITATION**; the operational definition is DR-1 (advisor).
- **Why the rule scores 86 %.** (5 × 1.00 + 0.14)/6. Advanced reaches the hardest corner, where 86-87 %
  of its needed decisions are infeasible. S1 = 1.000.
- **Why the prior scores 68 %.** It is a macro mean. Advanced accounts for 0.165 of the 0.324 gap. On the
  other five profiles the prior keeps at 14-29 % of needed decisions; the guards and ensemble
  conservatism contribute.
- **Why advanced scores about 1 %.**
  1. Advanced is HIGH at the start with P 0.995.
  2. The reward gives no one-step gain for a harder angle or more repetitions.
  3. The state is aliased with other profiles, which provide 64-66 % of the updates, so Q(KEEP) >
     Q(DECREASE_ZONE).
  4. D-055 removes the easier moves the unguarded prior would make.
  5. Ensemble averaging drops 0.105 to 0.011.
  6. The M5 ceiling is below 0.9 for every policy. [R-1: overstated; corrected in Cycle 2]

  The decisive simulator value is σ = 3.
- **Why completion is about 100 %.** The prior stays near the start (D 0.438), moves limited and
  fatigue_sensitive easier, and the quit penalty dominates. Completion trades off against challenge.
- **IMPLEMENTATION BUG:** none found (E0 passed; every equivalence test is bitwise).
- **CLINICAL VALIDATION REQUIREMENT:** whether any profile, threshold or "needed" definition corresponds
  to real patients needs a qualified professional.

Profile audit (`docs/PROFILE_AUDIT.md`):
- all 78 values are "assumption, no source" (RESEARCH ASSUMPTION);
- C-fs-2 does not behave as named (57 of 60 difficulties);
- gradually_improving reaches 165° at n = 19;
- ν and λ are never contrasted.

The three profile findings above are MODELLING LIMITATIONS and Phase 5 inputs.

---

### Acceptance criteria mapping

| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 | no change under `backend/`, `scripts/`, `docs/js/**`, golden; SHA recorded in `e0.json` | `git status`; `prior_unchanged` true | met for ALG-003E (pre-existing INT-001 `M` files untouched; `docs/js/learner.js` is not mine) |
| AC-2 | both modules; importlib for scripts; `--help`, `--quick`, `--out-dir` | `test_help_writes_nothing` (both), `test_cli_console_encoding.py` | met |
| AC-3 | §3.1-3.2 above; None count 0 | M1/M2/M3/M5 tests | met |
| AC-4 | `original_metric`, `evaluate_policy` | `test_original_metric_reproduces_evaluate_web_agent` (rule, fixed, model B) | met |
| AC-5 | `train_model_b` | `test_training_loop_is_bitwise_equal_to_pretrain` (2 seeds × 3 configs), `test_checkpoints_are_independent_copies_and_visits_change_nothing` | met |
| AC-6 | `e0a_check`, `e0b_check` | `e0.json`: both passed | met |
| AC-7 | `preregistration`, `run_pilot`, `apply_stop_rule` | timestamps in `preregistration.json` and `timing.csv` | met; all 4 reductions disclosed |
| AC-8 | E1-E7 | outputs; ≥ 5 seeds except G-train (3, stop-rule step 4, flagged) and E6 (one ensemble, step 1) | met with the pre-registered reductions; wall time exceeded only through machine suspension (see Deviations) |
| AC-9 | summary columns order; SENSITIVITY labels; R\* label; "counterfactual patient" label | quick-run test checks the S1 header | met |
| AC-10 | `_e8_rows` cites ALG-001 file/row/arm; Q0 run (no `results/alg003/`) | `e8_state_representation.csv` | met |
| AC-11 | `hypotheses.csv` | quick-run test checks all IDs | met |
| AC-12 | `docs/EVALUATION_ROOT_CAUSES.md` §6-7 | review | met |
| AC-13 | `parameter_rows`; `docs/PROFILE_AUDIT.md` §2 | `test_parameter_rows_are_generated_from_get_profile` | met |
| AC-14 | `claim_checks` | `test_claim_checks_return_a_verdict_for_every_claim`; `claims.csv` | met |
| AC-15 | appended section only | `git diff docs/WEB_AGENT_EVALUATION.md` (additions after the INT-001 change) | met |
| AC-16 | D-090..D-092 Proposed | review | met |
| AC-17 | no dependency; every value labelled [SIM] | — | met |
| AC-18 | own tests pass; journal and CURRENT_STATE updated | see below | partly: new tests take ≈ 50 s (> about 30 s); full suite not run by instruction |
| AC-19 | E-R12a..d cited, not re-implemented | review | met |

### Test results

The Orchestrator instructed the developer not to run the full suite; the Orchestrator does the final run.
Own files:

```
.venv/Scripts/python.exe -m pytest -q tests/test_alg003e_root_causes.py tests/test_alg003e_profile_audit.py tests/test_type_suppression_policy.py tests/test_cli_console_encoding.py
1 failed, 91 passed in 64.75s
FAILED tests/test_type_suppression_policy.py::test_whole_tree_follows_suppression_policy
  (caused by `# type: ignore` comments in experiments/dyna_validation.py l.777, l.934 and
   tests/test_dyna_q_validation.py, tests/test_dyna_validation_experiment.py, tests/test_empirical_dyna.py:
   the concurrent ALG-003 developer's files; none in ALG-003E files)
slowest: quick pipeline test 34.1 s
.venv/Scripts/python.exe -m pytest -q tests/test_learning_docs.py  -> 155 passed in 2.45s (after the CODE_MAP edit)
node docs/tests/logic.test.mjs -> All 76 tests passed
.venv/Scripts/python.exe -m pyright (4 ALG-003E files) -> 0 errors
.venv/Scripts/python.exe -m pyright (project) -> 11 errors: the 10 known errors in scripts/ plus
  experiments/dyna_validation.py:318 (ALG-003, not mine)
```

### Significant decisions

- D-090 (root-cause design), D-091 (metric reporting convention), D-092 (profile audit classification):
  all Proposed. D-093..D-097 unused.

### Deviations from the plan / unresolved issues

1. **Role-rule violation (disclosed).** Before the typing refactor, one batch of edits to
   `experiments/root_causes.py` was applied with a Python script run through Bash, not with Edit/Write.
   Every later edit used Edit/Write. The file content is what the tests and pyright check.
2. **Stop rule.** The pilot projection exceeded 1,800 s, so all four pre-registered reductions were
   applied in order:
   - (1) dropping the new B0 seeds leaves E6 with one ensemble (the gtrain ensemble is reported
     descriptively);
   - (2) dropping the 7,500 checkpoint means HB-1 compares 30,000 with 15,000;
   - (3) E4 runs single swaps only;
   - (4) G-train runs with 3 seeds, below the 5-seed rule.
3. **Wall time.** The run took 75,735 s of wall time because the laptop was suspended for about 20.5 h.
   The watchdog flagged "E5|B0|14" (74,275 s) and "E5|G-train|2026" (74,286 s) against their 2,594 s
   ceilings. Every other run stayed within its ceiling, and the estimated compute time is about 1,750 s.
   Results are deterministic, E0b passed on the B0 tables, and the run was not restarted (Orchestrator
   instruction).
4. **Changes after the full run (results unaffected):**
   - `feasible_directions` gained an `lru_cache`. It is a pure function of two frozen values.
   - The quick-mode checkpoints changed from (40, 80, 120) to (60, 120) to shorten the test.

   The full settings are unchanged.
5. **AC-18 time.** The new tests add about 50 s, mostly the two-run quick pipeline at 34 s, against the
   "about 30 s" target.
6. **`attribution.csv`.** The generated state-representation row reads "pending" in its CI cells
   because E8 has no single contrast. The cited values are in `e8_state_representation.csv`, and the
   table in `docs/EVALUATION_ROOT_CAUSES.md` §6 gives them. This is a reporting gap, not a missing
   dependency.
7. **HR-b, HS-2 and HG-1 fail as pre-registered.** They are reported, not reworded.
8. **G-train guarded and unguarded evaluations are identical** in every cell. Guard-blocked pairs are
   never updated in guarded training, and the trained pairs' values stay above them. This was observed,
   not proven.
9. **Concurrent work.** Two problems come from the concurrent ALG-003 developer's files:
   - pyright's 11th error;
   - the suppression-policy failure.

   `docs/js/learner.js` is also modified, and not by ALG-003E.
10. START_HERE was not changed, because no learning file was added.

### Reviewer prompt

```
Task ID: ALG-003E
Cycle: 1
What changed: two opt-in experiments (experiments/root_causes.py, experiments/profile_audit.py), two test
  files, the CLI registration in tests/test_cli_console_encoding.py, docs/EVALUATION_ROOT_CAUSES.md,
  docs/PROFILE_AUDIT.md, an appended section in docs/WEB_AGENT_EVALUATION.md, a pointer line in
  docs/RESEARCH_NOTES.md §6, D-090..D-092 (Proposed), learning/CODE_MAP.md, DEVELOPMENT_JOURNAL.md,
  CURRENT_STATE.md.
Files to inspect: the above; outputs in results/alg003e/root_causes/ and results/alg003e/profiles/.
Acceptance criteria to verify: AC-1..AC-19 (table above).
Risky areas / edge cases:
  - Metric equivalence with evaluate_web_agent._evaluate (Model B included, guarded gate, mask mode).
  - Bitwise training equivalence: the replicated loop vs pretrain("B", guard); the checkpoint copies.
  - The M1 proof's claim that guards never block the needed direction (operators < and >=).
  - The M5 bound and the room definition (zone harder = smaller level).
  - The E3 exact one-step reward: the KEEP-history approximation; the quality closed form; the challenge
    Poisson-binomial; the time term by MC; the crosscheck in e3_crosscheck.csv.
  - The E4 counterfactual construction (dataclasses.replace; profiles.py untouched).
  - The stop rule applied all four steps: check preregistration.json (pilot, reductions) vs timing.csv.
  - Watchdog flags caused by machine suspension (timing.csv EXCEEDED rows).
  - The HB-1 contrast uses 15,000 (the 7,500 checkpoint was dropped).
  - attribution.csv state-representation row reads "pending" (see Deviation 6).
  - Disclosed Bash-script edit (Deviation 1).
How to run tests:
  .venv/Scripts/python.exe -m pytest -q tests/test_alg003e_root_causes.py tests/test_alg003e_profile_audit.py
  .venv/Scripts/python.exe -m pytest  (full suite)
  .venv/Scripts/python.exe -m pyright experiments/root_causes.py experiments/profile_audit.py tests/test_alg003e_root_causes.py tests/test_alg003e_profile_audit.py
  Optional rerun (about 30 min compute): .venv/Scripts/python.exe -m experiments.root_causes --out-dir <tmp>
  and .venv/Scripts/python.exe -m experiments.profile_audit --out-dir <tmp>
  (preregistration.json refuses to be overwritten in an existing folder; use a fresh --out-dir).
Earlier findings addressed: n/a (Cycle 1).
```

## Cycle 2: 2026-12-24

This cycle responds to REVIEW.md Cycle 1 (CHANGES_REQUIRED) and applies R-1 and R-3..R-8. R-9 (test time)
and R-10 (Bash edit) are informational and need no change. No experiment was re-run. No default, metric,
reward, guard, profile or prior changed. `learning/CURRENT_STATE.md` was not edited: the ALG-003
developer owns it in this round.

### Changes

| Path | Change | Finding |
|------|--------|---------|
| `docs/EVALUATION_ROOT_CAUSES.md` | M5 check (§3) and §7 item 6 limited to the five evaluated policies, with the bound maxima separated from the achieved values; the reviewer's exploratory 0.904 noted; §6 metric-definition row qualified | R-1 |
| `docs/WEB_AGENT_EVALUATION.md` | appended section: "room bound below 0.9 for every policy" replaced by the qualified statement; aliasing and ensemble marked indicative or descriptive | R-1, R-5 |
| `docs/EVALUATION_ROOT_CAUSES.md` | §5 E5 and the §6 row: G-train advanced contrast described as 3 seeds whose interval is the range of the 3 paired differences (0.066, 0.111, 0.193); classified "contributes (3 seeds, indicative only)"; PROPOSED IMPROVEMENT label carries the −0.138 all-profile and −0.045 completion trade-off and "not recommended on this evidence" | R-3 |
| `docs/EVALUATION_ROOT_CAUSES.md` | §5 E3 and §7 item 3: 0.643 named as the decision-weighted mean of per-state shares, 0.746 as the pooled share, 0.660 as the DECREASE_ZONE share at (2,1,1) | R-4 |
| `docs/EVALUATION_ROOT_CAUSES.md` | §5 E3 and §7 item 3: the 0.41 Q-gap is mostly continuation value that E3 does not measure (one-step mixture gain −0.016). §7 item 5: one ensemble, members 0.000-0.381, mean driven by seed 2026 | R-5 |
| `docs/EVALUATION_ROOT_CAUSES.md` | §8: compute about 1,750-2,000 s (may exceed the 1,800 s cap; suspension inferred, not logged); full-design projection 2,682.7 s and the reduction sequence; §5 and §6: HB-1 as registered not testable, substitute 30k − 15k inconclusive | R-6 |
| `docs/EVALUATION_ROOT_CAUSES.md` | §2: the None count cited from the `runs.csv` `accuracy_none` column, because `e0.json` has no such field. §8: a note on the "pending" state-representation row | R-7 |
| `experiments/root_causes.py` | the attribution E8 lookup matched `arm == "BO"`, but the ALG-001 label is "BO (oracle: not deployable, upper bound)". It now matches the prefix, and no "pending" text is written when E8 exists. Takes effect at the next run; the 2026-12-22 `attribution.csv` was not regenerated | R-7 |
| `docs/PROFILE_AUDIT.md`, `experiments/profile_audit.py` (`SOURCES`, docstring) | S-D now cites `workflow/tasks/DEV-004/PLAN.md` §4.5 l.244-249 only; S-A cites `profiles.py` l.3-5 | R-8 |
| this file | Cycle 1 Part 3 marked as superseded where corrected; this Cycle 2 section | all |

### Corrected Part 3 passages (replace the Cycle 1 text when transferring)

- **§3.2 M5, measured.** The bound holds in 2250 of 2250 courses. For the **five evaluated policies**, the
  advanced bound stays below 0.9 in every course (maxima: rule 0.241, prior 0.340, R\* 0.625). M5
  depends on the policy's own easier moves E, so it does **not** cap a policy that regains room by easier
  moves at MEDIUM sets. The reviewer's exploratory long-run approximation finds a guarded policy near
  0.904 (`tests/review/alg003e_metric_ceiling.py`). That approximation ignores fatigue, set index and
  course restarts. A ceiling near 0.9 is not excluded.
- **§3.4 Metric definition row.** M5 bound < 0.9 in every advanced course *of the 5 evaluated policies*.
  It is not a cap for all policies. The classification stays structural for M1 and M2.
- **§3.4 Pre-training vs runtime row.**
  - Advanced: +0.123 from **3 seeds**, below the 5-seed rule. The interval [0.066, 0.193] is the range of
    the 3 paired differences, not a 95 % CI. Classification: "contributes (3 seeds, indicative only)".
  - All-profile: −0.138 [−0.421, 0.194], no measurable contribution.
  - Completion: −0.045 [−0.083, −0.002].
  - Label: PROPOSED IMPROVEMENT, not adopted and not recommended on this evidence, because the advanced
    gain comes with worse all-profile appropriate and completion point estimates.
- **§3.4 Training budget.** HB-1 as registered (30,000 vs 7,500) is not testable after stop step 2. The
  substitute 30,000 − 15,000 gives +0.051 [−0.079, 0.223], inconclusive.
- **§3.3 None count.** 0, from the `accuracy_none` column of `runs.csv` (`e0.json` has no such field).
- **§3.5 Why advanced is about 1 %, items 3, 5 and 6:**
  - **(3)** The state is aliased. Other profiles provide 66.0 % of the DECREASE_ZONE updates at (2,1,1)
    HIGH. Over all advanced needed-decision states their share is 0.643 (decision-weighted mean of
    per-state shares) or 0.746 (pooled). The mixture's one-step zone gain is negative (−0.016 to
    −0.129). This is consistent with the prior's Q(KEEP) − Q(DECREASE_ZONE) = 0.41, but most of that gap
    is continuation value, which was not measured. Aliasing is therefore a plausible contributor, not a
    demonstrated cause.
  - **(5)** Descriptive, one ensemble: ensemble 0.011 vs a member mean of 0.105. The members score
    0.000, 0.014, 0.058, 0.070 and 0.381, so the mean is driven by seed 2026.
  - **(6)** For the five evaluated policies the M5 bound stays below 0.9 in every advanced course (bound
    maxima: rule 0.241, prior 0.340, R\* 0.625; achieved: rule 0.128, R\* 0.440, prior 0.018). The bound
    does not cap a policy that regains room at MEDIUM sets, so the ≈ 1 % is not explained by a metric
    ceiling.
- **Commands, seeds and timings.** The full-design projection was 2,682.7 s. The stop-rule steps then
  gave 2,012.6, 1,948.2, 1,906.2 and 1,646.7 s. The suspension was inferred from concurrent-run timings
  at 73,740-73,990 s; it was not logged. Compute time is therefore about **1,750-2,000 s**, which may
  exceed the 1,800 s cap.

### Test results

The full suite was not run, by Orchestrator instruction.
```
.venv/Scripts/python.exe -m pytest -q tests/test_alg003e_root_causes.py tests/test_alg003e_profile_audit.py tests/test_learning_docs.py
213 passed in 60.56s
.venv/Scripts/python.exe -m pyright experiments/root_causes.py experiments/profile_audit.py
0 errors, 0 warnings, 0 informations
```

### Deviations / unresolved

- `results/alg003e/root_causes/attribution.csv` (2026-12-22 run) still contains "pending" in the
  state-representation CI cells until the next run. The code is fixed and the documents give the E8
  values. The coordinator instructed: no re-run.
- R-9 (new tests take about 50 s) is unchanged and left to the Orchestrator's acceptance.

### Reviewer prompt

```
Task ID: ALG-003E
Cycle: 2
What changed: documentation corrections for R-1, R-3..R-8; two small code changes (attribution E8 label
  match in experiments/root_causes.py; S-A/S-D locations in experiments/profile_audit.py SOURCES). No re-run.
Files to inspect: docs/EVALUATION_ROOT_CAUSES.md (§2, §3 M5, §5 E3/E5, §6, §7 items 3/5/6, §8),
  docs/WEB_AGENT_EVALUATION.md (appended section only), docs/PROFILE_AUDIT.md §1,
  experiments/root_causes.py (attribution block), experiments/profile_audit.py (SOURCES),
  this file (Cycle 2 corrected passages).
Acceptance criteria to verify: AC-12 (R-1 resolved), AC-13 (R-8), AC-3/AC-7 citations (R-6, R-7).
Risky areas: any remaining "for every policy" / "perfect policy" wording; consistency of 0.643 / 0.746 /
  0.660; the G-train wording; HB-1 substitute wording; the existing attribution.csv still says "pending".
How to run tests:
  .venv/Scripts/python.exe -m pytest -q tests/test_alg003e_root_causes.py tests/test_alg003e_profile_audit.py tests/test_learning_docs.py
Earlier findings addressed: R-1, R-3, R-4, R-5, R-6, R-7, R-8 (R-2 merged into R-1; R-9, R-10 informational).
```
