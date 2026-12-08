# Multi-Agent Development Workflow

This workflow applies to every development task after DEV-001B. The main
Claude Code session is the **Orchestrator**. It delegates work to three custom
subagents defined in `.claude/agents/` using the Agent tool. It does not act out
their roles itself.

## 1. Roles

| Role | Definition | Tools | Owns (may write) |
|------|-----------|-------|------------------|
| Orchestrator | main session | all (normal permissions) | `workflow/STATUS.md`, `workflow/TASKS.md`, `workflow/tasks/<ID>/TASK.md`, `workflow/WORKFLOW.md`, `workflow/templates/**`, `CLAUDE.md`, `.claude/**`, approval status in `docs/DECISIONS.md`, `references/extracted/**`, `learning/MORNING_REPORT.md` |
| Planner | `.claude/agents/planner.md` | Read, Glob, Grep, Write, Edit (no shell) | `workflow/tasks/<ID>/PLAN.md` |
| Developer | `.claude/agents/developer.md` | Read, Glob, Grep, Write, Edit, Bash | `backend/**`, `tests/**` except `tests/review/**`, `experiments/**`, `scripts/**`, `docs/**`, `learning/**` except `learning/MORNING_REPORT.md`, `README.md`, `requirements.txt`, `pyproject.toml`, `workflow/tasks/<ID>/IMPLEMENTATION.md` |
| Reviewer | `.claude/agents/reviewer.md` | Read, Glob, Grep, Write, Edit, Bash | `tests/review/**`, `workflow/tasks/<ID>/REVIEW.md` |

The human (project owner) approves decisions, plans and commits.

## 2. Per-task artifacts

Each task has its own directory `workflow/tasks/<TASK-ID>/`:

| File | Author | Content |
|------|--------|---------|
| `TASK.md` | Orchestrator | Task statement, scope, restrictions, approvals log |
| `PLAN.md` | Planner | Analysis, plan, acceptance criteria, decisions required, handoff prompts |
| `IMPLEMENTATION.md` | Developer | Changes, test results, AC mapping, deviations, reviewer prompt (one section per cycle) |
| `REVIEW.md` | Reviewer | Findings, AC verification, verdict, correction instructions (one section per cycle) |

Templates are in `workflow/templates/`. Each author creates their own file
from the template. No agent pre-fills another agent's file.

## 3. Orchestration procedure

1. **Read** `workflow/STATUS.md`, `workflow/TASKS.md` and the user's task
   statement. Create `workflow/tasks/<ID>/TASK.md`. Set the task to `PLANNING`.
   If the specification changed, regenerate
   `references/extracted/project_specification.txt` with
   `scripts/extract_docx_text.py`.
2. **Delegate planning** to `planner` with a full handoff (section 4).
3. **Save the plan**: check that the Planner wrote `PLAN.md` with acceptance
   criteria and handoff prompts.
4. **Approval gate A.** Show the human the plan summary and every
   *Decision required* item (architectural, mathematical, clinical). Wait for
   approval. Record the answers in `TASK.md` → "Approvals log". If a decision is
   rejected, return to step 2 with the feedback. Set `APPROVED_FOR_IMPLEMENTATION`.
5. **Delegate implementation** to `developer` (handoff = the plan's Developer
   prompt + section 4 fields). Set `IMPLEMENTING`.
6. **Optional parallel test design.** The `reviewer` may write independent
   tests in `tests/review/` at the same time **only if** the plan lists
   disjoint file ownership. Otherwise the review runs after implementation.
7. **Delegate review** to `reviewer` after the Developer finishes (handoff =
   the plan's Reviewer prompt + the Developer's reviewer prompt). Set `IN_REVIEW`.
8. **Correction cycle.** On `CHANGES_REQUIRED`, send the Reviewer's correction
   instructions to the `developer`, then review again. Each cycle adds a
   "Cycle N" section to IMPLEMENTATION.md and REVIEW.md.
