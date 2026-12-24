# INT-001: Implementation Report

Author: Developer

## Cycle 1: 2026-12-20

Scope: PLAN.md §4 (recovery, renumbering, compatibility C-1..C-11, suppression policy §4.5, docs §4.7),
plus the Orchestrator's triage of AUD-002 B-01..B-06 (TASK.md approvals log) and the late item
"docs/README.md: 75 node tests, `docs/js/session.js` in the file tree". Git was used read-only only
(show, diff, status, log, rev-parse, hash-object, cat-file, ls-tree). Nothing staged or committed.
Restores were written as bytes by a scratch tool (`subprocess.run(["git","show",rev:path]).stdout` →
`Path.write_bytes`) after checking `git diff --quiet 15925d3 0f1b6f4 -- <path>` (main never changed it) or,
for untracked files, that the path does not exist on main. Scratch evidence:
`C:\Users\amitr\AppData\Local\Temp\claude\s\599804019705\scratchpad\int001\` (`tools/`, `baseline_main/`, `after_c1/`).

### D0 baseline (before any edit)
`tools/run_default_path.sh baseline_main`: `experiments.demo_simulation --seed 2026`,
`experiments.reward_curves --seed 2026 --svg-dir`, `experiments.train_agent --agent q-learning|dyna-q --seed 2026
--episodes 300`, `experiments.run_experiments --quick --seed 2026 --out-dir`. Pyright on main: 18 errors.
Node: 63/63 (before INT-001W).

### Restore table (AC-1)
| Path | Source | Action | Verification |
|------|--------|--------|--------------|
| `backend/rl/episode.py`, `backend/simulation/profiles.py`, `backend/training/baselines.py` | e5208ab | B | `git diff --quiet e5208ab` → identical |
| `tests/test_{actions,difficulty,dyna_q,episode,evaluation_protocol,experiment_analysis,patient_profiles,q_learning,rule_baseline,run_experiments,safety,simulated_patient,spaces,svg_plot,train_agent_demo,training_runner,transitions}.py` (17 files) | e5208ab | B | identical (all 17) |
| `experiments/reward_term_analysis.py`, `tests/test_reward_term_analysis.py`, `docs/REWARD_RESEARCH.md` | c1b8d20 | B | `git hash-object` = blob of c1b8d20 |
| `backend/core/difficulty.py`, `backend/reward/__init__.py`, `experiments/analysis.py`, `experiments/run_experiments.py`, `experiments/train_agent.py` | e5208ab | B+R | diff vs e5208ab = one line each (D-048 → D-064) |
| `backend/training/runner.py`, `backend/training/evaluation.py` | e5208ab | B+R+A | diff vs e5208ab = 2 renames + B-01/B-02 hunks + docstring |
| `tests/test_reward.py` | e5208ab | B+A | diff = boundary-test exception for `strategies.py` (see Deviations D-1) |
| `tests/test_learning_docs.py` | e5208ab | B+A | diff = `"INT-001"` appended to `JOURNAL_ENTRY_ORDER` |
| `learning/CODE_MAP.md`, `learning/DEVELOPMENT_JOURNAL.md`, `learning/CURRENT_STATE.md` | e5208ab | B+R+docs | renames + INT-001 rows / entry / state |
| `backend/reward/strategies.py`, `backend/training/reward_dispatch.py` | c1b8d20 | B+R+A | renames, C-1, C-3, B-01 (below) |
| `tests/test_type_suppression_policy.py` | c1b8d20 | B+R | docstring D-046 → D-062 only; policy unchanged |
| `docs/QA_002_SUPPRESSION_INVENTORY.md` | c1b8d20 | B+R | 2× D-046 → D-062, new section 7 "INT-001 addendum" |
| `backend/rl/q_learning.py` | merge | M | `git diff 0f1b6f4` = exactly the 3 TypeGuard hunks (+6/−5); `git diff e5208ab` = exactly main's `load_q_table` |
| `docs/DECISIONS.md` | merge | M | `git diff --numstat 0f1b6f4` = 152 added, 0 deleted |
| `tests/review/**` (7 files) | — | not touched | reviewer R0 |

### Changes (beyond pure restores)
| Path | Change | Reason |
|------|--------|--------|
| `backend/reward/strategies.py` | `RewardContext.difficulty_changed: bool = False` (validated); strategies call the default reward through `_default_breakdown` with it; eighth default component `("change_cost", -base.change_cost)`; `_largest_base_total = max_total - min_total`; docstrings "seven" → "eight" terms | C-1, C-3, B-01 for the strategy path |
| `backend/training/reward_dispatch.py` | `step_reward(..., difficulty_changed: bool)` (required keyword) forwarded in both paths | B-01 |
| `backend/training/runner.py` | `difficulty_changed=executed is not Action.KEEP`; `SafetyContext(..., last_target_accuracy=...)` at the decision (set t) and for the next mask (set t+1); docstring | B-01, B-02 |
| `backend/training/evaluation.py` | same in `run_policy_episode`; `greedy_path(..., *, last_target_accuracies=None)` with length check | B-01, B-02 |
| `backend/training/model_b_runner.py` | docstring corrected; `ValueError` for `reward_strategy`; `GreedyAgent` runtime-checkable protocol replaces `# type: ignore[attr-defined]` | B-03, C-5, §4.5 |
| `backend/safety/constraints.py` | `_is_finite` (catches OverflowError) in `SafetyContext` and both guards | B-04 |
| `backend/reward/set_reward.py` | floor check uses `_is_finite_number` | B-04 |
| `scripts/pretrain_web_agent.py` | argparse (`--output`, default unchanged), `main(argv)`; `pretrain("A", guard=False)`; typed `_evaluation_results` replaces `# type: ignore[index]`; `make_gate(difficulty: DifficultyConfig, ...)`; `pretrain` docstring | B-05, B-02, §4.5 |
| `scripts/export_web_model.py` | argparse with `--check` (dry run, exit 1 if stale, writes nothing); `main(argv) -> int` | B-05 |
| `scripts/evaluate_web_agent.py` | argparse; `pretrain("A", guard=False)`; typed `perform_set`; unreachable-None guard | B-05, B-02, §4.5 |
| `scripts/check_low_accuracy_guard.py`, `scripts/experiment_challenge_weight.py` | argparse, `main(argv)` | B-05 |
| `scripts/analyze_trial.py` | `_utf8_stdout()` reconfigures a non-UTF-8 `TextIOWrapper` stdout to UTF-8 | B-06 |
| `tests/test_low_accuracy_guard.py`, `tests/test_model_b.py`, `tests/test_spec_reward.py` | `type: ignore` → tagged `pyright: ignore[reportArgumentType]  # invalid-input: ...` or typed doubles; `test_spec_reward` uses `FakeObservation` and a module-level `QLearningAgent` import | §4.5, pyright |
| `tests/test_reward_strategies.py` (15), `tests/test_reward_dispatch.py` (12), `tests/test_difficulty_index.py` (3), `tests/test_int001_compat.py` (8), `tests/test_int001_fixes.py` (17) | new (counts = `test_` functions) | §4.8, B-01..B-06 |
| `docs/DECISIONS.md` | rows D-062/D-063/D-064 + renumbering note after D-045; sections D-062, D-063 (a-f), D-064, "INT-001 notes on D-048, D-050, D-055" appended | §4.2, AC-3 |
| `docs/MDP_DESIGN.md` | status note; Model B implemented (§4); set index not implemented (§6); D-052 note (§8); D-050 options (§10); D-048/D-055 guards (§12) | B-03 |
| `docs/WEB_AGENT_EVALUATION.md` | `dyna_q_model_a` line: "same reward" corrected, numbers produced without the change cost, not regenerated | B-01 / B-03 |
| `docs/README.md` | 63 → 75 node tests; `session.js` in the tree | INT-001W hand-over |
| `learning/*` | journal entry INT-001 (13 subsections); ID renames (QA-002 3×, RES-003 2×); CODE_MAP rows for the 5 new test files; CURRENT_STATE rewritten for INT-001 (porcelain list) | §4.7 |

### ID mapping (AC-4)
D-046 → D-062 (QA-002), D-047 / D-047a..f → D-063 / D-063a..f (RES-003), DEV-009 D-048 → D-064. Edited
occurrences: `difficulty.py` 1, `reward/__init__.py` 1, `strategies.py` 2, `reward_dispatch.py` 1, `runner.py` 2,
`analysis.py` 1, `run_experiments.py` 1, `train_agent.py` 1, `test_type_suppression_policy.py` 1,
`QA_002_SUPPRESSION_INVENTORY.md` 2, `DEVELOPMENT_JOURNAL.md` 5, `CURRENT_STATE.md` (line rewritten).
Residual `grep "D-04[678]"` hits in code/tests are all main's D-048/D-055 guards (runner/evaluation comments added
by B-02, `test_int001_fixes.py`), and the inventory's "renumbered D-046 → D-062" sentence; in learning/ the
"(נקראה D-046/D-047 לפני INT-001)" notes. Workflow records were not rewritten.

### Compatibility C-1..C-11 (AC-7)
| # | Result | Evidence |
|---|--------|----------|
| C-1 | change cost component added | `test_components_sum_exactly_...` (3 configs × 150 seeded cases × 5 strategies), `test_change_cost_is_charged_only_when_...` |
| C-2 | superseded by B-01 (fixed) | `test_int001_fixes.py` B-01 tests, `test_strategy_path_forwards_the_change_flag` |
| C-3 | bound = `max_total - min_total` | `test_largest_base_total_bounds_...`, `test_spec_like_bound_...`, `test_overflowing_coefficients_...` |
| C-4 | C2 accepts accuracy weight 0; C3 unaffected | `test_gated_improvement_accepts_a_zero_accuracy_weight_...` |
| C-5 | Model B rejects strategies before the session | `test_model_b_runner_rejects_a_reward_strategy` |
| C-6 | `pretrain_web_agent.training_config()` constructs | `tests/test_web_model_export.py` passes |
| C-7 | same function object, 60 states equal | `tests/test_difficulty_index.py` |
| C-8 | superseded by B-02 (fixed) | B-02 tests |
| C-9 | `SpyAgent` 4-arg calls work | `test_low_accuracy_guard.py`, `test_model_b.py`, `test_spec_reward.py` pass |
| C-10 | generated files unchanged, not regenerated | `test_web_model_export.py` passes; `export_web_model.py --check` → "up to date" (test) |
| C-11 | fresh-interpreter imports | `test_each_module_imports_first_in_a_fresh_interpreter` (6 modules, `-W error`) |

### AUD-002 findings
| ID | Fix | Regression tests (`tests/test_int001_fixes.py` unless noted) |
|----|-----|-----------------|
| B-01 | `difficulty_changed = executed is not KEEP` in `run_episode`, `run_policy_episode` (via `step_reward`) and the strategy context | `test_run_policy_episode_charges_the_change_cost_...`, `..._with_keep_pays_no_change_cost`, `test_run_episode_charges_the_change_cost_and_the_agent_learns_that_reward`, `test_default_change_cost_keeps_rewards_unchanged`; dispatch tests |
| B-02 | accuracy in `SafetyContext` in both loops (decision and next mask); `greedy_path` optional accuracies; scripts pin `pretrain("A", guard=False)` | guarded gate never violated: `run_episode` (PERMITTED/VALID × limited/advanced × 40 seeds, incl. bootstrap masks), `run_policy_episode` (3 profiles × 40 seeds, VALID mode + a harder-seeking policy); negative control without the guard shows violations; `greedy_path` tests |
| B-03 | MDP_DESIGN, WEB_AGENT_EVALUATION, model_b_runner docstring | documentation (reviewer reads) |
| B-04 | overflow-safe checks at the 4 places | `test_huge_ints_raise_value_error_not_overflow_error` (5 cases), ordinary values still accepted |
| B-05 | argparse in 5 scripts, parse before any work | `test_scripts_parse_arguments_before_any_work` (5 scripts × `--help` / unknown flag, job entry points patched to fail, SHA-256 of the 3 committed generated files unchanged); `--output` default; `export --check` up to date / stale without writing |
| B-06 | UTF-8 stdout | `--help` and report through a cp1252 `TextIOWrapper` decode as UTF-8 with `→ – °` |

### Acceptance criteria mapping
| AC | Status | Evidence |
|----|--------|----------|
| AC-1 | met | restore table |
| AC-2 | met | q_learning diffs above |
| AC-3 | met | DECISIONS numstat 152/0; rows and sections present; statuses Preliminary/Proposed/Proposed |
| AC-4 | met | ID mapping section |
| AC-5 | met | `test_type_suppression_policy.py` passes; 0 `type: ignore`; inventory section 7 |
| AC-6 | met | default-path outputs identical to D0 except wall-clock and output-path lines (`diff -r -x timing.csv`: only `reward_curves.txt` "wrote <path>" lines and `run_experiments.txt` timing/path lines differ; all CSV, JSON, MD, SVG identical); `test_web_model_export.py` passes; node 75/75 |
| AC-7 | met | C table |
| AC-8 | met (INT-001 subset) | kappa=0 full runs (Q-Learning and Dyna-Q, 2 seeds) StepRecords equal; decomposition; registry; C4 discount guard; CLI smoke for all 5 names in `train_agent` and `run_experiments --quick` |
| AC-9 | met | 2357 passed (full suite); node 75/75; pyright 10 (≤ 18) |
| AC-10 | met | journal INT-001 entry, `JOURNAL_ENTRY_ORDER`, CODE_MAP rows, CURRENT_STATE porcelain list |
| AC-11 | met | no git write; no edit of `docs/js/**`, `docs/*.html`, `docs/css`, `firestore.rules`; no dependency; DEV-009 stays IN PROGRESS. Default reward/update rules/seeds unchanged; the B-01/B-02 behaviour change applies only to non-default configurations (approved fixes) |
| AC-12 | met | this report |

### Test results (actual output)
- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` (first full run): `1 failed, 2356 passed in 85.04s`.
  The failure was `test_learning_docs.py::test_no_approved_claim_for_proposals[DEVELOPMENT_JOURNAL.md]`: line 1126
  of my new journal entry put an approval word ("המאושרים", meaning findings accepted for fixing) on a line that
  also mentions D-048. I reworded the line ("שנבחרו לתיקון"). After that, `tests/test_learning_docs.py` showed `149 passed`.
- Final full run, same command: `2357 passed in 608.73s (0:10:08)` (AC-9 met).
- After that run I made text-only edits to correct the pyright count (15 → 10) in `learning/CURRENT_STATE.md`,
  `learning/DEVELOPMENT_JOURNAL.md` and `docs/QA_002_SUPPRESSION_INVENTORY.md`. I then reran the tests that read
  those files: `tests/test_learning_docs.py tests/test_type_suppression_policy.py tests/test_workflow_infrastructure.py`
  gave `452 passed in 7.76s`.
- `node docs/tests/logic.test.mjs`: `All 75 tests passed`.
- `.venv/Scripts/python.exe -m pyright`: `10 errors, 0 warnings, 0 informations` (main had 18). None are in
  `backend/` or `tests/`. 9 are monkey-patched module attributes or `object` indexing in
  `scripts/check_low_accuracy_guard.py`, `scripts/evaluate_web_agent.py` and `scripts/experiment_challenge_weight.py`,
  and 1 is the `SimpleNamespace` argument in `scripts/export_web_model.py:245`.
- `learning/CURRENT_STATE.md` names the basename of every `git status --porcelain` path at the time of this
  report (checked with a grep loop).

### Significant decisions
- D-062 (Preliminary), D-063 (Proposed), D-064 (Proposed) recorded; no status changed. The INT-001 code fixes are
  recorded as notes under "INT-001 notes on the implementation of D-048, D-050 and D-055" (no new ID).

### Deviations from the plan / unresolved issues
- D-1: the restored `tests/test_reward.py::test_reward_package_imports_nothing_from_backend` rejected the recovered
  `strategies.py` (it imports `backend.reward.set_reward`). DEV-009 PLAN §4 step 2 explicitly designs that import.
  The test now allows exactly that one sibling import for `strategies.py`; every other rule is unchanged
  (nothing outside `backend.reward`; `set_reward.py` imports nothing from `backend`). Reviewer: please judge
  whether this is acceptable or a weakening.
- D-2: `backend/reward/set_reward.py` changed (B-04 floor check). DEV-009 AC-2 says set_reward unchanged; the
  change is an approved INT-001 fix and does not alter any valid-input result.
- D-3: PLAN said "DR-1 open, do not charge change cost"; superseded by the approved B-01 fix. Recorded Model A
  numbers were not regenerated; annotated in `docs/WEB_AGENT_EVALUATION.md` and DECISIONS.
- D-4: `step_reward` now requires `difficulty_changed` (keyword, no default) so no caller can silently drop it.
- D-5: `experiments/train_agent.py::greedy_path` (a separate reporting helper using `mask_table` with
  `SafetyContext(completed_sets=t)`) was not changed: not in the B-02 list; its gates have no accuracy guards.
- Pyright went from 18 to 10 errors, none in `backend/` or `tests/`. The remaining errors are pre-existing
  (AUD-002 S-4): monkey-patching of loaded script modules and `dict[str, object]` indexing in `scripts/`, and one
  `SimpleNamespace` in `export_web_model.py`. I left that one alone to keep the code path that writes the
  generated files minimal.
- The porcelain test depends on the working tree; files created after this report (AMIT.md, REVIEW.md, new
  reviewer tests) need an Orchestrator re-sync of `learning/CURRENT_STATE.md`.

### Reviewer prompt
```
Task ID: INT-001
Cycle: 1
What changed: recovery of QA-002 / RES-003 / DEV-009 code onto main (byte-exact restores + 2 hand merges),
  renumbering D-046/D-047/D-048(DEV-009) -> D-062/D-063/D-064, compatibility C-1..C-11, removal of main's
  7 `type: ignore` comments by typing, AUD-002 fixes B-01..B-06, docs (DECISIONS, MDP_DESIGN,
  WEB_AGENT_EVALUATION, QA_002 inventory addendum, docs/README.md), learning/ (journal, CODE_MAP, CURRENT_STATE).
Files to inspect: backend/training/{runner,evaluation,reward_dispatch,model_b_runner}.py,
  backend/reward/{strategies,set_reward}.py, backend/safety/constraints.py, backend/rl/q_learning.py,
  scripts/{pretrain_web_agent,export_web_model,evaluate_web_agent,check_low_accuracy_guard,
  experiment_challenge_weight,analyze_trial}.py, tests/test_{reward_strategies,reward_dispatch,difficulty_index,
  int001_compat,int001_fixes}.py, tests/test_reward.py (deviation D-1), docs/DECISIONS.md (additions only).
Acceptance criteria to verify: PLAN §7 AC-1..AC-12; DEV-009 subset of PLAN §4.8; B-01..B-06 of AUD-002.
Risky areas / edge cases:
  - B-02 changes Model A behaviour for guarded gates (intended); confirm default gates/results unchanged
    (rerun scratchpad int001/tools/run_default_path.sh into a fresh folder and diff -r -x timing.csv with
    baseline_main; only wall-clock and path lines may differ).
  - B-01: recorded dyna_q_model_a numbers now differ in provenance from the code (annotated, not regenerated).
  - strategies: change_cost as 8th component; kappa=0 bit identity only when no change cost is charged.
  - D-1 boundary-test exception for strategies.py.
  - --help of the 5 scripts must never run a job or touch docs/js/model or docs/tests/golden.
How to run tests: .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider ; node docs/tests/logic.test.mjs ;
  .venv/Scripts/python.exe -m pyright
Earlier findings addressed (if cycle > 1): n/a
```

## Cycle 2: 2026-12-20

Input: REVIEW.md "Cycle 1 — R1" (verdict CHANGES_REQUIRED: R-3, R-4; R-5 accepted as a recommendation) and
`workflow/tasks/INT-001W/REVIEW.md` R-2/R-3. The INT-001W review assigned `docs/js` to INT-001 for this cycle
only. Git was used read-only. I did not edit `tests/review/**`, the TASK/PLAN/REVIEW files, AGENTS.md, `.codex/`,
AMIT.md, `docs/js/model/*` or `docs/tests/golden/*`.

### Changes
| Path | Change | Finding |
|------|--------|---------|
| `learning/CURRENT_STATE.md` | The QA-002 and RES-003 history lines now say "D-062 (נקראה D-046 לפני INT-001)" and "D-063 (נקראה D-047 ...)". The porcelain table now names `console.py`, `demo_simulation.py`, `reward_curves.py`, `extract_docx_text.py`, `test_cli_console_encoding.py`, the three new reviewer files and AMIT.md. Also updated: the `test_experiment_analysis.py` count (21), the node count (76) and the Cycle 2 status | R-3, R-2 (porcelain) |
| `experiments/console.py` (new) | `use_utf8_output()`: reconfigures `sys.stdout`/`sys.stderr` to `encoding="utf-8", errors="replace"` when they are `io.TextIOWrapper` objects that are not already UTF-8. UTF-8 streams and other stream types are left alone | R-4 |
| `experiments/{demo_simulation,reward_curves,reward_term_analysis,run_experiments,train_agent}.py` | `use_utf8_output()` is the first statement of `main` | R-4 |
| `scripts/{evaluate_web_agent,pretrain_web_agent,export_web_model,check_low_accuracy_guard,experiment_challenge_weight}.py` | Import the helper (all of them already put the repository root on `sys.path`) and call it before `parse_args` | R-4 |
| `scripts/analyze_trial.py`, `scripts/extract_docx_text.py` | Small inline copy, also for stderr with `errors="replace"`. These two import nothing from the repository; `extract_docx_text.py` is run with `python -I`, so it cannot import `experiments` | R-4 |
| `experiments/analysis.py` | `session_metrics` rescoring passes `difficulty_changed=s.executed_action is not Action.KEEP` | R-5 |
| `docs/js/export.js` | `sessionsCsv`: a non-array `setResults` (or `decisions`) is treated as empty | INT-001W R-2 |
| `docs/tests/logic.test.mjs` | New test "INT-001W R-2". Damaged sessions (`setResults` = `{}`, `"abc"`, `5`, `true`) and `decisions` = an object: no throw, and only the valid rows | INT-001W R-2 |
| `docs/DECISIONS.md` | New section "INT-001 note on D-047 item 4: early End after a full set" (status Proposed; documents existing behaviour; no new value). Additions only: `git diff --numstat 0f1b6f4` = 163/0 | INT-001W R-3 |
| `docs/README.md` | Node test count 75 → 76 | follows R-2 |
| `tests/test_cli_console_encoding.py` (new, 7 test functions) | `--help` of every `scripts/*.py` (7) and of the 5 experiment CLIs runs in a subprocess with `PYTHONIOENCODING=cp1252`, `PYTHONUTF8=0`, cwd = an empty tmp dir. Checks: exit 0; "usage" printed; stdout is valid UTF-8; the cwd stays empty; size and mtime of the repository root files and of everything under `docs/` and `results/` are unchanged. Also: the arrow is kept in the `evaluate_web_agent` help; the helper switches legacy streams and leaves UTF-8 and non-wrapper streams alone; ASCII output is byte-identical after the switch | R-4 |
| `tests/test_experiment_analysis.py` | New test `test_rescored_returns_charge_the_change_cost_for_executed_changes_only` (change cost 0.25 [SIM, test only]; 3 executed changes reduce the return by exactly 3 × 0.25) | R-5 |
| `learning/CODE_MAP.md`, `learning/DEVELOPMENT_JOURNAL.md` | `console.py` in the tree; a row for the new test file; count 20 → 21; journal §10 and §12 updated for Cycle 2 | docs |

### Grep for local IDs (R-3, second pass)
`grep -rnE "D-04[678]"` over `learning/`, `docs/*.md`, `backend/`, `experiments/` and `tests/` (excluding `tests/review`): every hit is main's web-app decision, or carries the new ID next to the old one ("D-062 (נקראה D-046 ...)", the DECISIONS renumbering note, the inventory sentence "renumbered D-046 → D-062"). The only stale lines were the two in CURRENT_STATE named by R-3.

### Verification
- R-4: before this cycle, `PYTHONIOENCODING=cp1252 python scripts/evaluate_web_agent.py --help` exited 1 (reviewer and Orchestrator reproductions). With this cycle's changes, the same check over all 7 scripts and 5 experiment modules exits 0 (manual loop and `tests/test_cli_console_encoding.py`: 17 passed).
- R-5: default outputs are unchanged. `tools/run_default_path.sh after_c2`, then `diff -r -x timing.csv` against `baseline_main`: only the "wrote <path>" lines of `reward_curves.txt` and the timing/path lines of `run_experiments.txt` differ. All CSV, JSON, MD and SVG files are identical. The default experiment rewards have `change_cost` 0.
- Reviewer tests `tests/review/test_int001_independent.py` (including the R-3 and R-4 tests that failed in R1): pass.
- `node tests/review/int001w_web.test.mjs`: 16 passed, 1 skipped, 0 failed.

### Test results (actual output)
- Full suite run after the code changes, before the last CURRENT_STATE count fix: `1 failed, 2411 passed in 97.32s`. The failure was the reviewer test `test_current_state_test_counts_match_the_real_files`, because CURRENT_STATE still said `test_experiment_analysis.py` (20); the file now has 21 tests. Fixed in CURRENT_STATE.
- Final run: see "Cycle 2 final run" below.
- `node docs/tests/logic.test.mjs`: `All 76 tests passed`.
- `.venv/Scripts/python.exe -m pyright`: `10 errors, 0 warnings, 0 informations` (unchanged from Cycle 1; all in `scripts/`, pre-existing).

### AMIT.md and the porcelain test
The porcelain test (`tests/review/test_edu002_doc001_independent.py`) only checks that each basename appears in the
text of CURRENT_STATE.md. A name for a file that does not exist yet is therefore tolerated. AMIT.md now exists (Orchestrator) and is named
in the porcelain table.

### Deviations / open issues
- R-4 was fixed more broadly than the finding: every CLI in `scripts/` and `experiments/`, and stderr as well as stdout, as the Orchestrator's handoff asked. On a legacy-code-page pipe, non-ASCII output is now UTF-8 (previously it either crashed or used the code page). Interactive consoles are already UTF-8 in Python 3.11, so they are unaffected.
- `scripts/extract_docx_text.py` (owned by the Orchestrator's workflow, but under `scripts/`) gained the inline helper. Its output file is unchanged.
- `sessionsCsv` also treats a non-array `decisions` as empty. Before, an object there worked by accident and a string produced garbage cells. This is the same class as R-2.
- Cycle 1 deviations D-1..D-5 still stand.

### Reviewer prompt (Cycle 2)
```
Task ID: INT-001
Cycle: 2
What changed: R-3 (CURRENT_STATE IDs), R-4 (experiments/console.py + calls in all CLIs; inline copies in
  analyze_trial.py and extract_docx_text.py), R-5 (analysis.py difficulty_changed), INT-001W R-2 (export.js
  + node test), INT-001W R-3 (DECISIONS note, Proposed), docs/README 76, learning docs.
Files to inspect: experiments/console.py, the 5 experiments CLIs and 7 scripts (first lines of main),
  experiments/analysis.py:134-142, docs/js/export.js:35-45, docs/tests/logic.test.mjs (last test),
  docs/DECISIONS.md (last section), tests/test_cli_console_encoding.py, tests/test_experiment_analysis.py
  (new last-but-many test), learning/CURRENT_STATE.md.
Acceptance criteria to verify: AC-4 (no local-meaning D-046/D-047/D-048 left), B-05/B-06 in a real
  subprocess on a legacy code page, AC-6 (default outputs unchanged), AC-9/AC-10.
Risky areas: reconfigure() of sys.stdout during in-process tests (helper skips non-TextIOWrapper and
  UTF-8 streams); the DECISIONS note must describe existing behaviour only; the snapshot test watches
  docs/, results/ and root files by size+mtime.
How to run tests: .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider ; node docs/tests/logic.test.mjs ;
  node tests/review/int001w_web.test.mjs ; .venv/Scripts/python.exe -m pyright
Earlier findings addressed: R-3 (fixed), R-4 (fixed), R-5 (fixed), R-2 porcelain (developer part; AMIT.md
  named), INT-001W R-2 (fixed), INT-001W R-3 (documented).
```

### Cycle 2 final run
- I made the last CURRENT_STATE.md edit (the AMIT.md row) before this run. Every `git status --porcelain` basename
  is named in CURRENT_STATE (grep loop, no missing name).
- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`: `2412 passed in 95.13s`.
- `node docs/tests/logic.test.mjs`: `All 76 tests passed`.
- `.venv/Scripts/python.exe -m pyright`: `10 errors, 0 warnings, 0 informations`.
- The only edit after this run is this results paragraph, in this file.
