# DEV-006: Implementation Report

Author: Developer

## Cycle 1: 2026-12-05

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `backend/rl/q_learning.py` | new: `EpsilonSchedule`, `QLearningConfig`, `spec_example_config`, `QLearningAgent` (stdlib + NumPy only) | AC-1..AC-5, AC-8 |
| `backend/rl/spaces.py` | additive: `action_mask(actions)` (+ NumPy import) | adapter from `Action` to the boolean mask |
| `backend/rl/__init__.py` | docstring only | lists the new module and the D-035 boundary |
| `backend/training/__init__.py`, `backend/training/runner.py` | new package: `MaskMode`, `EpsilonDecayTrigger`, `TrainingConfig`, `StepRecord`, `EpisodeLog`, `TrainingLog`, `TrainingStreams`, `make_streams`, `reward_outcome_of`, `selection_mask`, `mask_table`, `run_episode`, `run_training`, protocols `LearningAgent`, `SessionPatient` | AC-6..AC-12 |
| `backend/reward/set_reward.py` | fix (c) only: `_is_finite_number` (float conversion with `OverflowError` handled) used in `_is_real`, `_config_real`, `_read_fraction` and the `completion_time_s` check | DEV-005 R-1, AC-14 |
| `experiments/train_agent.py` | new CLI; agents are selected through the registry `AGENT_BUILDERS` (DEV-007 adds a `"dyna-q"` entry) | AC-13 |
| `tests/test_q_learning.py` | new, 47 tests (hand example, validation, selection, invariants) | AC-2..AC-5, AC-8 |
| `tests/test_training_runner.py` | new, 98 tests (trace, wiring, safety, truncation, determinism, bounds, streams) | AC-6..AC-12 |
| `tests/test_train_agent_demo.py` | new, 17 tests (CLI, subprocess run with `-W error`) | AC-13 |
| `tests/test_package_boundaries.py` | additive: new prefixes in five rows, new `training` row, q_learning allow-list test, "nothing imports the runner" test, `import sys` | AC-1 |
| `tests/test_reward.py` | regression tests for fix (c) | AC-14 |
| `docs/MDP_DESIGN.md` | §8 and §13 implementation notes, Q-6 and Q-16 rows annotated (still Open) | AC-15 |
| `docs/DECISIONS.md` | D-035..D-038 added as Proposed (table rows and rationale); no status changed | AC-15 |
| `docs/RESEARCH_NOTES.md` | new §9; fixes (b) F-18, (d) §6.6, (e) §8.4 | AC-14, AC-15 |
| `docs/EXERCISE_GEOMETRY.md` | fixes (a) diagram B, (b) §3 | AC-14 |
| `docs/ROADMAP.md`, `README.md` | DEV-006 row; "Training demo" command | AC-15 |

No change to `requirements.txt`, `pyproject.toml`, `backend/core`, `backend/safety`, `backend/simulation`, `backend/rl/episode.py`, CLAUDE.md, `.claude/**`, `learning/`, workflow status files.

