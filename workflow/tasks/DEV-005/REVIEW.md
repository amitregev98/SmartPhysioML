# DEV-005: Review

Author: Reviewer

## Cycle 1: 2026-12-05

### Scope reviewed
- Diff / files: `backend/reward/__init__.py`, `backend/reward/set_reward.py` (read in full);
  `git diff backend/simulation/patient.py` (guard only: new `SimulationNumericalError`, `_exp`,
  `_check_finite`, `_check_finite_positive`, docstring paragraph, checks at session start, per
  repetition and end of set; no other line changed); `git diff tests/test_package_boundaries.py`
  (additive: `backend.reward` in core/rl/safety rows, new `reward` row, new static test; nothing
  removed or weakened); new `tests/test_reward.py`, `tests/test_simulator_numerics.py`,
  `tests/test_reward_curves.py`; `experiments/reward_curves.py`; doc diffs (MDP_DESIGN §10,
  RESEARCH_NOTES §6.6, §7, §8, DECISIONS D-034 + D-032 note, ADVISOR_QUESTIONS A-13/P-16, ROADMAP).
- Task records: TASK.md, PLAN.md (rev. 1), IMPLEMENTATION.md (Cycle 1).
- Unchanged, confirmed by `git status`/`git diff --quiet HEAD`: `backend/simulation/profiles.py`,
  `requirements.txt`, `pyproject.toml`, `experiments/demo_simulation.py`,
  `tests/test_demo_simulation.py`, `tests/test_simulated_patient.py`,
  `tests/review/test_dev004_independent.py`, `learning/`.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | Package exists with the PLAN §4.2 API (plus two documented public helpers `time_score`, `challenge_score`). Imports: `math`, `dataclasses`, `enum`, `typing` only; reviewer AST test `test_reward_source_imports_only_the_standard_library` passes. Boundary rows as planned; `test_package_respects_import_boundaries[reward/core/rl/safety/simulation]` pass. |
