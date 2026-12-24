# RES-003: Review

Reviewer: independent. Scope: docs-only deliverable `docs/REWARD_RESEARCH.md` plus
`experiments/reward_term_analysis.py` and `tests/test_reward_term_analysis.py`.

## Cycle 1

### Method
Equations re-derived from `backend/reward/set_reward.py` (read in full, l.170-402); E1-E5 and 400
random observations recomputed with an independent reference in
`tests/review/test_res003_independent.py`; both evidence commands re-run into the scratchpad
(`...\scratchpad\rv_res003\curves.txt`, `term.txt`), never the repo; citations checked against
`references/extracted/*.txt` and `docs/`; `git diff 15925d3 -- backend/reward` is empty.

### Acceptance criteria
| AC | Verdict | Evidence |
|----|---------|----------|
| AC-1 twelve sections, English, SIMULATION-ONLY header | PASS | doc l.3-5 header; sections 1-12 present (l.7, 42, 119, 231, 299, 340, 375, 400, 532, 557, 611, 634) |
| AC-2 every term has equation, range, file:line, matching code | PASS with R-2 | table l.77-86 vs `set_reward.py:361-389`, `251-262`, `265-276`; ranges CONTINUE [1,4], SESSION [2,5], quit [-5, -1-1/R], safety [0,4] confirmed by 400-sample random check (test `test_equations_match_reference_on_random_observations_and_ranges`). The plan's [0,4] was correctly overridden by the code. One loose phrase: R-2 |
| AC-3 one-step derivation, P-1/P-2, saturation, sign rule, break-even, [SIM] evidence | PASS | eq. 3.1 correct (w>=0, P>=0, ordering gives easiest cell); multi-step Claim 3.2 tagged [HYP]; break-even one-step closed form h = (x-4)/(x+5) verified (4.4 gives 0.0426, 5.0 gives 0.1000, 8.0 gives 0.3077); all quoted numbers match the re-run (below). Wrong zone statement in 4.1 f: R-1 |
| AC-4 distinct subsections for hacking, misspecification, scaling, challenge, improvement, safe progression, shaping, immediate/long-term, Markov | PASS | 4.1-4.5, 5.1-5.3, 6, 7 |
| AC-5 >= 3 candidates, exact equations, parameters, Markov, kappa=0 | PASS | C1-C4 l.417-518. Algebra verified: C1 kappa=0 equals default (review test, 100 random cases, plus developer test); C3 deviation `max(0, dD)` is correct and matches the plan's own sentence; C4 terminal form r_base - Phi(s) gives sum gamma^t F_t = -Phi(s0) (review test `test_c4_shaping_telescopes_to_minus_phi_s0`); step sizes 1/12, 1/6, 1/9 verified. Markov verdicts justified (C2 no, C1/C3/C4 as Markov as the default); shaping assumption list (form and gamma, state-only, Markov, terminal/truncation, executed action, optimality only) is complete for this project |
| AC-6 evidence classes tagged, no invented citation | PASS with R-3 | grep: only the specification (lines 110, 114, 117, 118 confirmed), Tsiakas (§4.4 p.4 reward exponential and Gaussian mean 3 at txt l.189-197; §5.5 quit model l.312; quit assumption l.157-158 confirmed), interview lines 13, 40, 49, 50 confirmed (tagged [CLIN]); Ng et al. 1999 appears at l.342 labelled "general background, not cited from the repository" with no title, page or theorem; Sutton and Barto named only as not used; no other year found by grep. Class mixing is cosmetic: R-3 |
| AC-7 protocol with pre-registered predictions, falsifiers, reward-independent primary measures | PASS | section 10 l.557-609: P-C1..P-C4, P-M with falsifiers, D-042 measures primary, sensitivity post-hoc, guards. DEV-008 counts (K_rep 10, E 300, K_e 100, 5 sets) confirmed in `docs/EXPERIMENTS.md` l.54-58 and `run_experiments.py:96` |
| AC-8 at least 8 RQ questions each linked to a [CLIN] item | PASS | RQ-1..RQ-12 l.619-632; local numbering clash with DEV-008 "RQ-12" disclosed |
| AC-9 no change to backend, references, existing tests, results, `.codex/`, `AGENTS.md` | PASS | `git diff 15925d3 -- backend/reward` empty; RES-003 touched only the three new files plus its task folder. The other modified backend/tests/learning files belong to QA-002 and earlier tasks; not attributable to RES-003 |
| AC-10 DECISIONS.md Proposed rows | DEFERRED (accepted) | Orchestrator restriction; `git diff -- docs/DECISIONS.md` is empty. The D-047 text in IMPLEMENTATION.md was read: one error, R-1 (F-d) |
| AC-11 CURRENT_STATE, journal | DEFERRED (accepted) | Orchestrator restriction; journal text read, no invented dates (dates marked "per task records", hours unknown) |
| AC-12 suite green, pyright clean | PASS for RES-003 files, see suite result | 10 developer tests + 9 review tests pass; pyright on the two new files 0 errors |

