# ALG-002: Review

Author: Reviewer

## Cycle 1: 2026-12-22

SIMULATION-ONLY. Every simulator number below is [SIM]; nothing here is a clinical result.

### Scope reviewed
- Task records: `workflow/tasks/ALG-002/TASK.md` (gate row Q-1..Q-7, IDs D-077..D-081), `PLAN.md` (AC-1..AC-21,
  RA-1..RA-5, U1..U5, §4.1 rule, §8.2 reading), `IMPLEMENTATION.md` Cycle 1 (§1.0-§1.11, Part 2 draft P2.1-P2.11).
- Context: `ALGORITHM_AUDIT.md` Part 1; spec `references/extracted/final_project_official.txt` §4.4 (l.99-141),
  §4.5 (l.143-156), §4.9 IV (l.201); equations file EQ1 (l.5), EQ15 α = 0.1 (l.29), EQ17 γ = 0.9 (l.35).
- New code read in full or in the reviewed parts: `experiments/q_learning_validation.py` (931 lines, all),
  `experiments/q_learning_usefulness.py` (metric helpers l.140-300, training/evaluation l.300-430, criteria
  l.583-718, r12 l.762-951, sweep l.954-1020), `tests/js/alg002_rl_checks.mjs` (head), `backend/rl/q_learning.py`
  l.255-390, `docs/js/rl.js` (all), `scripts/evaluate_web_agent.py` l.1-175.
- Outputs: `results/alg002/{reference,usefulness,r12,sweep}/**` and the four `*_run.log` files (git-ignored).
- Docs: `docs/DECISIONS.md` D-077..D-081 (l.1085-1145), `docs/RESEARCH_NOTES.md` l.536-556,
  `docs/MDP_DESIGN.md` l.510-520, `learning/Q_LEARNING_VALIDATION.md` §5, `learning/CURRENT_STATE.md` l.5-11, 109-118.
- Scope check: `git diff HEAD --numstat -- docs/DECISIONS.md` → `328 0` (additions only). `git status` shows
  `backend/**`, `docs/js/*.js` and `scripts/pretrain_web_agent.py` as modified against HEAD, but every one of
  them has a file mtime ≤ 2026-12-20 15:13 (ALG-001 / earlier work), while every ALG-002 file is dated
  2026-12-21 12:14-12:37. `git diff HEAD --stat -- docs/js/model docs/tests/golden` is empty. The prior
  (`dyna_q_prior.json`), `model_a.js` and the golden files are untouched (mtime 2026-12-20 07:46).

### Independent verification (summary of what I re-derived myself)

**1. Bellman update.**
- HC-1..HC-6 re-derived by hand. All six agree with PLAN §5.1 and P2.2:
  - HC-1 U1..U5 give y = −1.5, 4, 0.875, 1.25, 4 and δ = −2.5, 3, −0.125, 1.5, 1.5;
  - HC-1 final table [[0.5, 1, 1], [0.9375, 1, 3.25]]; the contrasts (unmasked 1.25, as-terminal −0.125) hold;
  - HC-2: Q_{k+1} = 0.1 + 0.99 Q_k gives Q_100 = 10(1 − 0.99^100) = 6.33968;
  - HC-3: Q_10 = 5(1 − 0.9^10) = 3.2566078;
  - HC-4: 0.1 / 0.009 versus 0 / 0.1.
- HC-5 holds for the dyadic rewards the test uses. In floating point, old + 1·(r − old) is not r in
  general: old = 1e17, r = 1 gives 0. P2.2's "exactly" is true only for those values (see R-7).
- My own hand sequence RV-1 (3 × 2, Q0 = −2, α = 0.25, γ = 0.75, a self-loop, a truncated step, a terminal
  step, and a context-dependent next mask whose forbidden entry is the larger one) gives:
  - deltas [6.5, 0.71875, 3.5, −2, −1.125];
  - final table [[−2.5, −0.65625], [−2, −1.8203125], [−1.125, −2]].
  - `QLearningAgent.update` and `learn` reproduce both with `==`. Counts [[1, 2], [0, 1], [1, 0]], 5 real steps.
- My own oracle `_rv_update` (pure Python; no import from `backend.rl` or `experiments`) on fresh random
  sequences was compared with `QLearningAgent.update`/`learn` and with JS `DynaQAgent` (planning 0, my own
  node helper and PRNG):
  - the sequences draw a fresh random next-state mask per transition, which the developer's fixed
    per-state masks do not exercise;
  - three settings (α, γ, Q0) = (0.1, 0.9, 0), (0.3, 0.95, 0.75), (0.7, 1.0, −4), 6000 transitions each, and
    3000 transitions through JS;
  - every δ and every table entry is bit-equal (`==`) in Python and JS.
