# QA-002: Review Report

Reviewer: Reviewer agent

## Cycle 1 - test maintenance (call R1)

Scope: type-only edits (comment conversion and deletion) in `tests/review/`. No task verdict is issued in this section.

### Edits

| File | Line (15925d3) | Rule | Category | Disposition | New comment |
|------|----------------|------|----------|-------------|-------------|
| test_dev002_independent.py | 48 | reportArgumentType | invalid-input | converted | `# pyright: ignore[reportArgumentType]  # invalid-input: a plain int is not an Action and must raise TypeError` |
| test_dev002_independent.py | 50 | none (stale) | none | comment deleted | (none) |
| test_dev002_independent.py | 97 | reportArgumentType | invalid-input | converted | `... # invalid-input: float, bool, str and None levels must raise TypeError` |
| test_dev003_independent.py | 121 | reportReturnType | test-double (existing untagged ignore) | tag added | `... # test-double: deliberate protocol violation (S-1 above), the gate must fail closed` |
| test_dev003_independent.py | 159 | reportArgumentType | invalid-input | converted | `... # invalid-input: non-Action proposals must make the gate fail closed` |
| test_dev005_independent.py | 233 | reportArgumentType | test-double | converted | `... # test-double: Spy stands in for the observation to record attribute reads` |
| test_dev005_independent.py | 261 | reportArgumentType | invalid-input | converted | `... # invalid-input: a whole SetResult is not an observation and must raise TypeError` |
| test_dev005_independent.py | 263 | reportArgumentType | invalid-input | converted | `... # invalid-input: latent state is not an observation and must raise TypeError` |
| test_dev007_independent.py | 454 | reportArgumentType | invalid-input | converted | `... # invalid-input: non-int planning_steps must raise TypeError` |
| test_dev007_independent.py | 458 | reportArgumentType | invalid-input | converted | `... # invalid-input: an unknown model_kind must raise` |
| test_dev007_independent.py | 460 | reportArgumentType | invalid-input | converted | `... # invalid-input: legacy RandomState is not a Generator and must be rejected` |
| test_dev007_independent.py | 462 | reportArgumentType | invalid-input | converted | `... # invalid-input: an int in place of DynaQConfig must raise` |
| test_dev007_independent.py | 471 | none (stale) | none | comment deleted | (none) |
| test_dev008_independent.py | 390 | reportArgumentType | invalid-input (existing untagged ignore) | tag added | `... # invalid-input: True and 1.0 are not ints (S-2 above) and the call must raise` |
| test_review_hook_fail_closed_cycle2.py | 125 | none (stale) | none | comment deleted (O-2 accepted) | (none) |

Totals: 10 `type: ignore` with diagnostics converted, 3 stale `type: ignore` deleted, 2 untagged pyright ignores tagged; 15 lines edited. No assertion, exception class, parametrize id or seed touched; no narrowing assert added; no `Any`, `cast`, file-level directive.

### Commands and results
- Annotation-stripped `ast.dump` vs `git show 15925d3:<path>` (scratch script `scratchpad/r1q2/astdiff.py`): IDENTICAL for all six files (dev002, dev003, dev005, dev007, dev008, review_hook_cycle2).
- `grep "type: ignore" tests/review`: 0 hits.
- Stale-mode audit (`audit_tool.py --mode stale`, pyright inside the copy): 73 files, 0 diagnostics, i.e. 0 unnecessary suppressions. This also shows that the trailing `# <tag>: <reason>` text does not break the directive.
- Strip-all audit: 77 diagnostics on 64 lines in total; in `tests/review/` exactly 12 diagnostics on 12 lines (dev002 48, 97; dev003 121, 159; dev005 233, 261, 263; dev007 454, 458, 460, 462; dev008 390), each now carrying a tagged narrow `pyright: ignore`.
- `.venv/Scripts/python.exe -m pyright` on the real tree: 7 errors, 0 warnings. ALL 7 are in `tests/review/test_res003_independent.py` (lines 55, 56, 58, 59, 61, 76, 121, `SimpleNamespace` passed as a typed argument). This file is untracked, belongs to RES-003 (not QA-002), and was not present when D1 measured 72 files (the audits now see 73). It is not in my scope and was not touched. The 12 review-owned lines of QA-002 give 0 errors.
- Full suite `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider`: `3 failed, 1792 passed in 2991.05s`. Failures:
  - `tests/review/test_res003_independent.py::test_worked_examples_e1_to_e5` and `::test_analysis_script_cell_count_easiest_best_and_no_repo_write` (RES-003 review tests, not touched by me; the files I edited pass);
  - `tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files` (the porcelain list in `learning/CURRENT_STATE.md` does not yet name the new untracked RES-003 review file; Orchestrator/Developer must update CURRENT_STATE).
  I did not investigate these three further because they are caused by the concurrent RES-003 file; whether they also fail without it is NOT VERIFIED.
