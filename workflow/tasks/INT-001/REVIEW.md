# INT-001: Review

Author: Reviewer

## Cycle 1 — R0: 2026-12-20

Pre-step only (PLAN §4.9 R0 + AUD-002 B-07(a) / DR-3). No developer work is reviewed in this section; the
INT-001 acceptance criteria are verified in the R1 section after the developer's Cycle 1.

### Scope reviewed / changed
- Restored (reviewer-owned, PLAN rows 16-21 and U6):
  `tests/review/test_dev002_independent.py`, `test_dev003_independent.py`, `test_dev005_independent.py`,
  `test_dev007_independent.py`, `test_dev008_independent.py`, `test_review_hook_fail_closed_cycle2.py`
  (from `e5208ab`), `tests/review/test_res003_independent.py` (untracked, from `c1b8d20`).
- Fixed: `tests/review/test_edu002_doc001_independent.py` (B-07(a), DR-3).
- Git: read-only commands only (`show`, `diff`, `rev-parse`, `hash-object`, `log`, `status`).

### R0.1 Restore evidence
Precondition, main never changed the files since the fork point:
`git diff --quiet 15925d3 main -- tests/review/<f>` returned 0 for all seven files.

Method: the six modified files differ from main only in suppression-comment lines (QA-002: `# type: ignore[...]`
replaced by tagged `# pyright: ignore[...]  # invalid-input|test-double: ...` or removed). These hunks were
applied exactly as in `git diff main e5208ab -- tests/review/` (17 changed lines). The untracked file was
written with the exact `git show c1b8d20:...` content. The Reviewer may not write files through Bash, so the
Write/Edit tools were used, followed by a byte/blob check:

| File | Check | Result |
|------|-------|--------|
| 6 modified files | `git hash-object <f>` == `git rev-parse e5208ab:<f>` | all 6 `OK` (e.g. dev002 `4d07985`, dev003 `fd94945`, dev005 `70e0fbe`, dev007 `e95c68d`, dev008 `fbd1fb4`, hook `c4a99c1`) |
| 6 modified files | `git diff --quiet e5208ab -- <f>` | exit 0 for all 6 |
| `test_res003_independent.py` | `git show c1b8d20:<f> \| cmp - <f>` | `BYTE-IDENTICAL`; blob `125c1ee` == `125c1ee` |

Note: `core.autocrlf=true`; the six tracked files are CRLF in the working tree like every other checked-out
file, and their blobs are identical to `e5208ab`. The untracked file is LF, byte-identical to the stored blob.

Decision renumbering (D-046→D-062, D-047→D-063, DEV-009 D-048→D-064): `grep "D-0[0-9][0-9]"` over the seven
restored files finds **no decision reference**, so nothing was renumbered (only `RES-003` appears, as a task ID
in the res003 docstring).

### R0.2 B-07(a) / DR-3 fix of the privacy test
Root cause (AUD-002 B-07): tokens came from every git identity, including the tool identity
`Claude <noreply@anthropic.com>`, so every file-name mention `CLAUDE.md` in `learning/` was a hit. Once `AMIT.md`
exists, the same happens with the human token of the owner.

Change in `tests/review/test_edu002_doc001_independent.py` (helpers + 2 new tests, original test kept):
- `author_tokens()` reads `git log --all --format=%an%x09%ae` per identity. Identities with an e-mail domain in
  `BOT_EMAIL_DOMAINS` (`anthropic.com`) or a name ending in `[bot]` are skipped. Human tokens come from the name
  and the e-mail's local part. Generic provider words are excluded. **Stricter than before:** alphanumeric pieces
  with a letter (GitHub-style usernames and local parts with digits) are now tokens too. Before, only
  purely alphabetic pieces counted.