- Terminal targets use r only and truncated targets bootstrap (RV-1 V2/V4; and the replay below).
- The masked max ignores a forbidden maximum (RV-1 V5; selection test with a forbidden 9.0).
- Selection with ε = 0.4, 5 allowed of 6 actions, 2 tied maximisers, n = 50 000 (Python and JS, separate
  seeds) is within 5σ of P(tie) = (1 − ε)/2 + ε/5 = 0.38 and P(other) = 0.08. The forbidden action is
  never chosen. `greedy_action` returns the lowest tied index.
- ε schedule: 0.9·0.9999^300 = 0.873400; Σ_k = 9000.
- JS persistence round trip: max |ΔQ| ≤ 5e-7, idempotent, counters kept.
- Q-table initialisation and indexing: prior row 27 = ((0,2,1), LOW) reads KEEP = 0.0 and
  DECREASE_REPS = 0.0. These are its only permitted actions under the LOW guard, so they tie.
  Index (0·3 + 2)·4 + 1 = 9 → 3·9 + 0 = 27. The prior range is [−5.294715, 38.206294] ⊂ [−62.5, 50].
- **Conclusion: no implementation bug. The Bellman update, masks, ε-greedy and tie-breaking are correct in
  Python and JS.**

**2. Reference experiment.**
- Own environment definitions (rebuilt from PLAN §6.2 text and the IMPLEMENTATION §1.1 redesign) and my
  own value iteration:
  - E1 reproduces every hand value V\* = 10 / 9.9 / 9.56 / 9.004 (abs 1e-9); g = 0.1504, Q\*((2,2), KEEP) = 8.8536;
  - E3-original: g = 0.2317, B = 19.695, so g < 2B (the redesign was required);
  - E3 final: Q\* = 20 / 16.5, g = 3.5, sd_y = 0.5, B = 1.41776, so g ≥ 2B;
  - every Q\* recorded in `reference/config.json` for E1, E2, E3 and E3-original agrees with mine within 1e-9.
- Re-runs of the code under test with my own Q\*, metric and agreement:
  - RA-1: E1 GEN-0 seed 3, E1 GEN-pess seed 7;
  - RA-3: E3 GEN-0 seed 2, E3 EPS0.1-0 seed 5;
  - all pass, and each reproduces the recorded `final.csv` max_err bit for bit. The experiment modules were
    edited after the runs (mtime 12:32-12:33 vs outputs ≤ 12:24); these re-runs show that the edits did
    not change the outputs on the re-run paths.
- RA-4-style replay, independent of the developer's: every `learn` call of a production run (E2 SCHED-0,
  seed 3, 30 000 steps) was recorded and replayed through my oracle with my own E2 masks. The final table
  is bit-equal, and every bootstrap mask passed equals my lattice mask of s′.
- Verdicts RA-1..RA-5 follow from `final.csv` under the pre-registered rules: medians and minima
  recomputed; every E1 production condition has agreement 1 in 10/10 seeds; E3 max_err ≤ 0.509 ≤ B.
- Truncation-as-terminal bias:
  - my mean-field fixed point is Q = r + γ(1 − p_last(s,a))V(s′), where p_last is the share of visits at
    step 10 under uniform behaviour and uniform starts. It predicts a mean signed error of −3.458;
  - the recorded median is −2.938;
  - the gap is the upward maximisation bias of the noisy constant-α table: the same oracle at α = 0.02
    (400 000 steps, seeds 0-1) ends at −3.36 / −3.71;
  - the reported −2.94 is therefore correct as a measurement at α = 0.1, and its sign and size are
    explained.
- E3 redesign timing:
  - the redesign itself is forced by the rule and verified (g < 2B before, g ≥ 2B after);
  - the claimed order (`--prereg-only` at 07:29:10, full run at 07:29:32) cannot be confirmed from files,
    because `run()` rewrites `config.json` first, so its mtime is now 07:29:33.1;
  - "before any learning run" is therefore NOT VERIFIED (see R-5). Nothing suggests tuning: the rule
    uses only Q\*, g and B, and RA-3 passes by a wide margin.
- Convergence hedging:
  - P2.4, D-079 and MDP_DESIGN l.510-520 correctly say that constant α is not Robbins–Monro and that the
    geometric ε is not GLIE;
  - they make no theoretical claim for the simulator or the app;
  - Kaelbling 1996 appears only as "candidate, to be verified by the owner";
  - the stationary variance α σ²/(2 − α) = 0.0526 σ² and B = 2.8355 sd_y are correct;
  - one imprecise contraction sentence (R-3) and a Watkins & Dayan attribution that is not in
    `references/` (R-2) remain.

**3. Usefulness experiment.**
- Metric IV `appropriate_all` = `scripts/evaluate_web_agent.py` l.123-133. The match covers:
  - the accuracy of set t before decision t;
  - None or < 0.6 → easier, and ≥ 0.9 → harder;
  - `difficulty_direction` of the executed action.
- `band_time` counts quit sets as outside the band; `appropriate_feasible` uses the evaluated gate's
  mask. Both follow PLAN §7.3.