Default reward unchanged: `git diff 15925d3 -- backend/reward` is empty.
Privacy: grep counts for `amitr`, `Amit`, `Regev`, `OneDrive`, `Desktop`, `C:\Users` and the
Hebrew folder name are 0 in the document, the script, the test and IMPLEMENTATION.md.

### Evidence re-run (seed 2026)
- `python -m experiments.reward_curves --seed 2026`: E1 3.3750, E2 4.3750, E3 -2.8750, E4 -5.0000,
  E5 2.1250, E6 3.9500, E7 4.6167, E8 4.3750; diagnostic rows (limited 3.894/4.608, 2.067/2.092,
  -3.979/-3.979; advanced 3.979/4.646, 3.972/4.642, 3.844/4.732) all identical to the document.
- `python -m experiments.reward_term_analysis --seed 2026 --samples 200`: every cell of the
  table in section 3.4 (best cell, D, mean, rho default and challenge), the per-term rho and
  quit-rate figures (limited hardest quit 0.960, quitP 4.800, total -3.979; advanced time and
  completion rho nan), the C1 table (all 36 values) and the break-even table (all 12 values
  incl. gamma 0.99) match the document exactly.
- Scratch checks quoted in the document were reproduced with the script's helpers: cells within
  0.05 of the best default mean: limited 4, intermediate 11, advanced 40, fatigue_sensitive 5,
  gradually_improving 4, variable 11; C1 kappa = 1 cells (1,0,3), (2,0,3), (4,0,3), (1,0,3),
  (1,0,3), (2,0,3), all quit rate 0, limited accuracy term 0.44.

### Findings
| ID | Severity | Where | Finding | Required change |
|----|----------|-------|---------|-----------------|
| R-1 | Medium (factual error) | `docs/REWARD_RESEARCH.md` l.251-253 (4.1 f); also IMPLEMENTATION.md D-047 text, F-d | The text says that with the challenge term ON the best cells move "to the smallest zone and 10 repetitions" and that the band is met "by shrinking the zone". The run shows the best challenge cells are (0,2,3) for limited and gradually_improving (zone level 2 = the LARGEST zone, 15 deg), (0,1,3) for intermediate, fatigue_sensitive, variable (middle), and (0,0,3) only for advanced. `settings_for` confirms level 2 = 15 deg tolerance. What is constant is angle level 0 and 10 repetitions. The "zone shrinking" reading of the hacking risk is therefore not supported for 5 of 6 profiles. | Correct 4.1 f to "smallest angle, 10 repetitions, zone small, middle or large depending on profile"; remove or qualify "by shrinking the zone"; keep the granularity [HYP]. Apply the same wording when the D-047 F-d text is inserted ("smallest, middle or largest zone"). Section 3.4 bullet and the C1 statement at l.443 (smallest zone at kappa = 1) are correct. |
| R-2 | Low | `REWARD_RESEARCH.md` l.88 | "accuracy and quality are None exactly when m = 0 (:354-355)". The code only requires None when m = 0 (raises otherwise); it does not require non-None when m > 0. | Reword to "must be None when m = 0". |
| R-3 | Low (tag hygiene) | l.60-68, 98-109, 133-137, 352-366, 261 | Code facts and mathematical proofs are tagged [SIM], and 4.2 uses the double tag [SIM]/[CLIN]. Not a numerical or citation problem, but the classes are slightly blurred because a code fact is not a simulator finding. | Optional: add one sentence to the legend saying that [SIM] also covers statements about this repository's code and the arithmetic of the [SIM] configuration, and split the double tag in 4.2. |
| R-4 | Info | l.290-297 | Line wrapping in 4.5 is broken (short lines). Cosmetic. | Optional. |

No invented clinical threshold found: theta_A 0.6, band [0.6, 0.9], kappa, lambdas are all marked
[SIM] / "TBD - requires validation"; the interview is tagged [CLIN] and not used as a rule.

### Script and tests
`experiments/reward_term_analysis.py`: reviewed in full. Uses only public APIs, writes nothing,
common random numbers, `break_even_hazard` bisection is sound (monotone decreasing in h for
hard > quit reward; returns 0 or 1 at the edges), `spearman` uses average ranks (ties checked
against `np.corrcoef` in the review test). No forbidden imports. Pyright: 0 errors.
Independent tests added: `tests/review/test_res003_independent.py`, 9 tests: E1-E5, 400-case
equation and range check, one-step closed form, Spearman, C1 kappa = 0, C4 telescoping, C3
step sizes, script structure and no-write.

### Test results
Command: `.venv/Scripts/python.exe -m pytest tests/review/test_res003_independent.py tests/test_reward_term_analysis.py -q -p no:cacheprovider`
Result: 19 passed (10 developer + 9 review; review file alone: 9 passed in 1.69s).
Pyright (`experiments/reward_term_analysis.py`, `tests/test_reward_term_analysis.py`): 0 errors, 0 warnings.
Full suite (`.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`): 1 failed, 1794 passed in 2990.83s.
The single failure is `tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files`
(CURRENT_STATE.md does not yet name the new RES-003 files). It is expected: the CURRENT_STATE update was deferred
by the Orchestrator (AC-11) and QA-002 is editing `learning/` in parallel. It is not a RES-003 defect and must be
re-run green after the sequential CURRENT_STATE update, which must name `REWARD_RESEARCH.md`,
`reward_term_analysis.py`, `test_reward_term_analysis.py`, `test_res003_independent.py` and the RES-003 task files.

