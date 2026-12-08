# DEV-004: Implementation Report

Author: Developer

## Cycle 1: 2026-12-04

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `backend/simulation/profiles.py` | New | `PatientProfile` (validated latent parameters), six [SIM] profile factories, `PROFILE_NAMES`, `get_profile`, `all_profiles` |
| `backend/simulation/patient.py` | New | `SyntheticPatient`, `SetObservation`, `LatentSnapshot`, `SetResult`; formulas of PLAN 4.3 with a comment on every formula line |
| `backend/simulation/__init__.py` | Docstring | Modules, SIMULATION-ONLY status, circularity rule |
| `experiments/__init__.py`, `experiments/demo_simulation.py` | New | CLI demo, `main(argv) -> int`, sections [1]-[7] |
| `tests/test_simulated_patient.py` | New | Hand-check of the formulas, draw order, invariants sweep, P-1..P-4, session dynamics, reproducibility, observable/latent split |
| `tests/test_patient_profiles.py` | New | Names, table values, validation, seed-fixed qualitative comparisons (300 samples) |
| `tests/test_demo_simulation.py` | New | Demo sections, key lines, same-seed identity, argparse error |
| `tests/test_package_boundaries.py` | Changed | R-1 fix: `core` row now forbids `mediapipe, cv2, fastapi, starlette, sqlalchemy, sqlite3` (`sqlite3` added to the shared `CV_WEB_DB` tuple, so `rl`, `safety`, `simulation` forbid it too). New `simulation` row: `backend.rl`, `backend.safety`, `backend.reward`, `CV_WEB_DB`. New test that code outside docstrings in `backend/simulation` never contains reward, policy, agent or q_table. No existing assertion weakened. |
| `docs/RESEARCH_NOTES.md` | New section 6 "Synthetic patient model (DEV-004) [SIM]" (formulas, profiles, properties, circularity, limitations); former section 6 renumbered 7 (no document references it) | AC-10 |
| `docs/MDP_DESIGN.md` | Notes in section 7 and section 9 | AC-10 |
| `docs/DECISIONS.md` | New row and entry D-032 (Proposed). No existing status changed | AC-10 |
| `docs/ROADMAP.md`, `README.md` | DEV-004 status; "Simulation demo" command | AC-10 |

Public API:

- `PatientProfile` (frozen dataclass, 13 validated fields plus `name`), `PROFILE_NAMES`, `get_profile(name)` (KeyError if unknown), `all_profiles()`.
- `SyntheticPatient(profile, rng: numpy.random.Generator)`, properties `profile`, `sessions_started`, `session_active`; methods `start_session()`, `perform_set(settings: ExerciseSettings) -> SetResult`.
- `SetResult(settings, observation: SetObservation, latent: LatentSnapshot)`.

Formulas as implemented (all [SIM]; identical to PLAN 4.3 and RESEARCH_NOTES 6.1):
`C_n = (A0 + g n) exp(sigma_day delta_n)`; per repetition (after drawing `u`, then `z_e, z_q, z_t`): `A = C_n (1 - kappa F)`, `d = theta / A`, `s = max(0, d - 1) + F`, `p = min(1, lam max(0, s - s*))`, quit if `u < p`; `aim = min(theta, A)`, `e = aim + sigma (1 + nu F) z_e`, `err = |e - theta|`, hit if `err <= tau`, `q = clip(exp(-s) + sigma_q z_q, 0, 1)`, `t = T0 max(1, d)(1 + F) exp(sigma_T z_t)`, `F = min(1, F + phi d)`; between sets `F = (1 - rho) F`.

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 | `patient.py` `start_session`, `perform_set` (draws: `standard_normal()` once; per repetition `random()` then `standard_normal(3)`, before the quit check) | `test_one_set_matches_the_formulas_computed_by_hand`, `test_certain_quit_stops_before_the_first_repetition`, `test_draw_order_one_normal_per_session_and_four_numbers_per_repetition` | Met |
| AC-2 | `perform_set` | `test_invariants_for_every_setting_of_the_first_set` (6 profiles x 60 settings x 3 seeds), `test_invariants_over_multi_set_sessions` | Met |
| AC-3 | common random numbers by design | `test_p1_...`, `test_p2_...`, `test_p3_...` (6 profiles, 20 seeds, settings pairs), `test_p4_easy_setting_without_strain_never_quits` (50 seeds) | Met |
| AC-4 | `start_session`, `perform_set` | `test_fatigue_starts_at_zero_and_recovers_between_sets`, `test_new_session_resets_fatigue_and_counts_sessions`, `test_perform_set_needs_an_active_session`, `test_quit_ends_the_session_until_a_new_one_starts`, `test_improvement_is_exogenous...` | Met |
| AC-5 | `profiles.py` | `test_exactly_the_six_named_profiles_in_order`, `test_profile_table_values`, validation tests (every field: range, NaN, inf, bool, non-number), four seed-fixed comparisons | Met (no profile value changed) |
| AC-6 | explicit `Generator` only | `test_same_seed_gives_equal_results_and_different_seed_does_not` (6 profiles), `test_only_a_generator_is_accepted_as_rng` (int, None, RandomState) | Met |
| AC-7 | no forbidden imports; no banned words outside docstrings | `test_package_respects_import_boundaries[simulation]`, `test_simulation_code_never_names_reward_policy_or_agent` | Met |
| AC-8 | separate dataclasses | `test_fatigue_is_only_in_the_latent_snapshot`, `test_results_contain_plain_python_numbers` | Met |
| AC-9 | `experiments/demo_simulation.py` | `tests/test_demo_simulation.py` (4 tests, 7 parametrised cases) and the two real runs below | Met |
| AC-10 | docs listed above | review of the diff; D-032 Proposed; no status changed | Met |
| AC-11 | - | full suite and demo output below | Met |

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q`
```
815 passed in 12.80s
```
Before this task: 656 passed; DEV-004 adds 159 tests (all pass, no existing test changed except the stricter boundary table).
Subset (`test_simulated_patient`, `test_patient_profiles`, `test_demo_simulation`, `test_package_boundaries`): `163 passed in 0.94s`.

Demo command (twice, second run diffed against the first; the first also ran with `-W error`, exit code 0):
`.venv/Scripts/python.exe -m experiments.demo_simulation --seed 2026`
Result of `diff run1.txt run2.txt`: no differences (printed IDENTICAL).

```
=== Adaptive Shoulder Rehabilitation: simulation foundation demo ===
SIMULATION-ONLY. Not clinically validated. Not a medical device.
No learning agent and no reward function are used. seed=2026, sets per cell=200