- U1..U4 recomputed from `cells.csv` with my own bootstrap (different generator, 4000 resamples): all four
  verdicts reproduced ("not shown", "partly useful", "partly useful", "not shown").
- Per-seed differences (5 seeds):

  | arm, gate | U1 completion vs random | U1 band_time vs random | U4 |
  |---|---|---|---|
  | QL-B guarded | all 5 > 0 | 3 > 0, 2 < 0 (−0.078, −0.180): genuinely inconclusive | 4 > 0, 1 < 0 |
  | QL-B unguarded | all 5 > 0 | all 5 > 0 | — |
  | QL-A unguarded | — | all 5 > 0 | exactly 0 in all 5 seeds |

- QL-A unguarded U4 is 0 by construction, not by chance. Model A has no performance in its state, so the
  greedy path is the same for every profile (R-8).
- SC-1 recomputed: a fresh `fixed_start` evaluation (6 courses, both gates) equals the budget-0 cells of
  QL-B and QL-A for all six profiles (completion, band_time, D_mean, appropriate_all, above90).
- Nothing in `cells.csv` is left out of the report.
- The headline answer to the usefulness question, however, is not the pre-registered primary verdict (R-1).

**4. R-12.**
- I re-ran E-R12a for `advanced`. It reproduces the recorded cells, difference (+0.00886) and CI exactly.
- With n = 3 courses, the 2000-resample percentile CI equals [min, max] of the three course differences.
  The reason: P(all three resamples equal the minimum) = 1/27 > 0.025. I verified this on the re-run.
- Rule (i) therefore fires because one of three courses has a difference ≤ 0.
- The overall best cell for `advanced` is (3,0,3), which is above 90°.
- The classification follows the pre-registered rule correctly. The written conclusion "not a Q-Learning
  issue" is stronger than these data (R-4).

**5. Sweep.**
- The reading follows the rule (recomputed from `sweep.csv`): no alternative has ≥ 2 positives without a
  negative.
- With 3 seeds the CI equals the range of the three seed differences. Default completion is 0.992, so
  completion has at most +0.008 of headroom.
- "Default not contradicted in this screen" is the pre-registered phrase and is justified as worded.
- P2.8's list of settings that are "worse on at least one" omits α = 0.05 (completion −0.025, negative), and
  it carries none of the low-power caveat (R-6).

**6. Budget overrun.**
- `timing.csv`: E2 EPS0.1-opt seeds 4 and 5 ran concurrently and took 10 138.3 s and 10 139.5 s. Seeds 7
  and 8 took 6 473.2 s and 6 472.5 s. Seed 6, between them, took 3.1 s.
- Identical stall lengths in two processes at the same time point to a system-wide pause. They do not point
  to compute.
- `time.perf_counter` includes time spent in sleep, per the Python docs.
- My re-run of seed 4 alone took about 4.8 s (including value iteration) and reproduced `final.csv` bit for bit.
- The 91 784 s wall time of the developer's full-suite run is independent corroboration that this host sleeps.
- The explanation is plausible and adequately disclosed, as an inference.
- One residual oddity: both pauses fell inside the roughly 10 s window of the same condition. That fits a
  sleep → brief wake → sleep cycle, but it cannot be proven.

**7. Labels, decisions and scope.**
- D-077..D-081 are all "Proposed". D-080 adds "[APPROVAL needed before any change]", and no entry contains
  approval wording.
- `docs/DECISIONS.md` is additions-only against HEAD (328 added, 0 removed).
- There is no ALG-002 change to `backend/**`, `docs/js/**`, the prior, the golden files or
  `scripts/pretrain_web_agent.py` (mtime evidence above).