- `strip_file_references()` replaces paths (any run containing `/`, e.g. `.claude/`, `.claude/hooks/x.py`,
  `workflow/tasks/X`) and file names with a known extension (`CLAUDE.md`, `AMIT.md`) by a space before matching.
  Backticked spans are **not** stripped wholesale (the PLAN's suggestion), because that would hide a name in
  backticks. Only file-like tokens are removed.
- `test_author_token_helpers_still_catch_a_real_name_in_prose` (synthetic identity, no real names stored):
  bot and `[bot]` identities give no tokens, while a GitHub no-reply address still yields the username. A name in
  prose, an e-mail, a name next to Hebrew text and a username are all caught. `X.md`, `` `.x/` ``, `.x/hooks/y.py`
  and `workflow/x` are not hits. A name next to its own file name (`Jordan edited JORDAN.md`) is still caught.
- `test_real_git_author_token_in_prose_is_still_detected`: for every human token read from git at run time,
  `Written by <Token> ...` is detected and `<TOKEN>.md` / `` `.<token>/` `` is not.
- Result: the privacy test passes on the current tree. The new tokens (usernames with digits) have no hit in
  `learning/*.md`, `README.md` or `docs/ROADMAP.md` (`grep` exit 1).

### R0.3 Porcelain test (B-07(b)): not changed
`test_current_state_porcelain_list_matches_git_except_new_review_files` is unchanged. Its intent is that
CURRENT_STATE names every working-tree change. It fails until the Developer's last CURRENT_STATE edit (PLAN §4.6).
Basenames missing from `learning/CURRENT_STATE.md` at the time of this run (this changes while the developers work):
`docs/js/main.js`, `docs/js/progress.js`, `docs/js/session.js` (INT-001W), `backend/reward/strategies.py`,
`backend/training/reward_dispatch.py`, `workflow/tasks/AUD-001/`, `AUD-002/`, `INT-001/`, `INT-001W/`.
CURRENT_STATE must list, at the final run, the basename of **every** `git status --porcelain` path. That includes
root `AMIT.md` (allowed by the DR-3 fix) and every untracked `workflow/tasks/*` directory. The seven restored
review files are already named there.

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/review`
```
FAILED tests/review/test_edu002_doc001_independent.py::test_current_state_porcelain_list_matches_git_except_new_review_files
1 failed, 445 passed in 37.05s
```
- The only failure is the porcelain test (R0.3, Developer-owned data, expected before the final CURRENT_STATE edit).
- `tests/review/test_res003_independent.py`: `9 passed` (its dependency `experiments/reward_term_analysis.py`
  is already restored by the developer, untracked).
- Full-project suite not run in R0 (developers editing in parallel); it is run in R1.

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `tests/review/test_edu002_doc001_independent.py` (privacy test) | AUD-002 B-07(a): false positive from the tool identity versus `CLAUDE.md`. Fixed in R0 per DR-3, with self-tests | resolved (R0) |
| R-2 | minor | `learning/CURRENT_STATE.md` vs porcelain test | AUD-002 B-07(b): CURRENT_STATE does not yet name all working-tree changes (list in R0.3). Developer, last edit of INT-001 | open |

### Verdict (R0)
R0 is complete. No INT-001 verdict yet: the developer's Cycle 1 is reviewed in R1, which ends with
APPROVED / CHANGES_REQUIRED / BLOCKED.

## Cycle 1 — R1: 2026-12-20

### Scope reviewed
- Developer Cycle 1 (`IMPLEMENTATION.md`): every file of `git diff 0f1b6f4` (64 tracked files) and every
  untracked non-workflow file; restore sources `e5208ab` (tracked local work), `c1b8d20` (stash untracked),
  base `15925d3`, main `0f1b6f4`. Git used read-only (`diff`, `show`, `archive`, `ls-tree`, `rev-parse`,
  `hash-object`, `status`, `stash list`). Nothing staged (`git diff --cached --name-only` empty), stash and
  `backup-before-main` (= `e5208ab`) intact, HEAD = `0f1b6f4`.
- Web-app files (`docs/js/**`, `docs/sw.js`, `docs/tests/**`) belong to INT-001W and are reviewed by the other
  reviewer; here only checked for no loss and that the generated files are unchanged.
- Scratch evidence (outside the repo): `C:\Users\amitr\AppData\Local\Temp\claude\s\599804019705\scratchpad\int001r\`
  (`main_tree/` = `git archive 0f1b6f4`, `out_main/`, `out_wt/`).

### R1.1 No loss (hunk by hunk)
Method: a Python checker run from stdin (no file written in the repo) parses `git diff -U0` for
BASE→LOCAL and BASE→MAIN and checks that each hunk's added lines are present in the working tree as one
contiguous block (line endings normalised); for the stash-untracked commit every file is compared whole
(CRLF-normalised). Result:

| Side | Hunks present verbatim | Residual | Residual explained |
|------|------------------------|----------|--------------------|
| LOCAL `15925d3..e5208ab` | 167 / 180 | 13 | All 13 are the planned renumbering (D-046→D-062, D-047→D-063, DEV-009 D-048→D-064) in `difficulty.py`, `reward/__init__.py`, `runner.py` (2), `analysis.py`, `run_experiments.py`, `train_agent.py`, DECISIONS (2 hunks), CURRENT_STATE, journal; plus the B-01 edits of the `step_reward(...)` call in `runner.py`/`evaluation.py` (one-line call reformatted with `difficulty_changed`). Separately: every one of the 82 lines that LOCAL added to `docs/DECISIONS.md` is present after renumbering (0 missing). |
| MAIN `15925d3..0f1b6f4` | 52 / 73 | 21 | Python (10): B-04 (`set_reward.py`, `constraints.py` ×2), B-03/C-5/§4.5 (`model_b_runner.py`), B-05 (`main()` → `main(argv)` in 5 scripts, export `main` body, pretrain docstring/`pretrain("A")`), §4.5 suppression removals (`evaluate_web_agent.py`, 3 tests), B-06 insertion (`analyze_trial.py`, 0 lines missing). Docs (3): `docs/README.md` 63→75 tests, `WEB_AGENT_EVALUATION.md` B-01 note, (DECISIONS: 0 deletions). Web app (8): `docs/js/{decisions,export,main,progress}.js`, `docs/sw.js`, `docs/tests/logic.test.mjs` = INT-001W fixes (F-01..F-03, S-01, S-04), out of this review. No unexplained residual. |
| UNTR `c1b8d20` (31 files) | 21 byte-identical | 10 | `strategies.py`, `reward_dispatch.py`, `test_type_suppression_policy.py`, QA-002 inventory (planned B+R/B+A edits, diffs read in full); 6 `workflow/tasks/*/TASK.md` (Orchestrator annotations, DR-2/DR-4). |

`git diff --numstat 0f1b6f4 -- docs/DECISIONS.md` = `152 0` (main text untouched). Generated files
`docs/js/model/dyna_q_prior.json`, `docs/js/model/model_a.js`, `docs/tests/golden/model_a_golden.json`:
`git diff --quiet 0f1b6f4` exit 0 and `hash-object` = main blob for all three.

### R1.2 Default-path outputs (AC-6), independent baseline
I did not reuse the developer's `baseline_main`: I exported main with `git archive 0f1b6f4` into scratch
(import check: `backend.training.runner.__file__` resolves into the export) and ran the D0 commands
(`demo_simulation --seed 2026`, `reward_curves --seed 2026 --svg-dir`, `train_agent` q-learning and dyna-q
`--seed 2026 --episodes 300`, `run_experiments --quick --seed 2026`) on main and on the working tree.
`diff -r -x timing.csv out_main out_wt`: only the `wrote <path>` lines of `reward_curves.txt` and the
wall-clock/path lines of `run_experiments.txt` differ; every CSV, JSON, MD, SVG and the demo/train outputs
are identical. The developer's `baseline_main` also matches my main run (same differences only). **PASS.**

### R1.3 Fix verification (mutation check against the old code)
The developer's `tests/test_int001_fixes.py` was run unchanged against the main export (old code) in scratch:
`30 failed, 5 passed`. The failures are semantic, not import errors: `3.375 == -6.625` (change cost not
charged, B-01), guard violations `assert 1 <= 0` / StepRecords executing a harder action after a low set
(B-02), `OverflowError: int too large to convert to float` (B-04), `TypeError: main() takes 0 positional
arguments` / no `parse_args` (B-05), `UnicodeEncodeError '\u2192'` (B-06). The 5 that pass on main are the
intended controls (negative control without guard, cost 0 unchanged, ordinary values accepted). So the
tests detect a revert of each fix.

Root-cause reading: B-01 — the cost is now forwarded in the one place each loop builds the reward
(`step_reward(..., difficulty_changed=executed is not Action.KEEP)`, `runner.py:339-347`,
`evaluation.py:157-165`) and through the strategy path (`RewardContext.difficulty_changed`), with
`difficulty_changed` a required keyword so no caller can silently drop it. B-02 — accuracy reaches both the
decision context and the bootstrap context (`runner.py:314`, `:354`; `evaluation.py:136`), as in
`model_b_runner`. B-04 — `_is_finite` catches OverflowError at all four sites. B-05/B-06 — see R-4 below.

### R1.4 Deviations D-1..D-5 (judgement)
| Dev. | Judgement | Reason |
|------|-----------|--------|
| D-1 boundary exception in `tests/test_reward.py` | **Acceptable** | The package-level rule (nothing outside `backend.reward`) is unchanged; the exception allows exactly one sibling module for exactly one file, and DEV-009 PLAN §4 step 2 designs that import. `tests/test_package_boundaries.py` is unchanged. My test `test_strategies_module_imports_only_stdlib_and_set_reward` pins it. DEV-009 must still re-confirm its AC-11 ("boundary tests pass without weakening edits") in its own review. |
| D-2 `set_reward.py` B-04 | **Acceptable** | Approved fix; one line; valid inputs unchanged (default outputs identical, R1.2). DEV-009 AC-2's literal "set_reward unchanged" is superseded; record it when DEV-009 is reviewed. |
| D-3 change cost charged (DR-1 superseded) | **Acceptable** | Orchestrator approval in TASK.md; recorded Model A numbers annotated, not regenerated; generated files byte-unchanged. |
| D-4 `step_reward` requires `difficulty_changed` | **Acceptable (improvement)** | Only two call sites, both pass it; prevents the B-01 class of silent omission. |
| D-5 `experiments/train_agent.greedy_path`/`mask_table` without accuracy | **Acceptable** | `train_agent.build_gate` only ever builds level bounds or the level-range constraint (`train_agent.py:124-129`); no accuracy guard can reach these helpers today. Note: if a guard is ever added to these CLIs, the same inertness returns there. |

### R1.5 Safety and scope
- Guards never bypassed: independent Dyna-Q test (3 profiles × 12 seeds × PERMITTED/VALID, epsilon 1)
  shows no harder action after a set < 0.6 and no easier action at ≥ 0.9, and the PERMITTED bootstrap mask
  never contains a forbidden direction; a negative control without guards does violate (test is meaningful).
- Model B runner rejects `reward_strategy` with ValueError before `start_session` is called (independent test).
- Scripts: every `pretrain("A", ...)` call passes `guard=False` (AST test), so the recorded Model A
  behaviour is pinned as approved.
- No clinical value added: the values cited in the new MDP_DESIGN/DECISIONS text (0.6, 0.9, floor -1,
  ramp_high 0.1, change cost 0.25, accuracy weight 0) all exist on main (`pretrain_web_agent.py:119-125`,
  `performance.py:50-51`) and are marked [SIM]. No decision status changed (D-062 Preliminary, D-063/D-064
  Proposed; INT-001 notes say "statuses unchanged").
- `backend.rl` imports: unchanged rules, `tests/test_smoke.py` passes. No new dependency. 0 `type: ignore`
  in the tree; 0 pyright ignores in `backend/`, `experiments/`, `scripts/`.
- DEV-009 still IN PROGRESS (no DEV-009 IMPLEMENTATION.md).

### R1.6 Renumbering (AC-4)
`grep "D-04[678]"` over every changed/untracked non-workflow file: all hits in code, scripts, tests and
docs mean main's decisions (Model B D-047, guard D-048) or are explicit renumbering notes. **Two misses in
`learning/CURRENT_STATE.md`:** line 155 (QA-002 history: "… את D-046 ב-`docs/DECISIONS.md` …") and line 156
(RES-003 history: "ההחלטה D-047 נרשמה כ-**Proposed**"). Both mean the local decisions, and in
`docs/DECISIONS.md` D-046/D-047 are now main's web-app decisions, so these lines now point a reader to the
wrong decision — exactly the "silent ID miss" hazard of PLAN §5 (R-3). The journal's QA-002/RES-003 entries
were renumbered correctly; DECISIONS' only `D-047a` mention is the renumbering note (line 866).

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | R1.1 (LOCAL 167/180, residual all planned; UNTR 21/31 identical, 10 planned edits) |
| AC-2 | PASS | `git diff 0f1b6f4 -- backend/rl/q_learning.py` = exactly the TypeGuard import/annotation + 4 removed ignores; `load_q_table` present |
| AC-3 | PASS | numstat 152/0; rows D-062 Preliminary, D-063 Proposed, D-064 Proposed; D-063a..f; note at l.69; `test_decisions_log_has_renumbered_rows_...` |
| AC-4 | **FAIL** | R1.6: `learning/CURRENT_STATE.md:155-156` still cite D-046/D-047 for QA-002/RES-003 (R-3); `test_learning_current_state_names_local_decisions_by_their_new_ids` fails |
| AC-5 | PASS | `test_type_suppression_policy.py` passes; 0 `type: ignore`; inventory §7 addendum |
| AC-6 | PASS | R1.2 independent main baseline; generated files byte-unchanged; node 75/75 |
| AC-7 | PASS | C-1/C-3 (`test_strategy_total_is_exact_fsum_...` with cost 0.25 and floor -1), C-5, C-7 (`test_difficulty_index_reexport_...`, 60 states, direction derived from physical values), C-11 developer test passes |
| AC-8 | PASS (INT-001 subset) | kappa=0 full Dyna-Q runs (2 seeds × 20 episodes) give identical StepRecords; decomposition exact for 4 strategies × 2 bases × ~60 cases; CLI smoke in developer tests passes |
| AC-9 | **FAIL (at this time)** | Full suite: 4 failed (R1.7); two are real defects (R-3, R-4), one is porcelain (reviewer/Orchestrator files), one was my own suppression tag (fixed, rerun green). Pyright 10 errors (main 18), none in `backend/`/`tests/` |
| AC-10 | PASS except R-3 | journal INT-001 entry, `JOURNAL_ENTRY_ORDER`, CODE_MAP; porcelain passed in my first full run (2357 passed) |
| AC-11 | PASS | nothing staged; no edit of `docs/*.html`, `docs/css`, `firestore.rules`; no dependency; default outputs unchanged |
| AC-12 | PASS | IMPLEMENTATION.md Cycle 1 has all required parts |
| AUD-002 B-01, B-02, B-03, B-04, B-06 | PASS | R1.3, R1.5; docs read (MDP_DESIGN §4/§8/§10/§12, WEB_AGENT_EVALUATION, model_b_runner docstring) |
| AUD-002 B-05 | **FAIL (partial)** | R-4: `evaluate_web_agent.py --help` exits 1 with `UnicodeEncodeError` when stdout is a pipe with a legacy code page (this machine's default, cp1255) |

### Independent tests
New file `tests/review/test_int001_independent.py` (36 tests; pyright 0 errors; no suppressions).
| Test | Purpose | Result |
|------|---------|--------|
| `test_dyna_q_model_a_with_guarded_gate_never_executes_or_bootstraps_a_forbidden_direction[PERMITTED/VALID]` | B-02 with Dyna-Q incl. bootstrap masks | pass |
| `test_unguarded_gate_does_violate_...` | negative control | pass |
| `test_pretrain_model_a_calls_pin_guard_false` | B-02 approval (recorded behaviour pinned) | pass |
| `test_frozen_evaluation_charges_the_change_cost_only_on_executed_changes`, `test_learning_runner_feeds_the_agent_the_charged_reward` | B-01, expected value derived from EQ9 − cost | pass |
| `test_default_dispatch_is_bitwise_the_default_reward_when_no_cost_is_configured` | AC-6 / DEV-009 AC-2 bit identity | pass |
| `test_strategy_total_is_exact_fsum_and_carries_the_change_cost_component[4]` | C-1, C-3 decomposition with cost and floor -1 | pass |
| `test_kappa_zero_full_dyna_q_run_equals_the_default_run` | DEV-009 AC-14 first bullet | pass |
| `test_model_b_runner_rejects_a_strategy_before_the_session_starts` | C-5 | pass |
| `test_huge_ints_raise_value_error_everywhere[±10**400]`, `test_ordinary_and_nan_values_keep_their_behaviour` | B-04 | pass |
| `test_help_and_unknown_flags_exit_quickly_without_touching_generated_files[5 scripts]` | B-05 in a real subprocess, cp1252 pipe, SHA-256 of generated files | **4 pass, `evaluate_web_agent.py` FAILS (R-4)** |
| `test_export_check_is_a_dry_run_that_reports_up_to_date` | B-05 `--check` | pass |
| `test_analyze_trial_help_through_a_legacy_code_page_pipe_is_utf8` | B-06 subprocess | pass |
| `test_difficulty_index_reexport_and_independent_formula_on_every_state` | C-7 | pass |
| `test_strategies_module_imports_only_stdlib_and_set_reward` | D-1 pinned narrowly | pass |
| `test_decisions_log_has_renumbered_rows_with_unchanged_statuses_and_unique_headings` | AC-3/AC-4 | pass |
| `test_recovered_files_do_not_use_the_old_local_ids[9 files]` | AC-4 | pass |
| `test_learning_current_state_names_local_decisions_by_their_new_ids` | AC-4 in learning/ | **FAILS (R-3)** |

### R1.7 Test runs (actual output)
- Before adding my file: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` → `2357 passed in 69.05s`.
- With my file (first version): `4 failed, 2390 passed in 9077.35s (2:31:17)` (machine was also running other
  work). Failures: porcelain test (missing `tests/review/int001w_web.test.mjs`,
  `tests/review/test_int001_independent.py`, `tests/review/test_int001w_independent.py`: reviewer files,
  Orchestrator re-sync, not a developer defect); `test_help_..._[evaluate_web_agent.py]` (R-4);
  `test_learning_current_state_...` (R-3); `test_type_suppression_policy.py::test_whole_tree_follows_suppression_policy`
  (my own untagged ignore — fixed by typing the doubles, no suppression left).
- After that fix: `tests/review tests/test_type_suppression_policy.py tests/test_learning_docs.py` →
  `3 failed, 643 passed in 44.34s` (porcelain, R-4, R-3 only).
- `node docs/tests/logic.test.mjs` → `All 75 tests passed`.
- `.venv/Scripts/python.exe -m pyright` → `10 errors, 0 warnings, 0 informations` (main: 18; all 10 in
  `scripts/`, pre-existing AUD-002 S-4 class).

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | privacy test | (R0) | resolved (R0) |
| R-2 | minor | `learning/CURRENT_STATE.md` vs porcelain test | Developer's paths: resolved (porcelain passed at 2357). Now failing only for reviewer files created afterwards (`test_int001_independent.py`, `test_int001w_independent.py`, `int001w_web.test.mjs`) | resolved for the developer; Orchestrator re-sync at close-out |
| R-3 | minor (AC-4) | `learning/CURRENT_STATE.md:155`, `:156` | Missed renumbering: the QA-002 and RES-003 history lines still cite D-046 / D-047, which in `docs/DECISIONS.md` are now main's web-app decisions | open |
| R-4 | minor (B-05/B-06 class) | `scripts/evaluate_web_agent.py` (docstring l.20-21 `→`, used as argparse description) | `python scripts/evaluate_web_agent.py --help` with stdout piped on Windows (cp1255/cp1252) exits 1 with `UnicodeEncodeError: '\u2192'`, so B-05's "`--help` exits 0" is not met in the real environment. No side effect (fails before any work). The developer's B-05 test runs in-process with a UTF-8 capture, so it cannot see this | open |
| R-5 | minor, non-blocking | `experiments/analysis.py:136` | Rescoring `reward_for_step(s.observation, s.reward_outcome, reward_config)` omits `difficulty_changed`, the same omission class as B-01. Latent: no experiment reward config sets `change_cost` (default outputs unaffected) | open (recommendation) |
| R-6 | info | `tests/test_reward.py` (D-1), `set_reward.py` (D-2) | Acceptable; DEV-009's own review must re-confirm its AC-2/AC-11 wording | noted |

### Verdict
`CHANGES_REQUIRED`

### Correction instructions for the Developer
1. **R-3** `learning/CURRENT_STATE.md` lines 155 and 156: give the new IDs, e.g. "D-062 (then D-046)" in the
   QA-002 line and "D-063 (then D-047)" in the RES-003 line (or the "נקראה D-046 לפני INT-001" form used on
   line 47). Expected: `tests/review/test_int001_independent.py::test_learning_current_state_names_local_decisions_by_their_new_ids`
   passes; no other text changed.
2. **R-4** `scripts/evaluate_web_agent.py`: make `--help` (and the report output) safe on a legacy code page,
   at the root: either reconfigure stdout to UTF-8 before parsing (as `analyze_trial._utf8_stdout`) or keep
   the help text ASCII. Apply the same rule to the other four B-05 scripts if their help/output can contain
   non-ASCII (they pass today). Add a developer regression test that runs the script in a **subprocess**
   with `PYTHONIOENCODING=cp1252`. Expected: `test_help_and_unknown_flags_exit_quickly_without_touching_generated_files[evaluate_web_agent.py]`
   passes; generated files unchanged.
3. **R-5 (recommended; Orchestrator may defer):** in `experiments/analysis.py:136` pass
   `difficulty_changed=s.executed_action is not Action.KEEP`, or document there that rescoring ignores the
   change cost. Expected: default outputs byte-identical (no experiment config has a change cost).
4. Then rerun the full suite, node and pyright, and update CURRENT_STATE (last edit). The porcelain test will
   still need the Orchestrator's re-sync for reviewer-created files.

## Cycle 2: 2026-12-20

### Scope reviewed
Developer Cycle 2 (`IMPLEMENTATION.md` "Cycle 2"): `experiments/console.py` (new) and its calls in the
5 experiment CLIs and 5 scripts; inline copies in `scripts/analyze_trial.py` and `scripts/extract_docx_text.py`;
`experiments/analysis.py` (R-5); `learning/CURRENT_STATE.md` (R-3, porcelain); `docs/js/export.js` and
`docs/tests/logic.test.mjs` (INT-001W R-2); the new last section of `docs/DECISIONS.md` (INT-001W R-3);
`tests/test_cli_console_encoding.py`; the new test in `tests/test_experiment_analysis.py`. Git read-only;
HEAD still `0f1b6f4`, nothing staged, `stash@{0}` intact.

### Earlier findings
| ID | Status now | Evidence |
|----|-----------|----------|
| R-2 | resolved | Full suite passes, including the porcelain test. CURRENT_STATE names my reviewer files and AMIT.md |
| R-3 | resolved | `learning/CURRENT_STATE.md:164-165` now read "D-062 (נקראה D-046 לפני INT-001)" and "D-063 (נקראה D-047 לפני INT-001)". Every remaining D-046/D-047 hit is main's decision or carries the new ID (l.14, 47, 48, 158). `test_learning_current_state_names_local_decisions_by_their_new_ids` passes |
| R-4 | resolved | `use_utf8_output()` is the first statement of `main` in all 10 CLIs (read at each call site); `analyze_trial`/`extract_docx_text` use the inline copy first. My subprocess test `test_help_and_unknown_flags_..._[evaluate_web_agent.py]` (cp1252 pipe) now passes; the developer's subprocess test covers all 7 scripts and 5 experiment modules. The helper skips UTF-8 streams and non-`TextIOWrapper` streams (pytest capture), so in-process tests are unaffected |
| R-5 | resolved | `analysis.py:136-142` passes `difficulty_changed=s.executed_action is not Action.KEEP` (same expression as the runners); developer regression test added |
| R-6 | noted (unchanged) | DEV-009 must re-confirm its AC-2/AC-11 |

### Independent verification (actual output)
- **extract_docx_text output unchanged:** main's version (`git show 0f1b6f4:scripts/extract_docx_text.py | python -I - …`)
  and the new version on `references/project_specification.docx`: `cmp` IDENTICAL, both "Wrote 46450 characters";
  also identical to `references/extracted/project_specification.txt`, and identical when run with stdout piped
  under `PYTHONIOENCODING=cp1252` (exit 0).
- **Default outputs (AC-6):** reran the five D0 commands on the working tree into `scratchpad\int001r\out_wt_c2\`
  and compared with my R1 main export run (`out_main`): `diff -rq -x timing.csv` over all files except the two
  log files → no difference (exit 0); in the logs only `wrote <path>` and timing lines differ. The UTF-8 switch did not
  change any output byte.
- **DECISIONS:** `git diff --numstat 0f1b6f4 -- docs/DECISIONS.md` = `163 0` (additions only). The new note is
  **Proposed**, describes the existing `endSessionEarly` order, and adds no value or status change.
- **Generated files:** `git diff --quiet 0f1b6f4 -- docs/js/model docs/tests/golden` exit 0; porcelain empty for both.
- **INT-001W R-2:** `sessionsCsv` now guards `setResults`/`decisions` with `Array.isArray`. I checked this by reading
  the code and running the node tests below; the INT-001W reviewer owns that finding.

### Test run
- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider` → `2412 passed in 98.14s (0:01:38)`.
- `node docs/tests/logic.test.mjs` → `All 76 tests passed`.
- `node tests/review/int001w_web.test.mjs` → `16 passed, 1 skipped, 0 failed`. The skip is the main-baseline comparison,
  which runs only when `INT001W_MAIN_DIR` is set.
- `.venv/Scripts/python.exe -m pyright` → `10 errors, 0 warnings, 0 informations` (unchanged; all in `scripts/`,
  pre-existing AUD-002 S-4 class; main had 18).

### Independent tests
No new reviewer test file in Cycle 2. My R1 tests in `tests/review/test_int001_independent.py` already
cover R-3 and R-4 (both now pass), and the developer added the R-5 regression test. So the porcelain list needs no
new sync for this cycle.

### Acceptance criteria (changes since R1)
| AC | Result | Evidence |
|----|--------|----------|
| AC-4 | PASS | R-3 resolved |
| AC-6 | PASS | re-verified after Cycle 2 (above) |
| AC-9 | PASS | 2412 passed; pyright 10 (≤ 18, none in backend/tests); node 76/76 |
| AC-10 | PASS | CURRENT_STATE names every porcelain basename (porcelain test green), counts match |
| AUD-002 B-05/B-06 | PASS | R-4 resolved; `--help` exits 0 on a legacy-code-page pipe for every CLI |
| All other ACs | PASS (unchanged from R1) | — |

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1..R-5 | — | — | see the table above | resolved |
| R-6 | info | DEV-009 | re-confirm DEV-009 AC-2/AC-11 in DEV-009's own review | noted |

No new findings.

### Verdict
`APPROVED`

