# DEV-006: Review

Author: Reviewer

## Cycle 1: 2026-12-05

### Scope reviewed
- New: `backend/rl/q_learning.py`, `backend/training/__init__.py`, `backend/training/runner.py`,
  `experiments/train_agent.py`, `tests/test_q_learning.py`, `tests/test_training_runner.py`,
  `tests/test_train_agent_demo.py`.
- Diffs: `backend/rl/spaces.py` (additive `action_mask` only), `backend/rl/__init__.py` (docstring),
  `backend/reward/set_reward.py` fix (c) (file untracked since DEV-005; inspected in source:
  `_is_finite_number` lines 102-112, used at 117, 128, 308, 356), `tests/test_package_boundaries.py`,
  `tests/test_reward.py` (block at line 465), docs (MDP_DESIGN, DECISIONS, RESEARCH_NOTES,
  EXERCISE_GEOMETRY, ROADMAP, README).
- Not attributed to the Developer: CLAUDE.md, workflow/STATUS.md, workflow/TASKS.md, `.codex/`,
  `AGENTS.md`; DEV-004B / DEV-005 changes (already APPROVED).
- `requirements.txt`, `pyproject.toml`: no diff (`git diff --stat` empty for both).

### Mathematical verification (independent)
- **TD target and update.** `td_target` (q_learning.py:295-329): terminal returns `r`; otherwise
  `r + γ·max(Q[s'][mask])`, so truncated and normal bootstrap identically; both flags raise
  `ValueError` before any read (317-318); `next_mask=None` is accepted only when terminal (323-324).
  `update` (346-357) computes `old + α·(y − old)` on the single entry (s, a). Matches PLAN §4.3.
- **H1–H7.** Re-derived with `fractions.Fraction` from PLAN §4.5 rules only. The exact rational
  table is `[[3/10, 29062/100000, 0], [118/1000, 0, 41/1000], [-1/10, 0, -2/10]]`, equal to the
  plan's table; the agent reproduces every y, δ and Q to 1e-12, Q(2,1) stays exactly 0.0,
  greedy policy `[0, 0, 0]`. Contrasts (0.05, 0.31062, 0.28) also follow by hand
  (0.1·0.5; 0.1·(3+0.9·0.118); 0.2+0.1·0.8).
- **I-4.** The proof sketch in PLAN §4.3 is correct (y ∈ [r_min+γL, r_max+γU] ⊆ [L, U] and the
  update is a convex combination for α ∈ (0, 1]). Checked by a 40 000-step adversarial run (one
  region always pays +5 and stays, the other always −5 and stays, 10 % truncated) with α = 0.1 and
  α = 1.0: Q reaches beyond ±49 and never leaves [−50, 50]. Also through the runner on all six
  profiles × both reward configs: all entries finite and within [min(0, min_total/0.1),
  max(0, max_total/0.1)].
- **ε-greedy.** Draw order (258-272): `u` always drawn; exploration draws one integer over
  `flatnonzero(mask)`; exploitation draws only on a tie among `mask & (row == max)`. A pure-Python
  oracle written from PLAN §4.4 on an identical generator matches the agent action-by-action and
  bit-for-bit on Q over 6 random toy MDPs × 3000 steps (random masks, random flags, random α, γ, Q0,
  coarse rewards forcing ties, periodic ε decay). A unique maximiser consumes exactly one number
  (generator positions compared). Masked-out entries with Q ≈ 1000 are never selected nor
  bootstrapped when every allowed entry is negative.
- **ε schedule.** `value(k) = max(ε_min, ε0·d^k)` computed from k (97); 0.899820009 at k = 2;
  floor reached exactly (0.5, 0.25, 0.125, 0.1). Runner decays after SESSION_COMPLETED by default,
  per episode only with `EVERY_EPISODE` (runner.py:285-287, 358-362); no decay after a mid-session
  quit, a safety stop or a first-set quit (reviewer tests).
- **Proposed vs executed.** runner.py:297-300, 325-333: the agent proposes, `gate.review` decides,
  `apply_action` and `learn` use the executed action; `StepRecord` keeps both and the reasons.
  PERMITTED mode: 0 overrides on all six profiles. VALID mode with the SIM `LevelRangeConstraint`:
  overrides occur, overridden steps execute KEEP with reason `("level_range",)`, and
  `update_counts` equals the count of (state_index, executed) pairs exactly.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | q_learning.py imports only `math`, `dataclasses`, `numpy` (38-41). Boundary diff: `rl` row gains `backend.reward`, `backend.safety`, `backend.training`; core/safety/reward/simulation rows gain `backend.training`; new `training: CV_WEB_DB` row; no prefix removed. Allow-list test and "nothing imports training" test added. Reviewer `test_agent_and_runner_imports_hide_the_simulator` re-checks independently. |