### Public API
- `backend.rl.q_learning`: `EpsilonSchedule(initial, decay_factor=1.0, minimum=0.0).value(k)`, `QLearningConfig(learning_rate, discount, epsilon, initial_q=0.0)`, `spec_example_config()`, `QLearningAgent(n_states, n_actions, config, exploration_rng)` with `select_action(state, mask)`, `greedy_action(state, mask)`, `greedy_policy(masks)`, `td_target(reward, next_state, next_mask, *, terminal, truncated)`, `update(...) -> delta` (no counters), `learn(...)` (update + `update_counts[s,a] += 1` + `real_steps += 1`), `decay_epsilon()`, properties `n_states`, `n_actions`, `config`, `q_table` (copy), `update_counts` (copy), `epsilon`, `decay_count`, `real_steps`, `planning_updates` (always 0). For DEV-007 the private fields `_q`, `_update_counts`, `_rng`, `_planning_updates` are plain attributes of the class.
- `backend.rl.spaces.action_mask(actions) -> np.ndarray` (bool, length 7).
- `backend.training`: see the Changes row. `run_training(agent, patient, gate, config, *, safety_stop_rule=None) -> TrainingLog`; `make_streams(seed) -> TrainingStreams(patient, exploration, planning)`.

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 API, stdlib + numpy only, boundary rows | `q_learning.py`; `test_package_boundaries.py` rows | `test_q_learning_module_imports_only_stdlib_and_numpy`, `test_package_respects_import_boundaries[training/rl/...]`, `test_nothing_outside_training_imports_the_runner` | Met |
| AC-2 validation, copies | `_real`, `_check_state/_action/_mask`, config `__post_init__`, `q_table`/`update_counts` | `test_invalid_*`, `test_tables_are_copies`, `test_greedy_policy_validation` | Met |
| AC-3 selection | `select_action` | `test_select_action_never_returns_a_masked_out_index_property` (4 seeds x 500 random masks, ties forced), `test_epsilon_zero_...`, `test_epsilon_one_...`, `test_select_action_follows_the_documented_draw_order` (replica on an identical generator), `test_same_seed_...` | Met |
| AC-4 target and update | `td_target`, `update` | `test_hand_example_h1_to_h7_exact_with_update_and_td_target` (I-1: one entry changes), `test_next_mask_none_is_only_accepted_when_terminal`, `test_terminal_and_truncated_together_is_an_error`, `test_masked_max_ignores_forbidden_entries_even_if_larger`, `test_never_updated_entries_keep_q0_exactly` (I-3) | Met |
| AC-5 hand example | as above | `test_hand_example_*` (7 tests incl. the three contrasts, counts, greedy policy, counters) | Met |
| AC-6 determinism | `make_streams`, runner | `test_same_seed_gives_identical_logs_and_q_tables_and_other_seed_differs`, `test_no_global_random_state_is_used`, `test_make_streams_*`, `test_planning_stream_is_not_used_...` | Met |
| AC-7 Q bounds (I-4) | `QLearningAgent.update`, `FloatingPointError` guard | `test_q_values_are_finite_and_inside_the_theoretical_bounds` (6 profiles x 2 reward configs x 2 seeds), `test_q_values_stay_inside_the_theoretical_bounds_on_random_toy_mdp`, `test_non_finite_update_is_detected`, NaN/inf reward cases in `test_invalid_state_action_mask_reward_flags` | Met |
| AC-8 schedule and decay | `EpsilonSchedule.value`, `run_episode` end | `test_epsilon_schedule_values` (0.899820009), `test_epsilon_decays_once_per_successful_episode_by_default`, `test_epsilon_decay_every_episode_trigger_...`, `test_first_set_quit_does_not_decay_...`, `test_step_record_logs_the_epsilon_used_at_the_decision` | Met |
| AC-9 wiring | `run_episode` | `test_runner_trace_gives_exact_rewards_and_q_values` (40 seeds, both branches 0.4375 and 0.74125 covered by `test_runner_trace_covers_both_branches_over_seeds`), `test_learn_receives_executed_action_next_mask_at_next_decision_and_reward_of_next_set`, `test_first_set_quit_gives_an_empty_episode_and_no_learning`, `test_patient_quit_is_terminal_...`, `test_reward_outcome_mapping` | Met |
| AC-10 safety | `selection_mask`, `gate.review` in `run_episode` | `test_permitted_mode_never_overrides_and_stays_in_range[6 profiles]`, `test_valid_mode_overrides_are_replaced_by_keep_and_keep_is_learned[6 profiles]`, `test_valid_mode_counts_grow_at_keep_...`, `test_start_outside_the_range_only_moves_toward_it` | Met |
| AC-11 no hidden data | runner reads only `.observation`; agent gets ints, float, bools, masks | `test_runner_works_with_a_patient_that_has_no_hidden_state`, `test_spy_agent_receives_only_plain_python_and_numpy_bool_data`, `test_runner_source_never_mentions_hidden_simulator_data_outside_docstrings` | Met |
| AC-12 truncation | `safety_stop_rule` hook | `test_safety_stop_rule_truncates_without_quit_penalty_and_still_bootstraps`, `test_safety_stop_has_precedence_over_a_patient_quit_...` | Met |
| AC-13 CLI | `experiments/train_agent.py` | `tests/test_train_agent_demo.py` incl. `test_exact_documented_command_exits_zero_with_warnings_as_errors` (two subprocess runs, `-W error`, empty stderr, identical stdout), `test_demo_writes_no_file` | Met |
| AC-14 fixes (a)-(e) | see Changes | `tests/test_reward.py` regression block; `tests/review/test_dev005_independent.py::test_huge_integers_fail_loudly` still passes (41 passed in that file); (a), (b), (d), (e) are documentation edits | Met |
| AC-15 docs | see Changes | `git diff docs/DECISIONS.md`: only D-035..D-038 rows and rationale added | Met |
| AC-16 full suite | n/a | full run below | Met |

