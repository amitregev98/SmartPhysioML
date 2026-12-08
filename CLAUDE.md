# CLAUDE.md — Persistent Development Instructions

These instructions apply to every development session on this repository.

## 1. Project objectives and scope

**Adaptive Shoulder Rehabilitation** is a final-year Software Engineering project.
A camera with MediaPipe Pose monitors shoulder rehabilitation exercises based on
the **Clock Exercise**. An adaptive mechanism based on a Markov Decision Process
(MDP) and **Dyna-Q** adjusts exercise difficulty to each patient's performance.

This repository's owner is responsible for: backend, reinforcement learning,
motion analysis, simulation, performance evaluation and system testing.
The frontend is developed separately by the project partner; its technology is
not yet chosen.

This is a **research prototype**. It is not a medical device and must not be
used to make clinical decisions.

## 2. Sources of truth

1. `references/project_specification.docx` is the **primary** requirements source.
2. `references/notebooklm_mdp_research.txt` contains **recommendations**, not all
   approved. Treat them as proposals.
3. `docs/DECISIONS.md` records which decisions are approved and which are proposals.
4. `references/tsiakas_2015.pdf` is cited by the specification (Tsiakas et al., 2015).

Agents cannot read `.docx` directly. Use the git-ignored text copy
`references/extracted/project_specification.txt`, and regenerate it with
`.venv/Scripts/python.exe -I scripts/extract_docx_text.py references/project_specification.docx references/extracted/project_specification.txt`
whenever the specification changes.

Never silently replace a requirement with an assumption. If a document cannot
be read, say so explicitly. Reference documents are not committed (see `.gitignore`).

## 3. Architecture principles

- Python backend, independent of any frontend framework.
- Tabular Q-Learning and Dyna-Q, implemented from scratch with NumPy where
  appropriate (no RL libraries).
- Develop and test the algorithm against **simulated patients** before
  integrating real camera input.
- Difficulty adaptation happens **at the end of each set** (preliminary).
- Two experimental state representations (see `docs/MDP_DESIGN.md`):
  - Model A: angle, target zone size, repetitions.
  - Model B: Model A + fatigue/performance proxy (pending academic approval).
- Each action changes **one** difficulty dimension by **one** level, or keeps
  the current difficulty.
- **Safety constraints are independent** of the learning agent and always have
  the final say over any action the agent proposes.

**Do not modify the approved architecture without explicit authorization.**
Propose changes in `docs/DECISIONS.md` as *Proposed* and wait for approval.

## 4. Separation of concerns

| Package               | Responsibility                       | Must NOT depend on                          |
|-----------------------|--------------------------------------|---------------------------------------------|
| `backend.core`        | Domain types, configuration          | RL, CV, API, storage                        |
| `backend.rl`          | MDP, Q-Learning, Dyna-Q              | MediaPipe/OpenCV, FastAPI, databases, frontend |
| `backend.simulation`  | Simulated patients                   | CV, API, storage, frontend                  |

Future packages (motion analysis, API, persistence) are added only when a task
requires them, and must depend on `core`/`rl` — never the other way round.
`tests/test_smoke.py` enforces that `backend.rl` imports no forbidden library.

## 5. Coding conventions

- Python 3.11. English for all source code, comments, docstrings and technical docs.
- PEP 8 naming; type hints on all public functions; docstrings on public modules,
  classes and functions.
- No magic numbers for clinical or difficulty values: everything goes through
  explicit, documented configuration.
- Pure, deterministic functions where possible. All randomness takes an explicit
  seed or `numpy.random.Generator` so experiments are reproducible.
- Small modules, explicit dependencies, no global mutable state.
- Add a dependency only when a task needs it; pin it in `requirements.txt`,
  declare it in `pyproject.toml`, and justify it in `docs/DECISIONS.md`.

## 6. Testing requirements

- Framework: pytest, configured in `pyproject.toml`.
- Run with the existing venv: `.venv\Scripts\python.exe -m pytest`
- Every new feature ships with unit tests; bugs get a regression test.
- RL tests use fixed seeds and check properties (e.g. valid actions, Q-table
  shape, safety constraints never violated) rather than fragile exact values.
- Safety constraints require dedicated tests, including boundary cases.
- Warnings are treated as errors.
- All tests must pass before a task is reported as complete.

## 7. Documentation requirements

- Update `docs/` whenever a design changes:
  - `MDP_DESIGN.md` — mathematical model and open questions.
  - `RESEARCH_NOTES.md` — findings, assumptions, limitations.
  - `ROADMAP.md` — development stages and status.
  - `DECISIONS.md` — decision log (Approved / Preliminary / Proposed / Rejected).