[1] Difficulty configuration (SIMULATION-ONLY example, D-027)
  target angle levels (deg, abstract; not a clock position or anatomical angle): 0:30 1:60 2:90 3:120 4:150
  target zone tolerance levels (deg; larger = easier): 0:5 1:10 2:15
  repetition levels: 0:3 1:5 2:7 3:10
  |S| = 60 states, |A| = 7 actions

[2] State enumeration and valid actions
  index  (angle, zone, reps)  angle_deg  tol_deg  reps  valid actions
      0  (0, 0, 0)                 30.0      5.0     3  KEEP, INCREASE_ANGLE, INCREASE_ZONE, INCREASE_REPS
      1  (0, 0, 1)                 30.0      5.0     5  KEEP, INCREASE_ANGLE, INCREASE_ZONE, INCREASE_REPS, DECREASE_REPS
      2  (0, 0, 2)                 30.0      5.0     7  KEEP, INCREASE_ANGLE, INCREASE_ZONE, INCREASE_REPS, DECREASE_REPS
      3  (0, 0, 3)                 30.0      5.0    10  KEEP, INCREASE_ANGLE, INCREASE_ZONE, DECREASE_REPS
     29  (2, 1, 1)                 90.0     10.0     5  KEEP, INCREASE_ANGLE, DECREASE_ANGLE, INCREASE_ZONE, DECREASE_ZONE, INCREASE_REPS, DECREASE_REPS
     58  (4, 2, 2)                150.0     15.0     7  KEEP, DECREASE_ANGLE, DECREASE_ZONE, INCREASE_REPS, DECREASE_REPS
     59  (4, 2, 3)                150.0     15.0    10  KEEP, DECREASE_ANGLE, DECREASE_ZONE, DECREASE_REPS
  valid-action counts (actions x states): 4 x8, 5 x24, 6 x22, 7 x6

[3] Example transitions and safety gate
  (2, 1, 1) --INCREASE_ANGLE--> (3, 1, 1)   harder
  (2, 1, 1) --INCREASE_ZONE--> (2, 2, 1)   easier (larger zone)
  (2, 1, 1) --KEEP--> (2, 1, 1)   unchanged
  (4, 2, 3) --INCREASE_ANGLE--> rejected: InvalidActionError (action INCREASE_ANGLE is invalid in state (4, 2, 3): level out of bounds)
  gate [SIM example LevelRangeConstraint lowest=(0, 1, 0) highest=(3, 2, 2)]:
    (3, 1, 1) proposed INCREASE_ANGLE -> executed KEEP (overridden: level_range)
    (2, 1, 1) proposed INCREASE_ANGLE -> executed INCREASE_ANGLE
  episode outcomes (sets per session = 3 [SIM]):
    continue                       outcome=continue terminal=False truncated=False
    session completed (terminal)   outcome=session_completed terminal=True truncated=False
    patient quit (terminal)        outcome=early_termination terminal=True truncated=False
    safety stop (truncated)        outcome=early_termination terminal=False truncated=True

[4] Synthetic patient profiles (latent parameters, SIMULATION-ONLY)
  name                 capacity_deg precision_sd fatigue/rep recovery improve/session session_sd
  limited                      70.0          8.0       0.030     0.50             0.0       0.03
  intermediate                110.0          5.0       0.020     0.50             0.0       0.03
  advanced                    160.0          3.0       0.010     0.50             0.0       0.03
  fatigue_sensitive           110.0          5.0       0.080     0.30             0.0       0.03
  gradually_improving          70.0          8.0       0.030     0.50             5.0       0.03
  variable                    110.0          7.0       0.020     0.50             0.0       0.15