- Labels: F2-6 is labelled "IMPLEMENTATION BUG-like robustness gap". That is a non-standard label. It is
  acceptable in content, but the plan's label set has no such category (minor, part of R-7).

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | IMPLEMENTATION §1.2. I spot-checked `q_learning.py:259-283, 285-290, 306-368` and `rl.js:51-90, 126-152`; they match. |
| AC-2 | PASS | HC-1..HC-6 re-derived by hand (above); developer tests `tests/test_alg002_bellman_oracle.py` pass. RV-1 and RV-2 (mine) pass. |
| AC-3 | PASS | Developer: 4 × 10 000 (Python), 2000 (JS). Mine: 3 × 6000 Python and 3000 JS, with context-dependent masks, all bit-equal. |
| AC-4 | PASS | Developer kinds/mask tests (Python and JS). Mine: RV-1 V2/V4/V5 and a forbidden maximum in selection. |
| AC-5 | PASS | Developer 5σ/χ² tests. Mine: mixed ε + tie case, Python and JS, within 5σ; schedule values. |
| AC-6 | PASS | Developer state-27 tests (Python and JS). Mine: prior row 27 read directly (KEEP = DECREASE_REPS = 0.0). |
| AC-7 | PASS | Developer round-trip / C-8 / C-10 tests. Mine: independent JS round trip (≤ 5e-7, idempotent). |
| AC-8 | PASS | Developer reproducibility tests. Mine: 5 re-runs bit-identical to the recorded `final.csv`; `task_r12a` re-run identical to `results.json`. |
| AC-9 | PASS | Developer invariant-interval and overflow tests. Prior range checked by me. |
| AC-10 | PASS | Developer no-reset tests (`tests/test_alg002_persistence_resets.py`) pass in the full suite. |
| AC-11 | PASS | C-1..C-16 labelled with evidence (§1.3). No bug, so §9.2 was not triggered. Label nits in R-7. |
| AC-12 | PASS (with R-5) | Outputs and plots present; RA rows reported with values; runtime disclosed. "E3 fixed before learning runs" NOT VERIFIED from files (R-5). |
| AC-13 | PASS (with R-2, R-3) | P2.4 assumption table, no claim for the simulator or the app. Watkins & Dayan attribution (R-2) and contraction wording (R-3) to fix. |
| AC-14 | PASS (with R-1) | All profiles, 5 seeds, CIs, SC-1..SC-3 (SC-1 recomputed by me), U1..U5. The headline answer misstates the primary verdict (R-1). |
| AC-15 | PASS for the rule; FAIL for the stated conclusion → R-4 | Class (i) follows the rule (re-run). "Not a Q-Learning issue" is not supported (R-4). |
| AC-16 | PASS | `tied_untrained` in every QL evaluation row of `cells.csv`; C-3 confirmed, C-4 refuted with E-U0. |
| AC-17 | PASS (with R-6) | Reading recomputed. P2.8 omits α = 0.05 and the low-power caveat (R-6). |
| AC-18 | PASS | See scope check above. |
| AC-19 | PASS | D-077..D-081 Proposed; MDP_DESIGN, RESEARCH_NOTES, learning files and CURRENT_STATE updated. |
| AC-20 | PASS (with R-1..R-7) | Part 2 draft present with failed and descriptive results. The wording corrections below are needed before the Orchestrator transfers it. |
| AC-21 | PASS | Run 1 below (2655 passed) is the developer's tree. The two Run 2 failures come from a foreign concurrent file and from my files not yet being named. Node 76/76. Pyright: no ALG-002 errors. |

### Independent tests
New files (both under `tests/review/`; name them in `learning/CURRENT_STATE.md`):
- `tests/review/test_alg002_independent.py`
- `tests/review/alg002_js_oracle_check.mjs`

| Test | Purpose | Result |
|------|---------|--------|
| `test_rv1_hand_sequence_exact` | Own dyadic hand sequence (truncated, terminal, self-loop, context mask with a larger forbidden entry); `update` and `learn`, counters | pass |
| `test_rv2_terminal_gamma_one_dyadic_closed_form` | Q_k = 3 − 2·0.5^k exactly, γ = 1 | pass |
| `test_oracle_bit_equal_python[3 settings]` | Own oracle vs `update`/`learn`, 6000 random transitions, per-transition random masks | pass |
| `test_oracle_bit_equal_js_planning_zero` | Own oracle vs JS `DynaQAgent` (planning 0), 3000 transitions | pass |
| `test_js_persistence_round_trip_independent` | toJSON/fromJSON within 5e-7, idempotent | pass |
| `test_epsilon_greedy_mixed_tie_statistics_python` / `_js` | ε = 0.4 with 2 tied maximisers and a forbidden maximum, 5σ | pass |
| `test_epsilon_schedule_values_and_decay_counter` | schedule values, Σε = 9000, decay counter | pass |
| `test_reference_envs_q_star_gap_and_bound` | Own VI: E1 hand values, E3-original g/B, E3 final g/sd/B | pass |
| `test_recorded_q_star_matches_reviewer_value_iteration` | `config.json` Q\* = my VI (1e-9), 4 environments | pass |
| `test_truncation_as_terminal_bias_matches_reviewer_fixed_point` | Fixed-point prediction −3.458 vs recorded −2.938 (tolerance explained in the docstring) | pass |
| `test_ra1_ra3_rerun_with_reviewer_q_star[4 runs]` | RA-1 (2 seeds) and RA-3 (2 seeds) with my Q\*; bit-identical to `final.csv` | pass |
| `test_slow_e2_seed_reruns_in_seconds_and_reproduces` | E2 EPS0.1-opt seed 4: < 60 s, bit-identical | pass |
| `test_ra4_style_replay_with_reviewer_oracle` | Record `learn` calls, replay through my oracle and masks, bit-equal | pass |
| `test_usefulness_verdicts_recomputed` | U1..U4 and the 4 verdicts from `cells.csv` with my bootstrap | pass |
| `test_sc1_recomputed_budget_zero_equals_fixed_start` | Fresh fixed_start evaluation = budget-0 QL cells | pass |
| `test_r12a_advanced_rerun_and_rule` | Re-run E-R12a advanced; CI = [min, max] of 3 course diffs; class (i) | pass |
| `test_sweep_reading_follows_rule` | Rule recomputed; the 6 settings negative on ≥ 1 metric (incl. α = 0.05) | pass |

