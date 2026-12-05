# DEV-007: Implementation Report

Author: Developer

## Cycle 1: 2026-12-05

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `backend/rl/dyna_q.py` | new: `ModelKind`, `DynaQConfig`, `ModelOutcome`, `DynaQAgent` (`learn`, `plan`, `plan_pair`, `model_outcomes`, `observed_pairs`, `dyna_config`) | AC-1..AC-5 |
| `backend/rl/__init__.py` | docstring lists `dyna_q` | documentation |
| `backend/training/runner.py` | `run_training` reports per-run `real_steps` / `planning_updates` (agent counter after minus before); `TrainingLog` docstring says so | DEV-006 review R-3 |
| `experiments/train_agent.py` | `build_dyna_q`, `"dyna-q"` in `AGENT_BUILDERS`, `--planning-steps` (default 100), `--model last\|all`, Dyna-Q configuration line, model-size counter line; update line now uses `MASK_DESCRIPTIONS[config.mask_mode]` | AC-10; DEV-006 review R-1 |
| `tests/test_dyna_q.py` | new, 80 tests | AC-1..AC-9, R-3 |
| `tests/test_package_boundaries.py` | new row: `dyna_q.py` imports only stdlib, numpy, `backend.rl.q_learning` | AC-1 |
| `tests/test_train_agent_demo.py` | additive Dyna-Q and R-1 tests; the invalid-agent case `"dyna-q"` (which became valid) replaced by `"sarsa"` plus two invalid Dyna-Q option cases | AC-10 |
| `docs/RESEARCH_NOTES.md` | §9.4 visit-count-bias sentence (R-2), §9.5 R-3 note, new §10 (model table, (1-alpha)^k, terminal flag, limitations), §7 pointer | AC-11 |
| `docs/MDP_DESIGN.md` §13 | implementation note | AC-11 |
| `docs/DECISIONS.md` | D-039 **Proposed** + rationale section; no existing status touched | AC-11 |
| `docs/ROADMAP.md`, `README.md` | DEV-007 row, demo command | plan |

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 subclass, imports | `dyna_q.py` (`DynaQAgent(QLearningAgent)`) | `test_dyna_q_subclasses_q_learning_and_overrides_only_learn`, `test_dyna_q_module_imports_only_stdlib_numpy_and_the_q_learning_module` | Met (see deviation 1) |
| AC-2 validation | `DynaQConfig.__post_init__`, `DynaQAgent.__init__`, `plan`, `plan_pair` | `test_config_validation`, `test_constructor_validation`, `test_plan_pair_on_an_unobserved_pair...`, `test_a_failed_learn_changes_nothing` | Met |
| AC-3 order direct, model, planning | `DynaQAgent.learn` | `test_d1_intermediate_values_show_the_order...` (n=0 gives 0.2, n=1 gives 0.38) | Met |
| AC-4 model semantics | `learn` model-update block | `test_d3_...`, `test_stored_masks_are_read_only_copies_and_terminal_entries_store_none`, `test_observed_pairs_are_in_first_observation_order` | Met |
| AC-5 P-1..P-6, sampling | `plan`, `plan_pair` | `test_p1_...` to `test_p6_...`, `test_pairs_are_sampled_uniformly_with_integers_of_the_planning_generator`, `test_all_outcomes_draws_follow_the_stored_counts` (0.75 +- 0.03, 4000 draws) | Met |
| AC-6 hand examples | same | `test_d1_one_real_step_with_two_planning_steps`, `test_d2_explicit_planning_updates`, `test_d3_...` (abs 1e-12) | Met |
| AC-7 n=0 equivalence | structural (`plan(0)` draws nothing) | `test_n0_agent_level_equivalence_is_bitwise` (2 kinds x 3 seeds, 300 steps, Q bitwise, actions, planning-generator state), `test_n0_runner_level_equivalence` (2 kinds x 2 profiles x 3 seeds: equal `TrainingLog`, Q and counts) | Met |
| AC-8 determinism, separate stream | `planning_rng` | `test_same_seed_gives_identical_results...`, `test_another_planning_seed_changes_q...` | Met |
| AC-9 functional | whole | `test_short_training_is_safe_finite_and_bounded` (6 profiles x n in {5,100} x 2 kinds: executed action permitted, Q finite, `|Q| <= max|r|/(1-gamma)`, `planning_updates == n * real_steps`) | Met |
| AC-10 CLI | `train_agent.py` | demo tests incl. determinism, no file written, n=0 output equals q-learning, `-W error` exact command (DEV-006 command test unchanged); manual runs below | Met |
| AC-11 docs | docs listed above | review | Met |
| AC-12 suite, no dependency | none added | full suite | Met |
| R-1 | `MASK_DESCRIPTIONS` | `test_configuration_describes_the_selected_mask_mode` | Done |
| R-2 | RESEARCH_NOTES §9.4 | doc | Done |
| R-3 | `run_training` | `test_training_log_counters_are_per_run_for_a_reused_agent`, `..._q_learning_agent` | Done |