| AC-2 | PASS | Validation at q_learning.py:49-62, 77-97, 109-121, 153-161, 223-244, 311-324; nothing clamped. `q_table`/`update_counts` return `.copy()` (192-199). Developer `test_invalid_*`, `test_tables_are_copies`. |
| AC-3 | PASS | Oracle comparison `test_agent_matches_independent_oracle_on_random_masked_mdp[0-5]`; `test_masked_out_huge_values_never_selected_nor_bootstrapped`; `test_single_allowed_action_draws_no_tie_break_number`; developer property test (4 seeds × 500 masks). |
| AC-4 | PASS | `test_hand_example_rederived_with_fractions`, `test_terminal_and_truncated_together_raise_and_change_nothing` (Q, counts unchanged after the error; `next_mask=None` with truncated raises). |
| AC-5 | PASS | Fraction re-derivation equals the plan table exactly; developer `test_hand_example_*` covers counts, counters, contrasts. |
| AC-6 | PASS | `test_two_runs_same_seed_identical_and_planning_stream_untouched` (identical `TrainingLog` and Q; seed 9 differs; planning stream untouched). `test_make_streams_is_seedsequence_spawn_three_in_order`. grep: no `np.random.seed` / stdlib `random` in backend/rl, backend/training, the CLI. |
| AC-7 | PASS | `test_q_stays_inside_minus_fifty_fifty_over_long_random_run[0.1, 1.0]`, `test_runner_q_bounds_all_profiles[12 cases]`; NaN/inf rewards rejected by `_real` (60-61). |
| AC-8 | PASS | `test_epsilon_schedule_formula`; decay triggers checked in reviewer tests (first-set quit, mid-session quit, safety stop: no decay). |
| AC-9 | PASS | `test_runner_masks_reward_timing_and_executed_action`: with a context-dependent test constraint (odd set counts allow only KEEP and decreases) the selection mask at t equals `action_mask(gate.permitted_actions(s, ctx(t)))`, the next mask equals the mask at `completed_sets = t+1`, None at the terminal step; reward of step t equals `reward_for_step` of the observation of set t+1 (accuracy encodes the set number). Developer §4.7 trace passes. |
| AC-10 | PASS | `test_valid_mode_learns_keep_on_overrides_and_permitted_mode_never_overrides[6 profiles]`: executed ∈ permitted every step, PERMITTED 0 overrides and proposed == executed, VALID overrides > 0 with KEEP learned, every visited state inside the range. |
| AC-11 | PASS | Reviewer `ScriptedPatient` results expose only `observation`; `Spy.learn` asserts `type(...) is int/float/bool` and bool ndarray or None. Runner imports nothing from `backend.simulation`; agent method parameters are only indices, masks, reward and flags (`test_agent_public_signatures_carry_no_patient_objects`). grep: no "latent"/"fatigue" in backend/rl, backend/training, the CLI. |
| AC-12 | PASS | `test_safety_stop_hook_truncates_and_bootstraps_with_nonzero_q0`: rule called once with (2, s'), SAFETY_STOP takes precedence over a simultaneous patient quit, truncated, no quit penalty, non-None next mask, Q = Q0 + α(r + γQ0 − Q0) with Q0 = 1 (proves the bootstrap), episode ends after one step, no ε decay. |
| AC-13 | PASS | Exact command run twice (first with `-W error`): both exit 0, stdout byte-identical (`cmp`), stderr empty, `git status --porcelain` unchanged; header, Q summary, greedy policy, easy-bias caveat and "smoke demonstration" line printed. Runtime well under 5 s. |
| AC-14 | PASS | (a) EXERCISE_GEOMETRY.md:174; (b) EXERCISE_GEOMETRY.md:91-93 and RESEARCH_NOTES F-18 labelled [PROP] with P-13; (c) set_reward.py:102-112 and its four call sites, regression tests at test_reward.py:465-490, `tests/review/test_dev005_independent.py` passes; (d) RESEARCH_NOTES.md:214-216; (e) RESEARCH_NOTES.md:302-304. |
| AC-15 | PASS | `git diff docs/DECISIONS.md` has 0 removed lines; D-035..D-038 rows are Proposed. MDP_DESIGN §8 (231), §13 (398), Q-6 and Q-16 still Open (427, 437). RESEARCH_NOTES §9 labels every value. |
| AC-16 | PASS | Full suite below; `requirements.txt` and `pyproject.toml` unchanged. |

### Independent tests
File: `tests/review/test_dev006_independent.py` (40 tests).
| Test | Purpose | Result |
|------|---------|--------|
| `test_hand_example_rederived_with_fractions` | H1-H7 exact with rationals; `update` touches no counter | pass |
| `test_agent_matches_independent_oracle_on_random_masked_mdp[0-5]` | Pure-Python oracle of §4.3/§4.4, identical generators, actions and Q bit-identical | pass |
| `test_masked_out_huge_values_never_selected_nor_bootstrapped` | Adversarial mask (forbidden ≈ 1000, allowed negative) | pass |
| `test_single_allowed_action_draws_no_tie_break_number` | Draw count of the greedy branch | pass |
| `test_terminal_and_truncated_together_raise_and_change_nothing` | Both flags / missing mask | pass |
| `test_q_stays_inside_minus_fifty_fifty_over_long_random_run[α=0.1, 1.0]` | I-4 reaching the bound | pass |
| `test_runner_q_bounds_all_profiles[6 profiles × 2 rewards]` | I-4 through the runner | pass |
| `test_runner_masks_reward_timing_and_executed_action` | Masks at t and t+1, reward from set t+1, executed action | pass |
| `test_valid_mode_learns_keep_on_overrides_and_permitted_mode_never_overrides[6]` | Proposed vs executed, safety | pass |
| `test_safety_stop_hook_truncates_and_bootstraps_with_nonzero_q0` | Truncation end-to-end | pass |
| `test_first_set_quit_no_learning_and_no_default_decay`, `test_patient_quit_mid_session_is_terminal_with_penalty_and_no_decay` | Episode edge cases | pass |
| `test_make_streams_is_seedsequence_spawn_three_in_order`, `test_two_runs_same_seed_identical_and_planning_stream_untouched` | Reproducibility | pass |
| `test_agent_and_runner_imports_hide_the_simulator`, `test_agent_public_signatures_carry_no_patient_objects` | Information hiding, boundaries | pass |
| `test_learn_is_update_plus_counters_for_subclassing` | DEV-007 contract: `learn` calls the (overridable) `update` once, `update` counts nothing | pass |
| `test_epsilon_schedule_formula` | Schedule values and floor | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
Before adding the reviewer file:  1225 passed in 44.36s
After adding the reviewer file:   1265 passed in 50.03s
```

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `experiments/train_agent.py:124` | The configuration line always prints "update: executed action, safety-permitted mask" even with `--mask valid` (confirmed: `--mask valid --safety level-range` prints "mask mode: valid" and then "safety-permitted mask"). The output contradicts itself in the experimental mode. | open |
| R-2 | minor | `docs/RESEARCH_NOTES.md` §9.4, `workflow/tasks/DEV-006/IMPLEMENTATION.md` (observation) | The "greedy stays at / points back to the start state" result has a likely mechanical explanation that is not stated: with Q0 = 0 and almost all rewards positive, an entry's value grows with its number of updates (α = 0.1, far from converged), so greedy prefers the most-updated pairs, and the start state (visited every episode) and KEEP there are the most updated (start row: KEEP 94 updates, Q 18.6; INCREASE_ANGLE 46 updates, Q 6.4). The doc correctly says "not evidence for or against", but should name this visit-count bias so the result is not read as a learned preference. | open |
| R-3 | minor | `backend/training/runner.py:388` | `TrainingLog.real_steps` is the agent's cumulative counter, not the steps of this run; for an agent reused across `run_training` calls (likely in DEV-008) it overstates the run. Either document it as cumulative in the `TrainingLog` docstring or report `len(steps)` for the run. | open |

No blocker or major finding. No scope creep beyond the small additions declared in
IMPLEMENTATION.md (config property, "net difficulty steps" line, extra boundary test), which are
harmless. No invented clinical values or references: all values carry [REQ], [EVID, interpreted]
or [SIM] labels. No new dependency. No file writes, secrets or patient data.

Readiness for DEV-007: clean. `update` is a pure TD step with no counters; `learn` = `update` +
`update_counts` + `real_steps` and calls `self.update`, so a subclass can override either. The
`_rng`, `_q`, `_planning_updates` fields are plain attributes; the planning stream is separate and
untouched by Q-Learning. One note for DEV-007: if Dyna-Q overrides `update`, `learn` will call the
override; the planner should decide whether that is intended.

### Verdict
APPROVED

### Correction instructions for the Developer (if CHANGES_REQUIRED)
None required. Optional, non-blocking follow-ups (can be folded into DEV-007 or DEV-008):
1. R-1: in `print_configuration`, print the mask according to `config.mask_mode` (for example
   "safety-permitted mask" for PERMITTED, "valid-action mask (gate may override; KEEP learned)"
   for VALID). Expected: `--mask valid` output no longer says "safety-permitted".
2. R-2: add one sentence to RESEARCH_NOTES §9.4 explaining the visit-count bias of Q0 = 0 with
   positive rewards in an unconverged table.
3. R-3: state in the `TrainingLog` docstring that `real_steps` / `planning_updates` are the agent's
   cumulative counters, or report the per-run count.

### Human input needed (if BLOCKED)
- None. Q-6 and Q-16 remain Open by design.