Two of my own assertions failed on the first run and were corrected; the corrections are recorded here:
- my hand value 0.87341 for 0.9·0.9999^300 was wrong; the correct value is 0.87340;
- my first tolerance for the truncation fixed point (0.5) ignored the maximisation bias, which was then
  measured at α = 0.02 and is explained in the docstring.

`tests/review/test_alg002_independent.py` alone: `23 passed in 27.27s`.

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`
Run 1 (baseline, 14:16-14:21, before my test files existed):
```
2655 passed in 309.89s (0:05:09)
```
Run 2 (14:25-14:30, with my two new files):
```
FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
FAILED tests/test_type_suppression_policy.py::test_whole_tree_follows_suppression_policy
2 failed, 2676 passed in 320.13s (0:05:20)
```
Neither failure is caused by ALG-002's work:
- **Porcelain test.** Its unlisted paths are
  `['experiments/profile_audit.py', 'tests/review/alg002_js_oracle_check.mjs', 'tests/review/test_alg002_independent.py']`.
  The two review files are mine and expected; the Orchestrator names them in CURRENT_STATE.
- **`experiments/profile_audit.py`.** This untracked file is **not part of ALG-002** and not mine. It was
  created at 2026-12-22 14:24:45 while this review was running, after `workflow/STATUS.md` and
  `workflow/tasks/ALG-003E/TASK.md` changed at 14:16, so it is probably a concurrent ALG-003E session.
- **Suppression-policy test.** It fails only on blanket type-ignore comments in that same foreign file
  (first item `experiments/profile_audit.py: line 261`). `grep "type: *ignore|pyright: *ignore"` finds none
  in `experiments/q_learning_*.py`, `tests/test_alg002_*.py` or my test file.
- **Baseline.** The developer's tree passed in full in Run 1, before that file existed.

My file alone: `23 passed in 27.27s`.

`node docs/tests/logic.test.mjs` → `All 76 tests passed ✔`.

`.venv/Scripts/python.exe -m pyright` → `16 errors, 0 warnings, 0 informations`:
- 10 are the pre-existing errors in `scripts/` that the developer reported (check_low_accuracy_guard 1,
  evaluate_web_agent 2, experiment_challenge_weight 6, export_web_model 1);
- 6 are in the foreign `experiments/profile_audit.py`;
- 0 are in ALG-002 files or my test file (my first draft had 2, which I fixed).

**For the Orchestrator:** rerun the full suite after the concurrent `profile_audit.py` work is settled and
my two files are named in CURRENT_STATE.

### Findings
Labels: IMPLEMENTATION BUG / MODELLING LIMITATION / RESEARCH ASSUMPTION / DOC INCONSISTENCY.

| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | major | IMPLEMENTATION.md l.19-20, l.227, l.486-487, **l.526-530**; `docs/RESEARCH_NOTES.md` l.550-551; `learning/Q_LEARNING_VALIDATION.md` l.32; `learning/CURRENT_STATE.md` l.7 | DOC INCONSISTENCY (reporting against the pre-registration). PLAN §7.5 gives ONE verdict, for QL-B guarded; for QL-A and unguarded QL-B, "the same table is reported ... without a separate verdict". The draft, however: assigns "partly useful" verdicts to the secondary arms; calls them "Pre-registered verdict" (RESEARCH_NOTES l.551); answers the usefulness question with the headline "**Partly.**" (P2.9 l.526). The pre-registered primary answer is "**not shown**". The secondary-arm results are real (U1 and U2 hold in 5/5 seeds), but they must be reported as descriptive, not as a verdict and not as the headline. | open |
| R-2 | minor | IMPLEMENTATION.md l.443 (P2.4) | DOC INCONSISTENCY. "usually attributed to Watkins and Dayan, 1992": this source is neither in `references/` nor provided by the owner (CLAUDE.md §8; TASK Q-3 permits only Kaelbling et al. 1996 as a candidate). | open |
| R-3 | minor | IMPLEMENTATION.md l.460-461 (P2.4 item 1) | DOC INCONSISTENCY (maths wording). "each own update shrinking the error by at most 0.99 (HC-2)" is not true per entry. One update gives \|e′\| ≤ (1 − α)\|e\| + αγ‖e‖∞, so an entry's error can grow. The factor 1 − α(1 − γ) = 0.99 bounds the sup-norm error over a sweep in which every pair is updated at least once. HC-2 is the self-loop special case. | open |
| R-4 | major | IMPLEMENTATION.md l.268-272 (§1.6), l.491-494 (P2.7), l.545 (F2-10); `docs/RESEARCH_NOTES.md` l.552-553; `learning/Q_LEARNING_VALIDATION.md` l.34; `learning/DEVELOPMENT_JOURNAL.md` l.1297; `learning/CURRENT_STATE.md` l.7 | RESEARCH ASSUMPTION overstated. Class (i) follows the pre-registered rule, but "R-12 is consistent with the reward → ... **not a Q-Learning issue**" (and "שאלה של התגמול ... לא של Q-Learning") claims more than E-R12a supports. (a) n = 3 courses, so the CI is exactly [min, max] of three differences (verified), and "not > 0" means one course of three ≤ 0. (b) The point estimate favours > 90° (+0.009/step), and the overall best `advanced` cell is (3,0,3) > 90°: the reward is near-indifferent, it does not prefer ≤ 90°. (c) The best cells are selected on the same 3 courses (36 vs 24 candidates). (d) E-R12a is a KEEP-only proxy that ignores transitions and D-052 continuation (PLAN's own caveat). (e) E-R12b (1/5 seeds above 90° on advanced alone) is consistent with indifference but also with limited exploration; it does not discriminate. The data show that R-12 does not need a Q-Learning defect to be explained. They do not show that Q-Learning plays no part. | open |
| R-5 | minor | IMPLEMENTATION.md l.28-31 (§1.1), l.575-576 (§1.11 item 2); D-077 | DOC INCONSISTENCY. The claim that `config.json` (07:29:10) predates the runs (07:29:32) cannot be checked from files: `run()` rewrites `config.json` before the jobs, and the file's mtime is 07:29:33.1. "No learning run had happened before" (including the pilot, which itself runs E3 EPS0.1-0, and earlier quick-mode test runs) is the developer's statement only. The redesign is rule-forced and verified mathematically, so this is a wording issue, not evidence of tuning. | open |
| R-6 | minor | IMPLEMENTATION.md l.506-508 (P2.8), l.295-297 (§1.7) | DOC INCONSISTENCY / incomplete reporting. P2.8 lists the alternatives that are worse on at least one metric but omits α = 0.05 (completion −0.025, `negative`). Neither place says that with 3 seeds a percentile CI equals the range of the 3 seed differences ("positive"/"negative" = all 3 seeds of one sign), or that default completion 0.992 leaves ≤ 0.008 headroom, so the completion arm of the rule can hardly turn positive. The pre-registered phrase "default not contradicted in this screen" itself is justified. | open |
| R-7 | minor | IMPLEMENTATION.md l.419-420 (HC-5), l.512-514 and l.517-519 (P2.9 answers 1 and 3), l.51-60 and l.465-467 (E3), l.541 (F2-6 label) | DOC INCONSISTENCY (precision). (a) HC-5 "Q equals the last reward exactly" holds for the dyadic values tested, not for all floats (old = 1e17, r = 1 → 0). (b) Answer 1, "for every setting where the theory says it should": E1 EPS0.1-0/-pess and FAST-0 satisfy (A2) and the deterministic theory, yet end with max_err 0.17-2.18 at T. They reach the optimal policy, not Q\*, within the budget; say so. (c) Answer 3 "value loss ≤ 0.41" is a median; the per-seed maximum on E2 (non-oracle) is 0.81. (d) The E3 redesign makes V\* ≡ 20, so at Q\* every target's base equals Q\*(s,a) and only the ±0.5 reward noise remains (sd_y = 0.5). Transition randomness matters only in the transient. Wherever E3 is called "large-gap stochastic" (P2.4 item 2, P2.9 answers 1 and 3, RESEARCH_NOTES l.541), state this and that H/L were a free choice under the rule. (e) F2-6 "IMPLEMENTATION BUG-like robustness gap" is not one of the four labels; use RESEARCH ASSUMPTION or MODELLING LIMITATION plus "robustness gap, needs approval (D-080)". | open |
| R-8 | info | IMPLEMENTATION.md l.224 (U4 for QL-A unguarded `0.000 [0, 0]`) | MODELLING LIMITATION, not stated. Under the level-bounds gate, Model A's frozen greedy policy is a fixed path independent of the patient (no performance in the state; D-051 carry-over), so U4 fails by construction (difference exactly 0 in all 5 seeds). Adding one sentence is recommended; not required. | open (optional) |
| R-9 | info | IMPLEMENTATION.md §1.4 l.117-135 | Budget overrun: the explanation is plausible and adequately disclosed as an inference (evidence in point 6 above). No change required. | closed (no action) |

No IMPLEMENTATION BUG was found by this review. All findings are documentation or interpretation fixes. None
needs a production-code change, a new run or a human decision.

### Verdict
`CHANGES_REQUIRED`

### Correction instructions for the Developer
Text-only corrections. Do not re-run the experiments, change code, outputs, the prior or any test.
1. **R-1 (usefulness headline).**
   - In IMPLEMENTATION §1.0 (l.19-20), §1.5 table (l.227), P2.6 (l.486-487) and P2.9 (l.526-530), and in
     `docs/RESEARCH_NOTES.md` l.550-551, `learning/Q_LEARNING_VALIDATION.md` §5 and `learning/CURRENT_STATE.md`
     l.7, state that the pre-registered answer (PLAN §7.5, QL-B guarded, app-like) is **"not shown"**.
   - Describe QL-B unguarded and QL-A unguarded as descriptive results ("meet U1 and U2 in 5/5 seeds; no
     verdict per PLAN §7.5"). Do not call them a verdict.
   - Expected: the P2.9 usefulness answer begins with "Not shown (pre-registered primary verdict)".
   - The code and `results.json` may keep the computed labels, but the text must call them
     "descriptive, not pre-registered verdicts".
2. **R-4 (R-12 wording).**
   - In §1.6 (l.268-272), P2.7, F2-10, RESEARCH_NOTES l.552-553, `learning/Q_LEARNING_VALIDATION.md` l.34,
     `learning/DEVELOPMENT_JOURNAL.md` l.1297 and CURRENT_STATE l.7, replace "not a Q-Learning issue" (and
     the Hebrew equivalent) with: class (i) by the pre-registered rule; the spec reward is near-indifferent
     between the best ≤ 90° and > 90° KEEP cells for advanced (+0.009/step).
   - Add that with 3 courses the CI is the range of the three course differences, that the overall best
     advanced cell is (3,0,3) > 90°, and that the best cells are selected on the same data.
   - Conclude: R-12 does not require a Q-Learning defect, but the evidence does not exclude exploration or
     coverage effects. The hand-off to Phase 4 and ALG-003E is unchanged.
3. **R-2.** Delete "usually attributed to Watkins and Dayan, 1992;" from P2.4 (l.443), or mark it explicitly
   as "not in `references/`, not provided by the owner, not cited". Keep Kaelbling et al. (1996) as the only
   named candidate.
4. **R-3.** Rewrite P2.4 item 1 so that it says: "for a deterministic MDP the sup-norm error contracts by at
   most 1 − α(1 − γ) = 0.99 over any interval in which every pair is updated at least once; a single update
   can increase an individual entry's error; HC-2 shows the factor on a self-loop."
5. **R-5.** In §1.1 and §1.11 item 2 (and D-077 if desired), say that the on-disk `config.json` is the copy
   rewritten at 07:29:33 by the full run (identical deterministic content). Say also that the pre-run order
   rests on the session's shell log and is not verifiable from file timestamps.
6. **R-6.** In P2.8 and §1.7, add α = 0.05 to the settings that are negative on at least one metric. Add one
   sentence: with 3 seeds the CI equals the seed range, and default completion (0.992) leaves ≤ 0.008
   headroom, so the screen has little power to contradict the default.
7. **R-7.**
   - (a) Qualify HC-5 "exactly" ("for the dyadic rewards used").
   - (b) Qualify answer 1 ("within T = 100 000; EPS0.1 and FAST behaviours reach the optimal policy but not
     Q\*").
   - (c) Change answer 3 to "median value loss 0.38-0.41 (per-seed max 0.81)".
   - (d) Add the E3 caveat (V\* ≡ 20; only reward noise at Q\*; H/L a free choice under the rule) where E3 is
     called "large-gap stochastic".
   - (e) Relabel F2-6 with one of the four labels.
8. Optional: **R-8**, one sentence on the structural U4 = 0 of Model A under the level-bounds gate.
9. Add a "Cycle 2" section to IMPLEMENTATION.md listing each change (finding ID → file:line). Run the full
   suite and `node docs/tests/logic.test.mjs` again and report the counts.

### Human input needed
- None for this cycle. The previously open owner items are unchanged: the convergence-theorem citation,
  D-080, D-081 and the metric-IV definition.

---

## Cycle 2: 2026-12-22

### Scope reviewed
- `workflow/tasks/ALG-002/IMPLEMENTATION.md`: the "Cycle 2" section (§2.1-§2.4) and the in-place corrections
  it lists.
- `docs/RESEARCH_NOTES.md` §12 (l.538-560), `learning/Q_LEARNING_VALIDATION.md` §5 (l.30-34), and
  `learning/DEVELOPMENT_JOURNAL.md` l.1297.
- `results/alg002/reference/final.csv`, used to verify the two newly cited numbers.
- Carry-over accepted by the Orchestrator: `learning/CURRENT_STATE.md` belongs to the concurrent ALG-003E
  developer and was not judged.

### Earlier findings
| ID | Status now | Evidence |
|----|-----------|----------|
| R-1 | resolved | The P2.9 usefulness answer and RESEARCH_NOTES l.550-552 now say the pre-registered primary verdict is "not shown" and that the secondary arms are "reported without a verdict". IMPLEMENTATION l.239 adds a note under the §1.5 table, and the learning note §5 is aligned. `grep -i "partly useful"` over IMPLEMENTATION, RESEARCH_NOTES, the learning note and the journal finds it only in the Cycle 2 corrections log and reviewer prompt (l.239, 667, 700, 715), which quote the withdrawn text. CURRENT_STATE l.7 still says "partly useful"; this is the accepted carry-over. |
| R-2 | resolved | "Watkins" now appears only in the Cycle 2 log (l.668, 703, 719). It is absent from P2.4, `docs/DECISIONS.md` and `docs/MDP_DESIGN.md`. Kaelbling 1996 remains a candidate source only. |
| R-3 | resolved | P2.4 item 1 (around l.490-494) now gives the per-update bound \|e′\| ≤ (1 − α)\|e\| + αγ‖e‖∞. It says 0.99 bounds the sup-norm error over a sweep that updates every pair at least once, and that HC-2 is the self-loop special case. This is mathematically correct. |
| R-4 | resolved | The R-12 conclusion in P2.7, RESEARCH_NOTES l.552-556, learning note l.34 and journal l.1297 now has all of the following: class (i) by the rule "on weak evidence"; the CI is the min..max of three differences; the best cell (3,0,3) is above 90°; selection on the same courses; the KEEP-only proxy; and "It is not shown that Q-Learning plays no part". "Not a Q-Learning issue" now appears only in the corrections log (l.670). |
| R-5 | resolved | §1.1 l.35 and §1.11 l.631-632 now say that `config.json` is rewritten by `run()` (mtime 07:29:33.1) and that the order of events is a developer statement. |
| R-6 | resolved | P2.8 l.550 now lists α = 0.05 (completion −0.025). l.554 and §1.7 l.325 state that 3 seeds give a CI equal to the range of the 3 seed differences, and that a default completion of 0.992 leaves ≤ 0.008 headroom. |
| R-7 | resolved | All five parts are fixed, with one wording nit (N-1 below). (a) HC-5 is qualified, with the 1e17 counter-example (l.450-451). (b) Answer 1 says "within the tested budget". (c) "median value loss ≤ 0.41, per-seed maximum 0.81" is in P2.9 answer 3. (d) The E3 caveat (V\* ≡ 20; only reward noise at Q\*; H and L a free choice) is in P2.9 and RESEARCH_NOTES l.542-544. (e) F2-6 is relabelled MODELLING LIMITATION (l.596). |
| R-8 | resolved (optional item applied) | IMPLEMENTATION l.241: U4 = 0 for QL-A unguarded is now stated as a property of Model A by construction. |
| R-9 | closed | No action was required. |

**The two new numbers, recomputed from `results/alg002/reference/final.csv`:**
- **E1 max_err at T, by condition:**
  - EPS0.1-0: 0.1668-0.7596
  - EPS0.1-pess: 0.2064-2.1797
  - FAST-0: 0.0907-0.6224

  The combined range is 0.0907-2.1797, so "0.09-2.18" is correct for these three conditions.
- **E2 value loss:** the per-seed maximum over the non-oracle conditions is 0.80976, so "0.81" is correct.

**N-1 (info, no change required).** P2.4 item 1 names the conditions behind the range: EPS0.1-0,
EPS0.1-pess and FAST-0. Two other places say "under ε = 0.1 behaviours and FAST-0 … max_err 0.09-2.18":
P2.9 answer 1 (l.560-561) and RESEARCH_NOTES l.541-542. Read literally, that also covers EPS0.1-opt, whose
max_err is 0.0048-0.021, outside the stated range. The intended conditions are clear from P2.4, so this is a
precision nit only. If convenient, the Orchestrator can add "(EPS0.1-0/-pess)" when transferring Part 2.

### Test run
Restricted run, as instructed (the ALG-003E files are still changing):
```
.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/test_alg002_bellman_oracle.py tests/test_alg002_exploration_ties.py tests/test_alg002_persistence_resets.py tests/test_alg002_js_q_learning.py tests/test_alg002_reference_experiment.py tests/test_alg002_usefulness_experiment.py tests/test_learning_docs.py tests/review/test_alg002_independent.py
248 passed in 102.57s (0:01:42)
```
`node docs/tests/logic.test.mjs` → `All 76 tests passed ✔`.

The full suite was not run in this cycle; the Orchestrator runs it after ALG-003E settles. At that point,
`learning/CURRENT_STATE.md` must name my two review files and be aligned with R-1 and R-4 (the accepted
carry-over).

### Findings (Cycle 2)
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| N-1 | info | IMPLEMENTATION.md l.560-561; RESEARCH_NOTES l.541-542 | "ε = 0.1 behaviours" is broader than the conditions behind 0.09-2.18 (EPS0.1-opt is lower). This is a wording nit only. | open (optional) |

All earlier findings R-1..R-8 are resolved; R-9 is closed. No blocking finding remains.

### Verdict
`APPROVED`

This approval assumes two follow-ups by the Orchestrator, outside ALG-002's ownership: aligning
`learning/CURRENT_STATE.md` with R-1 and R-4 (and naming my review files), and running the full suite after
ALG-003E settles.