### Hand-example results (exact, abs 1e-12)
- D1 (n=2, last): Q(0,1) 0.2, 0.38, 0.542; `real_steps` 1, `planning_updates` 2, `observed_pairs` ((0,1),).
- D2: Q(1,1) 0.3 then `plan_pair(1,1)` delta 2.7 gives 0.57; Q(2,0) -0.1, `plan_pair(2,0)` delta -0.99 gives -0.199 (masked max y = -1.09); `plan_pair(0,0)` raises KeyError; counters 3 and 2.
- D3: last keeps one outcome (reward 3), all keeps (1, 3); Q(0,0) 0.39, then 0.651.

### Test results
Command: `.venv/Scripts/python.exe -m pytest -q`
```
1345 passed in 54.91s      (baseline 1265; +80)
```
Manual CLI runs (exit 0, also with `-W error`, about 1 s):
- `--agent dyna-q --planning-steps 100 --model last --profile intermediate --episodes 300 --seed 2026` run twice: outputs byte-identical (`cmp`). Counters: real steps 1199, planning updates 119900, model size 176 pairs.
- Same with `--planning-steps 0` versus `--agent q-learning` (same seed): `diff` shows only three lines (the agent name, the Dyna-Q configuration line, the model-size line); progress, counters, Q summary, policy and path are identical.

### Significant decisions
- D-039 added to `docs/DECISIONS.md` as **Proposed**. No status changed. Q-6 and Q-16 stay open.

### Deviations from the plan / unresolved issues
1. `DynaQAgent` does not re-define the `planning_updates` property. The base property already returns the counter that `plan_pair` increments, so an override would be dead code. It overrides only `__init__` and `learn`, which satisfies "only `learn` and `planning_updates`" as a subset.
2. `test_train_agent_demo.py`: one parametrised case (`--agent dyna-q` expected to be invalid "until DEV-007") became wrong by design. I replaced it with `--agent sarsa` and added two invalid Dyna-Q option cases. No test was weakened; coverage grew.
3. The Dyna-Q options are bound with `functools.partial` in `main`, so the `AgentBuilder` signature and the registry are unchanged.
4. Numpy's `integers(1)` consumes no random bits (found by a failing test of mine, which I fixed by observing two pairs). So with one observed pair a planning draw is a no-op for the generator state. This does not affect results; ALL_OUTCOMES still calls `integers` always, so draw order is fixed by kind.
5. R-3 changes the semantics of `TrainingLog.real_steps` for a reused agent only; for a fresh agent the values are unchanged (all DEV-006 tests, including reviewer tests, pass untouched).
6. Observation (not a defect): at n=100 the Dyna-Q Q values of the start state are 36.8 to 39.2 versus 6.4 to 18.6 for Q-Learning in the same run and the greedy start action is DECREASE_ANGLE instead of KEEP. Consistent with the (1-alpha)^k analysis; one seed, not an evaluation.

### Reviewer prompt
```
Task ID: DEV-007 (Dyna-Q), plus DEV-006 review fixes R-1..R-3
Cycle: 1
What changed: new backend/rl/dyna_q.py (DynaQAgent subclass, ModelKind LAST_OBSERVATION / ALL_OUTCOMES);
  experiments/train_agent.py (dyna-q, --planning-steps, --model, mask description R-1);
  backend/training/runner.py run_training (per-run counters, R-3); docs; new tests/test_dyna_q.py.
Files to inspect: backend/rl/dyna_q.py; backend/training/runner.py (run_training end);
  experiments/train_agent.py; tests/test_dyna_q.py; tests/test_package_boundaries.py;
  tests/test_train_agent_demo.py; docs/RESEARCH_NOTES.md §9.4, §10; docs/DECISIONS.md D-039;
  docs/MDP_DESIGN.md §13.
Acceptance criteria to verify: DEV-007 PLAN §7 AC-1..AC-12; R-1, R-2, R-3.
Risky areas / edge cases: draw order in plan/plan_pair (pair draw, then outcome draw only for
  ALL_OUTCOMES, always drawn even for one outcome); stored masks read-only copies, None when terminal;
  n=0 bitwise equivalence (agent and runner); counters per run for a reused agent; model replays
  of terminal/truncated flags; unobserved pairs keep exactly Q0; deviation 1 and 2 above.
How to run tests: .venv/Scripts/python.exe -m pytest -q  (expect 1345 passed before your file);
  CLI: .venv\Scripts\python.exe -m experiments.train_agent --agent dyna-q --planning-steps 100 --model last --profile intermediate --episodes 300 --seed 2026
Earlier findings addressed (if cycle > 1): n/a (DEV-006 review R-1..R-3 handled here)
```