### Addendum: pyright and test stability (Orchestrator note)
- Pyright reported 7 errors in `tests/review/test_res003_independent.py` (SimpleNamespace passed as
  `ObservedSetPerformance`). Fixed by building real `SetObservation` objects and adding type hints; no Any, cast
  or ignore. `pyright` on the file: 0 errors, 0 warnings.
- `test_worked_examples_e1_to_e5` and `test_analysis_script_cell_count_easiest_best_and_no_repo_write` failed in
  another agent's run because that run caught my first draft: the E3 observation used 10 s instead of 14 s
  (tau 7 s gives s_time 0.625), and the script test used the `advanced` profile with 20 samples, where the
  easiest-cell margin is within noise. Both were test errors, corrected before the final run (E3 T = 14 s;
  profile `limited`, 30 samples, a clear margin). They revealed no defect in the deliverable. Three consecutive
  runs of the file: 9 passed each time.

### Verdict
CHANGES_REQUIRED

Numbered corrections (all documentation, small):
1. (R-1) Fix `docs/REWARD_RESEARCH.md` section 4.1 f and the D-047 F-d wording as described above.
2. (R-2) Reword the "None exactly when m = 0" phrase.
3. (R-3, R-4) Optional tag and wrapping tidy-up; not blocking.
After 1 and 2 the deliverable meets every acceptance criterion; no further review of the maths is needed.

## Cycle 2 - verification

### Method
Re-ran `python -m experiments.reward_term_analysis --seed 2026 --samples 200` into the scratchpad
(`...\scratchpad\rv2_res003\term.txt`, nothing written to the repo). Recomputed the C1 kappa = 1 cells with the
script's own helpers (`analyse_profile`, `c1_one_step_value`). Read the changed passages of
`docs/REWARD_RESEARCH.md` and the D-047 F-d text in IMPLEMENTATION.md.

### Findings re-checked
| ID | Status | Evidence |
|----|--------|----------|
| R-1 | RESOLVED | Re-run, section [1], best challenge cells: limited (0,2,3), intermediate (0,1,3), advanced (0,0,3), fatigue_sensitive (0,1,3), gradually_improving (0,2,3), variable (0,1,3). Doc 3.4 bullet (angle level 0, 10 repetitions, zone 2/1/0 by profile), 4.1 f (largest zone for limited and gradually_improving, middle for intermediate, fatigue_sensitive, variable, smallest only for advanced; "never raising the angle"), and 4.4 ("repetition dimension and, for some profiles, the zone dimension; angle stays at level 0") all agree with the run. Zone level 2 = 15 deg, larger zone = easier (`difficulty.py:43`). The D-047 F-d text carries the same corrected wording. The 3.4 table rows match the run. Section 8 C1 statement: kappa = 1 cells recomputed (1,0,3), (2,0,3), (4,0,3), (1,0,3), (1,0,3), (2,0,3), all quit rate 0; every one has zone level 0 (smallest) and repetitions level 3 (10), so "smallest zone and 10 repetitions" is true per profile (the doc's exclusion of `advanced` is only because its angle is high, 4, and does not make the statement false). |
| R-2 | RESOLVED | 2.3 now says "must be None when m = 0", which matches the one-directional check. |
| R-3 | RESOLVED | The legend now states that code facts and derivations are tagged [SIM] and that mixed paragraphs tag each sentence. In 4.2 the double tag is split into "[SIM] ... [LIT] ... [CLIN]" per sentence; grep finds no remaining `[X]/[Y]` double tag. |
| R-4 | RESOLVED (minor) | 4.5 wrapping repaired. One line in 4.1 f (the "[HYP] With R = 10 ..." sentence, about 119 characters) is slightly longer than its neighbours; purely cosmetic, not a finding. |

No new error introduced in the touched passages. Minor wording note, not a finding: "with a low angle level" in section 8 C1 is loose for angle level 2 of 5 (intermediate, variable) and level 4 (advanced is excluded); the numbers in the doc itself are right.

### Other checks
- `git diff 15925d3 --stat -- backend/reward`: empty (default reward unchanged). QA-002 edits elsewhere in backend are not RES-003's.
- Privacy grep over the doc, script, test and IMPLEMENTATION.md: `amitr` 0, `Amit` 0, `Regev` 0, `OneDrive` 0, `Desktop` 0, `C:\Users` 0, Hebrew folder name 0.
- Tests: `.venv/Scripts/python.exe -m pytest tests/test_reward_term_analysis.py tests/review/test_res003_independent.py -q -p no:cacheprovider` gives 19 passed in 1.09s. No Python file changed in Cycle 2, so the Cycle 1 full-suite and pyright results stand; the one Cycle 1 suite failure (CURRENT_STATE porcelain list) is tied to the deferred AC-11 update and must be re-run green after it.
- AC-10 and AC-11 remain deferred by the Orchestrator and are not findings.

### Verdict
APPROVED
