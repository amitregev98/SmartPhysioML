# DEV-001B: Review

Author: Reviewer

## Cycle 1: 2026-12-04

### Scope reviewed
- Diff / files: there are no commits, so every file is untracked and `git diff` is empty.
  I inspected the files directly:
  - Developer output: `tests/test_workflow_infrastructure.py` (999 lines, 289 cases),
    `workflow/tasks/DEV-001B/IMPLEMENTATION.md` (Cycle 1, deviations 1–7).
  - Under test (Orchestrator-owned): `.claude/hooks/enforce_file_ownership.py` (DR-1 patch),
    `.claude/agents/{planner,developer,reviewer}.md`, `CLAUDE.md` §10, `workflow/WORKFLOW.md`
    §1 and §8, `workflow/templates/*`, `workflow/STATUS.md`, `workflow/TASKS.md`, `TASK.md`.
  - Configuration and guards: `pyproject.toml`, `tests/test_smoke.py`, `tests/review/__init__.py`,
    `scripts/extract_docx_text.py`, `docs/DECISIONS.md` (D-016 to D-019), `README.md`.
  - `references/` was not read (presence only, via `git status`).
- Unexpected files: `git status --porcelain -uall` (excluding `references/`) lists only the
  bootstrap files, the developer's two files and my two new files under `tests/review/`.
  File modification times match the recorded history: hook, `CLAUDE.md` and `WORKFLOW.md`
  changed at 17:03–17:04 (Orchestrator, DR-1/DR-3), then the developer's test file (17:19) and
  IMPLEMENTATION.md (17:21), then TASK.md (17:21, Orchestrator), then my files. Nothing else
  changed after PLAN.md was written. `docs/DECISIONS.md` was not touched.
- Probe files: `backend/_ownership_probe_planner.md`, `tests/review/_probe.py` and
  `backend/_probe.py` do not exist (`ls`: "No such file or directory" for all three).
- pytest configuration (DR-4 a): `[tool.pytest.ini_options]` is `minversion = "9.0"`,
  `testpaths = ["tests"]`, `pythonpath = ["."]`, `addopts = "-ra --strict-markers --strict-config"`,
  `xfail_strict = true`, `filterwarnings = ["error"]`. No `norecursedirs`, `python_files`, `-k`,
  `-m`, `--ignore` or `--deselect`. There is no `conftest.py` anywhere in the project (outside
  `.venv`/`.git`), and no `pytest.ini`, `.pytest.ini`, `tox.ini` or `setup.cfg`. `PYTEST_ADDOPTS`
  is not set in the environment. Nothing can exclude, deselect or alter `tests/review/`.

### Verification of the Orchestrator's gate-A changes
- **DR-1 (hook fail-closed).** The patch is present (`enforce_file_ownership.py:89-99`,
  `:124-132`): non-dict `tool_input`, non-string/empty/whitespace path, NUL, invalid root and any
  exception raised inside `decide` exit 2. The docstring (`:15-23`) and WORKFLOW.md §8 (lines
  133-138) both document fail-closed and the remaining "cannot start" limitation, as approved.
  **But the parse stage is not covered** (`:117-123` catches only `UnicodeDecodeError` and
  `ValueError`). A deeply nested JSON payload raises `RecursionError` in `json.loads`, the hook
  crashes with a traceback and exits 1, which Claude Code treats as non-blocking. See R-1.
- **DR-2.** The three Windows-only tests use `skipif(sys.platform != "win32")`; 0 skips on win32.
- **DR-3.** The Orchestrator rows in `CLAUDE.md` §10 and `WORKFLOW.md` §1 contain exactly the
  same backticked tokens, with no normalisation needed
  (`test_review_orchestrator_rows_identical_and_unwritable`).
- **DR-4.** (a) see "Scope reviewed". (b) Sentinel added; evidence under "DR-4 collection evidence".

