# DEV-005: Implementation Report

Author: Developer

## Cycle 1: 2026-12-05

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `backend/reward/__init__.py` | new: package docstring, re-exports | AC-1 |
| `backend/reward/set_reward.py` | new: `RewardOutcome`, `ObservedSetPerformance` (Protocol), `InvalidObservationError`, `TimeScoreConfig`, `ChallengeShapingConfig`, `RewardConfig`, `RewardBreakdown`, `reward_for_step`, `simulation_example_reward_config`, `simulation_example_challenge_config`, plus two small public helpers `time_score` and `challenge_score` | AC-1..AC-9 |
| `backend/simulation/patient.py` | numerical guard only: `SimulationNumericalError`, `_exp`, `_check_finite`, `_check_finite_positive`; checks at session start, per repetition and at the end of a set. No change of arithmetic order, values or draws | AC-10 (review finding R-1) |
| `tests/test_reward.py` | new, 140 tests (examples, validation, termination, mapping, properties, extremes, integration, boundary) | AC-1..AC-9 |
| `tests/test_simulator_numerics.py` | new, 8 tests: R-1 cases and the pinned digest | AC-10 |
| `tests/test_reward_curves.py` | new, 7 tests of the script | AC-11 |
| `tests/test_package_boundaries.py` | additive only: `reward` row; `backend.reward` added to the core, rl and safety rows; new static test "no hidden-state words in backend/reward". No assertion weakened or removed | AC-1, AC-3 |
| `experiments/reward_curves.py` | new: sections [1]-[5], optional `--svg-dir` | AC-11 |
| `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md`, `docs/DECISIONS.md`, `docs/ADVISOR_QUESTIONS.md`, `docs/ROADMAP.md` | reward section (formulas, termination table, sign-rule conformance), new §6.6 and §8, D-034 (Proposed) with rationale, text-only note under D-032, A-13 and P-16, one roadmap line | AC-12 |

`profiles.py`, `requirements.txt`, `pyproject.toml` and every existing test file except the additive
rows in `tests/test_package_boundaries.py` are untouched. No new dependency.

### Public API (`backend.reward`)
`RewardOutcome` (CONTINUE, SESSION_COMPLETED, PATIENT_QUIT, SAFETY_STOP), `ObservedSetPerformance`,
`InvalidObservationError(ValueError)`, `TimeScoreConfig`, `ChallengeShapingConfig`, `RewardConfig`
(with `max_total`, `min_total`), `RewardBreakdown`, `reward_for_step(observation, outcome, config)`,
`simulation_example_reward_config()`, `simulation_example_challenge_config()`, and (additional to the
plan) `time_score(seconds_per_repetition, config)` and `challenge_score(accuracy, config)`.
In `backend.simulation.patient`: `SimulationNumericalError(ArithmeticError)`.

### SHA-256 of the simulator output (AC-10)
Digest of `repr()` of every `SetResult`: 6 profiles x seeds 0..19 x settings (30,15,3), (90,10,5),
(150,5,10) x 2 sessions x 3 sets (a new session is started whenever the session is inactive), 2160 sets.
```
BEFORE editing patient.py: 695d88a6e06f6576c9089e2ca4abd18fe13fe5658a43e6304c3e47de767bb805
AFTER  editing patient.py: 695d88a6e06f6576c9089e2ca4abd18fe13fe5658a43e6304c3e47de767bb805   (identical)
```
The "before" value was computed with a throwaway `python -c` before the first edit and is pinned in
`tests/test_simulator_numerics.py::PINNED_DIGEST`.

### Worked examples E1-E8 (verified, no difference from the plan)
Computed by `reward_for_step`, checked in `tests/test_reward.py::test_worked_examples` to 1e-12.

| # | acc | q | time | comp | bonus | chal | quit | total |
|---|-----|---|------|------|-------|------|------|-------|
| E1 | 0.8 | 0.7 | 0.875 | 1.0 | 0 | 0 | 0 | 3.375 |
| E2 | 0.8 | 0.7 | 0.875 | 1.0 | 1.0 | 0 | 0 | 4.375 |
| E3 | 0.5 | 0.6 | 0.625 | 0.4 | 0 | 0 | 5.0 | -2.875 |
| E4 | 0 | 0 | 0 | 0 | 0 | 0 | 5.0 | -5.0 (missing: accuracy, movement_quality, time) |
| E5 | 0.5 | 0.6 | 0.625 | 0.4 | 0 | 0 | 0 | 2.125 |
| E6 | 1.0 | 0.95 | 1.0 | 1.0 | 0 | 0 | 0 | 3.95 |
| E7 | 1.0 | 0.95 | 1.0 | 1.0 | 0 | 0.6667 | 0 | 4.6167 |
| E8 | 0.8 | 0.7 | 0.875 | 1.0 | 0 | 1.0 | 0 | 4.375 |

