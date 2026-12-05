# DEV-004: Review

Author: Reviewer

## Cycle 1: 2026-12-04

### Scope reviewed
- New: `backend/simulation/profiles.py`, `backend/simulation/patient.py`, `experiments/__init__.py`,
  `experiments/demo_simulation.py`, `tests/test_simulated_patient.py`, `tests/test_patient_profiles.py`,
  `tests/test_demo_simulation.py`; changed: `backend/simulation/__init__.py` (docstring),
  `tests/test_package_boundaries.py` (R-1 fix from DEV-002/003 and the new `simulation` row).
- Docs: `docs/RESEARCH_NOTES.md` §6, `docs/MDP_DESIGN.md` §7/§9 notes, `docs/DECISIONS.md` (D-032),
  `docs/ROADMAP.md`, `README.md`.
- `git status`: no change to `requirements.txt` or `pyproject.toml` (no new dependency).
  Changes to `CLAUDE.md`, `.claude/**`, `workflow/STATUS.md|TASKS.md|WORKFLOW.md` are the
  Orchestrator's and were not reviewed as developer work. RES-002/DEV-002/003 work is already approved.
- `git diff docs/DECISIONS.md | grep '^-[^-]'` prints nothing: only additions, no status changed.
  D-032 is **Proposed**.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | Line-by-line comparison of `patient.py:106-205` with PLAN §4.3: C_n (l.112), recovery (l.139), A_k (l.155), d_k (l.157), s_k (l.159), p_k with `min(1, ·)` (l.161), strict `u < p` (l.162), aim/e/err/hit (l.166-170), q clip (l.172), t (l.174-176), F update with `min(1, ·)` (l.178), m = 0 rules (l.191-194), quit ends session (l.203). Draw order: `standard_normal()` per session (l.110); per repetition `random()` then `standard_normal(3)` before the quit check (l.150-151). I confirmed `standard_normal(3)` equals three scalar draws in numpy 2.4.6. Independent oracle `OraclePatient` (written from the plan, scalar draws) matches every observation and latent field (rel 1e-12) over 6 profiles x 60 settings x 3 seeds x up to 3 sets, and the generators stay aligned afterwards (`test_ac1_oracle_matches_every_field_over_sessions_and_sets`). Quit paths: `test_ac1_oracle_covers_quits_on_first_and_later_repetitions` asserts that both zero-repetition and mid-set quits occurred and matched; `test_ac1_quit_on_first_repetition_consumes_exactly_four_draws`. |
