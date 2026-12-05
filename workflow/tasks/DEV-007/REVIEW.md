# DEV-007: Review

Author: Reviewer

## Cycle 1: 2026-12-05

### Scope reviewed
- New, untracked: `backend/rl/dyna_q.py`, `tests/test_dyna_q.py`.
- Changed for DEV-007 (untracked since DEV-006, compared by content and mtime against the DEV-006
  review at 09:39): `backend/training/runner.py` (`run_training` per-run counters, R-3),
  `experiments/train_agent.py` (dyna-q options, `MASK_DESCRIPTIONS`, R-1),
  `tests/test_train_agent_demo.py`.
- `git diff`: `backend/rl/__init__.py` (docstring only), `tests/test_package_boundaries.py`,
  `docs/RESEARCH_NOTES.md` §7, §9.4, §9.5, §10, `docs/MDP_DESIGN.md` §13, `docs/DECISIONS.md`
  D-039, `docs/ROADMAP.md`, `README.md`.
- Unchanged since the DEV-006 review (mtime before 09:39): `backend/rl/q_learning.py`,
  `tests/test_q_learning.py`, `tests/test_training_runner.py`,
  `tests/review/test_dev006_independent.py`. Orchestrator files, `.codex/` and `AGENTS.md` not
  reviewed (not the Developer's).
- `requirements.txt` and `pyproject.toml` are not modified (`git status`): no new dependency.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 subclass, imports | PASS | `dyna_q.py:79` `DynaQAgent(QLearningAgent)`; overrides only `__init__` and `learn` (`test_dyna_q_subclasses_...`). Imports `dataclasses`, `enum`, `numpy`, `backend.rl.q_learning` only (`dyna_q.py:37-42`; `test_dyna_q_module_imports_only_stdlib_numpy_and_the_q_learning_module`). Deviation 1 (no `planning_updates` override) accepted: the base property already returns the counter that `plan_pair` increments (`q_learning.py:217-219`, `dyna_q.py:190`); an override would be dead code. |
| AC-2 validation | PASS | `DynaQConfig.__post_init__` (`dyna_q.py:59-65`), constructor (`:92-97`), `plan` (`:195-200`), `plan_pair` (`:170-174`). Reviewer `test_validation`: same generator object -> ValueError; `True`, `1.0`, `np.int64(3)`, `"1"` -> TypeError; `-1` -> ValueError; string model kind, `RandomState`, non-config -> TypeError; `plan(0)` on an empty model is a no-op, `plan(1)` -> RuntimeError; `plan(True)` TypeError; `plan_pair` unobserved -> KeyError, out of range -> IndexError; a rejected `learn` adds nothing to the model and does not touch the planning generator. |
| AC-3 order | PASS | `dyna_q.py:139` direct (`super().learn`, which validates first), `:144-157` model, `:160` planning. Reviewer `test_d1_rederived_exactly` with n = 0, 1, 2 gives 0.2, 0.38, 0.542: planning already sees the stored outcome and the direct value 0.2. |
| AC-4 model semantics | PASS | LAST overwrites (`:154-155`), ALL appends (`:157`), first-observation order (`:151-153`). Reviewer `test_stored_masks_and_flags`: mutating the caller's array after `learn` leaves the stored mask unchanged, the stored mask is not writeable, a terminal step with a mask stores `None`, a truncated step stores the mask, a read-only caller mask is accepted. The oracle test mutates every caller mask after `learn` and still matches bitwise. |
| AC-5 P-1..P-6, sampling | PASS | P-1: `plan_pair` calls the inherited `update` (`:181-189`). P-2/P-3: `test_agent_matches_oracle_step_by_step` (Q0 = 0.5, unobserved entries stay exactly 0.5 with `update_counts` 0; `planning_updates == n · real_steps` after every step). P-4: `test_streams_are_isolated` (exploration state unchanged by `plan(200)`, planning state unchanged by 150 `select_action` calls, planning state does change under `plan`). P-5: `test_n100_training_is_safe_finite_bounded`. P-6: covered by the developer test `test_p6_...`; planning never calls `decay_epsilon` (code). Sampling: `test_planning_consumes_exactly_the_documented_draws` (generator state equals a replica that draws `integers(P)` and, for ALL only, `integers(#outcomes)`); `test_all_outcomes_empirical_frequencies_through_q` (3:1 outcomes, 4000 draws observed through Q with α = 1, frequency within 0.75 ± 0.03). |
| AC-6 hand examples | PASS | Re-derived with `fractions.Fraction` independently: D1 1/5, 19/50, 271/500 = 2 − 2·(9/10)³; D2 Q(1,1) 3/10 -> δ 27/10 -> 57/100, Q(2,2) −1/5, Q(2,0) −1/10 -> y −109/100, δ −99/100 -> −199/1000 (unmasked would give −0.19), KeyError for (0,0), counters 3 and 2, untouched entries exactly 0; D3 39/100 -> 651/1000, LAST keeps (3), ALL keeps (1, 3). D1 holds for three planning seeds. Agent matches all to 1e-12. |
| AC-7 n = 0 equivalence | PASS | Structural: `plan(0)` runs no loop iteration, so neither the pair draw nor the ALL outcome draw happens (`dyna_q.py:201`). Reviewer tests written independently: agent level 2 kinds × 3 seeds × 400 steps with only 3 states × 3 actions so that ALL_OUTCOMES stores many outcomes per pair (400 stored), terminal and truncated steps included: identical actions, `np.array_equal` Q after every step, planning generator state unchanged. Runner level 2 kinds × 3 profiles (`limited`, `variable`, `fatigue_sensitive`: patient quits and first-set quits occur) × 3 seeds: `TrainingLog` equal, Q and counts bitwise equal, epsilon and decay count equal, exploration and patient generator states equal, planning state untouched. Plus a truncation run (`safety_stop_rule` test hook, `safety_stop_count > 0`). No breaking case found. |
| AC-8 determinism | PASS | `test_different_planning_seed_changes_q_and_same_seed_reproduces`; developer `test_same_seed_...`, `test_another_planning_seed_...`. CLI run twice: byte-identical (see below). Note on deviation 4: `integers(1)` consumes no bits (confirmed: state unchanged). Consequence only: with a single observed pair the planning seed has no effect, and LAST and ALL coincide while every pair has one outcome. No plan or doc claim depends on the opposite. |
| AC-9 functional | PASS | Reviewer `test_n100_training_is_safe_finite_bounded`: n = 100, 6 profiles × 2 kinds × {PERMITTED, VALID} with the SIM level-range constraint: every executed action is in `gate.permitted_actions(state, context)`, Q finite, max abs(Q) <= max abs(r) / (1 − γ), `log.real_steps == len(steps)`, `planning_updates == 100 · steps`. A recording subclass asserts that `learn` receives only `int`, `float`, `bool` and bool arrays (no latent data). |
| AC-10 CLI | PASS | Exact command with `-W error`, run twice: exit 0, `cmp` identical, about 1 s; counters 1199 real, 119 900 planning, 176 pairs; caveats printed. DEV-006 command run twice: exit 0, identical. `--planning-steps 0 --model last` and `--model all` versus `--agent q-learning` (seed 2026, 300 episodes): `diff` shows only the agent name, the Dyna-Q configuration line and the model-size line. `git status --short` before and after all runs identical (nothing written). Reviewer `test_cli_n0_equals_q_learning_except_descriptive_lines` (both kinds, other profile and seed). |
| AC-11 docs | PASS, with finding R-4 | RESEARCH_NOTES §10.2 table, §10.3 numbers (0.9^100 = 2.66e-5, 0.9² = 0.81, checked), §10.4 terminal flag, §10.5 pairing (R-2) and Tsiakas vs Sutton and Barto sampling; §7 pointer; MDP_DESIGN §13 note; D-039 **Proposed** (`DECISIONS.md:56`), and `git diff docs/DECISIONS.md` has no removed line, so no status changed. Q-6 and Q-16 still Open. The single-seed observation is labelled "one run, not an evaluation". But its causal explanation is incomplete (R-4). |
| AC-12 suite, dependency | PASS | Full suite below; no dependency added. |
| DEV-006 R-1 | Resolved | `train_agent.py:94-97, 152`; `--mask valid --safety level-range` now prints "valid-action mask (the gate may override a proposal)"; reviewer `test_cli_dyna_q_is_deterministic_and_r1_mask_line`. |
| DEV-006 R-2 | Resolved | RESEARCH_NOTES §9.4 names the visit-count bias of Q0 = 0 with positive rewards. |
| DEV-006 R-3 | Resolved | `runner.py` `run_training` reports the agent counters after minus before; docstring of `TrainingLog` says per-run; fallback for a counter-less test double is `len(steps)`. Reviewer `test_r3_counters_are_per_run_for_a_reused_dyna_agent` (three runs of 7, 3, 5 episodes on one agent: each log equals its own steps and 4× for planning; the sum equals the agent totals). DEV-006 developer and reviewer tests are unchanged and pass. |

Other checks:
- Algorithm fidelity: direct update, model update, then n planning updates sampled uniformly over
  observed pairs from `planning_rng`; planning uses the stored next mask and the stored flags
  through the inherited `update` (terminal -> y = r, truncated -> bootstrap). Confirmed by a
  pure-Python oracle that shares no code with the agent: 2 kinds × n ∈ {0, 1, 3, 25} × 3 seeds ×
  250 steps on random toy MDPs (random masks, ε = 0.35 so both exploration branches and tie-breaks
  occur, terminal 15 %, truncated 10 %): actions, Q (bitwise, `tolist() ==`), counters and observed
  pairs equal after every step.
- `test_package_boundaries.py`: the 4 removed lines are the old `core`, `rl`, `safety`,
  `simulation` rows; each is replaced by a row with MORE forbidden prefixes (`backend.reward`,
  `backend.training`, `backend.safety` for `rl`). New rules were added (reward, training, q_learning
  and dyna_q import allow-lists, nothing imports the runner). Nothing was weakened (these changes
  date from DEV-005/DEV-006; DEV-007 added only the dyna_q allow-list test).
- Deviation 2: the `--agent dyna-q` "invalid until DEV-007" case became valid by design; it is
  replaced by `--agent sarsa` (same invalid-agent path) plus two invalid Dyna-Q option cases. Not a
  weakening.
- Deviation 3 (`functools.partial`): harmless; the registry and `AgentBuilder` are unchanged.
- No invented clinical values or references: n = 100 is labelled experimental; the all-outcomes
  model is labelled "no source in references/ [PROP]". No file writes, secrets or patient data.

### Independent tests
File: `tests/review/test_dev007_independent.py` (80 tests, all pass).

| Test | Purpose | Result |
|------|---------|--------|
| `test_d1_rederived_exactly`, `test_d2_rederived_exactly`, `test_d3_rederived_exactly[2]` | Fraction re-derivation of D1-D3, order of steps, counters, untouched entries | pass |
| `test_agent_matches_oracle_step_by_step[24]` | Independent oracle vs agent, both kinds, n 0/1/3/25, bitwise | pass |
| `test_n0_agent_level_bitwise_with_repeated_pairs[6]` | n = 0 agent equivalence with many outcomes per pair | pass |
| `test_n0_runner_level_bitwise[18]`, `test_n0_runner_level_bitwise_with_truncation[2]` | n = 0 runner equivalence incl. quits, first-set quits, truncation; generator states | pass |
| `test_streams_are_isolated[2]`, `test_planning_consumes_exactly_the_documented_draws` | Stream isolation and exact draw order | pass |
| `test_all_outcomes_empirical_frequencies_through_q` | 3:1 empirical sampling, observed through Q | pass |
| `test_different_planning_seed_changes_q_and_same_seed_reproduces` | Determinism and use of the planning stream | pass |
| `test_stored_masks_and_flags`, `test_terminal_flag_is_replayed_from_the_last_observation` | Mask copies, None for terminal, LAST replays only the latest context, ALL keeps both | pass |
| `test_last_observation_self_loop_planning_converges_to_the_infinite_horizon_value` | Documents the mechanism of R-4: Q -> r / (1 − γ) | pass |
| `test_validation` | AC-2 and failed-learn atomicity | pass |
| `test_n100_training_is_safe_finite_bounded[12]` | n = 100, all profiles, both masks, level-range gate; types passed to `learn` | pass |
| `test_r3_counters_are_per_run_for_a_reused_dyna_agent` | R-3 | pass |
| `test_cli_n0_equals_q_learning_except_descriptive_lines[2]`, `test_cli_dyna_q_is_deterministic_and_r1_mask_line` | CLI equivalence, determinism, R-1 | pass |
| `test_math_closed_forms_of_the_bias_section` | 2.66e-5 and 0.81 | pass |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
Before adding the reviewer file:  1345 passed in 63.37s (0:01:03)
After adding the reviewer file:   1425 passed in 70.19s (0:01:10)
```

### Investigation behind R-4 (reviewer measurement, seed 2026, intermediate, 300 episodes, n = 100)
| Agent | mean step reward r̄ | r̄ / (1 − γ) | mean discounted return of a session from the start | start-state Q row |
|-------|-------|------|------|------|
| Dyna-Q, LAST | 3.901 | 39.0 | 13.31 | 36.8 .. 39.2; after 300 000 extra planning updates 38.4 .. 39.4 |
| Dyna-Q, ALL | 3.902 | 39.0 | 13.32 | 23.8 .. 30.6; after 300 000 extra planning updates 25.6 .. 34.0 |
| Q-Learning | 3.880 | 38.8 | (same order) | 6.4 .. 18.6 |

Interpretation: the LAST start-state values are already at the fixed point of the learned model,
and that fixed point is about r̄ / (1 − γ), the value of a session that never ends. A real session
from the start has at most N − 1 = 4 decisions and a mean discounted return of about 13.3. Under
Model A the set index is missing, so many stored outcomes are CONTINUE, and the max in the target
can chain through pairs whose last stored outcome was CONTINUE without limit (51.7 % of the 176
stored LAST outcomes are terminal, but the max picks the continuing ones). Planning then performs
value iteration on a model with no horizon. The (1 − α)^k analysis of §10.3 is correct but
explains a different effect (loss of averaging, higher variance), not the level of about 39.

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-4 | major | `docs/RESEARCH_NOTES.md` §10.3 (last three sentences) and §10.4; `workflow/tasks/DEV-007/IMPLEMENTATION.md` deviation 6 | The demo observation (start-state Q 36.8–39.2 vs 6.4–18.6) is explained as "planning repeatedly pushes entries toward their stored targets" and called "consistent with the (1 − α)^k analysis". The measured cause is different: the values equal r̄ / (1 − γ) ≈ 39.0, the fixed point of a learned model without the set index, in which the max chains through CONTINUE outcomes indefinitely; real sessions return about 13.3 from the start. §10.4 discusses only the opposite direction (a pair replayed as terminal with the bonus). The text is honestly labelled as one run, but the wrong mechanism sits in the core analysis section that DEV-008 (Q-level and policy comparisons) and EDU-002 (owner learning material) will build on. Documentation only; the code is correct. | open |
| R-5 | minor | `experiments/train_agent.py:157-160` | The Dyna-Q configuration line labels every n (also 0 or 5) as "spec Fig. 4 / Tsiakas 2015 setting". Only n = 100 is that setting. | open |
| R-6 | minor | `experiments/train_agent.py:271-282, 305-307` | `--planning-steps` and `--model` are accepted and silently ignored with `--agent q-learning`. | open |
| R-7 | minor | `docs/ROADMAP.md` | DEV-004B, DEV-005 and DEV-006 rows say "Implemented, awaiting review" although their reviews are APPROVED. | open |

No blocker. The algorithm, the n = 0 equivalence, the stream isolation, the counters and the R-1..R-3
fixes are correct and independently verified.

### Verdict
CHANGES_REQUIRED

### Correction instructions for the Developer (if CHANGES_REQUIRED)
1. R-4 (required): in `docs/RESEARCH_NOTES.md` §10.3, replace the sentence "because planning
   repeatedly pushes entries toward their stored targets" with the measured mechanism: the Dyna-Q
   start-state values (36.8–39.2) are close to r̄ / (1 − γ) ≈ 39 (mean step reward 3.90, γ = 0.9),
   the fixed point of the learned model, in which the missing set index lets the max chain through
   CONTINUE outcomes as if the session never ended; the actual mean discounted return of a session
   from the start in that run is about 13.3. Keep the (1 − α)^k paragraph but state that it explains
   the loss of averaging (variance), not the level. In §10.4 add the second direction: a pair whose
   last stored outcome is CONTINUE is replayed as continuing even if it is often the last decision,
   so planning can overestimate values toward r̄ / (1 − γ); ALL_OUTCOMES reduces but does not remove
   this (start row 23.8–30.6 in the same run). Keep "one run, not an evaluation", and add that Q
   levels of Dyna-Q and Q-Learning are therefore not comparable as value estimates of the real
   4-decision session (a note for DEV-008). Add a one-line note under Cycle 2 in IMPLEMENTATION.md
   correcting deviation 6 (do not rewrite Cycle 1). Expected: no causal claim in §10.3/§10.4 that
   attributes the level of about 39 to (1 − α)^k. Optional: a test like
   `test_last_observation_self_loop_planning_converges_to_the_infinite_horizon_value`.
2. R-5 (minor, cheap): print "spec Fig. 4 / Tsiakas 2015 setting" only when n == 100; otherwise
   "EXPERIMENTAL (the spec / Tsiakas setting is 100)". Expected: `--planning-steps 5` no longer
   claims to be the spec setting. Update the demo test if it matches this text.
3. R-6 (minor, optional): either reject `--planning-steps` / `--model` with `--agent q-learning`
   (argparse error, exit 2) or print a line that they are ignored. Add a test.
4. R-7 (minor, optional): set the ROADMAP rows of DEV-004B, DEV-005 and DEV-006 to the approved
   state recorded in `workflow/STATUS.md` (do not change any decision status).

Re-run `.venv/Scripts/python.exe -m pytest -q`; `tests/review/test_dev007_independent.py` must
keep passing unchanged.

### Human input needed (if BLOCKED)
- None. Q-6 and Q-16 remain Open by design; D-039 stays Proposed.

## Cycle 2: 2026-12-05 (short re-review of the correction cycle)

### Verification
- R-4: `docs/RESEARCH_NOTES.md` §10.3 now attributes the 36.8-39.2 level to the fixed point
  r_bar / (1 - gamma) = 3.90 / 0.1 = about 39, caused by CONTINUE replay without a set index, against a real
  discounted return of about 13.3. The (1 - alpha)^k paragraph is stated to explain the loss of averaging
  (variance), "NOT the level". §10.4 has the opposite direction (CONTINUE replay), the ALL_OUTCOMES row
  23.8-30.6, and the DEV-008 note (Q levels not comparable; compare policies in the real environment).
  IMPLEMENTATION.md has a "Correction of Cycle 1 deviation 6" under Cycle 2; Cycle 1 is not rewritten.
  No causal claim ties the level of 39 to (1 - alpha)^k. Independent spot-check, command
  `PYTHONPATH=. .venv/Scripts/python.exe experiments/train_agent.py --agent dyna-q --episodes 300 --seed 2026`:
  start-row Q (LAST) = 36.792 / 38.052 / 39.209 / 38.704 / 38.334 / 38.965 / 39.073, i.e. 36.8 .. 39.2;
  block mean session reward about 15.6 over 4 decisions gives r_bar about 3.90 (matches 3.901);
  3.90 * (1 + 0.9 + 0.81 + 0.729) = 13.4, consistent with the stated 13.31 (the real return depends on the
  per-step reward sequence, so the closed form is only an approximation); max updated Q 39.362.
  I did not re-run the Q-Learning and ALL rows; they match my Cycle 1 measurements (3.880 / 13.24 and
  3.902 / 13.32 agree with the Developer's table).
- R-5: PASS. n = 100 prints "EXPERIMENTAL; spec Fig. 4 / Tsiakas 2015 setting, not an optimum"; n = 5 prints
  "EXPERIMENTAL" only (run and checked); regression test `test_spec_setting_label_only_for_n_100`.
- R-6: PASS. `--agent q-learning --planning-steps 5` and `--agent q-learning --model last` both exit with
  "error: --planning-steps and --model apply only to --agent dyna-q" (argparse error); the Dyna-Q defaults
  (n = 100, last_observation) are unchanged, as the 300-episode run above shows.
- R-7: PASS. ROADMAP rows DEV-004B, DEV-005, DEV-006 now read "Done (reviewed, APPROVED)"; DEV-007 reads
  "Implemented, in review (Cycle 2)". `git diff --stat docs/DECISIONS.md` shows only additions (Cycle 1 work),
  no status edit in this cycle.
- No `backend/` change in this cycle: the modification times of all `backend/` files (latest 09:41) are before
  the Cycle 1 review test file (09:54) and the Cycle 2 doc and script edits (09:58-09:59). Git cannot show this
  directly because the tree is uncommitted. `tests/review/test_dev007_independent.py` has mtime 09:54
  (unchanged since Cycle 1) and passes. No test weakened.
- Full suite: `.venv/Scripts/python.exe -m pytest -q` gives `1430 passed in 30.69s`.

### Findings
| ID | Severity | Status |
|----|----------|--------|
| R-1..R-3 | (Cycle 1) | resolved in Cycle 1, unchanged |
| R-4 | major | resolved |
| R-5 | minor | resolved |
| R-6 | minor | resolved |
| R-7 | minor | resolved |

No new findings.

### Verdict
APPROVED