## Cycle 2: 2026-12-05

Addresses REVIEW.md Cycle 1 findings R-4, R-5, R-6, R-7. No change to `backend/`.

### Changes
| Finding | Change |
|---------|--------|
| R-4 | `docs/RESEARCH_NOTES.md` §10.3: the causal sentence is replaced. The start-state level (36.8 to 39.2) is the fixed point of the learned model, about r_bar / (1 - gamma) = 3.90 / 0.1 = 39, because Model A has no set index and the masked max keeps following outcomes stored as CONTINUE; a real session returns about 13.3 discounted. The (1 - alpha)^k paragraph is kept and now states that it explains the loss of averaging (variance), not the level. §10.4: CONTINUE-replay direction added, ALL_OUTCOMES row 23.8 to 30.6, and a note for DEV-008 that Q levels of Dyna-Q and Q-Learning are not comparable as value estimates of the real session (compare real-environment evaluations). |
| R-5 | `experiments/train_agent.py` `print_configuration`: "spec Fig. 4 / Tsiakas 2015 setting" is printed only when n == 100; otherwise `[EXPERIMENTAL]`. |
| R-6 | `--planning-steps` and `--model` now default to `None`; with `--agent q-learning` an explicit use is an argparse error (exit 2); the defaults (100, last) are applied after that check. |
| R-7 | `docs/ROADMAP.md`: DEV-004B, DEV-005, DEV-006 rows set to "Done (reviewed, APPROVED)"; DEV-007 to "Implemented, in review (Cycle 2)". No decision status changed. |

### Reproduced numbers (seed 2026, intermediate, 300 episodes, n = 100, default reward, permitted mask)
Computed with a throwaway script run from stdin (nothing written). Identical to the reviewer's figures.
| Agent | mean step reward | r_bar / (1 - gamma) | mean discounted real return | start-state Q row (min .. max) |
|-------|------|------|------|------|
| Q-Learning | 3.880 | 38.8 | 13.24 | 6.4 .. 18.6 |
| Dyna-Q LAST | 3.901 | 39.0 | 13.31 | 36.8 .. 39.2 |
| Dyna-Q ALL | 3.902 | 39.0 | 13.32 | 23.8 .. 30.6 |

### Correction of Cycle 1 deviation 6
Deviation 6 said the high Dyna-Q start-state Q values were "consistent with the (1-alpha)^k analysis". That was wrong as a cause. The level is the fixed point of the learned model, about r_bar / (1 - gamma), reached because the missing set index lets the max chain through CONTINUE outcomes. (1 - alpha)^k explains only the loss of averaging. One seed, not an evaluation. The code was correct; only the explanation changed.

### Tests
- `tests/test_train_agent_demo.py`: new `test_spec_setting_label_only_for_n_100` (R-5); four new invalid cases in `test_invalid_options_are_argparse_errors` (R-6: `--planning-steps` or `--model` with the default or explicit q-learning agent). No test weakened; `tests/review/test_dev007_independent.py` unchanged and passing.
- Command: `.venv/Scripts/python.exe -m pytest -q`
```
1430 passed in 54.87s
```

### Reviewer prompt (Cycle 2)
```
Task ID: DEV-007, Cycle 2 (correction cycle 1)
What changed: RESEARCH_NOTES §10.3/§10.4 (R-4 mechanism), train_agent.py (R-5 label only for n = 100;
  R-6 argparse error for Dyna-Q options with q-learning), ROADMAP rows (R-7), tests in test_train_agent_demo.py.
Check: no causal claim attributes the level of about 39 to (1 - alpha)^k; numbers reproduce; n = 0 and
  default CLI outputs unchanged; reviewer file passes unchanged.
How to run tests: .venv/Scripts/python.exe -m pytest -q  (expect 1430 passed)
```