| AC-2 | PASS | Developer sweeps `test_invariants_*`; my oracle comparison covers the same space including multi-set sessions. Edge cases: fatigue saturates at exactly 1.0 with phi = 50 and kappa = 0.999, A_k stays > 0, outputs finite (`test_fatigue_saturates_at_one_and_capacity_stays_positive`). m = 0 gives `None` metrics and time 0.0 (developer test and mine). |
| AC-3 | PASS | Guaranteed by construction, not by chance: tau enters only `hit_k` (P-1); F^(2) >= F^(1) gives A smaller, d, s, p larger by induction, all updates monotone, and `min(1, ·)` clipping preserves order (P-2); with equal draws the shorter set is a prefix (P-3); `u >= 0` and strict `<` give no quit when p = 0 (P-4). Counterexample search: `test_crn_p1_p2_p3_hold_for_random_valid_profiles` (12 random valid profiles, kappa up to 0.99, phi up to 0.5, lam up to 2, 8 seeds) found none. Repetition-level prefix identity of P-3: `test_p3_first_repetitions_are_identical_repetition_by_repetition`. P-4 premise (s_k <= s_star at 30/15/3 for every profile, 50 seeds): `test_p4_premise_strain_stays_below_tolerance_at_the_easy_setting`. Scope note: R-2. |
| AC-4 | PASS | `test_fatigue_starts_at_zero_and_recovers_between_sets`, `test_new_session_resets_fatigue_and_counts_sessions`, `test_perform_set_needs_an_active_session`, `test_quit_ends_the_session_until_a_new_one_starts`; my oracle checks `(1 - rho)` recovery and session_active after quits. |
| AC-5 | PASS | `profiles.py:91-146` matches the PLAN §4.5 table exactly (defaults plus overrides checked by hand; demo section [4] prints the same values). Validation covers every field (range, NaN, inf, bool, non-number, empty name). The four seed-fixed comparisons exist with 300 samples. No value was changed from the plan. |
| AC-6 | PASS | Only `np.random.Generator` accepted (`patient.py:81`; int, None, RandomState rejected in tests). `test_simulation_does_not_touch_global_random_state` and `test_simulation_code_uses_no_global_numpy_random_functions` (mine). Same/different seed tests pass. |
| AC-7 | PASS | Simulation imports only `math`, `dataclasses`, `numpy`, `backend.core.difficulty`, `backend.simulation.profiles` (my allow-list test `test_simulation_imports_only_numpy_stdlib_and_backend_core`, no relative or dynamic imports). Developer deny-list row `simulation` forbids `backend.rl`, `backend.safety`, `backend.reward` and CV/web/DB. `grep -i "optimal|success|reward|policy|agent" backend/simulation/*.py`: all hits are in docstrings (the disclaimer); my tokenize-based test confirms for names, comments and non-docstring strings. |
| AC-8 | PASS | `SetObservation` has exactly the 8 observable fields; fatigue and C_n are only in `LatentSnapshot` (`test_observation_has_no_latent_quantities`, developer `test_fatigue_is_only_in_the_latent_snapshot`). |
| AC-9 | PASS | Exact command run three times (see below). Exit 0, also with `-W error`. Sections [1]-[7], header line 2 "SIMULATION-ONLY...", "60 states, 7 actions", the rejected INCREASE_ANGLE at (4, 2, 3), the `level_range` override, four episode outcomes, six profiles, "= yes" / "= no" in [7]. No files written (`test_demo_writes_no_files`). |
| AC-10 | PASS | RESEARCH_NOTES §6.1-6.5: formulas, table, properties, circularity statement (verbatim from PLAN §4.6), limitations, all under a [SIM] heading. MDP_DESIGN §7 (hidden history) and §9 (observation fields, fatigue latent only) notes. D-032 Proposed. ROADMAP row and README "Simulation demo" labelled simulation-only. No existing status changed. |
| AC-11 | PASS | Full suite below. The output of the exact command matches the block in IMPLEMENTATION.md byte for byte (after CRLF normalisation). |

### Circular-validation assessment
- Performance depends only on latent capacity, precision, fatigue and noise versus the physical
  `ExerciseSettings`. No formula references a reward, a policy, a target success rate or an
  "optimal" difficulty. The class does not receive levels or actions.
- Improvement is exogenous: C_n depends only on n (developer test with sigma_day = 0 confirms
  C_n = A0 + g n after very hard sessions).
- Profile values: the stated reason ("span the SIM difficulty configuration") is a scale calibration
  to the action range, not to any reward or agent; none exists yet. Results in the demo (for example
  accuracy 0.000 at the hard setting for most profiles) show no sign of tuning toward a "sweet spot".
- Observation/latent split is correct. Fatigue reaches the observation only indirectly, through the
  quality, time and quit effects, which is intended (these are the observable symptoms).

### Independent tests
File: `tests/review/test_dev004_independent.py` (40 tests, all pass).

