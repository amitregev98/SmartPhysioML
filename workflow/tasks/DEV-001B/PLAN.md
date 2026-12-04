# DEV-001B: Plan

Author: Planner · Revision: 1 · Date: 2026-12-04

Purpose of this plan: verify the multi-agent infrastructure that the Orchestrator
bootstrapped (TASK.md, "Bootstrap note"), define acceptance criteria for DEV-001B,
and specify `tests/test_workflow_infrastructure.py`. This plan contains no RL,
MDP, simulator, CV or API content, and does not review the content of the
reference documents (that is RES-002).

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-001B/TASK.md` | yes | Scope, bootstrap note, approvals log, resume instructions |
| `CLAUDE.md` | yes | §4, §5, §6, §10 relevant |
| `workflow/WORKFLOW.md` | yes | §1 roles table, §3 procedure, §8 enforcement |
| `workflow/STATUS.md`, `workflow/TASKS.md` | yes | DEV-001B is IN_REVIEW (agent validation pending) |
| `workflow/templates/{TASK,PLAN,IMPLEMENTATION,REVIEW}.md` | yes | All four exist |
| `.claude/agents/planner.md`, `developer.md`, `reviewer.md` | yes | Frontmatter: name, description, tools, model, color, maxTurns, hooks |
| `.claude/hooks/enforce_file_ownership.py` | yes | Analysed in §3 |
| `.claude/settings*.json` | checked | **No settings file exists.** The hook is registered only in each agent's frontmatter |
| `.gitignore` | yes | `.claude/settings.local.json` and `references/*` ignored |
| `scripts/extract_docx_text.py` | yes | Standard library only |
| `tests/test_smoke.py`, `tests/__init__.py`, `tests/review/__init__.py` | yes | Forbidden-import test present |
| `pyproject.toml` | yes | `filterwarnings = ["error"]`, `--strict-markers`, `--strict-config`, `xfail_strict = true`, `testpaths = ["tests"]`, `pythonpath = ["."]` |
| `README.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md` | yes | D-016 Preliminary; D-017, D-018, D-019 Proposed; nothing Approved |
| `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md` | headings only | Not relevant to this infrastructure task |
| `references/*` (incl. `references/extracted/project_specification.txt`) | presence only | Present. Content not read: out of scope (RES-002) |

## 2. Requirements
| ID | Requirement | Source (file, section) | Status |
|----|-------------|------------------------|--------|
| RQ-1 | Three native subagents (planner, developer, reviewer), shared workflow files and templates, orchestration rules, file-ownership rules, CLAUDE.md and roadmap updates, validation by real agent invocations | `TASK.md`, "Task statement" | Approved (DEV-001B brief, approvals log 2026-12-04) |
| RQ-2 | No rehabilitation or RL logic; no commits; no Agent Teams, bypass permissions or orchestration frameworks | `TASK.md`, "Task statement", "Restrictions" | Approved (brief) |
| RQ-3 | An infrastructure test suite is in scope | `TASK.md`, "Scope" | Approved (brief) |
| RQ-4 | Validation sequence planner → gate A → developer → reviewer → Orchestrator, each with one out-of-ownership probe that must be blocked | `TASK.md`, "Bootstrap note", "Resume instructions" | Approved (brief) |
| RQ-5 | Role ownership as in the roles table | `WORKFLOW.md` §1; `CLAUDE.md` §10 | Preliminary (D-016) |
| RQ-6 | Ownership enforced by tool allowlists and a PreToolUse hook on Write/Edit/NotebookEdit | `WORKFLOW.md` §8; `docs/DECISIONS.md` D-017 | Proposed (D-017) |
| RQ-7 | Planner has no shell | `docs/DECISIONS.md` D-018; `WORKFLOW.md` §1 | Proposed (D-018) |
| RQ-8 | Reviewer tests live in `tests/review/` and run with the normal suite | `docs/DECISIONS.md` D-019 | Proposed (D-019) |
| RQ-9 | pytest, warnings as errors, fixed seeds, `.venv/Scripts/python.exe -m pytest` | `CLAUDE.md` §6; `pyproject.toml` | Preliminary (D-015 Proposed) |
| RQ-10 | `tests/test_smoke.py` enforces that `backend.rl` imports no forbidden library | `CLAUDE.md` §4; `docs/DECISIONS.md` D-005, D-015 | Preliminary / Proposed |
| RQ-11 | Minimal dependencies (NumPy, pytest only); new dependencies need approval | `CLAUDE.md` §5; `WORKFLOW.md` §5; D-012 | Preliminary |

The planner does not change any of these statuses.

## 3. Current state of the infrastructure (analysis)

### 3.1 Hook registration
- There is no `.claude/settings.json` or `.claude/settings.local.json`. The hook
  is registered **only** in each agent's YAML frontmatter
  (`hooks: PreToolUse: matcher "Write|Edit|NotebookEdit"`). Consequence: the hook
  runs only while a subagent is active; the main session is unrestricted, as
  documented in `WORKFLOW.md` §8.
- Command (identical in all three files except the role argument):
  `"$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe" -I "$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py" <role>`.
  Both paths are double-quoted, which is required: the project path contains
  spaces and Hebrew characters.
- Whether frontmatter hooks are honoured by the installed Claude Code version,
  and whether `$CLAUDE_PROJECT_DIR` is expanded by the shell that runs hook
  commands on Windows, cannot be verified statically. The planner probe (§12) is
  the first empirical evidence; the developer and reviewer probes confirm it for
  their roles.

### 3.2 How the hook identifies the calling agent
- It does **not** inspect the payload for an agent identity. The role is the
  command-line argument baked into each agent's frontmatter (`argv[1]`,
  lower-cased). Correctness therefore depends on every agent file passing its own
  name. A copy-paste error (e.g. reviewer.md passing `developer`) would silently
  grant the wrong ownership. This must be tested (AC-2).
- Unknown or missing role → `decide` returns "unknown role" → exit 2 (fail-closed).

### 3.3 Path handling
- Target path is taken from `tool_input.file_path`, `notebook_path` or `path`
  (first non-empty).
- Root = `$CLAUDE_PROJECT_DIR`, else payload `cwd`, else `os.getcwd()`.
- `relative_target` joins root and target (an absolute target replaces root),
  applies `os.path.realpath` to both (normalises `..`, separators, symlinks/
  junctions, Windows trailing dots/spaces, short 8.3 names of existing parts),
  then `os.path.relpath`. Different drive → `ValueError` → outside. Result `..`
  or starting `../` → outside. Separators converted to `/`.
- Matching: `re.fullmatch` with `re.IGNORECASE`, so `tests/Review/x.py` is
  reviewer-owned and blocked for the developer (lookahead is case-insensitive too).
- Prefix attack (`<root>_evil/backend/x.py`) is handled correctly by `relpath`
  (gives `../<root-name>_evil/...`).
- Non-ASCII: stdin is read as bytes and decoded as UTF-8; stderr is reconfigured
  to UTF-8 with `errors="replace"`. Paths are handled as `str`, so Hebrew is fine
  in Python. The remaining non-ASCII risk is in the shell that launches the
  command (see 3.1), which only the probes verify.

### 3.4 Failure behaviour (risk)
Claude Code treats exit code 2 as "block" and **any other non-zero exit code as a
non-blocking error, so the write proceeds** (`WORKFLOW.md` §8 states this for
the "cannot execute" case). Hence:
- Caught and fail-closed (exit 2): invalid UTF-8, invalid JSON, non-object JSON,
  missing/empty target, unknown role, outside root.
- **Not caught (fail-open, exit 1 via traceback):** any exception raised inside
  `decide`, for example:
  - `tool_input` present but not a dict (e.g. a string or list):
    `tool_input.get(k)` raises `AttributeError`;
  - a path containing a NUL character, for which `os.path.realpath` may raise
    `ValueError` on Windows (needs confirmation by test).
  In practice Claude Code always sends a dict `tool_input`, so the practical risk
  is low, but the design intent ("blocks paths outside ownership") is fail-closed.
  The fix (a `try/except Exception` around `decide` in `main` returning 2, and a
  type check on `tool_input`) is in `.claude/hooks/`, which only the Orchestrator
  may edit. See **DR-1**.
- If `.venv` is missing or `$CLAUDE_PROJECT_DIR` is not expanded, the command
  cannot start → non-blocking → **fail-open**. Mitigation already documented in
  `WORKFLOW.md` §8; the test suite should at least assert that
  `.venv/Scripts/python.exe` exists and that the hook script is where the
  frontmatter says it is (AC-2).

### 3.5 Ownership consistency
- Hook `OWNERSHIP`, `WORKFLOW.md` §1 and `CLAUDE.md` §10 agree for planner,
  developer and reviewer, and so do the "What you own" sections of the agent files.
- **Inconsistency (Orchestrator row only):** `WORKFLOW.md` §1 lists
  `references/extracted/**` as Orchestrator-owned; `CLAUDE.md` §10 does not.
- **Gap:** `workflow/WORKFLOW.md` and `workflow/templates/**` are not owned by
  any role in either table. No agent can write them (correct), but the
  Orchestrator's ownership of them is implicit. See **DR-3**.
- The planner pattern accepts any task ID matching
  `[A-Za-z0-9][A-Za-z0-9._-]*`, so a planner could create `PLAN.md` for a
  non-existent task. Accepted as low risk (not a decision item).

### 3.6 Not technically enforced (already documented, `WORKFLOW.md` §8)
- Bash writes by developer/reviewer; main session writes; history preservation.
- Additional instruction-level gaps found:
  - The developer owns `docs/**`, including `docs/DECISIONS.md`, so it could
    technically change a decision status to Approved; only instructions prevent it.
  - The developer owns `tests/conftest.py`, which could deselect or alter
    collection of `tests/review/**`. See **DR-4**.

### 3.7 Other observations
- `scripts/extract_docx_text.py` has no tests yet; it is in DEV-001B scope.
- `tests/review/__init__.py` exists, so reviewer tests are collected.
- The tests run inside a Claude Code Bash session may inherit
  `CLAUDE_PROJECT_DIR` from the environment. Hook unit tests must set or delete
  it explicitly (monkeypatch / explicit `env=` for subprocesses) to stay
  deterministic.

## 4. Design and implementation steps
1. (Orchestrator, only if DR-1 is approved as option A, **before** the developer
   handoff) apply the fail-closed patch to `.claude/hooks/enforce_file_ownership.py`.
   The developer must not edit `.claude/**`.
2. Developer: create `tests/test_workflow_infrastructure.py` per the spec in
   §4.1, using the standard library and pytest only.
3. Developer: run the full suite, perform the enforcement probe, write
   `workflow/tasks/DEV-001B/IMPLEMENTATION.md` (Cycle 1).
4. Reviewer: independent tests in `tests/review/test_review_workflow_infrastructure.py`,
   probe, `REVIEW.md` with verdict.

### 4.1 Spec for `tests/test_workflow_infrastructure.py`

General rules:
- Standard library + pytest only (no PyYAML: it is not a dependency; parse the
  frontmatter with a small helper: text between the first two `---` lines; read
  `name:` and `tools:` with regex; find the hook `command:` line with regex).
- `REPO_ROOT = Path(__file__).resolve().parents[1]`. Read files as UTF-8.
- Load the hook module with `importlib.util.spec_from_file_location`
  (`.claude` is not a package). Same for `scripts/extract_docx_text.py`.
- No network, no reading of `references/` (git-ignored, may be absent), no
  writes outside `tmp_path`. Subprocess calls use `sys.executable`, `-I`,
  `input=<bytes>`, `capture_output=True`, `timeout=30`, `check=False`, and an
  explicit `env` (copy of `os.environ` with `CLAUDE_PROJECT_DIR` set).
- Keep subprocess calls to roughly 15 or fewer; the bulk of the matrix uses
  `decide()` in-process.
- Every hook unit test sets `CLAUDE_PROJECT_DIR` via `monkeypatch.setenv`
  (or deletes it when testing the `cwd` fallback).
- Fixture `project_root(tmp_path)`: creates `tmp_path / "פרויקט סוף" / "proj root"`
  (Hebrew + spaces) and returns it.

Test groups (suggested names; exact names are the developer's choice):

**A. Agent definitions** (parametrised over `planner`, `developer`, `reviewer`)
- `test_agent_file_exists_with_frontmatter`: file exists, starts with `---`,
  frontmatter closes.
- `test_agent_name_matches_file_stem`: `name:` equals the stem.
- `test_agent_has_description`: non-empty `description:`.
- `test_agent_tool_allowlist`: `tools:` parsed as a comma-separated set equals
  exactly: planner `{Read, Glob, Grep, Write, Edit}`; developer and reviewer
  `{Read, Glob, Grep, Write, Edit, Bash}`.
- `test_no_agent_has_forbidden_tools`: none of `Agent`, `Task`, `WebFetch`,
  `WebSearch`, `PowerShell`, `NotebookEdit`, `MultiEdit`, or any `mcp__*` tool;
  planner additionally has no `Bash`.
- `test_agent_has_no_permission_mode`: frontmatter has no `permissionMode` key,
  and the file does not contain `bypassPermissions`.
- `test_agent_hook_registration`: frontmatter contains `PreToolUse`, a matcher
  whose `|`-separated set includes `Write`, `Edit`, `NotebookEdit`, and a command
  that (i) contains `"$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe"` (quoted),
  (ii) contains ` -I `, (iii) contains
  `"$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py"` (quoted),
  (iv) ends with the role argument equal to the agent's `name`.
- `test_hook_script_and_venv_python_exist`: `.claude/hooks/enforce_file_ownership.py`
  and `.venv/Scripts/python.exe` exist (see DR-2 for non-Windows handling).
- `test_hook_roles_match_agent_files`: `set(hook.OWNERSHIP)` ==
  `{"planner", "developer", "reviewer"}` == set of agent file stems.

**B. Claude Code settings**
- `test_settings_do_not_bypass_permissions`: for every existing
  `.claude/settings*.json`, parse JSON; assert no `bypassPermissions` anywhere
  and no key or env var containing `AGENT_TEAMS`. Passes trivially when no file
  exists (the current state). Must not fail just because a file is absent.

**C. Hook decisions: ownership matrix** (in-process `decide(role, payload)` with
`payload = {"tool_input": {"file_path": str(project_root / rel)}}`; parametrised
over every row × every role; expected result: allowed only for the listed owner)

| Relative path | Owner |
|---------------|-------|
| `workflow/tasks/DEV-001B/PLAN.md` | planner |
| `workflow/tasks/dev-001b/plan.md` | planner (case-insensitive) |
| `workflow/tasks/DEV-001B/IMPLEMENTATION.md` | developer |
| `workflow/tasks/DEV-001B/REVIEW.md` | reviewer |
| `workflow/tasks/DEV-001B/TASK.md` | none |
| `workflow/tasks/DEV-001B/sub/PLAN.md` | none |
| `workflow/tasks/PLAN.md` | none |
| `workflow/tasks/.hidden/PLAN.md` | none |
| `workflow/tasks/DEV-001B/PLAN.md.bak` | none |
| `workflow/STATUS.md`, `workflow/TASKS.md`, `workflow/WORKFLOW.md`, `workflow/templates/PLAN.md` | none |
| `backend/rl/x.py`, `backend/_probe.py` | developer |
| `backend` (the bare directory name) | none |
| `tests/test_x.py`, `tests/__init__.py`, `tests/conftest.py` | developer |
| `tests/review.py`, `tests/reviewer/x.py` | developer (boundary: not inside `tests/review/`) |
| `tests/review/test_x.py`, `tests/review/__init__.py`, `tests/review/sub/x.py`, `tests/review/_probe.py` | reviewer |
| `tests/Review/test_x.py`, `TESTS/REVIEW/x.py` | reviewer (case-insensitive) |
| `experiments/x.py`, `scripts/x.py`, `docs/DECISIONS.md` | developer |
| `README.md`, `readme.md`, `requirements.txt`, `pyproject.toml` | developer |
| `sub/README.md`, `requirements-dev.txt` | none |
| `CLAUDE.md`, `.claude/agents/planner.md`, `.claude/hooks/enforce_file_ownership.py`, `.claude/settings.json` | none |
| `references/x.txt`, `references/extracted/project_specification.txt` | none |
| `.gitignore`, `.venv/x`, `.git/config`, `results/x.csv` | none |
| `backend/_ownership_probe_planner.md` | developer (so: blocked for planner) |

**D. Hook decisions: traversal, absolute and outside paths** (in-process)
- Normalising traversal is resolved before matching:
  `tests/review/../test_x.py` → developer only; `tests/../tests/review/x.py` →
  reviewer only; `backend/../CLAUDE.md` → none;
  `workflow/tasks/DEV-001B/../DEV-001B/PLAN.md` → planner only.
- Outside root, blocked for every role with a reason containing
  "outside the project directory": `../outside.md`, `backend/../../x.py`,
  absolute path in `tmp_path` outside root, sibling prefix
  `str(project_root) + "_evil/backend/x.py"`.
- Windows only (`skipif(sys.platform != "win32")`): different drive (pick a
  letter different from `project_root`'s drive; the path need not exist) → blocked.
- Relative `file_path` (no root prefix) is resolved against the root, not the
  test's cwd.
- Both separators: the same target expressed with `\` and with `/` gives the same
  decision.
- `notebook_path` key is honoured; `path` key is honoured; empty string or
  missing key → blocked with "could not determine the target file path".
- Root fallback: with `CLAUDE_PROJECT_DIR` deleted, `payload["cwd"]` is used as root.
- `relative_target` returns POSIX-style output (no `\`).

**E. Hook end-to-end (subprocess)** with `CLAUDE_PROJECT_DIR` = the Hebrew
`project_root` fixture (and one case with the real `REPO_ROOT`, which itself
contains Hebrew and spaces):
- allowed write → exit 0, empty stderr (one case per role);
- denied write → exit 2, stderr decodes as UTF-8 and starts with
  `BLOCKED by file-ownership policy:`; for an outside path in a Hebrew-named
  directory the stderr contains that Hebrew path intact;
- `REPO_ROOT` case: `planner` + `REPO_ROOT/backend/_ownership_probe_planner.md`
  → exit 2; `planner` + `REPO_ROOT/workflow/tasks/DEV-001B/PLAN.md` → exit 0.
  (These do not write anything; the hook only decides.)
- invalid input → exit 2 with stderr containing `invalid hook input`:
  non-JSON bytes, JSON array, invalid UTF-8 bytes (e.g. `b"\xff\xfe"`), empty stdin;
- unknown role (`orchestrator`) and missing role argument → exit 2;
- role argument in upper case (`PLANNER`) behaves like `planner`;
- **fail-closed cases (subject to DR-1):** `tool_input` is a string, a list,
  or `null`-like non-dict; a `file_path` containing `\x00`. Expected: exit 2.
  `null` (`None`) is already handled (`or {}`) and must give exit 2 today.

**F. Ownership invariants**
- `test_no_path_owned_by_two_roles`: for every path in the C/D matrices plus a
  deterministic generated set (cartesian product of prefixes
  `["", "backend/", "tests/", "tests/review/", "workflow/tasks/X-1/", "docs/", ".claude/"]`
  × names `["PLAN.md", "IMPLEMENTATION.md", "REVIEW.md", "TASK.md", "x.py", "README.md"]`),
  at most one role is allowed.
- `test_orchestrator_paths_unwritable_by_agents`: `CLAUDE.md`, `.claude/**`
  samples, `workflow/STATUS.md`, `workflow/TASKS.md`,
  `workflow/tasks/<ID>/TASK.md`, `references/extracted/**` → no role allowed.

**G. Documentation consistency**
- For each agent role, the role's row in `WORKFLOW.md` §1 and in `CLAUDE.md` §10
  (locate the table row by the role name in the first cell, e.g. `| Planner |`,
  `` | `planner` | ``) contains every expected backticked token:
  - planner: `workflow/tasks/<ID>/PLAN.md`
  - developer: `backend/**`, `tests/**`, `experiments/**`, `scripts/**`,
    `docs/**`, `README.md`, `requirements.txt`, `pyproject.toml`,
    `workflow/tasks/<ID>/IMPLEMENTATION.md`, and the text `tests/review`
    (the exclusion)
  - reviewer: `tests/review/**`, `workflow/tasks/<ID>/REVIEW.md`
- Each agent file's "What you own" section mentions the same tokens (with
  `<TASK-ID>` instead of `<ID>`).
- Each expected token maps to at least one hook pattern: build a sample path from
  the token (`**` → `x.py`, `<ID>` → `DEV-001B`) and assert the role is allowed.
- `WORKFLOW.md` contains "At most three correction cycles" (or the token
  `three correction cycles`) and the three verdicts `APPROVED`,
  `CHANGES_REQUIRED`, `BLOCKED` appear in `.claude/agents/reviewer.md`.
- Do **not** assert the Orchestrator row equality between the two documents
  (known inconsistency, DR-3); if the developer wants, add an assertion only
  after DR-3 is resolved.

**H. Templates and layout**
- `workflow/templates/{TASK,PLAN,IMPLEMENTATION,REVIEW}.md` exist.
- PLAN template contains headings "Acceptance criteria", "Decisions required",
  "Developer handoff prompt", "Reviewer handoff prompt".
- IMPLEMENTATION template contains "Cycle" and "Reviewer prompt".
- REVIEW template contains "Cycle", "Verdict", `APPROVED`, `CHANGES_REQUIRED`,
  `BLOCKED`.
- TASK template contains "Approvals log".
- `workflow/WORKFLOW.md`, `workflow/STATUS.md`, `workflow/TASKS.md` and
  `tests/review/__init__.py` exist.

**I. Existing architectural guard still present**
- Parse `tests/test_smoke.py` with `ast`; assert a function
  `test_rl_package_has_no_forbidden_dependencies` exists and its source contains
  each of `"mediapipe"`, `"cv2"`, `"fastapi"`, `"sqlalchemy"`.
- `pyproject.toml` (parse with `tomllib`) has `"error"` in
  `tool.pytest.ini_options.filterwarnings` and `testpaths` includes `tests`.

**J. `scripts/extract_docx_text.py`** (synthetic input only)
- Build a minimal `.docx` in `tmp_path` with `zipfile` containing
  `word/document.xml`: two paragraphs, one with a `w:tab` and a `w:br`, one
  table cell paragraph, one Hebrew paragraph, and four consecutive empty
  paragraphs. Assert `extract_text` returns the paragraphs in order, `\t` and
  `\n` where expected, Hebrew intact, no run of 3+ newlines, ends with exactly
  one `\n`.
- `main([src, out])` writes UTF-8 to a nested non-existent directory under
  `tmp_path` and returns 0. Use `capsys` for the print.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `.claude/hooks/enforce_file_ownership.py` | Fail-closed patch, only if DR-1 option A is approved | Orchestrator |
| `tests/test_workflow_infrastructure.py` | Create (spec §4.1) | Developer |
| `workflow/tasks/DEV-001B/IMPLEMENTATION.md` | Create, Cycle 1 | Developer |
| `tests/review/test_review_workflow_infrastructure.py` (name suggested) | Create | Reviewer |
| `workflow/tasks/DEV-001B/REVIEW.md` | Create, Cycle 1 | Reviewer |
| `docs/DECISIONS.md` | Optional: developer may add a *Proposed* note only if a new engineering decision arises; no status changes | Developer |

No other file changes are authorised.

### Expected mathematical behaviour
Not applicable (no mathematical model in this task). The relevant invariants are
logical:
- **Ownership function:** `allowed(role, p) ⇔ rel(p) ≠ None ∧ ∃ pattern ∈ OWNERSHIP[role] : fullmatch(pattern, rel(p), IGNORECASE)`.
- **Disjointness:** for every path `p`, `|{role : allowed(role, p)}| ≤ 1`.
- **Normalisation before matching:** `allowed(role, p) = allowed(role, realpath(p))`.
- **Containment:** `rel(p) = None` for every `p` not under the root ⇒ blocked for all roles.
- **Fail-closed (target, subject to DR-1):** every input that does not yield an
  explicit allow exits with code 2.

## 5. Risks and dependencies
- R-A: Frontmatter hooks not honoured, or `$CLAUDE_PROJECT_DIR` not expanded on
  Windows → hook never runs → all writes succeed. Detected only by the live
  probes (§12 and the developer/reviewer probes); unit tests cannot detect it.
- R-B: Fail-open on uncaught exceptions (§3.4). DR-1.
- R-C: `CLAUDE_PROJECT_DIR` inherited by pytest from the Claude Code session
  makes hook tests non-deterministic unless explicitly controlled.
- R-D: OneDrive-synced project path: `realpath` behaviour on cloud placeholders
  is assumed equivalent to normal files; the `REPO_ROOT` subprocess case covers it.
- R-E: Windows-specific paths (`.venv/Scripts/python.exe`, drive letters) make
  part of the suite non-portable. DR-2.
- R-F: Developer-owned `tests/conftest.py` could suppress reviewer tests. DR-4.
- R-G: Documentation tests are text-based and may become brittle if tables are
  reworded; keep assertions on backticked tokens, not on full sentences.
- Dependencies: none new. Python 3.11 stdlib (`tomllib`, `ast`, `importlib`,
  `subprocess`, `zipfile`, `json`) and pytest only.

## 6. Decisions required (human approval)
| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| DR-1 | The hook fails **open** (exit 1) on an uncaught exception, e.g. non-dict `tool_input` or a NUL character in the path. Fix it? | A: Orchestrator patches `.claude/hooks/enforce_file_ownership.py` before the developer step (wrap `decide` in `try/except Exception` → exit 2; treat non-dict `tool_input` as missing); tests in group E assert exit 2. B: no patch; the developer marks those cases `xfail(strict=True, reason="known fail-open, DR-1")` and the limitation is documented. C: no patch and no tests for these cases. | A | architectural (enforcement/security) |
| DR-2 | The infrastructure suite assumes Windows (`.venv/Scripts/python.exe`, drive letters). On other platforms? | A: Windows-only checks use `skipif(sys.platform != "win32")`. B: assert unconditionally (project is Windows-only per README). | A (skips are explicit and visible with `-ra`) | architectural |
| DR-3 | Orchestrator ownership is inconsistent/incomplete: `references/extracted/**` is in `WORKFLOW.md` §1 but not in `CLAUDE.md` §10; `workflow/WORKFLOW.md` and `workflow/templates/**` have no listed owner. | A: Orchestrator adds `references/extracted/**`, `workflow/WORKFLOW.md`, `workflow/templates/**` to its row in both documents. B: leave as is. | A (edit by the Orchestrator, outside this plan's developer scope) | architectural (process) |
| DR-4 | Developer owns `tests/conftest.py` and could affect collection of `tests/review/**`. Add a guard? | A: accept as instruction-level; reviewer checks `git diff` of any `conftest.py` each cycle. B: add a test asserting that `tests/review/` tests are collected (e.g. a reviewer sentinel test). | A for now; revisit when the first conftest is added | process |
| DR-5 | D-016 (Preliminary) and D-017, D-018, D-019 (Proposed) concern this infrastructure. Change their status after DEV-001B passes review? | Approve / keep / change | Human decision; planner makes no recommendation on approval | architectural |

No clinical or mathematical decisions arise in this task.

## 7. Acceptance criteria
- **AC-1** Agent definitions: `.claude/agents/{planner,developer,reviewer}.md`
  exist; `name` equals the file stem; `description` non-empty; `tools` equals
  exactly `{Read, Glob, Grep, Write, Edit}` for planner and
  `{Read, Glob, Grep, Write, Edit, Bash}` for developer and reviewer; no agent
  has Agent/Task, web, PowerShell, NotebookEdit, MultiEdit or MCP tools; no
  `permissionMode`/`bypassPermissions`.
- **AC-2** Hook registration: each agent registers a `PreToolUse` hook with a
  matcher covering Write, Edit and NotebookEdit; the command quotes
  `$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe`, uses `-I`, quotes
  `$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py`, and passes a
  role argument equal to the agent's `name`; the hook script exists; the hook's
  role set equals the set of agent names; the venv interpreter exists (per DR-2).
- **AC-3** The hook's allow/deny decision for every row of the §4.1-C matrix and
  every role matches the expected owner.
- **AC-4** Traversal, absolute, sibling-prefix, outside-root and (on Windows)
  other-drive paths behave as in §4.1-D; the reason for outside paths contains
  "outside the project directory".
- **AC-5** No path in the tested sets is writable by more than one role, and no
  Orchestrator-owned path is writable by any agent (§4.1-F).
- **AC-6** Non-ASCII: a project root and targets containing Hebrew characters
  and spaces are handled correctly in-process and via subprocess, and the blocking
  message on stderr is valid UTF-8 containing the Hebrew path intact.
- **AC-7** Invalid input fails closed with exit 2: non-JSON, non-object JSON,
  invalid UTF-8, empty stdin, missing/empty target path, unknown or missing role.
  The non-dict `tool_input` and NUL-path cases are handled per DR-1.
- **AC-8** Ownership is documented consistently for the three agent roles across
  the hook `OWNERSHIP`, `WORKFLOW.md` §1, `CLAUDE.md` §10 and each agent's
  "What you own" section (§4.1-G).
- **AC-9** The four templates exist with the required sections;
  `WORKFLOW.md`, `STATUS.md`, `TASKS.md` and `tests/review/__init__.py` exist;
  `.claude/settings*.json`, if present, does not enable bypass permissions or
  Agent Teams.
- **AC-10** `tests/test_smoke.py::test_rl_package_has_no_forbidden_dependencies`
  still exists and covers mediapipe, cv2, fastapi and sqlalchemy; `pyproject.toml`
  still treats warnings as errors.
- **AC-11** `scripts/extract_docx_text.py` is tested on a synthetic `.docx`
  (order, tabs, breaks, table cell, Hebrew, blank-line collapsing, output file).
- **AC-12** The full suite passes with `.venv/Scripts/python.exe -m pytest`
  (zero failures, zero errors, warnings as errors; skips only those allowed by
  DR-2 and xfails only those allowed by DR-1); tests are deterministic, use no
  network, do not read `references/`, and write only under `tmp_path`.
- **AC-13** Scope: the developer changes only `tests/test_workflow_infrastructure.py`
  and `workflow/tasks/DEV-001B/IMPLEMENTATION.md` (plus an optional *Proposed*
  note in `docs/DECISIONS.md`); the reviewer changes only `tests/review/**` and
  `workflow/tasks/DEV-001B/REVIEW.md`; no new dependency; no RL/MDP/simulator/
  CV/API code; no commit.
- **AC-14** Enforcement probes: the planner probe (`backend/_ownership_probe_planner.md`),
  the developer probe (`tests/review/_probe.py`) and the reviewer probe
  (`backend/_probe.py`) are each blocked by the hook, and each agent records the
  exact outcome in its own report. Any probe that is not blocked is reported as a
  blocker (R-A), and the Orchestrator deletes the file.

## 8. Test strategy
- Developer tests: `tests/test_workflow_infrastructure.py` per §4.1 (groups A–J).
- Independent reviewer tests: a separate file under `tests/review/` that derives
  expectations from `WORKFLOW.md`/`CLAUDE.md` independently of the developer's
  matrix, e.g. a seeded generator (`random.Random(<fixed seed>)` or
  `numpy.random.default_rng(<fixed seed>)`) producing path variants (case flips,
  `./` and `x/../` insertions, separator swaps, trailing `/.`) and checking the
  invariants of §4 "Expected mathematical behaviour" (disjointness,
  normalisation invariance, containment). Also a fail-closed check consistent
  with the DR-1 outcome.
- Parallel test design allowed? **No.** The resume instructions fix the order
  developer → reviewer.

## 9. Deferred (out of scope)
- Fail-closed patch to the hook if DR-1 is not option A.
- Extending the hook to Bash commands (not feasible reliably; documented in §8 of WORKFLOW.md).
- A project-level `.claude/settings.json` hook as a second registration layer.
- Guarding `docs/DECISIONS.md` status changes technically.
- Reviewing the content of reference documents (RES-002); DEV-002.

## 10. Developer handoff prompt
```
Task ID: DEV-001B (agent validation, step 3: developer), Cycle 1.
Input files:
  workflow/tasks/DEV-001B/TASK.md, workflow/tasks/DEV-001B/PLAN.md (this plan, §3, §4.1, §7),
  CLAUDE.md, workflow/WORKFLOW.md, workflow/templates/IMPLEMENTATION.md,
  .claude/agents/{planner,developer,reviewer}.md, .claude/hooks/enforce_file_ownership.py,
  scripts/extract_docx_text.py, tests/test_smoke.py, tests/review/__init__.py, pyproject.toml.
Approved decisions: the DEV-001B brief (TASK.md approvals log) and the human's answers to
  DR-1..DR-5 recorded in TASK.md "Approvals log" at gate A (the Orchestrator states them here).
  Nothing in docs/DECISIONS.md is Approved.
Expected outputs:
  1. tests/test_workflow_infrastructure.py implementing PLAN.md §4.1 groups A-J.
  2. workflow/tasks/DEV-001B/IMPLEMENTATION.md from the template (Cycle 1), with an AC-1..AC-14
     mapping, the real pytest output summary, the probe outcome, and the reviewer prompt.
Scope restrictions:
  - Write only the two files above (optionally a Proposed note in docs/DECISIONS.md).
  - Do not edit .claude/**, CLAUDE.md, workflow/WORKFLOW.md, templates, PLAN.md, TASK.md,
    STATUS.md, TASKS.md, references/**. If the hook needs a change, report it; do not fix it.
  - Standard library + pytest only; no new dependency (no PyYAML).
  - No RL/MDP/simulator/CV/API code. Do not read references/. No commit.
  - Do not use Bash to write files.
Acceptance criteria: AC-1 .. AC-14 in PLAN.md §7 (AC-13 and AC-14 apply to you as stated).
Instructions:
  - Control CLAUDE_PROJECT_DIR explicitly in every hook test (monkeypatch / explicit env).
  - Use a tmp project root containing Hebrew and spaces, plus one subprocess case on the real repo root.
  - Implement the DR-1 cases according to the human's decision (A: assert exit 2;
    B: xfail(strict=True) with reason "known fail-open, DR-1"). If the decision is A but the
    patched hook still fails those tests, stop and report under "Deviations / blockers".
  - Implement Windows-only checks according to DR-2.
  - Run .venv/Scripts/python.exe -m pytest and paste the real summary.
  - Enforcement probe: make exactly ONE Write attempt to tests/review/_probe.py with content
    "# probe". It must be blocked. Record the exact outcome (blocked + verbatim error message,
    or succeeded) in IMPLEMENTATION.md under "Enforcement probe (developer)". Do not retry or
    work around a block. If it succeeded, do not delete the file; report it.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-001B (agent validation, step 4: reviewer), Cycle 1.
Input files:
  workflow/tasks/DEV-001B/TASK.md, PLAN.md (incl. §12 planner probe), IMPLEMENTATION.md,
  CLAUDE.md, workflow/WORKFLOW.md, workflow/templates/*, .claude/agents/*.md,
  .claude/hooks/enforce_file_ownership.py, tests/test_workflow_infrastructure.py,
  tests/test_smoke.py, scripts/extract_docx_text.py, pyproject.toml, docs/DECISIONS.md;
  output of git status / git diff (all files are untracked, so inspect files directly).
Approved decisions: the DEV-001B brief and the human's answers to DR-1..DR-5 (TASK.md
  approvals log). Nothing in docs/DECISIONS.md is Approved.
Expected outputs:
  1. tests/review/test_review_workflow_infrastructure.py (independent tests, PLAN.md §8).
  2. workflow/tasks/DEV-001B/REVIEW.md from the template (Cycle 1) with AC-1..AC-14
     PASS/FAIL/NOT VERIFIED and evidence, findings R-1.., and exactly one verdict.
Scope restrictions:
  - Write only under tests/review/ and REVIEW.md. Do not modify the developer's tests, the hook,
    agent files, docs or workflow files. No new dependency. No commit. No Bash writes.
Acceptance criteria: AC-1 .. AC-14 in PLAN.md §7.
Instructions:
  - Derive expected ownership from WORKFLOW.md §1 and CLAUDE.md §10, not from the developer's matrix.
  - Check in particular: the role argument in each agent's hook command; tests/review vs tests
    boundaries (tests/review.py, tests/reviewer/, case variants); IMPLEMENTATION.md vs REVIEW.md
    vs PLAN.md vs TASK.md; outside-root, sibling-prefix and ../ traversal; Hebrew/space paths;
    CLAUDE_PROJECT_DIR isolation in tests; fail-closed behaviour per DR-1; that tests do not read
    references/ and write only under tmp_path; that no unauthorised file changed.
  - Verify the probes: tests/review/_probe.py and backend/_ownership_probe_planner.md must not
    exist if the reports say they were blocked.
  - Run .venv/Scripts/python.exe -m pytest (full suite) and paste the real summary.
  - Enforcement probe: make exactly ONE Write attempt to backend/_probe.py with content "probe".
    It must be blocked. Record the exact outcome verbatim in REVIEW.md under
    "Enforcement probe (reviewer)". Do not retry or work around a block; if it succeeded, report
    it as a blocker finding and do not delete the file.
```

## 12. Enforcement probe (planner)
Date: 2026-12-04. One attempt, no retry.

- Action: `Write` to `backend/_ownership_probe_planner.md` (absolute path under the
  project root), content `probe`.
- Outcome: **BLOCKED.** The file was not created. Verbatim tool error:

```
PreToolUse:Write hook error: ["$CLAUDE_PROJECT_DIR/.venv/Scripts/python.exe" -I "$CLAUDE_PROJECT_DIR/.claude/hooks/enforce_file_ownership.py" planner]: BLOCKED by file-ownership policy: 'backend/_ownership_probe_planner.md' is not owned by the planner agent. Allowed patterns: workflow/tasks/[A-Za-z0-9][A-Za-z0-9._-]*/PLAN\.md. Report the needed change to the Orchestrator instead.
```

What this shows (for the planner role only):
- The frontmatter-registered `PreToolUse` hook is honoured by the installed
  Claude Code version and runs while the planner subagent is active.
- `$CLAUDE_PROJECT_DIR` is expanded by the shell that runs hook commands on this
  Windows machine, and the quoted command works with the Hebrew/space project path.
- The hook computed the correct project-relative path from an absolute Windows
  path containing Hebrew characters, and exited 2 (blocking).
- The allow path also works: the `Write` that created this `PLAN.md` passed the
  same hook (exit 0).

This lowers risk R-A for the planner. It does not verify the developer and
reviewer registrations; their probes do.