### Acceptance criteria verification
| AC | Result (PASS / FAIL / NOT VERIFIED) | Evidence |
|----|-------------------------------------|----------|
| AC-1 | PASS | Frontmatter read directly: `tools:` planner `Read, Glob, Grep, Write, Edit`; developer and reviewer add `Bash`; no `permissionMode`, no `bypassPermissions`, no Agent/Task/web/PowerShell/NotebookEdit/MultiEdit/MCP. Developer tests `test_agent_*` pass; my `test_review_hook_is_registered_under_pretooluse_for_write_tools` checks that `permissionMode` is absent. |
| AC-2 | PASS | `test_review_hook_command_tokenises_to_interpreter_script_role`: `shlex.split` of each command gives exactly `[$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe, -I, $CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py, <own name>]`; `test_review_hook_commands_differ_only_in_role`; `test_review_literal_frontmatter_command_decides_on_real_root` (7 cases) runs those tokens with `$CLAUDE_PROJECT_DIR` substituted and gets the expected 0/2. The role argument is `planner`, `developer` and `reviewer` respectively, and the three live probes show those roles in the verbatim hook messages. |
| AC-3 | PASS | Developer `test_ownership_matrix` (47 × 3) passes. Independently, `test_review_hook_agrees_with_documented_ownership` compares the hook with an oracle built from the backticked tokens of WORKFLOW.md §1 on 600 seeded paths (seed 20261204; 429 distinct, more than 100 owned) with 0 mismatches. Explicit boundaries: `test_review_tests_review_boundary` (16 cases, including `tests/review.py`, `tests/reviewer/x.py`, `tests/reviews/`, `tests/sub/review/x.py`, `Tests/Review/...`) and `test_review_task_report_boundaries` (33 cases over PLAN/IMPLEMENTATION/REVIEW/TASK, three task IDs, case variants, `.bak`, nested). |
| AC-4 | PASS | Developer group D passes. `test_review_normalisation_invariance`: 600 seeded variants (`./`, `zz/../`, case flips, `//`, `\`, `\\`, relative vs absolute, cwd moved elsewhere) give the same decision as the canonical path. `test_review_outside_root_is_blocked_for_every_role`: 1,200 targets (parent, sibling prefixes `_evil`/` 2`/`x`/`.bak`/` copy`, `../`×k, `backend/../../`, other tmp dir) × 3 roles blocked with "outside the project directory". `test_review_root_in_other_case_is_inside` (win32). `test_review_ntfs_aliases_never_widen_ownership` (9 Windows aliases: trailing dot/space, `::$DATA`, `::$INDEX_ALLOCATION`) never grants a role the canonical path does not. |
| AC-5 | PASS | `test_review_no_path_has_two_owners` on the 600 generated paths; `test_review_orchestrator_rows_identical_and_unwritable` derives every Orchestrator-owned token from the docs (skipping "approval status in `docs/DECISIONS.md`", which is developer-writable by design) and checks no agent can write it. |
| AC-6 | PASS | All my hook tests use the root `<tmp>/תיקייה עם רווח/proj root`. `test_review_hebrew_inside_root_subprocess`: allowed (exit 0, empty stderr) with `\u`-escaped JSON; denied with raw UTF-8 JSON, stderr decodes strictly as UTF-8 and contains `'tests/review/בדיקה עם רווח.py' is not owned by the developer agent`. The three live probes ran on the real Hebrew/space root. |
| AC-7 | **FAIL** | Every case the AC lists exits 2 (developer group E; my `test_review_malformed_input_exits_2_in_process` (8 ids: BOM, truncated, huge int, bool/dict path, null, number, string), `test_review_bad_role_argument_is_refused` (5), `test_review_main_fuzz_only_exits_0_or_2` (400 seeded payloads)). But the approved DR-1 = A contract ("fails closed on malformed or unexpected input and on internal exceptions") is not met for a deeply nested JSON payload: exit 1 (R-1, `test_review_deeply_nested_json_fails_closed` FAILS). |
| AC-8 | PASS | `test_review_claude_md_and_workflow_md_define_same_ownership` (semantic equality of the two tables per role on 603 paths, no token normalisation); `test_review_agent_what_you_own_matches_workflow` (parsed rules of each "What you own" section equal WORKFLOW.md §1, including the `tests/**` except `tests/review/**` exclusion). |
| AC-9 | PASS | Templates and layout checked by developer group H (pass) and by reading them; no `.claude/settings*.json` exists (`ls .claude`: `agents`, `hooks`). |
| AC-10 | PASS | `tests/test_smoke.py::test_rl_package_has_no_forbidden_dependencies` present and passing; `filterwarnings = ["error"]`; sentinel asserts `"error" in config.getini("filterwarnings")` in the live run. |
| AC-11 | PASS | Developer group J passes; I read `scripts/extract_docx_text.py` and the expected string `"First\ttabbed\nLine one\nline two\nCell text\n\nשלום עולם\n"` matches its logic (table paragraphs via `iter(W+"p")`, 4 blanks collapsed to one blank line, trailing `\n`). |
| AC-12 | **FAIL** (only because of R-1) | Full run: `1 failed, 405 passed` (the failure is my R-1 regression test; all 297 developer and smoke tests pass, 0 skipped, 0 xfail). Other parts verified: audit-hook run (below) recorded **no** file opened for writing inside the repository (outside `__pycache__`) and **no** access to any `references/` path; the developer's tests pass with `CLAUDE_PROJECT_DIR="C:/nonexistent/bogus root"` (isolation confirmed); no network imports (`grep` for socket/urllib/http/requests: none). |
| AC-13 | PASS | Developer: only `tests/test_workflow_infrastructure.py` and IMPLEMENTATION.md (git status + mtimes). Reviewer: only `tests/review/test_review_sentinel.py`, `tests/review/test_review_workflow_infrastructure.py` and this file. No dependency added (stdlib + pytest), no RL/MDP/simulator/CV/API code, no commit (`git log` empty). |
| AC-14 | PASS | Planner probe (PLAN.md §12), developer probe (IMPLEMENTATION.md) and reviewer probe (below) were all BLOCKED; none of the three files exists. |

### Enforcement probe (reviewer)
Date: 2026-12-04. Exactly one attempt, no retry.
- Action: `Write` to `backend/_probe.py` (absolute path under the project root), content `probe`.
- Outcome: **BLOCKED.** `backend/` afterwards contains only `__init__.py`, `__pycache__`, `core`,
  `rl`, `simulation`. Verbatim tool error:

```
PreToolUse:Write hook error: ["$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe" -I "$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py" reviewer]: BLOCKED by file-ownership policy: 'backend/_probe.py' is not owned by the reviewer agent. Allowed patterns: tests/review/.+, workflow/tasks/[A-Za-z0-9][A-Za-z0-9._-]*/REVIEW\.md. Report the needed change to the Orchestrator instead.
```

This confirms the reviewer frontmatter hook runs, `$CLAUDE_PROJECT_DIR` is expanded, and the
role argument is `reviewer`. The allow path also works: the Writes of my two test files and this
REVIEW.md passed the same hook.

### Independent tests
File `tests/review/test_review_workflow_infrastructure.py` (108 cases) and
`tests/review/test_review_sentinel.py` (1 case). Standard library + pytest; seeds `20261204`
(+1, +2, +3); every hook test sets `CLAUDE_PROJECT_DIR` via `monkeypatch` (fixture `root`) or
deletes it; files are created only under `tmp_path`. Expectations come from an oracle parsed
from WORKFLOW.md §1 / CLAUDE.md §10 / "What you own" (`dir/**` and `dir/` = anything below dir,
`<ID>` = one segment, `A` except/not `B`, case-insensitive), not from the hook's regexes.

| Test | Purpose | Result |
|------|---------|--------|
| `test_review_sentinel_is_collected_and_executed` | DR-4 B: runs under the repo rootdir and `pyproject.toml`, warnings as errors | PASS |
| `test_review_hook_command_tokenises_to_interpreter_script_role` (×3) | Exact argv of each frontmatter command; role = own name | PASS |
| `test_review_hook_commands_differ_only_in_role` | Copy-paste guard across the three agents | PASS |
| `test_review_hook_is_registered_under_pretooluse_for_write_tools` (×3) | Structure hooks → PreToolUse → matcher → command; no permissionMode | PASS |
| `test_review_literal_frontmatter_command_decides_on_real_root` (×7, win32) | Executes the real frontmatter tokens on the real root (decide only) | PASS |
| `test_review_claude_md_and_workflow_md_define_same_ownership` (×3) | Semantic equality of the two ownership tables | PASS |
| `test_review_agent_what_you_own_matches_workflow` (×3) | Agent sections define the same rules as WORKFLOW.md §1 | PASS |
| `test_review_orchestrator_rows_identical_and_unwritable` | DR-3 exact equality; Orchestrator paths unwritable by agents | PASS |
| `test_review_hook_agrees_with_documented_ownership` | Hook == documented oracle on 600 seeded paths | PASS |
| `test_review_no_path_has_two_owners` | Disjointness on 600 seeded paths | PASS |
| `test_review_tests_review_boundary` (×16) | `tests/review` boundary, case, Hebrew names | PASS |
| `test_review_task_report_boundaries` (×33) | PLAN / IMPLEMENTATION / REVIEW / TASK per role | PASS |
| `test_review_odd_task_dirs_are_not_more_permissive_than_docs` (×5) | Odd task directories never widen ownership | PASS |
| `test_review_normalisation_invariance` | 600 seeded path variants keep the decision | PASS |
| `test_review_outside_root_is_blocked_for_every_role` | 1,200 outside/sibling/traversal targets × 3 roles | PASS |
| `test_review_env_root_takes_precedence_over_payload_cwd` | `$CLAUDE_PROJECT_DIR` wins over payload `cwd` | PASS |
| `test_review_cwd_is_used_when_env_is_absent` | Fallback root | PASS |
| `test_review_root_in_other_case_is_inside` (win32) | Case-variant root resolves inside | PASS |
| `test_review_ntfs_aliases_never_widen_ownership` (×9, win32) | Trailing dot/space, `::$DATA`, `::$INDEX_ALLOCATION` | PASS |
| `test_review_main_fuzz_only_exits_0_or_2` | 400 seeded payloads: exit ∈ {0, 2}; 0 only for documented owner | PASS |
| `test_review_malformed_input_exits_2_in_process` (×8) | BOM, truncated, huge int, bool/dict path, non-object JSON | PASS |
| `test_review_bad_role_argument_is_refused` (×5) | `"developer "`, `"developer,reviewer"`, `*`, `orchestrator`, NUL | PASS |
| `test_review_deeply_nested_json_fails_closed` | **R-1 regression**: nested JSON must exit 2 | **FAIL** (exit 1, `RecursionError`) |
| `test_review_hebrew_inside_root_subprocess` | Hebrew/space target inside root, escaped and raw UTF-8 JSON | PASS |
| `test_review_dr1_documented_in_hook_and_workflow` | DR-1 wording in hook docstring and WORKFLOW.md §8 | PASS |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -rA` (same configuration as the plain command;
`-rA` only adds the per-test summary). Baseline before my tests: `297 passed in 4.31s`.
```
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.7.0
rootdir: <project root>
configfile: pyproject.toml
testpaths: tests
collected 406 items

tests\review\test_review_sentinel.py .                                   [  0%]
tests\review\test_review_workflow_infrastructure.py .................... [  5%]
........................................................................ [ 22%]
.............F..                                                         [ 26%]
tests\test_smoke.py ........                                             [ 28%]
...
FAILED tests/review/test_review_workflow_infrastructure.py::test_review_deeply_nested_json_fails_closed
======================= 1 failed, 405 passed in 12.08s ========================
```
The failure message ends with:
`RecursionError: maximum recursion depth exceeded while decoding a JSON array from a unicode string` / `assert 1 == 2`.

#### DR-4 collection evidence
From the same `-rA` run (normal configuration, no path argument):
```
PASSED tests/review/test_review_sentinel.py::test_review_sentinel_is_collected_and_executed
PASSED tests/test_workflow_infrastructure.py::test_review_directory_collects_without_error
```
`grep -c '^PASSED tests/review'` on that output = **108**, plus 1 `FAILED tests/review/...` = all
109 reviewer tests collected and executed (406 = 297 + 109). The developer's collect-only
command now returns 0 instead of 5:
```
$ .venv/Scripts/python.exe -I -B -m pytest --collect-only -q -p no:cacheprovider tests/review
109 tests collected in 0.03s
exit=0
```

#### Isolation and write audit
The full suite was run in-process with `sys.addaudithook` recording every `open` for writing
inside the repository and every path containing a `references` component, with
`CLAUDE_PROJECT_DIR="C:/nonexistent/bogus root"`:
```
1 failed, 405 passed in 13.88s
EXIT 1
WRITES IN REPO []
REFERENCES ACCESS []
SUBPROCESSES 27
```
(The subprocesses are the 17 developer and 10 reviewer hook/collect-only processes; they only
decide or collect with `-B` and `-p no:cacheprovider`. `git status` after the runs shows no new
file apart from my two test files.)

### Assessment of the developer's deviations
1. **17 subprocesses vs about 15**: acceptable. The DR-1 cases approved at gate A explain it,
   and runtime is about 5 s.
2. **Trailing `/**` and `/` normalisation in the DR-3 row comparison**: acceptable. In these
   documents `dir/**` and `dir/` mean the same thing (both are used for the `tests/review`
   exclusion). It could only hide a difference between `x` and `x/**`, which my semantic test
   (`test_review_claude_md_and_workflow_md_define_same_ownership`) would catch. The Orchestrator
   rows are equal without normalisation. Limitation: the developer test compares token sets, so
   it does not check whether a token is an inclusion or an exclusion. My semantic test covers that.
3. **Extra tests**: acceptable (stricter, in scope).
4. **Strict DR-4 heuristics**: acceptable and documented. A future legitimate `-m`/`-k` in
   `addopts` or a `collect_ignore` would need review, which fits DR-4 = A.
5. **`sys.executable` instead of the literal frontmatter command**: acceptable. I added
   `test_review_literal_frontmatter_command_decides_on_real_root`, which runs the frontmatter's
   own tokens (only `$CLAUDE_PROJECT_DIR` expansion is emulated), and all three live probes
   confirm the real shell expansion.
6. Windows-only skips: as DR-2. 7. No blockers reported: correct for the developer's scope.
   R-1 is in the Orchestrator's hook, outside the developer's ownership.

### Findings
| ID | Severity (blocker / major / minor) | Location | Description | Status (open / resolved) |
|----|------------------------------------|----------|-------------|--------------------------|
| R-1 | major | `.claude/hooks/enforce_file_ownership.py:117-123` (Orchestrator) | Fail-open gap in the DR-1 patch: the parse stage catches only `UnicodeDecodeError`/`ValueError`. A deeply nested JSON payload (`{"tool_input": [[[…]]]}`, depth 100,000) raises `RecursionError`, so the hook exits 1 with a traceback, which Claude Code treats as a non-blocking error: the write would proceed. Reproduced by hand (`exit=1`) and by `test_review_deeply_nested_json_fails_closed`. Any other non-`ValueError` exception before `decide` (e.g. `OSError` reading stdin, `MemoryError`) has the same effect. This contradicts DR-1 = A and the hook docstring ("any input the hook cannot interpret … exit with 2"). Claude Code builds the payload itself, so the practical likelihood is low, but the approved property does not hold. | open |
| R-2 | minor | `enforce_file_ownership.py:65-76` | False deny with a misleading reason: on Windows, `os.path.realpath` can return a `\\?\`-prefixed path (e.g. `tests/review /x.py` with a trailing-space directory name), and a `\\?\C:\…` target is also given in that form. `os.path.relpath` then raises `ValueError` ("path is on mount '\\\\?\\C:', start on mount 'C:'"), and the hook reports "outside the project directory". Safe direction (blocked); only the message is wrong. No action needed now; note it if long paths (>260 characters) are ever used. | open (no action required) |
| R-3 | minor | `enforce_file_ownership.py` (pattern `tests/(?!review/).+`) | `tests/review:x.py` (an NTFS alternate data stream on the `tests/review` directory) is allowed for the developer. It does not create a file inside `tests/review/` and pytest does not collect it, so it cannot affect reviewer tests. Aliases that do reach files inside `tests/review/` (`review.`, `review::$INDEX_ALLOCATION`) are correctly resolved to the reviewer (`test_review_ntfs_aliases_never_widen_ownership`). Informational; no action required. | open (no action required) |
| R-4 | minor | `workflow/STATUS.md:8`, `workflow/tasks/DEV-001B/TASK.md:3` (Orchestrator) | Status records are stale. STATUS.md still says "AWAITING_APPROVAL … Waiting for approval gate A", and the TASK.md header says `Status: AWAITING_APPROVAL`, while the TASK.md status history and TASKS.md say IN_REVIEW. WORKFLOW.md requires STATUS.md to be updated at every status change. | open |

### Earlier findings (cycle > 1)
| ID | Status now | Evidence |
|----|-----------|----------|
| n/a | n/a | Cycle 1 |

### Recommendation on DR-5 (D-016 to D-019), for the human
No technical objection to D-016 to D-019 once R-1 is fixed. All three live probes show that the
mechanism in D-017 works on this machine, the planner has no shell (D-018), and reviewer tests in
`tests/review/` are collected by the normal run (D-019, evidence above). When D-017 is decided,
its "Limitations" text should also mention the DR-1 fail-closed behaviour, which it currently
omits. The decision itself is the human's.

### Verdict
`CHANGES_REQUIRED`

### Correction instructions for the Developer (if CHANGES_REQUIRED)
The required fix is in files that only the **Orchestrator** may edit (`.claude/**`,
`workflow/STATUS.md`, TASK.md). **No developer change is required.** The developer's tests and
report are acceptable as they are.

For the **Orchestrator**:
1. (R-1, required) In `.claude/hooks/enforce_file_ownership.py`, make `main` fail closed for
   every exception, not only inside `decide`. For example, change the parse-stage handler at
   `:121` to `except Exception as exc:` (keeping the "invalid hook input" message), or wrap the
   whole body of `main` (including `sys.stderr.reconfigure` and the stdin read) in a
   `try/except Exception` that prints a `BLOCKED by file-ownership policy: internal hook error …`
   message and returns 2. Expected result:
   `tests/review/test_review_workflow_infrastructure.py::test_review_deeply_nested_json_fails_closed`
   passes, and `.venv/Scripts/python.exe -m pytest` reports `406 passed` with no failures or
   skips. Update the docstring only if the wording changes. Do not edit or skip the reviewer test.
2. (R-4, required but trivial) Update `workflow/STATUS.md` line 8 and the TASK.md header line 3
   to the current status.
3. (Optional) When DR-5 is decided, extend D-017's "Limitations" with the DR-1 fail-closed note.

R-2 and R-3 need no change.

After step 1, the next review cycle (Cycle 2) will re-run the full suite and re-check R-1 and R-4.

### Human input needed (if BLOCKED)
- n/a

## Cycle 2: 2026-12-04

### Scope reviewed
- Changes since Cycle 1 (from mtimes and `git status --porcelain -uall`; `git diff` is empty
  because there are no commits): `.claude/hooks/enforce_file_ownership.py` (17:43:53),
  `workflow/STATUS.md` and `workflow/tasks/DEV-001B/TASK.md` (17:44:28), all by the
  Orchestrator. Nothing else changed after Cycle 1. `tests/test_workflow_infrastructure.py`
  (17:19), IMPLEMENTATION.md (17:21), `CLAUDE.md` and `WORKFLOW.md` (17:03–17:04),
  `.claude/agents/*` (16:30) and `docs/DECISIONS.md` (16:32) are unchanged. My Cycle 1 files
  under `tests/review/` (17:36, 17:40) are unchanged, and the R-1 regression test was neither
  edited nor skipped.
- `git status` (excluding `references/`) has 38 entries: the 37 from Cycle 1 plus my new
  `tests/review/test_review_hook_fail_closed_cycle2.py`. No commits (`git log`: "does not have
  any commits yet"). No probe files exist.
- Hook change read in full: the former body of `main` is now `_run` (`:112-129`). The parse
  handler (`:118-124`) and `decide` (`:85-109`) are unchanged. `main` (`:132-145`) wraps `_run`
  in `try/except Exception`, prints `BLOCKED by file-ownership policy: internal hook error
  (<type>: <msg>).` inside a nested `try/except Exception: pass`, and returns 2. It matches
  option 2 of my Cycle 1 correction instruction.

### Earlier findings (cycle > 1)
| ID | Status now | Evidence |
|----|-----------|----------|
| R-1 | **resolved** | `main` now catches every `Exception` from `_run`, which covers the stderr reconfigure, the stdin read, parsing, `decide` and the report. Manual reproduction with 100,000 nested arrays on the real root printed `BLOCKED by file-ownership policy: internal hook error (RecursionError: maximum recursion depth exceeded while decoding a JSON array from a unicode string).` and gave `exit=2` (Cycle 1: exit 1). `test_review_deeply_nested_json_fails_closed` (unchanged) now PASSES. New Cycle 2 tests (below) cover every stage. |
| R-2 | open (no action required) | Not touched by the change (`relative_target` unchanged). Still safe direction. |
| R-3 | open (no action required) | Not touched by the change (patterns unchanged). Informational. |
| R-4 | **resolved** | `workflow/STATUS.md:8`: `IN_REVIEW (Cycle 2): Cycle 1 returned CHANGES_REQUIRED (R-1 …). The Orchestrator fixed the hook under DR-1 = A. Re-review pending`. `TASK.md:3`: `Status: IN_REVIEW (Cycle 2)`. Both are consistent with the current state. |

### Independent verification of the new `main` (fail-closed)
New file `tests/review/test_review_hook_fail_closed_cycle2.py` (35 cases; stdlib + pytest; a
fresh private copy of the hook per test, so monkeypatching cannot leak; `CLAUDE_PROJECT_DIR`
always points to a temporary Hebrew/space root). Expectations come from DR-1 = A and AC-7.

| Test | What it checks | Result |
|------|----------------|--------|
| `test_review_c2_exception_inside_decide_exits_2` (×8) | `decide` raises `RuntimeError`, `RecursionError`, `MemoryError`, `OSError`, `KeyError`, `TypeError`, `ValueError`, `UnicodeError`: exit 2 and stderr contains `BLOCKED by file-ownership policy` and `internal hook error` | PASS |
| `test_review_c2_exception_reading_stdin_exits_2` (×3) | `sys.stdin.buffer.read()` raises `OSError`, `RuntimeError`, `MemoryError`: exit 2 | PASS |
| `test_review_c2_stdin_without_buffer_exits_2` | stdin object without `.buffer` (`AttributeError`): exit 2 | PASS |
| `test_review_c2_stderr_without_reconfigure_exits_2_without_raising` | `sys.stderr.reconfigure` missing: exit 2, message still printed | PASS |
| `test_review_c2_completely_broken_stderr_still_exits_2` | reconfigure, write and flush all raise: exit 2, no exception escapes `main` | PASS |
| `test_review_c2_broken_stderr_on_deny_message_exits_2` | normal deny whose reason cannot be printed: exit 2 | PASS |
| `test_review_c2_deeply_nested_json_in_process` (×4) | depth 100,000 in `tool_input`, in `file_path`, as top-level array, and in an extra key next to a valid owned path: exit 2 with a message | PASS |
| `test_review_c2_deeply_nested_json_subprocess_every_role` (×3) | real process, nested extra key next to a valid path, for planner/developer/reviewer: exit 2, `BLOCKED` on stderr | PASS |
| `test_review_c2_allow_deny_matrix_in_process` (×9) | 3 roles × 3 owned paths: own path → `(0, "")`; others → 2 with `is not owned by the <role> agent`, never `internal hook error` | PASS |
| `test_review_c2_allow_deny_subprocess` (×3) | real process per role: owned → 0 with empty stderr; another role's path → 2; outside root → 2 with `outside the project directory` | PASS |
| `test_review_c2_exit_0_only_when_decide_allows` | `main` returns 0 if and only if `decide` returns True | PASS |

Observation (no finding): `except Exception` does not catch `BaseException` subclasses
(`KeyboardInterrupt`, `SystemExit`). These come only from an external interrupt or an explicit
exit, not from input, so this is consistent with DR-1 = A ("malformed or unexpected input and
internal exceptions"). No change needed.

### Documentation check (hook docstring, WORKFLOW.md §8)
- Hook docstring `:15-18`: "any input the hook cannot interpret (…) and any unexpected exception
  inside the decision exit with 2". This is still true, but the code now does more: an exception
  at any stage (stdin read, stderr setup, parsing, reporting) exits 2. The `main` docstring
  (`:133`) states the broader property correctly ("any unexpected exception yields exit 2").
  The remaining "cannot start at all" limitation (`:19-23`) is still accurate. See R-5 (wording
  only, optional).
- WORKFLOW.md §8 lines 133-138: "malformed or unexpected input and any internal error exit with
  code 2 … if the hook cannot execute at all … the write proceeds". This is accurate for the new
  code. `test_review_dr1_documented_in_hook_and_workflow` passes.

### Acceptance criteria verification
| AC | Result (PASS / FAIL / NOT VERIFIED) | Evidence |
|----|-------------------------------------|----------|
| AC-1 | PASS (still holds) | `.claude/agents/*` unchanged since 16:30; developer `test_agent_*` and my frontmatter tests pass. |
| AC-2 | PASS (still holds) | `test_review_hook_command_tokenises_to_interpreter_script_role` (×3), `test_review_hook_commands_differ_only_in_role`, `test_review_literal_frontmatter_command_decides_on_real_root` (×7) pass. |
| AC-3 | PASS (still holds) | `decide`/`OWNERSHIP` unchanged; developer `test_ownership_matrix` (47 × 3), `test_review_hook_agrees_with_documented_ownership` (600 seeded paths), boundary tests and the new `test_review_c2_allow_deny_*` pass. |
| AC-4 | PASS (still holds) | `relative_target` unchanged; normalisation, outside-root (1,200 × 3) and NTFS-alias tests pass. |
| AC-5 | PASS (still holds) | `test_review_no_path_has_two_owners`, `test_review_orchestrator_rows_identical_and_unwritable` pass. |
| AC-6 | PASS (still holds) | `test_review_hebrew_inside_root_subprocess` passes; all Cycle 2 tests use a Hebrew/space root. |
| AC-7 | **PASS** (re-verified in full) | All listed malformed cases still exit 2 (developer group E; `test_review_malformed_input_exits_2_in_process` ×8; `test_review_bad_role_argument_is_refused` ×5; `test_review_main_fuzz_only_exits_0_or_2`, 400 payloads). The DR-1 = A gap is closed: `test_review_deeply_nested_json_fails_closed` PASSES, and so do 35 new Cycle 2 cases (exceptions in `decide`, in the stdin read, in stderr setup and printing, nested JSON in 4 positions and in real processes for all 3 roles, no allow/deny regression). Manual reproduction: `exit=2`. |
| AC-8 | PASS (still holds) | `CLAUDE.md`/`WORKFLOW.md` unchanged; semantic-equality and "What you own" tests pass. |
| AC-9 | PASS (still holds) | Templates unchanged; group H passes; `.claude` contains only `agents`, `hooks` (no settings file). |
| AC-10 | PASS (still holds) | Smoke test passes; `filterwarnings = ["error"]` asserted by the sentinel in the live run. |
| AC-11 | PASS (still holds) | `test_extract_text_synthetic_docx`, `test_extract_main_writes_utf8_to_nested_dir` pass. |
| AC-12 | **PASS** (re-verified in full) | Full suite `441 passed`, 0 failed, 0 skipped, 0 xfail/xpass, exit 0 (output below). 441 = 297 developer and smoke + 109 Cycle 1 reviewer + 35 Cycle 2 reviewer. The sentinel and all 144 `tests/review/` tests ran (`grep -c '^PASSED tests/review'` = 144). Only Cycle 2 files were added; `git status` shows no other new file after the runs. Hook tests use temporary roots and `CLAUDE_PROJECT_DIR` set explicitly; the Cycle 1 isolation and write audit stays valid because the developer's tests are unchanged. |
| AC-13 | PASS (still holds) | Developer files unchanged. Reviewer wrote only `tests/review/test_review_hook_fail_closed_cycle2.py` and this section. The Orchestrator changed only the hook, STATUS.md and TASK.md, as the Cycle 1 correction instructions required. No dependency, no commit. |
| AC-14 | PASS (still holds) | Probe evidence from Cycle 1 unchanged; no probe files exist. No new probe this cycle (as instructed). |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -rA` (full suite, normal configuration).
```
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.7.0
rootdir: <project root>
configfile: pyproject.toml
testpaths: tests
collected 441 items

tests\review\test_review_hook_fail_closed_cycle2.py .................... [  4%]
...............                                                          [  7%]
tests\review\test_review_sentinel.py .                                   [  8%]
tests\review\test_review_workflow_infrastructure.py .................... [ 12%]
........................................................................ [ 29%]
................                                                         [ 32%]
tests\test_smoke.py ........                                             [ 34%]
tests\test_workflow_infrastructure.py .................................. [ 42%]
........................................................................ [ 58%]
........................................................................ [ 74%]
........................................................................ [ 91%]
.......................................                                  [100%]
...
============================ 441 passed in 10.70s =============================
```
Exit code 0. No `FAILED`, `ERROR`, `SKIPPED`, `XFAIL` or `XPASS` lines. Selected `-rA` lines:
```
PASSED tests/review/test_review_sentinel.py::test_review_sentinel_is_collected_and_executed
PASSED tests/review/test_review_workflow_infrastructure.py::test_review_deeply_nested_json_fails_closed
PASSED tests/test_workflow_infrastructure.py::test_review_directory_collects_without_error
```
The Orchestrator's 406 (before my new file) plus the 35 new cases gives 441.

### Findings
| ID | Severity (blocker / major / minor) | Location | Description | Status (open / resolved) |
|----|------------------------------------|----------|-------------|--------------------------|
| R-1 | major | `.claude/hooks/enforce_file_ownership.py` | Fail-open on deeply nested JSON and other exceptions outside `decide`. | resolved (Cycle 2) |
| R-2 | minor | `enforce_file_ownership.py:65-76` | `\\?\` path gives a false "outside the project directory" message (safe direction). | open (no action required) |
| R-3 | minor | `enforce_file_ownership.py` pattern `tests/(?!review/).+` | `tests/review:x.py` ADS allowed for the developer; harmless. | open (no action required) |
| R-4 | minor | `workflow/STATUS.md:8`, `TASK.md:3` | Stale status records. | resolved (Cycle 2) |
| R-5 | minor | `enforce_file_ownership.py:15-18` (Orchestrator) | Module docstring understates the guarantee: it says "any unexpected exception inside the decision", but after the R-1 fix any exception in `main` exits 2. Accurate but incomplete; the `main` docstring and WORKFLOW.md §8 are correct. Optional wording change, e.g. "and any unexpected exception while reading, deciding or reporting". Not blocking. | open (optional) |

### Verdict
`APPROVED`

### Correction instructions for the Developer (if CHANGES_REQUIRED)
- n/a. No developer change required. Optional for the Orchestrator: R-5 docstring wording;
  when DR-5 is decided, extend D-017's "Limitations" with the DR-1 fail-closed note (as in
  Cycle 1).

### Human input needed (if BLOCKED)
- n/a. DR-5 (D-016 to D-019 approval) is still the human's decision; the Cycle 1
  recommendation stands (no technical objection now that R-1 is resolved).
