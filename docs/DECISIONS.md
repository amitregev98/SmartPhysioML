# Decision Log

Status values:

- **Approved:** confirmed by the project specification or by the advisor/partner.
- **Preliminary:** given as an engineering decision in the task brief; still to
  be checked against the specification.
- **Proposed:** suggested, not yet approved.
- **Rejected / Superseded:** kept for traceability.

> At DEV-001 the project specification was not available in `references/`.
> So no design decision is marked **Approved**. All decisions from the task brief
> are **Preliminary** until checked against the specification (DEV-002). The only
> Approved entries are the development-infrastructure decisions D-016 to D-019.

| ID | Decision | Status | Source |
|----|----------|--------|--------|
| D-001 | Python backend, independent of any frontend framework | Preliminary | DEV-001 brief |
| D-002 | Tabular Q-Learning and Dyna-Q | Preliminary | DEV-001 brief |
| D-003 | Implement RL from scratch with NumPy (no RL libraries) | Preliminary | DEV-001 brief |
| D-004 | Develop and test against simulated patients before camera input | Preliminary | DEV-001 brief |
| D-005 | `backend.rl` independent of MediaPipe, FastAPI, databases and frontend | Preliminary | DEV-001 brief |
| D-006 | Adapt difficulty at the end of each set | Preliminary | DEV-001 brief |
| D-007 | State Model A: angle, target zone size, repetitions | Preliminary | DEV-001 brief |
| D-008 | State Model B: Model A + fatigue/performance proxy | **Proposed** (pending academic approval) | DEV-001 brief |
| D-009 | Actions change one dimension by one level, or keep | Preliminary | DEV-001 brief |
| D-010 | Independent safety constraints with final say over agent actions | Preliminary | DEV-001 brief |
| D-011 | All clinical thresholds and difficulty values configurable; none treated as clinically approved | Preliminary | DEV-001 brief |
| D-012 | Minimal initial dependencies: NumPy and pytest only | Preliminary | DEV-001 brief |
| D-013 | Exact dependency pins in `requirements.txt`, compatible ranges in `pyproject.toml` | Proposed | DEV-001 implementation |
| D-014 | Reference documents, results, patient data and recordings excluded from Git | Proposed | DEV-001 implementation |
| D-015 | pytest treats warnings as errors; smoke test enforces RL import isolation | Proposed | DEV-001 implementation |
| D-016 | Multi-agent workflow: Orchestrator plus planner, developer and reviewer subagents, with human approval gates and at most 3 correction cycles | **Approved** (development infrastructure only) | DEV-001B brief; project owner, 2026-12-04 |
| D-017 | File ownership enforced by tool allowlists and a PreToolUse hook (Write/Edit only) | **Approved** (development infrastructure only, with the documented limitations) | DEV-001B implementation; project owner, 2026-12-04 |
| D-018 | Planner has no shell; the specification is read through a git-ignored text extraction | **Approved** (development infrastructure only) | DEV-001B implementation; project owner, 2026-12-04 |
| D-019 | Independent reviewer tests live in `tests/review/` and run with the normal suite | **Approved** (development infrastructure only) | DEV-001B implementation; project owner, 2026-12-04 |

> D-016 to D-019 were approved by the project owner when DEV-001B closed
> (2026-12-04), after the reviewer's verdict was APPROVED. They cover the
> **development infrastructure only**: they say nothing about the
> rehabilitation, MDP, RL or clinical design, and all limitations documented
> below and in `workflow/WORKFLOW.md` §8 still apply. Every other decision keeps
> its status above.

## Rationale for engineering decisions made in DEV-001

### D-013: Dependency pinning
- **Context:** results must be reproducible for academic evaluation.
- **Decision:** `requirements.txt` pins the exact versions verified in `.venv`
  (numpy 2.4.6, pytest 9.2.0). `pyproject.toml` declares compatible ranges
  (`numpy>=2.4,<3`, `pytest>=9.2,<10` as the `dev` extra) so the package metadata
  stays flexible.
- **Alternative:** ranges only. Rejected because installs would not be
  reproducible.