| Test | Purpose | Result |
|------|---------|--------|
| `test_ac1_oracle_matches_every_field_over_sessions_and_sets` (x6) | Independent re-implementation of PLAN §4.3, field-by-field, multi-set, generator alignment | PASS |
| `test_ac1_oracle_covers_quits_on_first_and_later_repetitions` | Both quit paths actually exercised and matched | PASS |
| `test_ac1_quit_on_first_repetition_consumes_exactly_four_draws` | Draws on a quit at k = 1 | PASS |
| `test_fatigue_saturates_at_one_and_capacity_stays_positive` | F clip at 1, kappa near 1, finite outputs | PASS |
| `test_no_quit_when_quit_rate_is_zero_even_at_the_hardest_setting` | lam = 0 never quits | PASS |
| `test_p4_premise_strain_stays_below_tolerance_at_the_easy_setting` (x6) | P-4 premise, not just its consequence | PASS |
| `test_crn_p1_p2_p3_hold_for_random_valid_profiles` (x12) | Counterexample search over random valid profiles | PASS |
| `test_p3_first_repetitions_are_identical_repetition_by_repetition` (x6) | P-3 prefix at repetition level | PASS |
| `test_simulation_does_not_touch_global_random_state` | No global RNG use (numpy and `random`) | PASS |
| `test_simulation_imports_only_numpy_stdlib_and_backend_core` | Allow-list boundary, no relative/dynamic imports | PASS |
| `test_simulation_code_uses_no_global_numpy_random_functions` | Only `np.random.Generator` referenced | PASS |
| `test_circularity_words_appear_only_in_docstrings` | Tokenize scan incl. "optimal", "success" | PASS |
| `test_observation_has_no_latent_quantities` | Exact observable field set | PASS |
| `test_demo_writes_no_files` | Demo writes nothing; header line | PASS |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
855 passed in 13.89s
```
(815 developer/earlier tests plus my 40.) Review file alone: `40 passed in 0.92s`.

Demo (outputs captured in the session scratchpad, outside the repository):
```
.venv/Scripts/python.exe -m experiments.demo_simulation --seed 2026   -> exit1=0
.venv/Scripts/python.exe -W error -m experiments.demo_simulation --seed 2026 -> exit2=0
.venv/Scripts/python.exe -m experiments.demo_simulation --seed 2027   -> exit3=0
diff run1 run2 -> no output (SAME_SEED_IDENTICAL)
diff run1 run3 -> differ (section [6] values change); run3 [7]: "same seed (2027) twice: identical results = yes", "different seed (2028): identical results = no"
diff run1 <IMPLEMENTATION.md block> -> MATCHES_IMPLEMENTATION_MD
```

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `patient.py:112`, `:175`; `profiles.py` validation | Valid but extreme parameters break numerics: `time_noise_sd=1000` or `session_variability_sd=1000` raise `OverflowError: math range error` from `math.exp`; `reach_capacity_deg=1e308, improvement_per_session_deg=1e308` gives C_n = inf; `reach_capacity_deg=1e-300` gives a completion time of about 3e303 s. No SIM profile is anywhere near these values, so no effect on this task. Worth handling (upper bounds on the log-scale SDs, or documentation) before any task sweeps random profiles. | open (non-blocking) |
| R-2 | minor | CRN design (`patient.py` draw order), RESEARCH_NOTES §6.3 | The CRN properties hold for the first set, and for later sets only while both runs have consumed the same number of draws. A quit (`break` skips the remaining repetitions' draws) or a different R shifts the stream for every later set and session. The docs correctly say "for a first set", but a DEV-005+ experiment comparing difficulty sequences on the same seed will not get pointwise-paired patients. Suggest noting this in RESEARCH_NOTES when experiments are designed (for example one generator per session). | open (non-blocking) |
| R-3 | minor | `docs/DECISIONS.md` D-032, "Alternatives" | "an adaptive patient that reacts to the difficulty history (rejected: circular)" overstates the case: a dose-response patient is not circular in itself (PLAN §9 defers it), and the model's fatigue already reacts to the difficulty within a session. Suggest "deferred (PLAN §9); higher risk of circularity" at the next doc touch. | open (non-blocking) |
| R-4 | minor | `profiles.py:135-139`, PLAN §4.5 | `gradually_improving` at session 0 is not `limited`-like in quit tolerance (s_star 0.5 versus 0.3); demo [6] medium: completion 1.000 versus 0.945. This follows the approved plan table and the developer flagged it; noted so the profile description is not read as "limited plus improvement". | open (non-blocking, info) |
| R-5 | minor | `tests/test_simulated_patient.py:189-198` | The developer P-3 test does not check the repetition-level prefix stated in PLAN §4.4 (only sums and the quit count); covered by my `test_p3_first_repetitions_are_identical_repetition_by_repetition`. | open (non-blocking, info) |

Carried over: DEV-002/003 review **R-1** (core row lacked CV/web/DB bans) is **resolved**:
`tests/test_package_boundaries.py:15,20` now forbids `mediapipe, cv2, fastapi, starlette, sqlalchemy,
sqlite3` for `core`; the `rl` and `safety` rows keep all earlier prefixes (only `sqlite3` added); no
assertion was weakened.

### Earlier findings (cycle > 1)
n/a (Cycle 1).

### Verdict
`APPROVED`

All eleven acceptance criteria pass, the formulas and the draw order match PLAN §4.3 exactly
(independent oracle), the CRN properties are guaranteed by construction, and no circular-validation,
scope or dependency problem was found. R-1 to R-5 are non-blocking notes for later tasks.

### Correction instructions for the Developer (if CHANGES_REQUIRED)
None.

### Human input needed (if BLOCKED)
None. D-032 remains Proposed; all profile values remain [SIM] and not clinical.
