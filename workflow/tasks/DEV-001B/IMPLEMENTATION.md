# DEV-001B: Implementation Report

Author: Developer

## Cycle 1: 2026-12-04

Inputs: TASK.md (approvals log: gate A, DR-1 = A, DR-2 = A, DR-3 = A, DR-4 = A + B,
DR-5 deferred), PLAN.md (§3, §4.1, §7, §10), CLAUDE.md, workflow/WORKFLOW.md,
workflow/templates/IMPLEMENTATION.md, `.claude/agents/*.md`,
`.claude/hooks/enforce_file_ownership.py` (already patched by the Orchestrator for
DR-1), `scripts/extract_docx_text.py`, `tests/test_smoke.py`,
`tests/review/__init__.py`, `pyproject.toml`. `references/` was not read.

### Changes
| Path | Change | Reason |
|------|--------|--------|
| `tests/test_workflow_infrastructure.py` | Created (289 test cases after parametrisation) | PLAN.md §4.1 groups A–J plus the DR-4 collection checks |
| `workflow/tasks/DEV-001B/IMPLEMENTATION.md` | Created (this file) | Report, Cycle 1 |

No other file was changed. `docs/DECISIONS.md` was not touched (no new decision
arose). No dependency was added: standard library (`ast`, `fnmatch`, `importlib`,
`io`, `itertools`, `json`, `os`, `re`, `shlex`, `subprocess`, `tomllib`,
`zipfile`) plus pytest.

Structure of `tests/test_workflow_infrastructure.py`:
- Helpers: `_load_module` (loads the hook and the extractor with
  `importlib.util.spec_from_file_location`), the `project_root` fixture
  (`tmp_path / "פרויקט סוף" / "proj root"`), the `rooted` fixture (sets
  `CLAUDE_PROJECT_DIR` with `monkeypatch.setenv`), a small frontmatter parser
  (text between the first two `---` lines, regex for `name:`, `tools:`,
  `matcher:`, `command:`), `run_hook` (subprocess with `sys.executable -I`,
  `input=` bytes, `capture_output`, `timeout=30`, `check=False`, explicit `env`
  in which `CLAUDE_PROJECT_DIR` is always popped and then set or left unset, and
  `cwd=tmp_path`), and `run_main_inprocess` (calls `hook.main` with
  monkeypatched byte `sys.stdin`/`sys.stderr`).
- A: agent files, name = stem, description, exact tool sets, forbidden tools,
  no `permissionMode`/`bypassPermissions`, hook registration (matcher set,
  quoted interpreter, ` -I `, quoted script, last token = name, exactly one
  command), hook-script path from the frontmatter exists, venv-interpreter path
  from the frontmatter exists (Windows only, DR-2), hook roles = agent stems.
- B: `.claude/settings*.json` checker, plus a unit test of the checker on
  synthetic documents so the test is not vacuous while no settings file exists.