9. **At most three correction cycles** (that is, up to four reviews in total).
10. **Stop** when the verdict is `BLOCKED`, or still `CHANGES_REQUIRED` after
    cycle 3. Set `BLOCKED` and report to the human. Do not keep looping.
11. **Close.** On `APPROVED`, run the full test suite yourself. Then update
    `workflow/STATUS.md` and `workflow/TASKS.md`, and give the human one
    consolidated report.
12. **Approval gate B.** Ask the human before any `git commit` or `git push`.
    Never commit automatically.

Agents run one at a time, except for step 6. The Orchestrator never edits a
file while an agent that owns it is running.

## 4. Handoff contents (mandatory)

Every delegation prompt includes:

- **Task ID**
- **Relevant input files** (paths)
- **Approved decisions** (IDs from `docs/DECISIONS.md` and the approvals log)
- **Expected outputs** (files to create or change, format)
- **Scope restrictions** (what not to touch or implement)
- **Acceptance criteria** (AC IDs or full text)
- **Specific instructions** for the receiving agent (cycle number, earlier
  findings to address, etc.)

Subagents start without this conversation's context. The handoff and the files
it lists are all they know.

## 5. Approval gates

Human approval is required for:
- architectural changes, or anything that contradicts `docs/DECISIONS.md`;
- mathematical model choices (state, action and reward definitions, update rules,
  hyperparameter policies) that are not already approved;
- any clinical threshold, difficulty value or patient-safety rule;
- adding dependencies;
- commits and pushes.

Agents propose; only the human approves. The Orchestrator records approvals and
changes decision status in `docs/DECISIONS.md`.

## 6. Status values

`NOT_STARTED` → `PLANNING` → `AWAITING_APPROVAL` → `APPROVED_FOR_IMPLEMENTATION`
→ `IMPLEMENTING` → `IN_REVIEW` → (`CHANGES_REQUIRED` → `IMPLEMENTING` …) →
`DONE`, or `BLOCKED` at any point.

## 7. Resuming an interrupted task

1. Read `workflow/STATUS.md` to find the active task and its status.
2. Read `workflow/tasks/<ID>/` in order: TASK → PLAN → IMPLEMENTATION → REVIEW.
   The last completed section shows where work stopped.
3. Check the working tree (`git status`, `git diff`) against IMPLEMENTATION.md.
   Report any unexplained changes to the human before continuing.
4. Continue from the step in section 3 that matches the status. Pass the
   existing artifacts in the next handoff. Never restart a task from scratch
   without the human's agreement.

## 8. Enforcement: what is technically enforced and what is not

**Enforced by Claude Code:**
- `tools:` in each agent's frontmatter is an allowlist. The Planner has no
  Bash/PowerShell, web or MCP tools. No agent can spawn other agents.
- A `PreToolUse` hook (`.claude/hooks/enforce_file_ownership.py`) runs before
  every Write/Edit/NotebookEdit by an agent. It blocks paths outside that
  agent's ownership and outside the project directory.
- Claude Code's normal permission system still applies to every tool call.
  This workflow does not enable `bypassPermissions` or any broader mode.

**Not enforced (instruction-level only):**
- Bash can write files. The Developer and Reviewer are told not to, and their
  Bash calls go through normal permission checks, but the hook does not cover
  Bash.
- The Orchestrator (main session) is not restricted by the hook.
- "Append a new cycle, do not delete history" cannot be enforced technically;
  check it with `git diff`.
- Once the hook runs, it fails closed (DR-1, DEV-001B): malformed or unexpected
  input and any internal error exit with code 2, so the write is blocked.
  But if the hook cannot execute at all (for example, `.venv` missing,
  `$CLAUDE_PROJECT_DIR` not expanded, or a syntax error in the hook script),
  Claude Code treats the error as non-blocking and the write proceeds. Keep `.venv` intact, and
  `tests/test_workflow_infrastructure.py` checks the hook's behaviour.
- Agent definitions load when the session starts. After you edit
  `.claude/agents/*.md`, restart the session or run `/agents` to reload them.