| AC-2 | PASS | Oracle written from PLAN §4.3-4.5 (`oracle()` in the reviewer file) agrees on 3000 seeded random configs × observations, all components within 1e-12, `missing` tuple identical; `total == fsum(components)` exactly; `min_total ≤ total ≤ max_total`; each component in [0, weight] (`test_oracle_agrees_on_random_configs_and_observations`). `max_total`/`min_total` equal the PLAN formulas over 200 random configs; default (5, −5). `math.fsum` used for the total (`set_reward.py:374`) and for `max_total` (`:202`). |
| AC-3 | PASS | Spy object with exploding non-observable attributes: the reward reads exactly the seven fields and nothing else (`test_reward_reads_only_the_seven_observable_fields`). `SetResult` and `LatentSnapshot` raise `TypeError` (developer test and `test_identical_observations_give_identical_rewards_regardless_of_hidden_state`). `LatentSnapshot` fields (`session_index`, `set_index`, `session_capacity_deg`, `fatigue_start`, `fatigue_end`) share no name with the seven fields. Real observations from all six profiles over all 60 settings are accepted (`test_guarded_simulator_observations_always_feed_the_reward`). Static "no hidden-state words" test passes. |
| AC-4 | PASS | `penalty = quit_penalty if outcome is PATIENT_QUIT else 0.0` (`:372`); bonus only on SESSION_COMPLETED (`:368`). Reviewer test over 1000 random configs: SAFETY_STOP penalty and bonus are always 0, and total(SAFETY_STOP) − total(PATIENT_QUIT) = P. Outcome string values equal `StepOutcome`/`TerminationReason` values (`test_outcome_strings_match_the_episode_module`); developer mapping test covers terminal/truncated agreement. Inconsistent outcome/observation combinations raise (7 parametrised reviewer cases). |
| AC-5 | PASS | Missing → 0 and named in fixed order ("accuracy", "movement_quality", "time"); E4 = −5.0 with all three missing (hand-derived). Missing accuracy also gives challenge 0 without an extra entry. |
| AC-6 | PASS (with R-1) | NaN, ±inf, < 0, > 1 for A/Q; NaN/inf/negative T; m > R, m < 0, R < 1; bools, strings, `np.int64` for ints → `TypeError`/`InvalidObservationError` as specified; nothing clamped (developer `test_values_are_never_clamped`; reviewer tests). Config: invalid values `ValueError`, wrong types `TypeError`, overflowing `max_total` `ValueError`. Edge: Python ints beyond float range raise a bare `OverflowError` (R-1). |
| AC-7 | PASS | Developer tests with weights 1e-300/1e300 and tau 1e-300/1e300, T = 0/1e-300/1e300 pass; reviewer random configs finite. Pure: equal inputs → equal frozen breakdown. |
| AC-8 | PASS | `simulation_example_reward_config().challenge is None`; `RewardConfig(...)` without the argument defaults to None (`test_challenge_shaping_is_off_by_default`). g(A) re-derived: g(0.45) = 1 − 0.15/0.3 = 0.5, g(0.95) = 1 − 0.05/0.3 = 0.8333, g(1.0) = 0.6667, g(0.3) = 0; script curve output matches. Risks (1)-(5) documented in MDP_DESIGN §10 and RESEARCH_NOTES §8.5. |
| AC-9 | PASS | Reviewer random-pair test (1000 configs, challenge OFF): total non-decreasing in A and Q, non-increasing in T, and more completed repetitions (same per-rep time) never lower a SAFETY_STOP total. Every PATIENT_QUIT total < 0 with the example config (2000 random observations); analytically total ≤ 3 + (R−1)/R − 5 < 0. |
| AC-10 | PASS (with R-2) | **Byte identity reproduced independently:** (a) executing the pre-guard `git show HEAD:backend/simulation/patient.py` as a separate module over the developer's protocol gives `2160 695d88a6…bb805`, the pinned digest; (b) my own protocol (seeds 1000..1005 with `default_rng([seed, 7])`, all 60 Model A settings cycled, 2160 sets) gives `224196674985e5b1…7217a5` for both old and new code (now pinned in the reviewer file); (c) the milestone-1 demo `experiments.demo_simulation.main(['--seed','2026'])` stdout is identical old vs new (sha256 `f7c12c58…3589`, 6049 chars). R-1 cases raise `SimulationNumericalError` naming the quantity (developer tests; reviewer `precision_sd_deg = 1e308` → "reached angle"/"sum of errors"). Guard never clamps (checks only raise). `profiles.py` unchanged; DEV-004 reviewer tests pass unmodified. Documented deviation: `time_noise_sd = 1000` only overflows for a positive draw (a negative one gives time 0, valid): correct. |
| AC-11 | PASS | `.venv/Scripts/python.exe -W error -m experiments.reward_curves --seed 2026` exit 0; header "SIMULATION-ONLY…"; sections [1]-[5]; E1-E8 totals in [4] (3.3750, 4.3750, −2.8750, −5.0000, 2.1250, 3.9500, 4.6167, 4.3750); diagnostic table identical to the one in IMPLEMENTATION.md and RESEARCH_NOTES §8.4. No file written without `--svg-dir` (`git status` unchanged); SVG well-formedness and determinism covered by `tests/test_reward_curves.py` (writes to `tmp_path`). |
| AC-12 | PASS (with R-3) | MDP_DESIGN §10 formulas match the code (checked line by line); termination table, mapping, sign-rule conformance ("too easy → r ≈ 0 not implemented") present. RESEARCH_NOTES §6.6 (guard, digest, R-2 pairing), §8 (values, examples, data categories, easy-bias, risks). D-034 "Proposed"; `git diff docs/DECISIONS.md` only additions, no status changed. [SIM] labels present. [SIM] values in code equal PLAN §4.8, which fixed them before any run, so no value was tuned after seeing results. |
| AC-13 | PASS | Full suite passes with warnings as errors (pyproject); `requirements.txt`, `pyproject.toml` unchanged; no new dependency. |

### Hand derivation of E1-E8 (independent, exact fractions)
s_time: E1 tau = 25/5 = 5 → (12 − 5)/8 = 7/8; E3 tau = 14/2 = 7 → 5/8; E6 tau = 3 ≤ 4 → 1.
E1 = 0.8 + 0.7 + 0.875 + 1 = 3.375; E2 = E1 + b = 4.375; E3 = 0.5 + 0.6 + 0.625 + 0.4 − 5 = −2.875;
E4 = −5; E5 = E3 + 5 = 2.125; E6 = 1 + 0.95 + 1 + 1 = 3.95; E7 = 3.95 + (1 − 0.1/0.3) = 4.6167;
E8 = 3.375 + g(0.8) = 3.375 + 1 = 4.375. All match code, tests, script and docs
(`test_worked_examples_by_hand`, `test_hand_values_match_the_documented_rounded_totals`).