### Hand example, exact results (from `tests/test_q_learning.py`, abs tolerance 1e-12)
| # | target y | delta | new Q(s,a) |
|---|----------|-------|------------|
| H1 | 2.0 | 2.0 | Q(0,1) = 0.2 |
| H2 | 1.18 | 1.18 | Q(1,0) = 0.118 |
| H3 | -1.0 | -1.0 | Q(2,0) = -0.1 |
| H4 | -2.0 | -2.0 | Q(2,2) = -0.2 |
| H5 | 0.41 | 0.41 | Q(1,2) = 0.041 |
| H6 | 3.0 (terminal) | 3.0 | Q(0,0) = 0.3 |
| H7 | 1.1062 (truncated) | 0.9062 | Q(0,1) = 0.29062 |

Final table `[[0.3, 0.29062, 0], [0.118, 0, 0.041], [-0.1, 0, -0.2]]`, `update_counts = [[1,2,0],[1,0,1],[1,0,1]]`, `real_steps = 7`, `planning_updates = 0`, `greedy_policy = [0,0,0]`. Contrasts: unmasked H5 gives 0.05, bootstrapped H6 gives 0.31062, terminal H7 gives 0.28 (all asserted). Runner trace: rewards 3.375 and 4.375; Q 0.3375 then 0.4375 (different pair) or 0.74125 (same pair), both asserted.

### CLI output (exact command, run twice, outputs identical; `-W error` also exit 0, runtime about 0.5 s)
```
.venv\Scripts\python.exe -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026
```
```
=== Adaptive Shoulder Rehabilitation: training demo ===
SIMULATION-ONLY. Not clinically validated. Not a medical device.

Configuration
  agent: q-learning   patient profile: intermediate [SIM]   seed: 2026
  |S| = 60 states, |A| = 7 actions, episodes = 300 [SIM]
  sets per session N = 5 [SIM]   initial state = (2, 1, 1) [SIM]
  alpha = 0.1 [REQ, EQ15]   gamma = 0.9 [REQ, EQ17]   Q0 = 0.0 [SIM]
  epsilon: eps0 = 0.9, decay factor = 0.9999 per successful session, minimum = 0.0 [EVID, interpreted from Tsiakas 2015 section 6]
  reward: default [SIM]   safety: none [SIM]   mask mode: permitted [SIM]
  update: executed action, safety-permitted mask; terminal = completed or quit, truncated = safety stop

Training progress (blocks of 50 episodes)
  episodes     mean_reward  completed  patient_quits  first_set_quits  overrides
  1-50              15.150         50              0                0          0
  ...
  251-300           15.357         50              0                0          0

Counters
  real steps (learn calls) = 1200   planning updates = 0
  overrides by the safety gate = 0   safety stops = 0
  epsilon decays = 300   final epsilon = 0.8734

Q-table summary
  pairs with at least one update: 179 of 420
  updated entries: min = 0.245   max = 18.621   mean = 2.177
  row of the initial state (2, 1, 1) (index 29):
    KEEP            Q =   18.621   updates = 94
    ...
Greedy policy of the 8 most visited states (mask at completed_sets = 1)
  (2, 1, 1)                       447  KEEP
  (2, 0, 1)                        88  INCREASE_ZONE
  ...
Greedy difficulty path from the initial state (difficulty only, no patient)
  decision 1: (2, 1, 1) --KEEP--> unchanged   (decisions 2-4 identical)
  net difficulty steps along the path (harder = +1, easier = -1): +0

Caveats
  The default reward favours the easiest settings on this simulator (RESEARCH_NOTES 8.4): a policy that moves toward easy settings reflects the reward, not a clinical finding.
  One seed and one patient: this is a smoke demonstration of the training loop, not an evaluation.
  All values are simulation assumptions. Not clinically validated. Not a medical device.
```
Observation: in this run the greedy policy does not drift toward easy settings (it stays at, or points back to, the start state). With 1200 updates and epsilon near 0.9 this is not evidence either way, and it is reported as observed (RESEARCH_NOTES §9.4). Nothing was tuned.

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q`
```
1225 passed in 35.19s
```
Baseline was 1053; +172 tests. Reviewer file `tests/review/test_dev005_independent.py`: 41 passed. Warnings are errors (pyproject).

### Significant decisions
- D-035, D-036, D-037, D-038 recorded in `docs/DECISIONS.md` as **Proposed**. No status changed. Q-6 and Q-16 remain Open (annotated in MDP_DESIGN §14).
- Small engineering choices (routine): `run_episode` builds `StateSpace` per call (60 objects, negligible); decay on a first-set quit only for `EVERY_EPISODE`; `td_target` validates `next_state` even for a terminal step; `selection_mask` takes the `TrainingConfig` as the plan lists and delegates to a private `_state_mask` shared with `mask_table`.

### Deviations from the plan / unresolved issues
- No functional deviation. Small additions beyond the plan text: `QLearningAgent.config` property; the CLI reports "net difficulty steps" and an extra caveat line for `--reward challenge`; `tests/test_package_boundaries.py` also gained `test_nothing_outside_training_imports_the_runner`.
- Hand-check of the plan: the plan's §4.7 trace and §4.5 table reproduce exactly; no arithmetic error found.
- Note for DEV-007: `update` does not touch counters; `learn` increments `update_counts` and `real_steps`; the selection draw order is documented in the module docstring and replicated by a test; `planning_updates` is a plain private field `_planning_updates`.
- Fix (c) note: `_is_finite_number` converts with `float(value)`, so ordinary ints still work (test `test_ordinary_ints_are_still_accepted`); `challenge_score(10**400, ...)` also now raises `InvalidObservationError` through `_is_real`.
- The runner assumes a patient session continues after the last set; it does not call `start_session` twice. A patient that quit stays inactive until the next `start_session` (the runner starts a session each episode).
- Pre-existing uncommitted changes (DEV-005 files, `backend/simulation/patient.py`) were not touched by this task.

### Reviewer prompt
```
Task ID: DEV-006 (Tabular Q-Learning baseline + training runner + fixes a-e)
Cycle: 1
What changed: new agent backend/rl/q_learning.py (stdlib + numpy only); additive action_mask in
  backend/rl/spaces.py; new package backend/training/ (runner.py); experiments/train_agent.py;
  fix (c) in backend/reward/set_reward.py; boundary-test rows; docs (MDP_DESIGN 8/13/14,
  DECISIONS D-035..D-038 Proposed, RESEARCH_NOTES 9 and fixes b/d/e, EXERCISE_GEOMETRY fixes a/b,
  ROADMAP, README).