Curves also match the plan: s_time(tau) 0..16 s = 1, 1, 1, 0.75, 0.5, 0.25, 0, 0;
g(A) = 0, 0, 0.5, 1, 1, 1, 0.8333, 0.6667. E6 > E1 and E7 > E8 hold (easy-bias).

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 | `backend/reward/`; boundary rows | `test_reward_package_imports_nothing_from_backend`, `test_package_respects_import_boundaries[reward, core, rl, safety, simulation]` | Done |
| AC-2 | `reward_for_step`, `RewardConfig.max_total/min_total` (fsum) | `test_bounds_components_and_exact_fsum_over_random_observations` (2000 observations x 2 configs, exact fsum), `test_worked_examples` | Done |
| AC-3 | `_read*` helpers read only seven fields | `test_objects_without_the_observable_fields_raise_type_error` (LatentSnapshot, SetResult, dict, str, None, int), `test_real_set_observations_from_every_profile_are_accepted_unchanged`, `test_reward_code_never_names_hidden_simulator_state` | Done |
| AC-4 | `_check_outcome`, penalty and bonus rules | `test_quit_penalty_only_on_patient_quit_and_bonus_only_on_session_completed`, `test_safety_stop_scores_the_same_observation_exactly_p_higher_than_a_quit`, `test_transition_result_mapping_for_all_four_kinds` | Done |
| AC-5 | `missing` tuple | `test_e4_reports_all_three_missing_measurements`, `test_missing_fields_contribute_zero_in_a_fixed_order`, `test_zero_repetitions_give_no_time_reward...` | Done |
| AC-6 | validation in `reward_for_step` and config `__post_init__` | `test_invalid_observation_values_raise`, `test_wrong_types_raise_type_error_and_nothing_is_coerced`, `test_invalid_*_config`, `test_overflowing_max_total_is_rejected`, `test_values_are_never_clamped` | Done (bool and wrong types raise TypeError, bad values InvalidObservationError, see below) |
| AC-7 | fsum, no unbounded intermediate | `test_extreme_weights_give_finite_totals` (1e-300, 1e300), `test_extreme_time_thresholds_and_times_give_finite_scores`, `test_reward_is_pure_and_deterministic` | Done |
| AC-8 | `ChallengeShapingConfig`, `challenge_score`; OFF in `simulation_example_reward_config` | `test_example_config_has_challenge_off_and_documented_values`, `test_challenge_table_and_edges`, `test_challenge_is_continuous_at_the_band_edges_and_bounded` | Done |
| AC-9 | formulas | `test_total_is_non_decreasing_in_accuracy_and_quality_and_non_increasing_in_time`, `test_every_quit_step_is_negative_for_the_example_config` | Done |
| AC-10 | guard in `patient.py` | `tests/test_simulator_numerics.py` (sigma_day = 1000 for a positive and a negative draw by seed search; 1e308 + 1e308 in the second session; sigma_T = 1000; pinned digest), existing `tests/review/test_dev004_independent.py` passes unmodified | Done |
| AC-11 | `experiments/reward_curves.py` | `tests/test_reward_curves.py` (sections, E1-E8 totals in [4], identical stdout for one seed, no write without `--svg-dir`, SVG parsed with `ElementTree`); also run by hand with `-W error` | Done |
| AC-12 | docs | reading; `git diff docs/DECISIONS.md` shows only additions | Done |
| AC-13 | whole suite | `.venv/Scripts/python.exe -m pytest -q`; `requirements.txt` and `pyproject.toml` unchanged | Done |

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q`
```
Baseline before DEV-004B/DEV-005: 855 passed
After DEV-004B (docs only):        855 passed
After DEV-005:                     1012 passed in 39.40s   (855 + 157 new tests: 140 + 8 + 7 + 2 in the boundary file)
```

### Output of `.venv\Scripts\python.exe -W error -m experiments.reward_curves --seed 2026 --svg-dir results/reward_curves` (exit 0)
```
[1] Reward configuration ([SIM] placeholders; EQ9 is an unweighted sum)
  weights: accuracy 1, movement quality 1, time 1, completion 1
  session completion bonus b = 1; quit penalty P = 5 (> sum of the four weights, so every quit step is negative)
  time score: full up to 4 s per repetition, zero from 12 s ...
  total range without challenge: [-5, 5]
  challenge term (EXPERIMENTAL, OFF by default): weight 1, band [0.6, 0.9], ramp 0.3; range with it ON: [-5, 6]
[2] One-at-a-time curves
    tau         0      2      4      6      8     10     12     16
    s_time 1.0000 1.0000 1.0000 0.7500 0.5000 0.2500 0.0000 0.0000
    A           0    0.3   0.45    0.6   0.75    0.9   0.95      1
    g      0.0000 0.0000 0.5000 1.0000 1.0000 1.0000 0.8333 0.6667
    OFF     2.575  2.875  3.025  3.175  3.325  3.475  3.525  3.575
    ON      2.575  2.875  3.525  4.175  4.325  4.475  4.358  4.242
    ...