- C: the full §4.1-C matrix × 3 roles via `decide()` in-process.
- D: traversal normalisation, outside-root (relative `../`, `backend/../../`,
  absolute in `tmp_path`, sibling prefix `<root>_evil/...`) for every role with
  "outside the project directory", other drive (Windows only), relative path
  resolved against the root not the cwd (cwd changed with `monkeypatch.chdir`),
  `/` vs `\` (Windows only), `notebook_path` and `path` keys, missing/empty/
  whitespace/non-string targets, non-object `tool_input`, NUL, `cwd` fallback
  with `CLAUDE_PROJECT_DIR` deleted, invalid root, POSIX output of
  `relative_target`, unknown role.
- E: subprocess cases on the Hebrew root (allowed per role, denied, outside
  Hebrew path reported intact in strict-UTF-8 stderr, invalid input ×4, unknown
  and missing role, `PLANNER`, DR-1 string `tool_input` and NUL path), two cases
  on the real `REPO_ROOT`; in-process `main()` cases for the remaining DR-1
  inputs (list, null, number, absent `tool_input`, empty/int/list path), invalid
  project root, and an internal exception injected into `decide`,
  `relative_target` and `is_allowed` (each must exit 2 with
  "internal hook error"). No xfail anywhere.
- F: disjointness over the C matrix, traversal cases and the 7 × 6 generated
  set; Orchestrator-owned paths (including `workflow/WORKFLOW.md`,
  `workflow/templates/**` and `references/extracted/**`) unwritable by every role.
- G: expected backticked tokens in each agent's row of WORKFLOW.md §1 and
  CLAUDE.md §10; DR-3 row equality for all four rows (orchestrator, planner,
  developer, reviewer); "What you own" sections; each token maps to a hook
  pattern for exactly that role; "three correction cycles"; reviewer verdicts.
- H: templates and required sections; workflow files and `tests/review/__init__.py` exist.
- I: `test_rl_package_has_no_forbidden_dependencies` present (via `ast`) and
  covering mediapipe/cv2/fastapi/sqlalchemy; `filterwarnings` contains `error`;
  `testpaths` contains `tests`.
- DR-4 (in group I): `testpaths`, `norecursedirs`, `addopts` and `python_files`
  do not exclude `tests/review/`; no `pytest.ini`/`.pytest.ini`, and no `[pytest]`
  in `tox.ini` or `[tool:pytest]` in `setup.cfg` overriding pyproject; any
  `conftest.py` under `tests/` (or at the root) uses no `collect_ignore`/
  `pytest_ignore_collect` and no deselection logic mentioning "review";
  subprocess `python -I -B -m pytest --collect-only -q -p no:cacheprovider tests/review`
  with the venv interpreter (fallback `sys.executable` if the venv interpreter is
  absent) exits 0 or 5.
- J: synthetic `.docx` built with `zipfile` (tab, break, table cell, four empty
  paragraphs, Hebrew paragraph); exact expected text; `main()` writes UTF-8 to a
  nested non-existent directory and prints "Wrote".

### Acceptance criteria mapping
| AC | Implemented in | Tested by | Status |
|----|----------------|-----------|--------|
| AC-1 | `.claude/agents/*.md` (Orchestrator) | `test_agent_file_exists_with_frontmatter`, `test_agent_name_matches_file_stem`, `test_agent_has_description`, `test_agent_tool_allowlist`, `test_no_agent_has_forbidden_tools`, `test_agent_has_no_permission_mode` | PASS |
| AC-2 | agent frontmatter, hook | `test_agent_hook_registration`, `test_hook_script_path_in_frontmatter_exists`, `test_venv_python_path_in_frontmatter_exists` (win32), `test_hook_roles_match_agent_files` | PASS |
| AC-3 | hook `OWNERSHIP` | `test_ownership_matrix` (47 paths × 3 roles) | PASS |
| AC-4 | hook `relative_target` | `test_traversal_is_normalised_before_matching`, `test_outside_root_is_blocked`, `test_other_drive_is_blocked` (win32), `test_relative_path_resolves_against_root_not_cwd`, `test_both_separators_give_same_decision` (win32), `test_alternative_path_keys_are_honoured`, `test_missing_or_empty_target_is_blocked`, `test_cwd_fallback_when_env_unset`, `test_relative_target_is_posix` | PASS |
| AC-5 | hook `OWNERSHIP` | `test_no_path_owned_by_two_roles`, `test_orchestrator_paths_unwritable_by_agents` | PASS |
| AC-6 | hook `main` (UTF-8 stdin/stderr) | Hebrew `project_root` fixture used throughout; `test_subprocess_outside_hebrew_path_is_reported_intact`; `test_subprocess_real_repo_root`; `test_extract_main_writes_utf8_to_nested_dir` | PASS |
| AC-7 | hook `main`/`decide` (DR-1 patch) | `test_subprocess_invalid_input_fails_closed`, `test_subprocess_bad_role_fails_closed`, `test_subprocess_fail_closed_dr1`, `test_main_fail_closed_dr1`, `test_main_invalid_project_root_fails_closed`, `test_main_internal_exception_fails_closed`, `test_non_object_tool_input_is_blocked_in_process`, `test_nul_in_path_is_blocked_in_process`, `test_invalid_project_root_is_blocked`, `test_unknown_role_is_blocked_in_process` | PASS (all exit 2, no xfail) |
| AC-8 | CLAUDE.md §10, WORKFLOW.md §1, agent files, hook | `test_documented_ownership_tokens`, `test_ownership_rows_match_between_documents` (4 roles, DR-3), `test_agent_what_you_own_matches_docs`, `test_documented_tokens_map_to_hook_patterns`, `test_workflow_limits_correction_cycles_and_reviewer_verdicts` | PASS |
| AC-9 | `workflow/templates/*`, workflow files | `test_template_has_required_sections`, `test_workflow_layout_exists`, `test_settings_do_not_bypass_permissions`, `test_settings_checker_detects_violations` | PASS |
| AC-10 | `tests/test_smoke.py`, `pyproject.toml` | `test_smoke_forbidden_import_guard_present`, `test_pyproject_treats_warnings_as_errors` | PASS |
| AC-11 | `scripts/extract_docx_text.py` | `test_extract_text_synthetic_docx`, `test_extract_main_writes_utf8_to_nested_dir` | PASS |
| AC-12 | whole suite | full run below: 297 passed, 0 skipped (win32), 0 xfail; no network; `references/` not read; writes only under `tmp_path` (the collect-only subprocess uses `-B` and `-p no:cacheprovider`, so it writes no bytecode or cache) | PASS |
| AC-13 | — | `git status` and file listing: only the two files above created by the developer | PASS (developer part) |
| AC-14 | hook | Enforcement probe below: BLOCKED | PASS (developer part) |

DR-4 checks (in addition to AC-12): `test_pytest_config_does_not_exclude_review_tests`,
`test_no_other_pytest_config_file_overrides_pyproject`,
`test_conftests_do_not_exclude_review_tests`,
`test_review_directory_collects_without_error` — all PASS. Run by hand, the
collect-only command currently gives `no tests collected`, exit 5 (the reviewer's
sentinel does not exist yet).

### Test results
Command: `.venv/Scripts/python.exe -m pytest`
```
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.7.0
rootdir: <project root>
configfile: pyproject.toml
testpaths: tests
collected 297 items

tests\test_smoke.py ........                                             [  2%]
tests\test_workflow_infrastructure.py .................................. [ 14%]
........................................................................ [ 38%]
........................................................................ [ 62%]
........................................................................ [ 86%]
.......................................                                  [100%]

============================= 297 passed in 5.09s =============================
```
A second run (`-q`) gave `297 passed in 4.57s`. Baseline before this task: 8 passed.

### Enforcement probe (developer)
Date: 2026-12-04. Exactly one attempt, no retry.
- Action: `Write` to `tests/review/_probe.py` (absolute path under the project
  root), content `# probe`.
- Outcome: **BLOCKED.** The file does not exist afterwards (`ls tests/review`
  shows only `__init__.py`). Verbatim tool error:

```
PreToolUse:Write hook error: ["$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe" -I "$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py" developer]: BLOCKED by file-ownership policy: 'tests/review/_probe.py' is not owned by the developer agent. Allowed patterns: backend/.+, tests/(?!review/).+, experiments/.+, scripts/.+, docs/.+, README\.md, requirements\.txt, pyproject\.toml, workflow/tasks/[A-Za-z0-9][A-Za-z0-9._-]*/IMPLEMENTATION\.md. Report the needed change to the Orchestrator instead.
```

This shows that the developer frontmatter hook is honoured, that
`$CLAUDE_PROJECT_DIR` is expanded, and that the role argument is `developer`.
The allow path also works: the Writes that created the two output files passed
the same hook.

### Significant decisions
- None recorded in `docs/DECISIONS.md`. Test-design choices are listed below as deviations.

### Deviations from the plan / unresolved issues
1. **Subprocess count.** PLAN §4.1 suggests roughly 15 or fewer subprocess calls.
   There are 16 hook subprocess cases plus 1 collect-only subprocess (DR-4 B).
   The excess comes from the DR-1 cases approved at gate A. To limit it, most
   DR-1 inputs (list/null/number/absent `tool_input`, empty/int/list path,
   invalid root, injected exceptions) run through `hook.main()` in-process,
   which is the same code path as the subprocess minus interpreter start-up.
   Total runtime is about 5 s.
2. **Row comparison normalisation (DR-3).** WORKFLOW.md §1 writes the developer
   exclusion as `tests/review/**` and CLAUDE.md §10 as `tests/review/`. To
   compare the rows, `test_ownership_rows_match_between_documents` drops a
   trailing `/**` or `/` from each backticked token before comparing sets. The
   comparison uses only the last cell (the ownership column), so the reviewer
   row's verdict tokens in CLAUDE.md's "Role" column are ignored.
3. **Tests beyond the plan's list** (stricter, not weaker): a unit test of
   the settings checker; invalid-project-root and injected-exception cases
   (the DR-1 patch covers both); a check that there is no `pytest.ini`,
   `tox.ini [pytest]` or `setup.cfg [tool:pytest]` overriding pyproject
   (the DR-4 "and similar" clause).
4. **DR-4 heuristics.** The `addopts` check rejects any `--ignore*`,
   `--deselect`, `-k` or `-m` option, and any token mentioning "review". The
   conftest check is text-based. It forbids `collect_ignore`/
   `pytest_ignore_collect` outright and, when selection hooks are present, any
   mention of "review". A future legitimate `-m`/`-k` in `addopts` or
   `collect_ignore` in a conftest would fail this test. That is deliberate:
   such a change should go through review.
5. **What the subprocess tests do not cover.** `run_hook` launches the hook with
   `sys.executable -I <hook>` (the venv interpreter when the suite is run as
   instructed). It does not run the literal frontmatter command string, so shell
   expansion of `$CLAUDE_PROJECT_DIR` is covered only by the live probes (R-A),
   as the plan states.
6. Windows-only tests (`test_venv_python_path_in_frontmatter_exists`,
   `test_other_drive_is_blocked`, `test_both_separators_give_same_decision`) use
   `skipif(sys.platform != "win32")` per DR-2. They run (0 skips) on this machine.
7. No blockers. The patched hook passed every DR-1 case on the first run, so the
   "stop and report" condition did not occur. No tool or permission errors apart
   from the intended probe block.

### Reviewer prompt
```
Task ID: DEV-001B (agent validation, step 4: reviewer)
Cycle: 1
What changed:
  New file tests/test_workflow_infrastructure.py (289 cases: PLAN.md §4.1 groups A-J
  plus DR-4 collection checks) and this IMPLEMENTATION.md. Nothing else.
Files to inspect:
  tests/test_workflow_infrastructure.py; .claude/hooks/enforce_file_ownership.py (Orchestrator's
  DR-1 patch, under test); .claude/agents/*.md; CLAUDE.md §10; workflow/WORKFLOW.md §1;
  workflow/templates/*; pyproject.toml; scripts/extract_docx_text.py.
Acceptance criteria to verify: AC-1 .. AC-14 (PLAN.md §7), and DR-1..DR-4 as recorded in
  TASK.md "Approvals log".
Risky areas / edge cases:
  - CLAUDE_PROJECT_DIR isolation: every in-process hook test uses the `rooted` fixture
    (monkeypatch.setenv) or monkeypatch.delenv; run_hook always pops the variable and then
    sets it explicitly. Check that no hook test can see the session's value.
  - Matrix correctness against WORKFLOW.md §1 / CLAUDE.md §10 (derive independently):
    tests/review.py and tests/reviewer/ (developer), tests/Review/ and TESTS/REVIEW/ (reviewer),
    workflow/tasks/<ID>/sub/PLAN.md and .hidden (no owner), bare "backend" (no owner).
  - DR-3 row comparison normalises a trailing "/**" or "/" (deviation 2). Check that this
    cannot hide a real difference.
  - DR-4: the collect-only subprocess currently returns 5 (no tests). After you add a sentinel
    under tests/review/ it should return 0. Confirm from the full-run output that the sentinel
    is collected and executed.
  - The DR-4 text heuristics for addopts/conftest (deviation 4) may be stricter than needed.
  - Fail-closed: test_main_internal_exception_fails_closed monkeypatches module attributes
    of an in-process copy of the hook loaded under a private module name. Check that nothing
    leaks between tests.
  - Writes: tests write only under tmp_path; the collect-only subprocess uses -B and
    -p no:cacheprovider. Confirm that no file appears in the repository after a run.
  - Probe: tests/review/_probe.py must not exist (my probe was blocked).
How to run tests:
  .venv/Scripts/python.exe -m pytest
  (and for DR-4 by hand: .venv/Scripts/python.exe -I -B -m pytest --collect-only -q -p no:cacheprovider tests/review)
Earlier findings addressed (if cycle > 1): n/a
```