[5] Session trace: intermediate, fixed difficulty (2, 1, 1), 3 sets, no adaptation
  set  reps  accuracy  quality  time_s  early_stop  fatigue start->end (latent)
    1   5/5       0.80     0.94   16.46       False  0.000 -> 0.083
    2   5/5       0.80     0.93   15.59       False  0.042 -> 0.126
    3   5/5       1.00     0.93   17.19       False  0.063 -> 0.147
  latent session capacity (deg) over 8 sessions:
    gradually_improving  66.8 73.1 83.5 90.7 88.9 97.0 97.5 99.2
    variable             86.8 96.8 136.3 152.5 103.2 121.9 97.0 82.8

[6] Fixed configurations x profiles (mean over 200 fresh patients, first set)
  configs: easy (0, 2, 0)=30/15/3, medium (2, 1, 1)=90/10/5, hard (4, 0, 3)=150/5/10
  profile             config   completion_rate mean_accuracy mean_quality mean_time_s mean_fatigue_end
  limited             easy               1.000         0.947        0.972       12.22            0.039
  limited             medium             0.945         0.110        0.686       27.75            0.192
  limited             hard               0.040         0.000        0.283       34.42            0.222
  intermediate        easy               1.000         1.000        0.977        9.10            0.016
  intermediate        medium             1.000         0.944        0.959       15.67            0.082
  intermediate        hard               0.900         0.000        0.601       45.97            0.271
  advanced            easy               1.000         1.000        0.979        7.56            0.006
  advanced            medium             1.000         1.000        0.975       12.79            0.028
  advanced            hard               1.000         0.882        0.951       26.23            0.094
  fatigue_sensitive   easy               1.000         0.998        0.966        9.25            0.066
  fatigue_sensitive   medium             1.000         0.920        0.875       17.20            0.341
  fatigue_sensitive   hard               0.225         0.000        0.452       47.51            0.793
  gradually_improving easy               1.000         0.947        0.972       12.22            0.039
  gradually_improving medium             1.000         0.113        0.684       28.51            0.196
  gradually_improving hard               0.110         0.000        0.278       42.16            0.265
  variable            easy               1.000         0.967        0.957        9.24            0.016
  variable            medium             1.000         0.817        0.937       16.14            0.083
  variable            hard               0.860         0.032        0.610       45.62            0.265

[7] Reproducibility
  same seed (2026) twice: identical results = yes
  different seed (2027): identical results = no
```

### Significant decisions
- D-032 (Proposed) in `docs/DECISIONS.md`: simulator design. No existing status changed.

### Deviations from the plan / unresolved issues
- Differences in names with the earlier code: none (DEV-002/003 names matched the plan).
- The wording of a few demo lines differs slightly from the plan outline (allowed by the plan).
- `sqlite3` was added to the shared `CV_WEB_DB` tuple, so it is also forbidden in `rl`, `safety`, `simulation` (stricter than before; nothing imported it).
- Observation (not a defect): `gradually_improving` at session 0 differs from `limited` in section [6] only through `s* = 0.5` versus `0.3`, as in the plan table.
- At the `hard` setting, `mean_accuracy` is 0.000 for several profiles because the zone is 5 deg and a patient beyond capacity aims at `A_k < theta - tau`; this follows from the formulas, no value was tuned.
- No errors. No dependencies added.

### Reviewer prompt
```
Task ID: DEV-004
Cycle: 1
What changed: synthetic patient simulator (backend/simulation/profiles.py, patient.py),
  CLI demo (experiments/demo_simulation.py), tests, docs (RESEARCH_NOTES section 6,
  MDP_DESIGN sections 7 and 9, DECISIONS D-032 Proposed, ROADMAP, README), and the
  carried-over fix in tests/test_package_boundaries.py (core row forbids CV/web/DB libs;
  new simulation row).
Files to inspect: backend/simulation/*.py, experiments/demo_simulation.py,
  tests/test_simulated_patient.py, tests/test_patient_profiles.py,
  tests/test_demo_simulation.py, tests/test_package_boundaries.py, docs diffs.
Acceptance criteria to verify: AC-1..AC-11 in workflow/tasks/DEV-004/PLAN.md section 7.
Risky areas / edge cases: draw order (1 normal per session start; per repetition
  random() then standard_normal(3), all before the quit check, also when quitting);
  m = 0 sets (None metrics, time 0, fatigue unchanged); u < p strict inequality;
  fatigue clipping at 1; kappa < 1 so capacity stays positive; circularity (no reward,
  policy, agent or optimal-difficulty reference in code); only Generator accepted;
  results are plain Python floats.
How to run tests: .venv/Scripts/python.exe -m pytest -q
  Demo: .venv/Scripts/python.exe -m experiments.demo_simulation --seed 2026 (run twice, diff;
  also another seed).
Earlier findings addressed (if cycle > 1): n/a. Carried over from DEV-002/003 review: R-1.
```