### Independent tests (`tests/review/test_dev005_independent.py`, 41 tests)
| Test | Purpose | Result |
|------|---------|--------|
| `test_oracle_agrees_on_random_configs_and_observations` | PLAN-derived oracle vs code, 3000 random cases incl. challenge ON, SAFETY_STOP with (completed False, early False); bounds, exact fsum, per-component ranges | pass |
| `test_max_and_min_total_match_the_plan` | max/min total formulas | pass |
| `test_worked_examples_by_hand[E1..E8]`, `test_hand_values_match_the_documented_rounded_totals` | exact-fraction E1-E8 | pass |
| `test_reward_reads_only_the_seven_observable_fields` | spy object; structural observable-only proof | pass |
| `test_reward_source_imports_only_the_standard_library` | AST import whitelist | pass |
| `test_identical_observations_give_identical_rewards_regardless_of_hidden_state` | SetResult/LatentSnapshot rejected; real obs == copied 7 fields | pass |
| `test_safety_stop_never_gets_the_quit_penalty_and_differs_from_quit_by_exactly_p` | termination rule, 1000 random configs | pass |
| `test_outcome_strings_match_the_episode_module` | enum value agreement | pass |
| `test_inconsistent_outcome_or_observation_raises[7]` | consistency rules | pass |
| `test_every_quit_is_negative_with_the_example_config` | quit sign | pass |
| `test_missing_scores_zero_and_is_named_but_invalid_raises` | missing vs invalid | pass |
| `test_wrong_types_raise_type_error[8]` | bool/str/float/np.int64 not coerced | pass |
| `test_huge_integers_fail_loudly` | adversarial 10**400 (documents R-1) | pass |
| `test_challenge_shaping_is_off_by_default` | default OFF | pass |
| `test_challenge_off_total_is_monotone_on_random_pairs` | monotonicity in A, Q, T, m | pass |
| `test_guarded_simulator_matches_the_reviewer_digest_of_the_pre_guard_simulator` | own digest computed with HEAD simulator | pass |
| `test_guard_raises_instead_of_clamping_for_huge_precision_noise` | guard fails loudly | pass |
| `test_tiny_capacity_that_overflows_the_demand_now_raises` | documents the behaviour change R-2 | pass |
| `test_huge_quality_noise_is_not_an_error_and_stays_in_range` | guard does not over-reach | pass |
| `test_guarded_simulator_observations_always_feed_the_reward` | 6 profiles × 60 settings → valid reward inputs | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
Before adding the reviewer file:  1012 passed in 33.50s
Reviewer file alone:              41 passed in 0.49s
Full suite with reviewer file:    1053 passed in 28.50s
```

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `backend/reward/set_reward.py:104, 113-118, 295, 343, 350` | A Python `int` beyond float range (e.g. `completion_time_s=10**400`, `target_accuracy=10**400`, a config weight `10**400`) raises a bare `OverflowError: int too large to convert to float` from `math.isfinite` / division, instead of `InvalidObservationError` (observation) or `ValueError` (config) as PLAN §4.4 specifies for out-of-range values. It still fails loudly, so no wrong reward can result. | open (non-blocking) |
| R-2 | minor | `backend/simulation/patient.py:199` (`_check_finite("relative demand d_k", …)`); `docs/RESEARCH_NOTES.md` §6.6 | Behaviour change for absurd but valid profiles: with `reach_capacity_deg = 1e-307` (or 5e-324) and theta = 150, the pre-guard simulator returned a finite observation (immediate quit, m = 0); now it raises `SimulationNumericalError` (demand overflows). The check is prescribed by PLAN §4.6 and ordinary profiles are byte-identical, but the docs only say 1e-300 is "valid but outside the meaningful domain" and do not state that smaller capacities now raise. | open (non-blocking) |
| R-3 | note | `docs/RESEARCH_NOTES.md` §8.4, `docs/MDP_DESIGN.md` §10 | Easy-bias is reported honestly and was predicted before the run (PLAN §4.5). One nuance: "highest at the easy setting for all six profiles" (default) includes `advanced`, where easy beats medium by only 0.007 (3.979 vs 3.972), also within sampling noise; the noise caveat is given only for the challenge-ON/intermediate case. | note |
| R-4 | note | repository root | Untracked `.codex/` and `AGENTS.md` (created 08:08) are not mentioned by either task's IMPLEMENTATION.md and are not Developer-owned paths; the Orchestrator should account for them before any commit. | note |
| R-5 | note | `experiments/reward_curves.py:286` | Sentinel `-1e9` for "best so far" is a bare number (not clinical); `-math.inf` would be cleaner. Cosmetic. | note |

### Verdict
`APPROVED`

All thirteen acceptance criteria pass. The reward matches an oracle derived from the plan, reads only
the seven observable fields, never penalises a safety stop, keeps challenge shaping OFF by default,
and the guard leaves every ordinary simulator result and the milestone-1 demo byte-identical
(reproduced independently against the pre-guard code). R-1 and R-2 are minor and non-blocking.

### Recommended follow-ups (non-blocking; may be folded into a later task)
1. R-1: in `backend/reward/set_reward.py`, make `_is_real`, `_config_real`, `_read_fraction` and the
   time check convert with `float(value)` inside `try/except OverflowError` and raise
   `InvalidObservationError` (observations) or `ValueError` (config). Expected: `10**400` in any
   numeric field gives the documented exception type; add a regression test.
2. R-2: add one sentence to `docs/RESEARCH_NOTES.md` §6.6 (and optionally the `patient.py` docstring):
   "a capacity so small that theta / A_k overflows (about A0 < 1e-306 for theta = 150) now raises
   `SimulationNumericalError`; before the guard it produced an immediate quit". Expected: the
   behaviour change is documented.
3. R-3: add "within sampling noise" for the `advanced` default margin (0.007) in RESEARCH_NOTES §8.4.
