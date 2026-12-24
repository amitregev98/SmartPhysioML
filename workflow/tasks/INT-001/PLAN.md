# INT-001: Plan

Author: Planner · Revision: 1 · Date: 2026-12-20

Working document. Scope = recovery + renumbering + compatibility of the local milestone-3 work on `main`.
Audit fixes are added later under section 12 (triage of AUD-001 / AUD-002). AMIT.md is written by the
**Orchestrator** at the end, not by the Developer.

Shorthand: `BASE` = `15925d3` (common base), `LOCAL` = `e5208ab` (backup-before-main), `UNTR` = `c1b8d20`
(untracked-files commit of `stash@{0}`), `MAIN` = `0f1b6f4`. `SCR` = scratchpad
`C:\Users\amitr\AppData\Local\Temp\claude\s\599804019705\scratchpad\int001\`.

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/INT-001/TASK.md` | yes | Binding facts, scope, restrictions (no git writes) |
| `CLAUDE.md`, template `workflow/templates/PLAN.md` | yes | Ownership table §10 |
| `SCR/local_files.txt`, `SCR/main_files.txt` | yes | 42 local M files; main: 55 A/M files |
| `SCR/local_tracked.diff` | yes, all hunks | Basis of the recovery table and ID inventory |
| `SCR/main_backend.diff`, `SCR/main_decisions.diff` | yes | Main's backend/scripts/tests and D-046..D-061 rationale sections |
| `SCR/untracked/**` (8 files) | strategies.py, reward_dispatch.py, test_type_suppression_policy.py read in full; others grepped for D-IDs | |
| `workflow/tasks/DEV-009/PLAN.md` | yes | AC-1..AC-18; D-048 reserved there |
| `workflow/tasks/QA-002/REVIEW.md`, `RES-003/REVIEW.md` | grepped (verdicts, D-IDs, counts) | QA-002 APPROVED (R2); RES-003 APPROVED after R-1 |
| `tests/test_learning_docs.py`, `tests/review/test_edu002_doc001_independent.py`, `tests/test_package_boundaries.py` | relevant parts | Git-coupled tests, KNOWN_COMMITS, journal rules, boundary rules |
| `workflow/tasks/DEV-010..012/*` | grepped | They reserve D-049/D-050/D-051, which also collide with main |
| `docs/DECISIONS.md` (working tree = main) | via main_decisions.diff | Main added rationale sections D-046..D-061 but **no summary-table rows** for them |
| `references/extracted/project_specification.txt` | not read | Not needed: this task changes no requirement |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Recover the latest local work manually, file by file; preserve every contribution on main (web app in `docs/`, backend additions) | INT-001 TASK.md "Task statement", "Scope" | Approved (owner brief 2026-12-20) |
| R-2 | Renumber local decision IDs (collision with main's D-046..D-061) | TASK.md "Facts", "Approved decisions" | Approved (brief) |
| R-3 | Decision statuses unchanged (no promotion): D-062 Preliminary, D-063 Proposed, D-064 Proposed | TASK.md "Approved decisions" | Approved (brief) |
| R-4 | No git write of any kind; changes local and unstaged | TASK.md "Restrictions" | Approved (binding) |
| R-5 | Out of scope: DEV-010..014, EDU-003, new deps, new clinical thresholds, changing default reward / Q-Learning / Dyna-Q update rules / seeds / recorded results, restyling the web app | TASK.md "Scope" | Approved (binding) |
| R-6 | Fix confirmed issues at root cause with regression tests | TASK.md "Task statement" | Approved (brief); triaged in §12 |
| R-7 | Every feature ships with tests; warnings are errors; full suite green | CLAUDE.md §6 | Approved |
| R-8 | QA-002 policy: no `type: ignore` anywhere; no pyright ignore in production trees (`backend`, `experiments`, `scripts`, `.claude`); test ignores narrow + tagged | D-062 (ex local D-046), `tests/test_type_suppression_policy.py` | Preliminary (recovered as is) |
| R-9 | DEV-009 default path must stay byte-identical; strategies experimental, non-default, [SIM] | DEV-009 PLAN §4, AC-2/AC-3 | Proposed (D-064) |

## 3. Current state of the code
- Working tree = MAIN + restored task records (`AGENTS.md`, `.codex/`, `workflow/tasks/{QA-002,RES-003,DEV-009..014,EDU-003}`, `STATUS.md`, `TASKS.md`). None of the local code is present.
- Baseline (Orchestrator): pytest 2202 passed / 1 failed (privacy test, §4.6); node 63/63.
- **Main never touched** `learning/**`, `experiments/**`, `tests/test_*.py` files listed locally, `tests/review/**`, or the backend files of local work except `backend/rl/q_learning.py`. Main touched `backend/reward/set_reward.py` (D-050), `backend/safety/constraints.py` (D-048/D-055), added `backend/core/performance.py`, `backend/rl/model_b.py`, `backend/training/model_b_runner.py`, 6 `scripts/*.py`, 5 tests, `docs/**` (web app).
- **Main contains 7 `# type: ignore` comments** that the recovered policy test rejects:
  - production: `backend/training/model_b_runner.py` (`agent.greedy_action`, attr-defined), `scripts/evaluate_web_agent.py` (`RecordingPatient.perform_set`, no-untyped-def), `scripts/pretrain_web_agent.py` (`prior["evaluation"]["results"]`, index);
  - tests: `tests/test_low_accuracy_guard.py` (2), `tests/test_model_b.py` (1), `tests/test_spec_reward.py` (1).
- DEV-009 local state: code only (strategies, dispatch, runner/evaluation hunks, `difficulty_index` move, CLI flags). **No DEV-009 tests, no D-048 entry, no docs, no IMPLEMENTATION.md, never reviewed.**
- `docs/DECISIONS.md` summary table on main ends at D-045; D-046..D-061 exist only as rationale sections.
- DEV-010/011/012 plans reserve D-049/D-050/D-051 (now also taken on main).

## 4. Design and implementation steps

### 4.0 Recovery method (all steps)
- Byte-exact restore = write the blob bytes of `LOCAL:<path>` (or `UNTR:<path>`) to the working file **via Python bytes**, e.g.
  `.venv\Scripts\python.exe -c "import subprocess,sys,pathlib; p=sys.argv[1]; pathlib.Path(p).write_bytes(subprocess.run(['git','show','e5208ab:'+p],check=True,capture_output=True).stdout)" <path>`.
  Never use PowerShell `>` (writes UTF-16). `git show` is read-only and allowed; `git restore/checkout/stash apply` are NOT.
- Verify each restored file: `git diff --quiet e5208ab -- <path>` (or `UNTR` for untracked; for those compare `git hash-object <path>` with `git rev-parse c1b8d20:<path>`; the `SCR/untracked/` copies are a fallback and must hash the same).
- Files later edited for renumbering/compat (marked "R" or "A" below) are first restored byte-exact, then edited, so `git diff e5208ab -- <path>` shows only the INT-001 edits.

### 4.1 Recovery table
Action codes: **B** = restore byte-exact (main never changed it); **B+R** = byte-exact, then renumber IDs (§4.3); **B+A** = byte-exact, then adapt (§4.4/§4.5); **M** = hand-merge; **RV** = reviewer-owned; **O** = Orchestrator, already done.

| # | Path | Source | Action | Owner |
|---|------|--------|--------|-------|
| 1 | `backend/core/difficulty.py` | LOCAL | B+R (D-048→D-064 in docstring) | Dev |
| 2 | `backend/reward/__init__.py` | LOCAL | B+R | Dev |
| 3 | `backend/rl/episode.py` | LOCAL | B | Dev |
| 4 | `backend/rl/q_learning.py` | LOCAL+MAIN | **M** (§4.2) | Dev |
| 5 | `backend/simulation/profiles.py` | LOCAL | B | Dev |
| 6 | `backend/training/baselines.py` | LOCAL | B | Dev |
| 7 | `backend/training/evaluation.py` | LOCAL | B | Dev |
| 8 | `backend/training/runner.py` | LOCAL | B+R (2 comments) | Dev |
| 9 | `docs/DECISIONS.md` | LOCAL+MAIN | **M** (§4.2) | Dev |
| 10 | `experiments/analysis.py` | LOCAL | B+R (1 comment) | Dev |
| 11 | `experiments/run_experiments.py` | LOCAL | B+R (1 comment) | Dev |
| 12 | `experiments/train_agent.py` | LOCAL | B+R (1 docstring) | Dev |
| 13 | `learning/CODE_MAP.md` | LOCAL | B, then count updates (§4.7) | Dev |
| 14 | `learning/CURRENT_STATE.md` | LOCAL | B+R, then rewrite for INT-001 **last** (§4.6/§4.7) | Dev |
| 15 | `learning/DEVELOPMENT_JOURNAL.md` | LOCAL | B+R, then INT-001 entry (§4.7) | Dev |
| 16-21 | `tests/review/test_dev002_independent.py`, `test_dev003_independent.py`, `test_dev005_independent.py`, `test_dev007_independent.py`, `test_dev008_independent.py`, `test_review_hook_fail_closed_cycle2.py` | LOCAL | B | **RV (step R0)** |
| 22-40 | `tests/test_actions.py`, `test_difficulty.py`, `test_dyna_q.py`, `test_episode.py`, `test_evaluation_protocol.py`, `test_experiment_analysis.py`, `test_patient_profiles.py`, `test_q_learning.py`, `test_reward.py`, `test_rule_baseline.py`, `test_run_experiments.py`, `test_safety.py`, `test_simulated_patient.py`, `test_spaces.py`, `test_svg_plot.py`, `test_train_agent_demo.py`, `test_training_runner.py`, `test_transitions.py` | LOCAL | B | Dev |
| 41 | `tests/test_learning_docs.py` | LOCAL | B, then append `"INT-001"` to `JOURNAL_ENTRY_ORDER` (§4.7) | Dev |
| 42 | `workflow/STATUS.md`, `workflow/TASKS.md` | — | O (done; not touched by Dev) | Orch |
| U1 | `backend/reward/strategies.py` | UNTR | B+R+A (§4.4) | Dev |
| U2 | `backend/training/reward_dispatch.py` | UNTR | B+R (+A if DR-1 = forward) | Dev |
| U3 | `experiments/reward_term_analysis.py` | UNTR | B | Dev |
| U4 | `tests/test_reward_term_analysis.py` | UNTR | B | Dev |
| U5 | `tests/test_type_suppression_policy.py` | UNTR | B+R (docstring D-046→D-062); policy itself NOT weakened | Dev |
| U6 | `tests/review/test_res003_independent.py` | UNTR | B | **RV (step R0)** |
| U7 | `docs/QA_002_SUPPRESSION_INVENTORY.md` | UNTR | B+R (2× D-046→D-062) + appended "INT-001 addendum" section (§4.5) | Dev |
| U8 | `docs/REWARD_RESEARCH.md` | UNTR | B (contains no D-046..48) ; optional appended note only, approved text not rewritten | Dev |

Main-only files adapted (not recovered): `backend/training/model_b_runner.py`, `scripts/evaluate_web_agent.py`, `scripts/pretrain_web_agent.py`, `tests/test_low_accuracy_guard.py`, `tests/test_model_b.py`, `tests/test_spec_reward.py` (§4.5); new tests (§4.4, §4.8).

### 4.2 The two hand merges
**`backend/rl/q_learning.py`** = MAIN's file + the 3 local hunks, nothing else:
1. `from typing import TypeGuard` after `from dataclasses import dataclass`;
2. `def _is_plain_int(value: object) -> TypeGuard[int]:`;
3. `_check_state` / `_check_action`: remove the 4 `# type: ignore[...]` comments (code unchanged).
Keep main's `load_q_table` (D-053) verbatim. Check: `git diff 0f1b6f4 -- backend/rl/q_learning.py` = exactly hunks 1-3; `git diff e5208ab -- backend/rl/q_learning.py` = exactly the `load_q_table` hunk.

**`docs/DECISIONS.md`** = MAIN's file, plus (no MAIN text changed or moved):
1. Summary table: after the D-045 row, insert local rows renumbered: **D-062** (ex D-046, QA-002, **Preliminary**), **D-063** (ex D-047, RES-003, **Proposed**, text "D-063a to D-063f"), **D-064** (DEV-009, **Proposed**, new row: "Experimental reward strategies C1-C4 behind `RewardStrategy`, `reward_dispatch`, `difficulty_index` moved to `backend.core`, reference held by the runner, strategies not in REWARD_NAMES; design items E-1..E-9 of `workflow/tasks/DEV-009/PLAN.md` §6; code recovered in INT-001, not yet reviewed"). Do NOT add summary rows for main's D-046..D-061 here (see §12 candidate T-?; Orchestrator decides).
2. A one-paragraph note above/below the table: "IDs D-062..D-064 were D-046/D-047/D-048 in local milestone-3 records (QA-002, RES-003, DEV-009) before INT-001; main's D-046..D-061 are different decisions."
3. At the end, after main's D-061 section: local section "Rationale for the decision made in QA-002 (Preliminary)" with heading `### D-062: ...`, then "Rationale for the decision made in RES-003 (Proposed)" with `### D-063: ...` and sub-items `D-063a`..`D-063f`; then a short new `### D-064` section (status Proposed; context, decision = DEV-009 PLAN §4 summary, alternatives = DEV-009 PLAN §6, consequences: default path unchanged; [SIM] coefficients TBD - requires validation; not reviewed).
Inside the recovered text, references to other decisions stay unchanged (D-034, D-042, D-043, D-045, D-033). Do not alter main's sections even where they say "D-047" (that is Model B).

### 4.3 Decision-ID renumbering
Mapping: local **D-046 → D-062**, **D-047 → D-063** (**D-047a..f → D-063a..f**), DEV-009 **D-048 → D-064**. Main's D-046..D-061 are untouched everywhere.

Occurrences to rewrite (recovered files only; complete list from the diff and untracked grep):
| Category | Files (count) |
|----------|---------------|
| Decision log | `docs/DECISIONS.md` local rows/sections (§4.2) |
| Code docstrings/comments (D-048→D-064) | `backend/core/difficulty.py` (1), `backend/reward/__init__.py` (1), `backend/reward/strategies.py` (2), `backend/training/reward_dispatch.py` (1), `backend/training/runner.py` (2), `experiments/analysis.py` (1), `experiments/run_experiments.py` (1), `experiments/train_agent.py` (1) |
| Tests (D-046→D-062) | `tests/test_type_suppression_policy.py` docstring (1). No test asserts on these IDs |
| Docs (D-046→D-062) | `docs/QA_002_SUPPRESSION_INVENTORY.md` (2). `docs/REWARD_RESEARCH.md`: none |
| learning/ | `learning/CURRENT_STATE.md` (local D-046/D-047 line), `learning/DEVELOPMENT_JOURNAL.md` (QA-002 entry: 3× D-046; RES-003 entry: 2× D-047) |
| Workflow records (QA-002, RES-003, DEV-009 TASK/PLAN/IMPLEMENTATION/REVIEW, STATUS, TASKS) | **Historical: do NOT rewrite.** The Orchestrator (owner of TASK.md files) adds one annotation line to `QA-002/TASK.md`, `RES-003/TASK.md`, `DEV-009/TASK.md`: "Decision IDs renumbered in INT-001: D-046→D-062, D-047→D-063, D-048→D-064." |
| Future plans DEV-010/011/012 (reserve D-049/D-050/D-051, now main's) | Not in scope; Orchestrator annotates their TASK.md with new reservations (DR-4). |

Hazard: `test_journal_links_and_decisions_resolve` only checks that a cited ID exists, and main's D-046/D-047 exist, so a **missed** rename would pass silently. Required check: in the files of the table above, `rg -n "D-04[678]"` must return only legitimate references (none in code/tests/inventory; in learning/ only ones that clearly mean main's decisions, if any are added).

### 4.4 Semantic compatibility of recovered DEV-009 code with main
| # | Risk | What the Developer must do |
|---|------|----------------------------|
| C-1 | `RewardBreakdown.change_cost` (D-050): `strategies._base_components` lists 7 terms and omits it; if a base config has `change_cost > 0` and the breakdown carries a cost, strategy totals would silently drop it | Add an 8th component `("change_cost", -base.change_cost)` after `quit_penalty`. With the cost 0 the fsum is bit-identical (adding 0.0 does not change an exactly-rounded sum), so the C1 kappa=0 identity holds; with cost > 0 compare with `pytest.approx` (two-stage fsum in `reward_for_step` may differ by 1 ulp). Update the module docstring ("seven default terms" → the default terms incl. change cost) |
| C-2 | Strategies and `reward_dispatch.step_reward` call `reward_for_step` without `difficulty_changed`, so `change_cost` is never charged in Model A training/evaluation. **Main's own Model A runner already behaves this way** (unchanged `runner.py`), while `model_b_runner` charges it | Do not change behaviour silently: decision **DR-1**. Until decided, keep the default path verbatim (byte-identity, AC-6) and add a test documenting the current behaviour |
| C-3 | `ChallengeShapingConfig.floor` may make `base.challenge` negative | No code change: strategies pass `base.challenge` through unscaled. `_largest_base_total` uses `max_total + quit_penalty`; with main's `min_total` now including `change_cost` and the challenge floor, change it to `max_total - min_total` (largest magnitude range) so the overflow bound stays valid. Test with floor=-1 |
| C-4 | C3 `acceptable` and C2 score read `target_accuracy` / weights; main's "spec" reward sets `accuracy_weight=0` | `GatedImprovementReward` rejects only all-zero (w_a+w_q+w_c); with w_a=0 it still works. Add a test that C2 accepts the "spec" config and C3 is unaffected |
| C-5 | `model_b_runner.run_episode_model_b` calls `reward_for_step` directly and ignores `TrainingConfig.reward_strategy` | Add a guard at the start: `if config.reward_strategy is not None: raise ValueError("Model B runner does not support reward strategies (D-064)")`. No main caller sets a strategy, so no result changes. Regression test |
| C-6 | `TrainingConfig.__post_init__` requires `reward_strategy.base == reward`; main's scripts build `TrainingConfig` without a strategy | No change; verify `scripts/pretrain_web_agent.training_config()` still constructs (covered by `tests/test_web_model_export.py`) |
| C-7 | `experiments.analysis.difficulty_index` becomes a re-export of `backend.core.difficulty.difficulty_index`; main's `scripts/evaluate_web_agent.py` and `pretrain_web_agent.py` import it from `experiments.analysis` | Keep the re-export (same function object). Test `experiments.analysis.difficulty_index is backend.core.difficulty.difficulty_index` and equality on all 60 states vs a literal re-implementation. If pyright flags an implicit re-export, use `from backend.core.difficulty import difficulty_index as difficulty_index` (no suppression) |
| C-8 | `SafetyContext.last_target_accuracy` (D-048 main): local `runner.run_episode` and `evaluation.run_policy_episode` build `SafetyContext(completed_sets=t)` | Unchanged on purpose (main's runner did the same; the guard is Model B only, documented in `pretrain_web_agent.pretrain`). No edit. Mention in IMPLEMENTATION as a known limitation |
| C-9 | `tests/test_low_accuracy_guard.py`, `test_model_b.py`, `test_spec_reward.py` import `FakePatient`, `SpyAgent`, `greedy_config`, `training_config` from `tests/test_training_runner.py`; local QA-002 changed `SpyAgent.__init__` to explicit `(n_states, n_actions, config, exploration_rng)` | Verify all calls pass 4 positional args (they do in the diff); run the three files |
| C-10 | `export_web_model.build_golden()` reads `reward_for_step(..., difficulty_changed=)`; golden/model files must stay up to date | `tests/test_web_model_export.py` must pass without regenerating. If it fails, STOP and report (recovered code must not change exported values) |
| C-11 | Circular import `runner` ↔ `reward_dispatch` (runtime import one way, `TYPE_CHECKING` the other) and `model_b_runner` → `runner` | Import smoke test: `import backend.training.model_b_runner` and `import backend.training.reward_dispatch` in a fresh interpreter |

### 4.5 Suppression policy on main's files (R-8)
Make main's code comply instead of weakening the policy:
- `backend/training/model_b_runner.py`: replace `agent.greedy_action(...)  # type: ignore` by typed code without suppression, e.g. a `runtime_checkable` Protocol `GreedyAgent` (with `greedy_action(state, mask) -> int`) checked when `learn=False`, raising `TypeError` if the agent lacks it. Behaviour for real agents identical.
- `scripts/evaluate_web_agent.py`: annotate `perform_set(self, settings: ExerciseSettings) -> SetResult` (imports from backend).
- `scripts/pretrain_web_agent.py`: in `main()`, keep `results = evaluate(...)`-typed value instead of indexing the untyped dict (e.g. read it from a typed local before building the dict, or narrow with `isinstance` checks). Output bytes of the script unchanged.
- tests: `test_low_accuracy_guard.py` (non-numeric threshold → tagged `# pyright: ignore[reportArgumentType]  # invalid-input: ...`; `perform_set` → typed signature), `test_model_b.py` (tagged invalid-input), `test_spec_reward.py` (tagged invalid-input).
- Append to `docs/QA_002_SUPPRESSION_INVENTORY.md` an "INT-001 addendum" table: file, line, rule, tag, reason for each new test ignore, and the 3 production fixes; new total. Do not edit the original 77-row sections.

### 4.6 Git-coupled tests (who fixes what)
Correction to the handoff: the porcelain-coupled test is `tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files` (reviewer-owned), not `tests/test_learning_docs.py`.
- **Porcelain test (RV-owned test, Dev-owned data):** the Developer makes `learning/CURRENT_STATE.md` name the basename of every `git status --porcelain` path, as the **last** edit before the final run (e.g. `.codex`, `AGENTS.md`, `AUD-001`, `AUD-002`, `DEV-009`..`DEV-014`, `EDU-003`, `INT-001`, `QA-002`, `RES-003`, `STATUS.md`, `TASKS.md`, `strategies.py`, `reward_dispatch.py`, every restored/modified/new file). The Developer has a shell and runs `git status --porcelain` (read-only). Files created later (reviewer tests, AMIT.md, REVIEW.md) make it fail again: the Orchestrator re-syncs at close-out or the reviewer exempts its own new files (as the test already does for EDU-002).
- **Privacy test** `test_no_git_author_names_or_emails_in_public_files` (known false positive: author "Claude" vs `CLAUDE.md`): **Reviewer** fixes it in `tests/review/` (its file). Additional conflict: once `AMIT.md` exists, CURRENT_STATE must name "AMIT.md", whose basename contains the author token "amit" → the two reviewer tests contradict. Recommended reviewer fix (DR-3): strip file names/paths (`[\w./-]+\.(md|py|json|txt)`) and backticked spans from the text before matching author tokens; add a self-test that a bare author name in prose is still detected.
- **KNOWN_COMMITS** (`tests/test_learning_docs.py`): any backticked hex token in the journal or CURRENT_STATE must be in the list. Either write commit IDs without backticks, or (Dev-owned) extend `KNOWN_COMMITS` with commits verified by `git cat-file -e` (`15925d3`, `0f1b6f4`, `e5208ab` if cited).
- `test_resumability_documents_agree_on_the_active_task` needs "EDU-002", "DOC-001", "MILESTONE_2_REPORT" in both CURRENT_STATE and `workflow/STATUS.md`; STATUS is Orchestrator-owned: Orchestrator keeps those tokens.

### 4.7 Documentation
- `learning/DEVELOPMENT_JOURNAL.md`: new entry `## INT-001: ...` (13 fixed subsections, Hebrew with English terms, links to `workflow/tasks/INT-001/TASK.md`, `PLAN.md`, `IMPLEMENTATION.md`); add `"INT-001"` after `"RES-003"` in `JOURNAL_ENTRY_ORDER`. No dates without a source (test_journal_dates_have_sources). Do not rewrite older entries beyond the ID renames (the QA-002 entry's "R2 not yet run" is historical; an optional one-line note "(later: R2 APPROVED, see REVIEW)" is allowed).
- `learning/CODE_MAP.md`: rows with exact `test_` counts for every test file whose count changed or that is new and listed (`test_code_map_test_counts_match_the_suite`).
- `learning/CURRENT_STATE.md`: 9 sections kept; state INT-001 status, DEV-009 open (§4.9), ID mapping, pending approvals (D-062 Preliminary, D-063/D-064 Proposed; keep "D-001..D-015" and "D-020..D-044" in section 3); never call an unapproved decision approved.
- `docs/DECISIONS.md` (§4.2). No change to `docs/ROADMAP.md`/`MDP_DESIGN.md` in the recovery part. Do not edit `docs/js/**`, `docs/*.html`, web docs.

### 4.8 DEV-009 status and INT-001 test minimum
Decision (planner recommendation, Orchestrator confirms): INT-001 **recovers** DEV-009 code, makes it pass and consistent with DEV-009/PLAN.md, and adds a **minimum** test set; the report is `workflow/tasks/INT-001/IMPLEMENTATION.md` (no `DEV-009/IMPLEMENTATION.md`). **DEV-009 stays IN PROGRESS** for a later formal plan-review cycle. The INT-001 review covers only these DEV-009 ACs: **AC-2, AC-3 (default-path regression, against a fresh main baseline), AC-9 (decomposition), AC-7 (registry/config subset), AC-14 first bullet (kappa=0 full-run identity), AC-15, AC-16 (CLI smoke)**. Not covered (stay open for DEV-009): AC-1 completeness review, AC-4, AC-5, AC-6, AC-8, AC-10, AC-11, AC-12, AC-13, AC-14 C4 parts, AC-17 docs (REWARD_RESEARCH implementation section, MDP_DESIGN note), AC-18 pyright on new modules (reported only).
New Developer test files (names chosen so DEV-009 can extend them): `tests/test_reward_strategies.py`, `tests/test_reward_dispatch.py`, `tests/test_difficulty_index.py`; plus `tests/test_int001_compat.py` for C-1, C-3, C-4, C-5, C-7, C-11 and the q_learning merge.

### 4.9 Step order
- **D0 (Dev, before any restore)**: capture a main baseline into `SCR/baseline_main/`: outputs of the default-path commands of DEV-009 PLAN AC-3 (demo, `reward_curves`, `train_agent` q-learning and dyna-q seed 2026 episodes 300, `run_experiments --quick` seed 2026; check exact flags with `--help`), `pytest` summary, `node docs/tests/logic.test.mjs`, pyright error count. The old baseline `m3_before` may be gone; do not rely on it.
- **R0 (Reviewer)**: restore rows 16-21 and U6 byte-exact; verify with `git diff --quiet`; no other edit. (If the Orchestrator prefers, R0 runs after D1 and D1's policy-test failures from `tests/review` are expected and listed.)
- **D1 (Dev)**: §4.1 restores → §4.2 merges → §4.3 renames → §4.4 adaptations → §4.5 suppression fixes → §4.8 tests → §4.7 docs (CURRENT_STATE last) → §4.10 verification.
- **R1 (Reviewer)**: review + privacy-test fix + porcelain-test maintenance for its own files.
- Audit fixes: only after §12 is filled and the Orchestrator assigns them (later cycles).

### 4.10 Verification
- `git diff --quiet e5208ab -- <B files>` for every B row; `git diff e5208ab -- <B+R/B+A files>` shows only the planned edits.
- Default-path outputs byte-identical to `SCR/baseline_main/` (normalise CRLF/BOM and wall-clock lines; exclude `timing.csv`).
- `.venv\Scripts\python.exe -m pytest` full suite; `node docs/tests/logic.test.mjs`; `.venv\Scripts\python.exe -m pyright` (report counts before/after; no new errors in recovered or adapted files).
- `git status --porcelain` reviewed: no file outside the plan changed; nothing staged.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| rows 1-15, 22-41, U1-U5, U7, U8 of §4.1 | restore / merge / rename / adapt | Developer |
| `backend/training/model_b_runner.py`, `scripts/evaluate_web_agent.py`, `scripts/pretrain_web_agent.py` | suppression-free typing; C-5 guard | Developer |
| `tests/test_low_accuracy_guard.py`, `tests/test_model_b.py`, `tests/test_spec_reward.py` | tagged suppressions / typed doubles | Developer |
| `tests/test_reward_strategies.py`, `tests/test_reward_dispatch.py`, `tests/test_difficulty_index.py`, `tests/test_int001_compat.py` | new | Developer |
| `workflow/tasks/INT-001/IMPLEMENTATION.md` | Cycle 1 report incl. restore verification table and ID mapping | Developer |
| rows 16-21, U6; privacy test fix; `tests/review/test_int001_independent.py`; `workflow/tasks/INT-001/REVIEW.md` | | Reviewer |
| TASK.md annotations (QA-002, RES-003, DEV-009, DEV-010..012), STATUS, TASKS, `AMIT.md` | | Orchestrator |

### Expected mathematical behaviour
- Default path: `step_reward(config with reward_strategy=None) == reward_for_step(o, outcome, config.reward).total` bit for bit (`difficulty_changed` not passed unless DR-1 decides otherwise).
- Strategy total = `math.fsum(components)` exactly; components = 7 default terms + `("change_cost", -base.change_cost)` + strategy terms. With `change_cost == 0`: C1 kappa=0, C2 weight=0, C3 up=fail=0, C4 potential_weight=0 totals equal the default bit for bit.
- `difficulty_index(s) = (h_angle + h_zone + h_reps)/3 ∈ [0,1]`, values unchanged on all 60 states.
- Overflow bound uses `max_total - min_total` (≥ 0) with main's `min_total = -(P + change_cost) + w_ch·floor`.
- Invariants preserved: masks, terminal/truncated flags, executed-action learning, epsilon decay, seeds; `load_q_table` semantics unchanged.

## 5. Risks and dependencies
- **Silent ID miss** (passes tests, wrong meaning): mitigated by the grep check in §4.3 and reviewer re-check.
- **Encoding/line-ending corruption** on restore: Python bytes write + `git diff --quiet`.
- **Default-path drift** after merge: D0 baseline + byte compare.
- **Reviewer-owned files needed for a green suite** (R0, privacy test, porcelain test): ordering in §4.9.
- **Policy test vs main's code**: 3 production edits on main's files; behaviour must be identical (`test_web_model_export`, node golden tests guard the exported values).
- **CURRENT_STATE coupling** re-breaks whenever any new file appears; final sync by the Orchestrator.
- **`docs/` is also the GitHub Pages root**: new `docs/*.md` files (REWARD_RESEARCH, inventory) are published with the web app; harmless but noted for triage.
- No new dependency. pyright exists in `.venv` (D-045); do not install anything.

## 6. Decisions required (human approval)
| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| DR-1 | Should Model A `run_episode` / `run_policy_episode` (via `step_reward`) and strategies pass `difficulty_changed` so `RewardConfig.change_cost` (D-050) is charged, as `model_b_runner` does? | (a) keep as is, document the inconsistency; (b) forward `difficulty_changed = executed is not KEEP` | (b) is the root-cause fix of an inconsistency, but it changes Model A results whenever `change_cost > 0` (e.g. `pretrain_web_agent.pretrain("A")`, Model A rows of `docs/WEB_AGENT_EVALUATION.md`); defaults (cost 0) unchanged. Owner decides; until then (a) | mathematical |
| DR-2 | Confirm renumbering D-046→D-062, D-047(a-f)→D-063(a-f), DEV-009 D-048→D-064 and annotate (not rewrite) historical workflow records | yes / other | yes | process (authorised by brief; confirm) |
| DR-3 | Fix of the two contradicting reviewer tests (privacy vs porcelain with `AMIT.md`/`CLAUDE.md`) | (a) strip file names before author matching; (b) exempt specific tokens; (c) exempt AMIT.md from porcelain test | (a) | engineering (Orchestrator) |
| DR-4 | New reservations for DEV-010/011/012 (their plans use D-049/D-050/D-051, now main's) | reserve D-065/D-066/D-067 now / at task start | reserve now, annotate TASK.md | process (Orchestrator) |
| DR-5 | DEV-009 stays IN PROGRESS with only the §4.8 AC subset covered by INT-001 | yes / review DEV-009 fully inside INT-001 | yes | process (Orchestrator) |
| DR-6 | Add summary-table rows for main's D-046..D-061 in `docs/DECISIONS.md` (statuses copied verbatim) | yes / no | defer to audit triage; no status change either way | documentation |
| E-1 | C-1 (`change_cost` component), C-3 (overflow bound), C-5 (Model B rejects strategies) | accept / change | accept (no result change) | engineering (Orchestrator, recorded under D-064 Proposed) |

No clinical value is introduced or changed. All strategy coefficients stay [SIM], TBD - requires validation.

## 7. Acceptance criteria
- AC-1: Every **B** row of §4.1 is byte-identical to its source (`git diff --quiet e5208ab|c1b8d20`), listed with result in IMPLEMENTATION.md.
- AC-2: `backend/rl/q_learning.py` differs from MAIN only by the 3 TypeGuard hunks and from LOCAL only by `load_q_table`.
- AC-3: `docs/DECISIONS.md`: every MAIN line unchanged (`git diff 0f1b6f4 -- docs/DECISIONS.md` has only additions); rows and sections D-062 (Preliminary), D-063 + D-063a..f (Proposed), D-064 (Proposed) present; renumbering note present.
- AC-4: No old local ID left: `rg "D-04[678]"` over the code/test/inventory files of §4.3 returns nothing; learning/ hits only where main's decisions are meant (each justified in IMPLEMENTATION.md). Main's files containing D-046..D-061 are unchanged except §4.5 edits.
- AC-5: `tests/test_type_suppression_policy.py` passes unchanged except its docstring ID; zero `type: ignore` in the tree; zero pyright ignores in `backend/`, `experiments/`, `scripts/`, `.claude/`; inventory addendum lists every new test ignore.
- AC-6: Default-path outputs (D0 commands) byte-identical to `SCR/baseline_main/` (normalised as in §4.10); `tests/test_web_model_export.py` passes without regenerating files; `node docs/tests/logic.test.mjs` 63/63.
- AC-7: C-1..C-11 each covered by a test or an explicit verification line in IMPLEMENTATION.md; `run_episode_model_b` with a strategy raises `ValueError`; `experiments.analysis.difficulty_index is backend.core.difficulty.difficulty_index`.
- AC-8: DEV-009 subset (§4.8): kappa=0 full seeded run gives `StepRecord`s equal to the default run; decomposition exact for every strategy on ≥100 seeded random inputs incl. `change_cost > 0` and challenge floor; `make_strategy` validation (unknown name, discount rules); C4 discount guard; CLI `--reward-strategy` smoke for every name in `train_agent` and `run_experiments --quick` on a tiny config, default output unchanged.
- AC-9: Full suite `.venv\Scripts\python.exe -m pytest` passes (warnings as errors), including the reviewer-fixed privacy test and the porcelain test at the time of the run; pyright: no new errors in recovered/adapted files (counts before/after reported).
- AC-10: `learning/` updated: INT-001 journal entry (13 subsections, links), `JOURNAL_ENTRY_ORDER` extended, CODE_MAP and CURRENT_STATE counts exact, CURRENT_STATE names every porcelain basename, no unapproved decision called approved.
- AC-11: Scope: no git write; nothing staged; no file of `docs/js/**`, `docs/*.html`, `docs/css/**`, `firestore.rules`, DEV-010..014/EDU-003 code; no new dependency; default reward, update rules, seeds and recorded results unchanged; DEV-009 status left IN PROGRESS.
- AC-12: IMPLEMENTATION.md "Cycle 1" contains: restore table with verification, merge evidence, ID mapping table with every edited occurrence, compat table C-1..C-11, D0 vs after comparison per file, test/pyright/node results, deviations, open questions.

## 8. Test strategy
- Developer tests: §4.8 files; regression tests for C-1, C-3, C-4, C-5, C-7, C-11; property tests with fixed seeds; worked numbers only where cheap. Full suite + node + pyright + byte comparison.
- Independent reviewer tests: `tests/review/test_int001_independent.py`: re-derive the restore check from git (blob hashes) for all B rows; assert the q_learning merge contents; parse DECISIONS.md and check IDs/statuses (D-062 Preliminary, D-063/D-064 Proposed, main's D-046..D-061 sections byte-equal to MAIN); scan for old IDs; kappa=0 identity and decomposition with `change_cost > 0` written independently; Model B strategy rejection; default-path byte comparison rerun.
- Parallel test design allowed? Yes after D1 step "restores done": Developer owns `tests/test_*.py`, Reviewer owns `tests/review/**`.

## 9. Deferred (out of scope)
- Full DEV-009 completion (remaining ACs, REWARD_RESEARCH implementation section, MDP_DESIGN note, DEV-009 review).
- DEV-010..014, EDU-003; renumbering inside their plans (Orchestrator annotations only).
- DR-1 implementation until decided; DR-6 summary rows.
- Rewriting historical workflow records; journal entries for main's web-app work (candidate for EDU-003 or audit triage).
- AMIT.md (Orchestrator).

## 10. Developer handoff prompt
```
Task ID: INT-001 (recovery of local milestone-3 work onto main). Role: developer. Cycle 1.
Input files: workflow/tasks/INT-001/TASK.md (binding) and PLAN.md (governs: §4.0-§4.10, §7);
CLAUDE.md; workflow/tasks/DEV-009/PLAN.md (§4, §7); evidence folder
C:\Users\amitr\AppData\Local\Temp\claude\s\599804019705\scratchpad\int001\ (local_tracked.diff,
main_backend.diff, main_decisions.diff, local_files.txt, main_files.txt, untracked/).
Approved decisions: owner brief 2026-12-20 (manual integration, ID renumbering, bug fixes with
regression tests). D-001..D-061 as on main. Renumbered: D-062 (ex D-046, Preliminary), D-063 +
D-063a..f (ex D-047, Proposed), D-064 (DEV-009, Proposed). Statuses must not change. DR-1 is
OPEN: do not make Model A charge change_cost.
Expected outputs: the restored/merged/adapted files of PLAN §4.1 and §4.5; new tests of §4.8;
docs/learning updates of §4.7; workflow/tasks/INT-001/IMPLEMENTATION.md "Cycle 1" (AC-12 content).
Scope restrictions: NO git write of any kind (no commit, add, restore, checkout, stash, reset,
clean, branch, merge); read-only git (show, diff, status, log, rev-parse, hash-object, cat-file)
only. Restore with Python bytes writes, never PowerShell '>'. Do not edit tests/review/**,
workflow/STATUS.md, workflow/TASKS.md, any TASK.md, AMIT.md, learning/MORNING_REPORT.md,
docs/js/**, docs/*.html, docs/css/**, firestore.rules, .codex/, AGENTS.md. No new dependency,
no clinical value, no change to the default reward, Q-Learning/Dyna-Q update rules, seeds or
recorded results. Do not weaken tests/test_type_suppression_policy.py. Do not implement
DEV-010..014 or the remaining DEV-009 ACs. Do not touch main's D-046..D-061 text.
Acceptance criteria: PLAN.md §7 AC-1..AC-12.
Instructions:
1. D0 first: capture the main baseline into scratchpad int001\baseline_main\ (PLAN §4.9).
2. Restore every B row, verify with git diff --quiet against e5208ab / c1b8d20; record results.
3. Hand-merge q_learning.py and DECISIONS.md exactly as PLAN §4.2.
4. Rename IDs per PLAN §4.3 (recovered files only); run the grep check.
5. Apply C-1, C-3, C-5 (and C-7 import form if pyright needs it) per PLAN §4.4; verify the others.
6. Remove the 7 main `type: ignore` comments per PLAN §4.5 without behaviour change; add the
   inventory addendum.
7. Write the §4.8 tests; run focused tests after each step.
8. Update learning/ (journal entry INT-001, JOURNAL_ENTRY_ORDER, CODE_MAP counts) and
   CURRENT_STATE.md LAST (porcelain basenames; no backticked unknown commit hashes).
9. Run the full suite, node docs/tests/logic.test.mjs, pyright, and the byte comparison.
   tests/review failures that are reviewer-owned (privacy test, R0 not yet done) are listed,
   not fixed.
10. If anything is impossible or contradicts the plan, stop that item, record it in
    IMPLEMENTATION.md and report. Report: files changed, test results, comparison evidence,
    deviations, open questions.
```

## 11. Reviewer handoff prompt
```
Task ID: INT-001 review. Role: reviewer.
Step R0 (before the developer, if the Orchestrator orders it): restore byte-exact from
e5208ab the six files tests/review/test_dev002_independent.py, test_dev003_independent.py,
test_dev005_independent.py, test_dev007_independent.py, test_dev008_independent.py,
test_review_hook_fail_closed_cycle2.py, and from c1b8d20 tests/review/test_res003_independent.py
(Python bytes write of `git show`; verify with git diff --quiet / hash-object). Nothing else.
Step R1 (after developer Cycle 1):
Input files: INT-001 TASK.md, PLAN.md, IMPLEMENTATION.md; DEV-009 PLAN.md; the scratchpad
evidence folder int001\; git diff / git status (read-only git only).
Approved decisions: owner brief 2026-12-20; D-062 Preliminary, D-063/D-063a..f Proposed,
D-064 Proposed; DR-1 open.
Expected outputs: tests/review/test_int001_independent.py; fix of
tests/review/test_edu002_doc001_independent.py::test_no_git_author_names_or_emails_in_public_files
per PLAN DR-3 (strip file names/paths before author matching, with a self-test that a bare
name in prose is still caught); porcelain-test maintenance for your own new files only;
workflow/tasks/INT-001/REVIEW.md "Cycle 1" with verdict APPROVED / CHANGES_REQUIRED / BLOCKED
and numbered findings (severity, file, evidence).
Scope restrictions: write only tests/review/** and INT-001/REVIEW.md. No git write, no install,
no production/doc edits.
Acceptance criteria: PLAN.md §7 AC-1..AC-12; DEV-009 ACs only as listed in PLAN §4.8.
Instructions:
1. Independently verify every B row against git blobs; verify the q_learning and DECISIONS
   merges (main text unchanged, statuses unchanged).
2. Search for missed renames (D-046/D-047/D-048 meaning local decisions) in code, tests, docs,
   learning/; confirm workflow records were not rewritten.
3. Check C-1..C-11 independently (kappa=0 identity, decomposition with change_cost > 0 and a
   negative challenge floor, Model B rejects strategies, difficulty_index re-export identity,
   import smoke).
4. Rerun the default-path byte comparison against scratchpad int001\baseline_main\, the full
   suite, node docs/tests/logic.test.mjs and pyright.
5. Confirm scope: no git write, nothing staged, web app files untouched, no clinical values,
   DEV-009 still IN PROGRESS, no policy-test weakening.
```

## 12. Audit findings triage (to be appended)
Placeholder. The Orchestrator will provide findings from AUD-001 / AUD-002; each will be triaged here as
Confirmed / Not confirmed / Needs decision, with root cause, fix owner, regression test and AC.
Candidates already noticed during planning (not yet triaged): C-2 / DR-1 (change cost not charged in
Model A), DR-6 (missing summary rows D-046..D-061), `docs/` doubling as Pages root, journal lacking the
web-app work.