[3] Termination table: PATIENT_QUIT penalty 5 only; SAFETY_STOP penalty 0; SESSION_COMPLETED bonus 1
[4] Worked examples: E1 3.3750, E2 4.3750, E3 -2.8750, E4 -5.0000, E5 2.1250, E6 3.9500, E7 4.6167, E8 4.3750
[5] Diagnostic: mean total of 200 first sets (default / challenge ON)
  profile                                easy                medium                  hard
  limited                   3.894 /     4.608     2.067 /     2.092    -3.979 /    -3.979   highest: default easy, challenge easy
  intermediate              3.971 /     4.645     3.885 /     4.657     1.817 /     1.817   highest: default easy, challenge medium
  advanced                  3.979 /     4.646     3.972 /     4.642     3.844 /     4.732   highest: default easy, challenge hard
  fatigue_sensitive         3.968 /     4.635     3.803 /     4.578    -1.946 /    -1.946   highest: default easy, challenge easy
  gradually_improving       3.877 /     4.604     2.579 /     2.631    -3.713 /    -3.713   highest: default easy, challenge easy
  variable                  3.919 /     4.608     3.738 /     4.544     1.244 /     1.257   highest: default easy, challenge easy
wrote results/reward_curves/{time_score,challenge_score,total_vs_accuracy,total_vs_quality,total_vs_completion}.svg
```
(Excerpt; the full text is in the command output. `results/` is git-ignored.)

### Easy-bias finding (reported, not tuned)
With the default reward the easiest demo setting has the highest mean total for all six profiles.
With the challenge term ON the winner is easy for four profiles, medium for `intermediate` (margin 0.012,
within noise) and hard for `advanced` (margin 0.086). No [SIM] value was changed after seeing this.
The finding is documented in `docs/RESEARCH_NOTES.md` §8.4 and `docs/MDP_DESIGN.md` §10. DEV-006 should read
its results with it and report both configurations (RD-1).

### Significant decisions
- D-034 recorded in `docs/DECISIONS.md` as Proposed; note under D-032 (text only). No status changed.

### Deviations from the plan / unresolved issues
- Added two small public helpers, `time_score` and `challenge_score`, so the script and tests use the same
  formulas as the reward (the plan's API list does not include them). Additive.
- `RewardConfig.max_total` returns infinity if the sum overflows (`math.fsum` raises `OverflowError`), and the
  constructor turns that into `ValueError`. Behaviour as specified in the plan.
- Type versus value errors: a bool, string or float where an int is required raises `TypeError`; a value out
  of range or an inconsistency raises `InvalidObservationError`. This follows PLAN §4.4 ("types: TypeError").
- AC-10 sign-of-draw cases: with `time_noise_sd = 1000` only a large positive draw overflows (a negative draw
  gives `exp` = 0 and a time of 0, which is valid); the test searches for a seed with a large positive draw.
  For `session_variability_sd = 1000` both signs raise (overflow, and underflow to capacity 0), as the plan says.
- The `tests/review/test_dev004_independent.py` suite passes unmodified (part of the 1012).
- The documented mapping from `TransitionResult` lives in a test helper and in the docs, not in the package,
  because `backend.reward` imports nothing from `backend` (plan §4.1).
- Not done: optional README line. `learning/` untouched.

### Reviewer prompt
```
Task ID: DEV-005 (experimental reward + simulator numerical guard R-1)
Cycle: 1
What changed: new package backend/reward/ (imports nothing from backend); read-only numerical guard in
  backend/simulation/patient.py (SimulationNumericalError); tests/test_reward.py,
  tests/test_simulator_numerics.py, tests/test_reward_curves.py; additive rows and one new static test in
  tests/test_package_boundaries.py; experiments/reward_curves.py; docs (MDP_DESIGN §10, RESEARCH_NOTES §6.6
  and §8, DECISIONS D-034 Proposed, ADVISOR_QUESTIONS A-13 and P-16, ROADMAP).
Files to inspect: backend/reward/set_reward.py; git diff backend/simulation/patient.py; the tests above;
  git diff tests/test_package_boundaries.py; experiments/reward_curves.py; git diff docs/.
Acceptance criteria to verify: AC-1..AC-13 in PLAN §7.
Risky areas / edge cases:
  - the guard must not change any arithmetic: recompute the SHA-256 with your own seeds/settings;
    pinned digest 695d88a6e06f6576c9089e2ca4abd18fe13fe5658a43e6304c3e47de767bb805 (2160 sets);
  - validation order (TypeError before InvalidObservationError), bool handling, m = 0 with T > 0;
  - exact fsum invariant and min_total <= total <= max_total; extreme configs;
  - SAFETY_STOP never gets the quit penalty; mapping from TransitionResult;
  - the easy-bias is reported honestly in the docs (no tuned value); sign-rule conformance statement
    ("too easy gives r near 0" is not implemented);
  - the "no hidden-state words" static test (identifiers, comments and messages of backend/reward);
  - Mermaid/markdown tables in docs.
How to run tests: .venv/Scripts/python.exe -m pytest -q (expect 1012 passed);
  .venv\Scripts\python.exe -W error -m experiments.reward_curves --seed 2026 --svg-dir results/reward_curves
Earlier findings addressed (if cycle > 1): n/a
```