- HEAD remains 15925d3; nothing committed or staged by me.

### Open items for the Orchestrator
1. Pyright normal run is not 0/0 because of `tests/review/test_res003_independent.py` (RES-003 owner), so AC-3 cannot be confirmed until that file is typed or removed from the tree.
2. The three full-suite failures above come from RES-003 artifacts and from the CURRENT_STATE porcelain coupling.

No task verdict in this call.

## Cycle 1 - verification (call R2)

Reviewer: Reviewer agent (fresh invocation, independent of R1 and the developers). Scratch: `scratchpad/r2q2/`. HEAD at start: 15925d3.

All evidence below was regenerated by me from commands (scratch `scratchpad/r2q2/`: `full.txt`, `pyright_after.json`, `strip.json`, `stale.json`, `collect_after.txt`, `after/`, `mut/`, `invcheck.py`, `tagcheck.py`, `astdiff.py`, `trace_run.py`). The Developer's outputs were not reused. Python commands are `.venv/Scripts/python.exe`.

### AC table
| AC | Result | Evidence and command |
|----|--------|----------------------|
| AC-1 | PASS | `invcheck.py` parses the inventory: 117 rows in section 4; the sorted (file, line, rule) set equals `qa2_before/audit_ignore-off.json` (117 diagnostics) exactly. 108 comment lines / 89 lines figures are the baseline's and unchanged. Method and commands documented in section 1 (repo-relative, no scratch paths) |
| AC-2 | PASS | Categories in section 4: invalid-input test 69, Missing narrowing 31, Test-double 13, Other analyzer limitation 3, Incorrect annotation 1; all within the 7 brief names, no "unknown". "Genuine defect: none found" is stated with evidence. Spot check: all 26 production rows plus 22 random test rows read against the baseline message and the source line at 15925d3 (`git show`): classifications plausible (e.g. #1-#9 `object` not narrowed after validator, #10 `None` subscript of `action_effect`, #11-#26 `dict[str, object]` cells, #27 `action_index(1)` inside raises, #84 `Obs` fake, #44 `DifficultyConfig(**values)` analyzer-limit). Mild remark: #4-#9 are labelled "Missing narrowing" with disposition "fixed: annotation" (the TypeGuard annotation is the fix of a narrowing gap); consistent with PLAN Q1, not a defect |
| AC-3 | PASS | `python -m pyright --outputjson` on the real tree: filesAnalyzed 75, errorCount 0, warningCount 0 (baseline 71 files; the 4 extra are policy test and the RES-003 files). `git diff 15925d3 -- pyrightconfig.json` empty. RES-003 files pass pyright and the policy test (item c) |
| AC-4 | PASS | `grep -rn "type: ignore" backend experiments tests scripts .claude/hooks`: 4 hits, all inside `tests/test_type_suppression_policy.py` (docstring line 5 and string literals at 110, 117, 118), none a COMMENT token. The policy test (tokenize on comments) passes on the whole tree, and my mutant with a real `# type: ignore` comment in tests, and in `.claude/hooks`, fails it |
| AC-5 | PASS | Zero `pyright: ignore` in `backend experiments scripts .claude` (grep and policy test); 26 production diagnostics fixed by typing; no `Any`/`cast` added (grep of added lines) |
| AC-6 | PASS | Strip-all audit from my own copy: 75 files, 77 errors on 64 lines. `invcheck.py`: section 5's 77 (file, line, rule) rows equal the audit exactly; 75 section-4 "kept" rows map by "line after" to audit rows (the other 2 are the pre-existing tagged review ignores). `tagcheck.py`: for all 77 rows the source line carries `# pyright: ignore[<rule>]  # <tag>: <reason>` with the inventory's rule, tag and reason (0 mismatches). Tags: invalid-input 70, test-double 4, analyzer-limit 3 |
| AC-7 | PASS | Stale-mode audit (own copy, pyright inside it): 75 files, errorCount 0. Trailing reason text does not break directives |
| AC-8 | PASS | `python -m pytest -q -p no:cacheprovider`: `1809 passed in 96.23s`, 0 failed, 0 skipped (warnings are errors). 1760 baseline + 49 extra (below). Coupled CURRENT_STATE test and `test_learning_docs.py` are part of that run |
| AC-9 | PASS | `pytest --collect-only -q` after vs `collect_before.txt`: 1760 baseline ids all present (0 missing, 0 renamed); 1809 now; extras 49 = `test_run_experiments.py` 16 (3 functions: 8 + 7 parametrized + 1), `test_type_suppression_policy.py` 14, plus parallel-task RES-003 `test_reward_term_analysis.py` 10 and `tests/review/test_res003_independent.py` 9 (not QA-002's). No added `skip`/`xfail`/`importorskip` (diff grep; the only added line matching is a comment "KEEP was skipped above"). AST diff (AC-10) shows no assertion, exception class or parametrize list changed in existing tests |
| AC-10 | PASS | `astdiff.py` (annotations stripped, `ast.unparse` of old vs new, all changed .py). IDENTICAL: profiles.py, all six review files (dev002, dev003, dev005, dev007, dev008, hook_cycle2) and test_actions, test_difficulty, test_episode, test_evaluation_protocol, test_experiment_analysis, test_patient_profiles, test_q_learning, test_reward, test_safety, test_simulated_patient, test_spaces. Residuals exactly the planned ones: q_learning.py = `from typing import TypeGuard`; episode.py = `_require_int` + two assignments; baselines.py = loop with `None` check; run_experiments.py = `_NUMERIC_CELL_TYPES`, `_as_float`, `_as_int`, `replicate_values` narrowing and 12 call sites; tests: test_dyna_q and test_training_runner SpyAgent `__init__` explicit signature, test_rule_baseline `dimension_of` helper with assert, test_transitions and test_svg_plot narrowing asserts, test_train_agent_demo import, test_run_experiments 3 new tests. `dyna_q.py` and all other production files unchanged (`git diff 15925d3 --stat` lists no other production file). Exceptions, messages and check order preserved in Q1 (body unchanged), Q2 (same message text, `next_set_number` then `sets_per_session`, then range checks) and Q3 (TypeError only on an unreachable path) |
| AC-11 | PASS (stated limit) | Re-ran demo, reward_curves, train_agent (q-learning, dyna-q 20, 300 episodes, seed 2026) and run_experiments `--quick` seeds 2026, 7 (`--profiles limited intermediate --include-all-model --safety level-range`), 11 (`--profiles advanced variable --no-svg`) into `r2q2/after`. 62 comparable files vs `qa2_before` after normalising BOM/CRLF and wall-clock text, `timing.csv` excluded: 0 differ. Only stdout lines of quick2/quick3 differ, and only in `(N s)` timings and the output-dir path. A `sys.settrace` line recorder over the three runs executed every edited line of `run_experiments.py` except the docstring lines and the three unreachable `raise TypeError` lines (565, 572, 589), which are covered by the new unit tests `test_row_cell_accessors_reject_non_numeric_cells` and `test_replicate_values_keeps_numbers_...`. The full-size default experiment was not run (documented limit) |
| AC-12 | PASS | Mutants on a scratch copy (`r2q2/mut`, real tree untouched): M1 `_is_plain_int` accepts bool: `test_q_learning.py` 2 failed (`test_epsilon_schedule_value_rejects_bad_counts`, `test_invalid_state_action_mask_reward_flags`) and `test_dyna_q.py::test_config_validation` fails (converted invalid-input tests still bite). M2 `_require_int` accepts bool: `test_episode.py` 2 failed (`[True-5-TypeError]`, `[2-True-TypeError]`). M3 swapped check order: 21 passed, so the order of the two type checks is NOT pinned (finding R-3, informational, order verified by reading and AST). M4 drop `None` check in baselines: 151 passed (unreachable path, as the plan predicted). M5a `_as_int` rounds: 2 failed (`..._equal_int_and_float...[cell6]`, `[cell7]`); M5b `_as_int`/`_as_float` accept `str`: 2 failed (`...reject_non_numeric_cells[7]`, `[1.5]`). Policy-test mutants (untagged ignore, `type: ignore` comment in tests and in `.claude/hooks`, tagged ignore in `backend`, bad tag in `experiments`, file-level `# pyright: basic`): the whole-tree test fails each time; unmutated copy passes |
| AC-13 | PASS | This is a fresh invocation, not the author of R1 or the developer calls. Verdict below |
| AC-14 | PASS | Counts of personal-path, owner-folder, `AppData`, `scratchpad` and e-mail patterns: inventory 0, policy test 0 (one regex hit was `@pytest.mark.parametrize`, a false positive of the e-mail pattern), journal diff 0 |
| AC-15 | PASS | Branch `backend-development`, HEAD 15925d3; `git diff --cached --stat` empty (nothing staged); 52 porcelain entries (unchanged during my run); `git diff 15925d3 -- requirements.txt pyproject.toml pyrightconfig.json` empty; `.codex/` and `AGENTS.md` appear only as untracked (`??`) and are not in any diff. `compileall -q backend experiments tests scripts .claude/hooks`: exit 0 |
| AC-16 | PASS | Journal entry present (links to TASK, PLAN, IMPLEMENTATION, REVIEW; Hebrew with English terms; R2 status stated as not yet run, dates marked unknown where not recorded); D-046 row exists, status Preliminary; the coupled CURRENT_STATE test passes in the full run |

Plan step 13 (DEV-010 note): IMPLEMENTATION.md states `q_learning.py` changed only at the import, `_is_plain_int` annotation and four comment lines; verified by `git diff`, `dyna_q.py` unchanged.

### Additional checks requested by the Orchestrator
- (a) `git diff 15925d3 -- docs/DECISIONS.md`: exactly two hunks, the D-046 table row (status Preliminary) and the new section "Rationale for the decision made in QA-002 (Preliminary)" at the end; nothing else changed. Content is accurate against the code and inventory. See finding R-2 (process).
- (b) R1's tagging of `tests/review/test_dev003_independent.py:121` and `test_dev008_independent.py:390`: `git diff -U0` shows only a trailing `# test-double: ...` / `# invalid-input: ...` text appended to existing `# pyright: ignore[...]` comments; AST identical for both. Comment-only, and it was necessary for the policy test to pass; accepted.
- (c) RES-003 files and `workflow/tasks/*` are outside QA-002's scope and excluded from the above diff analysis; pyright is 0/0 on the whole tree and the policy test passes on it.
- (d) All mutation checks ran on `scratchpad/r2q2/mut` only.

### Findings
| ID | Severity | Finding |
|----|----------|---------|
| R-1 | Info | The full-size default experiment was not rerun by anyone (plan-stated limit). Residual risk is limited to cell types never seen in the quick variants; the accessors accept every numeric type `int()`/`float()` accepted and the instrumented types (int, float, bool, None) are all covered. Not blocking |
| R-2 | Low (process) | D2 appended the D-046 rationale to `docs/DECISIONS.md` with a Bash heredoc, against the "do not use Bash to write files" rule, and disclosed it. The path is inside D2's ownership, the diff is limited to the D-046 row and rationale, and the content is correct, so no content defect and no rework. Recommendation: the Orchestrator notes it in the task record; no code or doc change needed |
| R-3 | Info | The order of the two type checks in `episode._check_set_numbers` (`next_set_number` before `sets_per_session`) is not pinned by any existing test (mutant M3 survives). The refactor preserves the order (read and AST diff), so this is only a characterization gap. A persistent test is optional and was not added (R2 adds no persistent tests) |
| R-4 | Info | `baselines._check_order` None branch is unreachable and untested (M4 survives), as the plan and D-046 state |
| R-5 | Info | Inventory categories label rows #4-#9 (`TypeGuard` fix) "Missing narrowing" with disposition "fixed: annotation"; consistent with PLAN Q1. No action |
| R-6 | Info | The Developer's Cycle 1 text said "full re-run not repeated" and gave an inexact counts paragraph; D2 corrected the counts and my independent full run is green (1809 passed) |

No blocking or major findings. No behaviour change found in reward, Q-Learning, Dyna-Q, masking, safety, simulator, seeds or recorded results; all experiment outputs are byte-identical after normalisation.

### Verdict
APPROVED