Files to inspect: backend/rl/q_learning.py, backend/training/runner.py, backend/rl/spaces.py,
  backend/reward/set_reward.py (git diff), experiments/train_agent.py, tests/test_q_learning.py,
  tests/test_training_runner.py, tests/test_train_agent_demo.py, tests/test_package_boundaries.py,
  tests/test_reward.py (block "regression: Python ints beyond float range"), docs diffs,
  workflow/tasks/DEV-006/PLAN.md (the contract).
Acceptance criteria to verify: PLAN section 7 AC-1..AC-16.
Risky areas / edge cases:
  - the draw order of select_action (u always drawn; second draw only when exploring or on a tie)
    because DEV-007 depends on it;
  - masked max and terminal/truncated targets (H5, H6, H7 contrasts);
  - the runner: reward of step t from the observation of set t+1, next mask at completed_sets=t+1,
    None only when terminal, executed (not proposed) action learned, decay trigger rules,
    first-set quit (no learn call);
  - VALID mode with LevelRangeConstraint (overrides -> KEEP is learned);
  - fix (c) must keep test_huge_integers_fail_loudly green and not change ordinary results;
  - nothing in D-035..D-038 changes any decision status;
  - the CLI result is reported as observed (no drift to easy settings in this run) without tuning.
How to run tests: .venv/Scripts/python.exe -m pytest -q   (expected 1225 passed before your own files)
  CLI: .venv\Scripts\python.exe -W error -m experiments.train_agent --agent q-learning --profile intermediate --episodes 300 --seed 2026   (run twice, compare)
Earlier findings addressed (if cycle > 1): n/a (carried-over DEV-005 R-1, R-2, R-3 and DEV-004B minor
  findings are fixes c, d, e, a, b).
```
