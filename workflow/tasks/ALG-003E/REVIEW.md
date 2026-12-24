# ALG-003E: Review

Author: Reviewer

## Cycle 1: 2026-12-24

> Every number below is SIMULATION-ONLY `[SIM]`. None is clinical.

### Scope reviewed
- Inputs read: TASK.md (DR-1..DR-7), PLAN.md (§3-§13, AC-1..AC-19), IMPLEMENTATION.md Cycle 1,
  `docs/EVALUATION_ROOT_CAUSES.md`, `docs/PROFILE_AUDIT.md`, the appended section of
  `docs/WEB_AGENT_EVALUATION.md`, D-090..D-092 in `docs/DECISIONS.md`.
- Code inspected: `experiments/root_causes.py` (imports, `feasible_directions`, `apply_stop_rule`,
  `cluster_ci`, the M5 bound, the E3 mixture), `experiments/profile_audit.py` (imports),
  `scripts/evaluate_web_agent.py` l.120-140, `scripts/pretrain_web_agent.py` l.60-235,
  `backend/safety/constraints.py` l.120-158, `backend/simulation/patient.py` l.142-230,
  `backend/simulation/profiles.py`.
- Raw outputs: `results/alg003e/root_causes/*` and `results/alg003e/profiles/*`. Recomputed with my own
  aggregation code (csv and numpy only, not the Developer's `classify`).
- Git, read-only. Nothing under `backend/` or `scripts/` is newer than 2026-12-22.
  `docs/js/learner.js` was modified on 2026-12-22 at 14:51. Its diff is ALG-003 C-9 / D-087
  (`storedAgentProblem`), so it is not ALG-003E work. The other `docs/tests/*` files that are new since
  12-22 belong to ALG-003 (`dyna_validation`, `persistence`, `fakes/`). There are no golden-file changes.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | `sha256sum docs/js/model/dyna_q_prior.json` gives `521d8da0…c8518` (identical); mtime 2026-12-20. `e0.json` has before = after. No ALG-003E file is under `backend/`, `scripts/`, `docs/js/**` or golden (see above). `test_prior_sha256_unchanged`. |
| AC-2 | PASS | Imports are numpy, the standard library, `backend`, `experiments`, and `scripts` via importlib (root_causes.py l.18-73, profile_audit.py l.20-50). `grep root_causes\|profile_audit backend` finds nothing. The Developer's `--help` tests pass. |
| AC-3 | PASS | IMPLEMENTATION.md §3.1-3.2 and EVALUATION_ROOT_CAUSES §2-3. The None count is 0: I recomputed `accuracy_none` = 0 over all 9,210 runs.csv rows. The cited source does not hold it (R-7). |
| AC-4 | PASS | `test_original_metric_reproduces_evaluate_web_agent` passes. My own aggregation of runs.csv reproduces the published cells (`test_published_seed77_cells_recomputed`). |
| AC-5 | PASS | The Developer's bitwise tests pass (rerun). |
| AC-6 | PASS | `e0.json`: E0a and E0b passed, max \|ΔQ\| = 4.996e-7 ≤ 5e-7, no differing greedy states. 84/84 `e0a_reproduction.csv` rows match. From raw rows: prior 0.6755 → 0.68, advanced 0.0110 → 0.01, rule 0.8565 → 0.86, rule advanced 0.1403 → 0.14, fixed completion 0.78. |
| AC-7 | PASS | Pre-registration was written at 14:43:59 and the pilot at 14:44:11 (`timing.csv`), before the E1 jobs. I recomputed `apply_stop_rule` from the recorded pilot seconds: 2682.7 s full, then 2012.6 → 1948.2 → 1906.2 → 1646.7 s after steps 1-4. Every step was needed and they ran in order. The pre-reduction projection is not disclosed (R-6). |
| AC-8 | PASS (with the disclosed reductions) | G-train has 3 seeds (stop step 4) and E6 has one ensemble (step 1). Wall time: see R-6. |
| AC-9 | PASS | SENSITIVITY_S1/S2/S3 are separate labelled columns in summary.csv and the doc tables. S4 is absent. R\* is labelled "constructed, non-deployable" and E4 rows "counterfactual patient". |
| AC-10 | PASS | E8 cites `results/alg001/state_representation/differences.csv`. I checked the Bt row at 26,400, with guards, all, M3i: 0.171786 [0.067328, 0.241775], positive. It matches. Q0 was run because `results/alg003/` is absent. |
| AC-11 | PASS | `hypotheses.csv` has HE-1..HB-1 plus HT-1. HR-b, HS-2 and HG-1 fail; HG-2, HQ-1 and HB-1 are inconclusive. Their predictions are identical to `preregistration.json`. |
| AC-12 | FAIL (content) | The table and answers are present, but answer "≈ 1 % advanced" item 6 and the WEB_AGENT_EVALUATION pointer state a claim that is not established and is approximately contradicted (R-1). Smaller overstatements are R-3, R-4 and R-5. |
| AC-13 | PASS | My `test_profile_audit_markdown_table_matches_get_profile` parses the 13 markdown rows against `get_profile`. Every value is "assumption, no source". One source location is misattributed (R-8). |
| AC-14 | PASS | Every §5.3 ID has a verdict in claims.csv. The C-fs-2 rule is in preregistration.json ("at every eligible difficulty") and was applied mechanically (57/60, so it fails). |
| AC-15 | PASS | The ALG-003E hunk is additions only. The other hunk is the earlier INT-001 note. |
| AC-16 | PASS | D-090, D-091 and D-092 are Proposed. `git diff docs/DECISIONS.md` has no removed lines. |
| AC-17 | PASS | No dependency was added. Every value is labelled [SIM]. No clinical value or new reference: only Tsiakas §5 via S-B, and no DOI or other citation. |
| AC-18 | NOT VERIFIED / partly | The full suite was not run, by Orchestrator instruction. The scoped run passes (below). The new tests take about 50 s, against the 30 s target (disclosed, R-9). |
| AC-19 | PASS | E-R12a, E-R12c and E-R12d are cited, not re-run. |

### Independent verification of the requested items

**1. E0 gate.** Reproduced from the raw rows (AC-6). The prior SHA is unchanged.

**2. Propositions.**
- **M1.** I derived the corners by enumerating all 60 states with `valid_actions`. The only state with no
  harder move is (4,0,3), and the only one with no easier move is (0,2,0). The guard operators
  (`constraints.py`: D-048 removes harder iff A < 0.6, D-055 removes easier iff A ≥ 0.9) match the metric
  (`evaluate_web_agent.py` l.126, l.130), so the proof is correct. From raw runs.csv, appropriate =
  needed − infeasible and wrong = 0 hold in **450 of 450 courses**, for both rule gates.
- **M2.** Guarded wrong is 0 in every guarded E1, E5-"both" and E6 row. The unguarded prior has wrong > 0
  for all six profiles (2,314 wrong moves).
- **M3.** Holds: fixed_start has 0 appropriate and 0 wrong in every row.
- **M4.** An exclusion, correctly handled.
- **M5.** The bound is valid: h ≤ 5 + E in all 2,250 courses, and observed ≤ bound (capped at 1, 6-decimal
  rounding). It is tight for the rule on advanced. The advanced maxima are 0.241 (rule), 0.340 (prior)
  and 0.625 (R\*), confirmed. **However, the bound depends on the policy's own easier moves E, so it caps
  only the measured policies** (R-1).
- **Does the metric structurally favour the rule?** Supported for the five non-advanced profiles. By M1
  the rule attains 1 − infeasible/needed, and S1 = 1.000 for the rule (recomputed). The docs correctly
  say the bias is not uniform.
- **R\* label.** The 0.906 is correctly labelled "constructed, non-deployable" everywhere. My own
  recomputation gives 0.9062.

**3. Causal claims about advanced.**

| Claim | Recomputed | Supported? |
|---|---|---|
| P(HIGH at start) = 0.995 | Own kernel of patient.py (Poisson-binomial over reps, 80-node Hermite over C_n). Sets 1-5 match claims.csv within 1e-4, and the (4,0,3) values within 1e-3 | Yes |
| One-step gains −0.253 / −0.252 / +0.154 | Read from e3_reward.csv, and the E3 mixture recomputed as Σ share·gain in 12/12 cells (2e-6). I did not re-derive the reward kernel; the Developer's simulator cross-check is 3/3 within 4 SE | Yes, as one-step quantities. The causal link to the 0.41 Q-gap is overstated (R-5) |
| 64 % other-profile updates | 0.6426 is the **needed-decision-weighted mean of per-state shares**. The pooled share is 0.746, and the DECREASE_ZONE share at (2,1,1) is 0.660 | Yes, but the doc does not say which share (R-4) |
| 88.5 % D-055 removal | guard_changed/decisions on advanced: D-055 only 0.8855, D-048 only 0.000, both 0.8855. D-055-only advanced appropriate 0.0177 = both | Yes |
| Ensemble 0.105 → 0.011 | Member mean 0.1046 (seeds 0.000, 0.014, 0.058, 0.070, 0.381), ensemble 0.0110 | Numbers yes. One ensemble; the mean is driven by seed 2026 (3 of 5 members ≤ 0.06). Stated causally in §7 (R-5) |
| σ = 3 counterfactual (σ = 5 → 0.79) | 0.7920, Δ +0.7743 [0.750, 0.799] | Yes, correctly labelled counterfactual |
| G-train +0.123 from 3 seeds | Paired differences 0.066, 0.111, 0.193, mean 0.1232. The reported CI [0.066, 0.193] is exactly the sample range: with n = 3, P(all resamples = min) = 1/27 > 2.5 % | Number yes. "positive / contributes" is not a 95 % inference (R-3) |

**G-train guarded = unguarded (the Developer's observation).** I confirmed it from the raw rows: 0 of 540
course rows differ, and guard_changed is 0. Explanation, which I checked on a fresh guarded
`pretrain("B", guard=True)` run (40 sessions per profile; test below):
1. The mask is a function of the Model B state (D-072), so at state s the guard blocks a fixed set B(s).
2. Guarded training only executes permitted actions. Dyna-Q planning replays only observed (s, a) pairs.
   So every blocked pair keeps update count 0 and Q = Q0 = 0. This is asserted exactly.
3. KEEP has index 0, is never blocked, and greedy ties go to the lowest index.

So the unguarded greedy action equals the guarded one at every state where max over permitted Q > 0.
This is a **sufficient condition, not a theorem**. In the short run, greedy actions differ at states whose
best permitted Q is ≤ 0. For example, state 81 has a LOW level with untrained permitted pairs at 0, and the
tie goes to a blocked lower index. The test asserts that every mismatch lies in that set. In the
30,000-session runs no evaluated state was of this kind.

**4. Pre-registration.**
- Stop rule: confirmed (AC-7).
- Failed and inconclusive hypotheses: reported verbatim, nothing reworded. HB-1 was registered against
  7,500 sessions. After stop step 2 it is tested against 15,000. This is disclosed, but strictly HB-1 as
  registered is "not testable", and the 15,000 contrast is a substitute (R-6).
- Sensitivity columns: labelled.
- Wall time: the two flagged runs (B0|14 at 74,275 s and G-train|2026 at 74,286 s) ran concurrently on
  the 2 workers. Their siblings took 285-311 s (B0) and 542-548 s (G-train). That puts the suspension at
  about 73,740-73,990 s (20.5 h), which is consistent with host suspension. So compute is about
  **1,750-2,000 s**, and the stated 1,750 s is the low end (R-6). Determinism plus E0b (which uses B0|14's
  table) supports "results unaffected".
- Deviation 4: `feasible_directions` is a pure function of two frozen dataclasses, so caching it cannot
  change a result. The full settings still use `CHECKPOINTS = (7_500, 15_000, 30_000)` and
  `BUDGET_PER_PROFILE = 5_000`. Quick mode only affects `make_settings(True)`. No effect on full results.

**5. Profile audit.** The table matches `profiles.py` (test). There are no invented sources. The S-A quote
is at profiles.py l.3-5 (cited as l.3-6). The S-B and S-E quotes exist. **The S-D quote exists only in
`workflow/tasks/DEV-004/PLAN.md` l.244-249, not in RESEARCH_NOTES §6.2** (R-8). The claim results are
confirmed:
- C-fs-2: 57/60 (48 strict) under the pre-registered "every eligible" rule;
- gradually_improving: A0 + g·19 = 165, and E[C_n] (70 + 5n)·exp(0.03²/2) matches within 1e-3;
- ν and λ are identical across all six profiles.

**6. Labels and decisions.** No IMPLEMENTATION BUG was found. The metric, the guards, the M1 identity and
E0 all check out. D-090..D-092 are Proposed and additions-only.

### Independent tests
| Test (`tests/review/test_alg003e_independent.py`) | Purpose | Result |
|------|---------|--------|
| `test_prior_sha256_unchanged` | AC-1 | pass |
| `test_infeasible_corners_are_exactly_the_two_grid_corners` | M1 premise from `valid_actions` | pass |
| `test_m1_rule_identity_holds_per_course` | M1 on 600 raw course rows | pass |
| `test_m2_guarded_wrong_is_zero_everywhere` | M2 plus unguarded wrong > 0 per profile | pass |
| `test_m3_fixed_start_never_appropriate` | M3 | pass |
| `test_accuracy_none_branch_never_reached` | None count = 0 | pass |
| `test_m5_bound_is_valid_and_below_0_9_on_advanced` | M5 validity and the measured maxima | pass |
| `test_published_seed77_cells_recomputed` | E0a and the 86 % decomposition, own aggregation | pass |
| `test_e0_record` | E0 record | pass |
| `test_advanced_chain_numbers` | 5661 / 0.9966 / 0.9823, 88.5 %, σ swap, 64.3 % | pass |
| `test_e3_mixture_is_the_update_weighted_mean_of_profile_gains` | E3 mixture and start-state gains | pass |
| `test_ensemble_vs_members_and_gtrain_contrast` | 0.105 → 0.011; G-train +0.123; CI = range | pass |
| `test_gtrain_guarded_and_unguarded_evaluations_identical` | raw identity | pass |
| `test_guarded_training_never_touches_blocked_pairs_so_unguarded_greedy_equals_guarded` | mechanism (fresh pretrain run) | pass |
| `test_profile_audit_markdown_table_matches_get_profile` | 13×6 doc table vs `get_profile`; ν, λ identical | pass |
| `test_advanced_p_high_at_start_and_corner_independent_kernel` | own patient.py kernel vs C-adv-2 | pass |
| `test_gradually_improving_capacity_reaches_165` | C-gi-1 analytic; C-fs-2 counts | pass |

Helpers (not collected by pytest):
- `tests/review/alg003e_recompute.py`: prints every recomputed number above.
- `tests/review/alg003e_metric_ceiling.py`: the exploratory ceiling computation for R-1.

### Test run
Scoped by Orchestrator instruction, because a concurrent ALG-003 developer is active. The full suite was
**not** run.
```
.venv/Scripts/python.exe -m pytest -q tests/test_alg003e_root_causes.py tests/test_alg003e_profile_audit.py tests/test_learning_docs.py tests/review/test_alg003e_independent.py
230 passed in 67.17s (0:01:07)

.venv/Scripts/python.exe -m pytest -q tests/review/test_alg003e_independent.py
17 passed in 2.08s

node docs/tests/logic.test.mjs
All 76 tests passed ✔
```

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | major | `docs/EVALUATION_ROOT_CAUSES.md` §7 "Why ≈ 1 % for advanced" item 6; `docs/WEB_AGENT_EVALUATION.md` appended section ("a room bound below 0.9 for every policy"); IMPLEMENTATION.md §3.5 item 6 | "Even a perfect policy is capped. The M5 bound is below 0.9 in every advanced course" overstates what was proved. M5 is (5 + E + app_easier)/needed, where E is the policy's own number of easier moves. It was measured only for the 5 evaluated policies, so it bounds those trajectories and no others. The §3 wording ("for any policy that does not deliberately move easier at MEDIUM sets") is correct; the §7 and WEB_AGENT_EVALUATION wording drops that qualifier. Counter-evidence: `tests/review/alg003e_metric_ceiling.py` builds a long-run approximation of the guarded MDP from the exact set-1 band map (`e4_band_map.csv`). It ignores fatigue, set index and course restarts. Its maximal advanced appropriate share is **0.904**, reached by a stationary guarded policy that holds zone ±5° at 7 reps, raises the angle on HIGH and lowers it on MEDIUM. It is an approximation, but it shows the ceiling is near 0.9, not "far below" it. Also, item 6's parenthetical "(the rule 0.13, R\* 0.44)" gives *achieved* appropriate values, not bound values (the bound maxima are 0.241 and 0.625). | open |
| R-2 | — | — | (merged into R-1: the mislabelled parenthetical numbers) | — |
| R-3 | minor | EVALUATION_ROOT_CAUSES §5 E5 and §6 row "Pre-training vs run-time"; IMPLEMENTATION §3.4 | G-train − B0 advanced +0.123 [0.066, 0.193] "positive / contributes" rests on 3 paired seeds. The percentile-bootstrap "CI" is exactly the sample range (min 0.066, max 0.193), so it is not a 95 % interval. The classification should carry "below the 5-seed rule; the interval is the range of 3 values". The "PROPOSED IMPROVEMENT candidate" label sits next to point estimates that are worse on all-profile appropriate (−0.138) and completion (−0.045 [−0.083, −0.002]); the label should state that trade-off. | open |
| R-4 | minor | EVALUATION_ROOT_CAUSES §5 E3 (HS-3 "64.3 % of real updates"), §7 item 3 ("64-66 %") | It is unclear which share is meant. 0.643 is the needed-decision-weighted mean of per-state shares; the pooled share over those states is 0.746, and 0.660 is the DECREASE_ZONE-specific share at (2,1,1). | open |
| R-5 | minor | EVALUATION_ROOT_CAUSES §7 items 3 and 5 | Causal wording goes beyond the evidence. (a) "For them the zone move has a negative expected gain, **so** the learned Q(KEEP) exceeds Q(DECREASE_ZONE) by 0.41": the one-step mixture gain at (2,1,1), t = 1, is −0.016, so most of the 0.41 gap is continuation value, which E3 does not measure. (b) "Averaging five seeds lowers advanced appropriate further: the members average 0.105, the ensemble 0.011": this is one ensemble, descriptive, and the member mean is driven by seed 2026 (0.381; the other four are 0.000-0.070). | open |
| R-6 | minor | EVALUATION_ROOT_CAUSES §8; IMPLEMENTATION Deviations 2-3; hypotheses.csv HB-1 | (a) The compute estimate "about 1,750 s" is the low end. The sibling durations put the suspension at 73,740-73,990 s, so compute is about 1,750-2,000 s, possibly above the 1,800 s cap. The suspension is inferred from the timing pattern, not logged. (b) The full-design projection (2,682.7 s, reproduced) is not reported. (c) HB-1 was registered against 7,500 sessions. Its 15,000 substitute should be reported as "registered HB-1 not testable (stop step 2); substitute contrast inconclusive". | open |
| R-7 | minor | EVALUATION_ROOT_CAUSES §2 and IMPLEMENTATION §3.1 cite `e0.json` `accuracy_none_total`; `attribution.csv` state-representation row | `e0.json` has no `accuracy_none_total` key. The value 0 is correct from the runs.csv `accuracy_none` column. `attribution.csv` says "pending" for state representation although E8 outputs exist (DR-6 reserves "pending" for missing outputs). This is disclosed as Deviation 6, but the machine-readable output still contradicts the doc. | open |
| R-8 | minor | `docs/PROFILE_AUDIT.md` §1 S-D row | "`docs/RESEARCH_NOTES.md` §6.2 = `workflow/tasks/DEV-004/PLAN.md` §4.5". The quoted text is only in DEV-004/PLAN.md l.244-249; RESEARCH_NOTES §6.2 is the value table and does not contain it. Also, S-A is at profiles.py l.3-5 (cited l.3-6). | open |
| R-9 | minor | AC-18 | The new tests take about 50 s, against the ≈ 30 s target (disclosed). The full suite is still pending the Orchestrator run. No code change is required if the Orchestrator accepts it. | open |
| R-10 | info | IMPLEMENTATION Deviation 1 | Edits to `experiments/root_causes.py` were made by a Bash script (role-rule violation, disclosed). The resulting content is covered by tests and this review. No correction is needed. | open (informational) |

No IMPLEMENTATION BUG was found. No architecture violation was found. No invented clinical value or
reference was found.

### Verdict
`CHANGES_REQUIRED`

### Correction instructions for the Developer
1. **R-1.** In `docs/EVALUATION_ROOT_CAUSES.md` §7 item 6, the appended section of
   `docs/WEB_AGENT_EVALUATION.md` and IMPLEMENTATION §3.5:
   - Replace "Even a perfect policy is capped" and "a room bound below 0.9 for every policy" with a
     statement limited to the evaluated policies. For example: "for the five evaluated policies the M5
     bound stays below 0.9 in every advanced course (maxima: rule 0.241, prior 0.340, R\* 0.625). M5 does
     not cap a policy that regains room by easier moves at MEDIUM sets."
   - Correct the parenthetical so that it shows either the bound maxima or labelled achieved values.
   - Optionally note, as exploratory and approximate, that a long-run guarded-policy ceiling near 0.9 is
     not excluded (reviewer's `alg003e_metric_ceiling.py`).
   - Do not change the metric.
2. **R-3.** In §5 E5 and the §6 row:
   - label the G-train advanced contrast "3 seeds, below the 5-seed rule; the interval equals the range of
     the 3 paired differences";
   - make the classification "contributes (3 seeds, indicative only)";
   - state the completion and all-profile trade-off next to the PROPOSED IMPROVEMENT label.
3. **R-4.** Name the share, for example "needed-decision-weighted mean of per-state shares, 0.643 (pooled
   0.746)", and keep 0.660 explicitly as the DECREASE_ZONE share at (2,1,1).
4. **R-5.** Soften §7 items 3 and 5. Item 3: the one-step mixture gain is negative (−0.016 to −0.129), and
   the prior's 0.41 gap also includes continuation value, which is not measured. Item 5: "descriptive,
   one ensemble; member values 0.000-0.381, mean driven by one seed".
5. **R-6.** In §8 and IMPLEMENTATION:
   - state the compute estimate as a range (about 1,750-2,000 s), noting that it may exceed the 1,800 s
     cap;
   - say the suspension is inferred from the concurrent-run timings;
   - report the full-design projection of 2,682.7 s;
   - report HB-1 as "as registered: not testable after stop step 2; substitute 30k − 15k: inconclusive".
6. **R-7.** Either add `accuracy_none_total` to `e0.json` in the code path, or cite the runs.csv
   `accuracy_none` column instead. Make the `attribution.csv` state-representation row cite the E8 values
   rather than "pending", or label the row "see e8_state_representation.csv (cited)" without the word
   "pending".
7. **R-8.** Cite S-D as `workflow/tasks/DEV-004/PLAN.md` l.244-249 only, unless an identical quote is
   found in RESEARCH_NOTES (give the line). Correct S-A to l.3-5.

No production default, metric, reward, guard, profile or prior may change in the correction cycle.

## Cycle 2: 2026-12-24

### Scope reviewed
- IMPLEMENTATION.md "Cycle 2": the changes table, the corrected Part 3 passages and the reviewer prompt.
  The Cycle 1 Part 3 lines that were corrected are now marked "[R-1: corrected in Cycle 2]" (l.176,
  l.199).
- `docs/EVALUATION_ROOT_CAUSES.md`: §2 (l.42-43), §3 M5 (l.92-101), §5 E3 (l.148-160), §5 E5
  (l.186-197), §6 (l.235, l.242, l.244), §7 items 3, 5 and 6 (l.278-296), §8 (l.309-328).
- `docs/WEB_AGENT_EVALUATION.md`: the appended section.
- `docs/PROFILE_AUDIT.md` §1.
- `experiments/root_causes.py` l.1810-1832 (the attribution block).
- `experiments/profile_audit.py` `SOURCES`.
- No experiment was re-run. `results/alg003e/**` is unchanged since Cycle 1.
- Accepted carry-over, per the Orchestrator: `learning/CURRENT_STATE.md` is owned by the ALG-003
  developer this round and was not assessed for R-1.

### Earlier findings
| ID | Status now | Evidence |
|----|-----------|----------|
| R-1 | resolved | I grepped for "every policy", "perfect policy", "for any policy" and "unreachable" across the four places (EVALUATION_ROOT_CAUSES, WEB_AGENT_EVALUATION, IMPLEMENTATION Part 3, DECISIONS) and the learning journal and code map. The only remaining hits are M2 "every policy has wrong = 0", which is proved, and the superseded Cycle 1 lines, which are marked. §3 l.96-101, §6 l.235, §7 item 6 l.290-296 and the WEB_AGENT_EVALUATION section all limit the M5 statement to "the five evaluated policies" and say M5 "does not cap a policy that regains room by easier moves at MEDIUM sets". The bound maxima (0.241 / 0.340 / 0.625) are now separate from the achieved values (0.128 / 0.440 / 0.018, which match my recomputation). The exploratory 0.904 is cited together with its approximations. |
| R-2 | merged into R-1 | — |
| R-3 | resolved | §5 l.189-192 and §6 l.242: "3 seeds, below the 5-seed rule"; the paired differences 0.066, 0.111, 0.193 are listed, and the interval is called "the range of these 3 values, not a 95 % interval"; the classification reads "contributes (3 seeds, indicative only)". The PROPOSED IMPROVEMENT label now says "not adopted; not recommended on this evidence" and gives −0.138 and −0.045. |
| R-4 | resolved | §5 E3 l.152 (66.0 %, the DECREASE_ZONE share at (2,1,1)) and l.158-160 (64.3 %, decision-weighted, and 74.6 %, pooled) both match my recomputation (0.660, 0.6426, 0.7462). §7 item 3 is consistent. |
| R-5 | resolved | §5 l.154-155 and §7 item 3: the gap is "mostly continuation value, which E3 does not measure … a plausible contributor and not a demonstrated cause". §7 item 5: "descriptive, from one ensemble only", with member values 0.000-0.381 and the mean driven by seed 2026. WEB_AGENT_EVALUATION marks aliasing "(indicative)" and the ensemble "(one ensemble, descriptive)". |
| R-6 | resolved | §8 l.312-322: projection of 2,682.7 s with the reduction sequence, compute "about 1,750-2,000 s", "may therefore have exceeded the 1,800 s cap", and the suspension "inferred … not logged". §5 l.194-196 and §6 l.244: "HB-1 as registered … cannot be tested"; the substitute 30k − 15k is inconclusive. |
| R-7 | resolved (doc and code); `attribution.csv` not regenerated (accepted) | Doc §2 l.42-43 cites the `runs.csv` `accuracy_none` column and states that `e0.json` has no such field. §8 l.325-328 explains the stale "pending". **Code change:** the arm match is now `str(r["arm"]).startswith("BO")` at l.1827-1828 (the ALG-001 label is "BO (oracle: not deployable, upper bound)"). The `results/alg003e/root_causes/e8_state_representation.csv` arms are B0-term, B0-true, BF, BH, BO (oracle…) and Bt. Only the oracle row starts with "BO"; "B0-…" uses a zero. There is one matching row per scope, so `next(...)` is unambiguous: all −0.180 [−0.341, −0.020], advanced −0.132 [−0.317, 0.025], unguarded. The change only reads `e8_rows` after `e8_state_representation.csv` has been written, and it only fills the "state representation" attribution dict. No other output, metric, CI or hypothesis depends on it, so no full-run result changes; only that row of `attribution.csv` will change at the next run. Note for the next run: the row cites the **unguarded** BO contrast while doc §6 cites the guarded one (−0.007). Both are cited ALG-001 values and the row points to `e8_state_representation.csv`, so this is not a finding. |
| R-8 | resolved | PROFILE_AUDIT §1: S-A is `profiles.py` l.3-5 and S-D is `workflow/tasks/DEV-004/PLAN.md` §4.5 l.244-249, with an explicit note that the quote is not in RESEARCH_NOTES §6.2. Both match the files (checked in Cycle 1). `experiments/profile_audit.py` `SOURCES` was updated to match. My markdown-table test still passes. |
| R-9 | open, informational | The test time is unchanged (≈ 50 s against ≈ 30 s). It is left to Orchestrator acceptance and is not blocking. |
| R-10 | informational | — |

New observation (not a finding): doc §2 l.42-43 also mentions that the run's final console status
reported `accuracy_none_total` = 0. There is no file that records this. The verifiable source (`runs.csv`)
is cited first, and I recomputed it as 0, so no correction is needed.

### Test run
Scoped by Orchestrator instruction, because the ALG-003 experiment is still running. The full suite was
not run.
```
.venv/Scripts/python.exe -m pytest -q tests/test_alg003e_root_causes.py tests/test_alg003e_profile_audit.py tests/test_learning_docs.py tests/review/test_alg003e_independent.py
230 passed in 66.65s (0:01:06)

node docs/tests/logic.test.mjs
All 76 tests passed ✔
```

### Acceptance criteria (changes since Cycle 1)
- AC-12 now PASS (R-1, R-3, R-4 and R-5 resolved).
- AC-13: PASS (R-8 resolved).
- AC-3 and AC-7 citations: PASS (R-6 and R-7 resolved).
- AC-18 is still NOT VERIFIED until the Orchestrator's full-suite run (R-9).
- All other ACs are unchanged from Cycle 1 (PASS).

### Verdict
`APPROVED`

This is conditional only on the Orchestrator's own full-suite run (AC-18), which this review could not
perform under the scoped-test instruction. The stale "pending" cells in the 2026-12-22 `attribution.csv`
and the ALG-003-owned `learning/CURRENT_STATE.md` wording are accepted carry-overs.