- **Explain significant engineering decisions** (context, alternatives, rationale)
  in `docs/DECISIONS.md`.
- **Owner learning material** (`learning/`, Hebrew with English technical terms)
  must be updated after each significant milestone so the project owner can
  explain the implementation, architecture and decisions in the project defence.
- **Development journal** (`learning/DEVELOPMENT_JOURNAL.md`) must gain an entry
  after every significant development task: what existed before, the problem,
  the design, files changed, why, alternatives, connections, data flow, how to
  run it, tests, limitations, where work stopped and what comes next. Never
  fabricate dates or rationales; mark unknown ones as unknown.
- **Current state** (`learning/CURRENT_STATE.md`) must be updated at the end of
  each task so a new session can resume from files alone.

## 8. Clinical safety limitations

- **All clinical thresholds and difficulty values require validation** by a
  qualified professional and must remain configurable.
- **Simulation parameters are not clinically approved settings.** Never present
  them as such.
- **Do not invent clinical thresholds.** Unknown values are marked
  `TBD — requires validation`.
- **Do not invent academic references.** Cite only sources that actually exist
  in `references/` or that the user provides.

## 9. Working rules

- **Do not implement features outside the current task.** Stop when the task is
  done; do not start the next one automatically.
- Do not delete or overwrite reference documents.
- Do not make changes outside this project directory.
- Do not recreate the virtual environment.
- Do not commit or push unless explicitly asked.
- At the end of a task, report: files changed, dependencies, test results,
  git status, decisions, open questions, and errors or limitations.

## 10. Multi-agent workflow

Full procedure: `workflow/WORKFLOW.md`. The main session is the **Orchestrator**.
It delegates real work with the Agent tool to three subagents in
`.claude/agents/`, and does not simulate their roles itself.

| Agent | Role | Writes only |
|-------|------|-------------|
| `planner` | Requirements, risks, plan, acceptance criteria, handoff prompts. No shell. | `workflow/tasks/<ID>/PLAN.md` |
| `developer` | Implements the approved scope, writes tests, runs them | `backend/**`, `tests/**` (not `tests/review/`), `experiments/**`, `scripts/**`, `docs/**`, `learning/**` (not `learning/MORNING_REPORT.md`), `README.md`, `requirements.txt`, `pyproject.toml`, `workflow/tasks/<ID>/IMPLEMENTATION.md` |
| `reviewer` | Independent verification, independent tests, verdict `APPROVED` / `CHANGES_REQUIRED` / `BLOCKED` | `tests/review/**`, `workflow/tasks/<ID>/REVIEW.md` |
| Orchestrator | Status, task records, approvals | `workflow/STATUS.md`, `workflow/TASKS.md`, `workflow/tasks/<ID>/TASK.md`, `workflow/WORKFLOW.md`, `workflow/templates/**`, `CLAUDE.md`, `.claude/**`, approval status in `docs/DECISIONS.md`, `references/extracted/**`, `learning/MORNING_REPORT.md` |

- **Loop:** plan → approval gate → implement → review → up to 3 correction
  cycles → stop if still unresolved → update status → consolidated report.
- **Handoffs** always include: task ID, input files, approved decisions, expected
  outputs, scope restrictions, acceptance criteria, specific instructions.
- **Approval gates (human):** unresolved architectural, mathematical or clinical
  decisions; new dependencies; any commit or push.
- **Ownership:** one agent edits a file at a time. Agents never overwrite another
  agent's report. IMPLEMENTATION.md and REVIEW.md gain one "Cycle N" section per
  cycle, and earlier findings are kept.
- **Enforcement:** tool allowlists and a PreToolUse hook
  (`.claude/hooks/enforce_file_ownership.py`) block agents' Write/Edit outside
  their ownership. Bash writes and the main session are **not** technically
  restricted (see WORKFLOW.md §8). No bypass-permission modes, no Agent Teams,
  no orchestration frameworks.
- **Testing:** the Developer and Reviewer each run the full suite with
  `.venv/Scripts/python.exe -m pytest`. The Orchestrator reruns it before
  closing a task.
- **Resuming:** read `workflow/STATUS.md`, then `workflow/tasks/<ID>/` in the order
  TASK → PLAN → IMPLEMENTATION → REVIEW. Compare with `git status` / `git diff`,
  then continue from the matching step (WORKFLOW.md §7).