### D-014: Git exclusions
- **Context:** the project will handle patient data and camera recordings, and
  the reference documents may not be publishable.
- **Decision:** ignore `references/*`, `results/*`, data/recording folders and
  common media/array formats. Keep only `.gitkeep` placeholders so the folder
  layout is visible.
- **Consequence:** reference documents must be shared outside Git. To publish one
  with permission, force-add it (`git add -f`) on purpose.
- **Trade-off:** `*.npy`/`*.npz`/`*.pkl` are ignored everywhere. If a small fixture
  of that type is ever needed in `tests/`, add an explicit exception.

### D-015: Test strictness and architectural guard
- **Context:** D-005 requires RL isolation; numerical code can hide problems
  behind warnings (e.g. NumPy runtime warnings).
- **Decision:** `filterwarnings = ["error"]`, `--strict-markers`, `--strict-config`.
  A smoke test checks that importing `backend.rl` does not load MediaPipe,
  OpenCV, FastAPI, Starlette or SQLAlchemy.
- **Limitation:** the guard only checks package import time. Later tasks should
  extend it to each RL module.

## Rationale for engineering decisions made in DEV-001B

### D-017: Enforcing file ownership
- **Context:** the brief requires per-agent file ownership and says Markdown
  instructions alone are not enforceable.
- **Decision:** each agent has a `tools:` allowlist. Its frontmatter registers a
  `PreToolUse` hook that runs `.claude/hooks/enforce_file_ownership.py <role>`
  before every Write/Edit/NotebookEdit, and blocks (exit 2) any path outside the
  role's patterns or outside the project.
- **Alternatives:** separate git worktrees per agent (heavier, and it complicates
  review of one working tree); instructions only (not enforceable).
- **Fail-closed behaviour (DR-1, DEV-001B):** once the hook runs, it blocks
  (exit 2) on anything it cannot interpret: invalid UTF-8 or JSON, a non-object
  payload or `tool_input`, a missing, non-string or empty path, a NUL character
  in the path, an invalid project root, an unknown or missing role, and any
  unexpected exception while reading, deciding or reporting (for example,
  `RecursionError` on deeply nested JSON). It exits 0 only when the path matches
  the role's ownership patterns.
- **Limitations (accepted):**
  - If the hook cannot start at all (`.venv` missing, `$CLAUDE_PROJECT_DIR` not
    expanded, a syntax error in the script), Claude Code treats the error as
    non-blocking and the write proceeds. The infrastructure tests check that
    the interpreter and the script exist where the frontmatter expects them.
  - It guards only Write/Edit/NotebookEdit. Bash can still write files
    (Developer and Reviewer need Bash to run tests).
  - The main session (Orchestrator) is not restricted.
  - `except Exception` does not catch `KeyboardInterrupt` or `SystemExit`
    (outside interruption, not input).
  - Instruction-level only: the Developer could technically change decision
    statuses in `docs/DECISIONS.md` or add a `conftest.py` that affects
    `tests/review/`. The Reviewer checks both every cycle.
  - Known minor findings from the DEV-001B review: on Windows, `\\?\`
    extended-length paths are blocked with an inaccurate reason (R-2). The
    Developer may write an NTFS alternate data stream on the `tests/review`
    directory itself, such as `tests/review:x.py`, which creates no file inside
    it (R-3).
  - See `workflow/WORKFLOW.md` §8.

### D-018: Planner without a shell
- **Context:** a shell would let the Planner modify files outside the hook's
  reach, and the Read tool cannot open `.docx`.
- **Decision:** the Planner gets only Read/Glob/Grep/Write/Edit. The Orchestrator
  generates `references/extracted/project_specification.txt` with
  `scripts/extract_docx_text.py` (standard library only, git-ignored output).
- **Trade-off:** the Planner cannot run `git diff`. The Orchestrator passes Git
  context in the handoff when it is relevant. Images and equation objects in the
  specification are not extracted.

### D-019: Location of reviewer tests
- **Decision:** `tests/review/` is owned by the Reviewer and collected by the
  normal pytest run, so independent tests keep guarding against regressions in
  later tasks.
