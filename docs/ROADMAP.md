# Roadmap

Incremental stages. Each stage is a separate, explicitly assigned task run through
the multi-agent workflow (`workflow/WORKFLOW.md`). Do not start a stage without
authorization. The sequence DEV-001 → DEV-001B → RES-002 → DEV-002 is fixed.
Stages after DEV-002 are **proposed** and may be reordered or changed with the
project partner and advisor. The live status is in `workflow/TASKS.md`.

| Stage | Title | Status |
|-------|-------|--------|
| DEV-001 | Project infrastructure | Done |
| DEV-001B | Multi-agent development infrastructure | Done (2026-12-04) |
| RES-002 | Reference document review and MDP design validation | Not started |
| DEV-002 | State and Action Space implementation | Not started |
| DEV-003 | Safety layer and set-to-set transitions | Proposed |
| DEV-004 | Reward function (per approved definition) | Proposed |
| DEV-005 | Simulated patient | Proposed |
| DEV-006 | Tabular Q-Learning | Proposed |
| DEV-007 | Dyna-Q | Proposed |
| DEV-008 | Simulation experiments and evaluation | Proposed |
| DEV-009 | Motion analysis (MediaPipe Pose) | Proposed |
| DEV-010 | Backend API / frontend integration | Proposed |
| DEV-011 | System testing and final evaluation | Proposed |

## Stage descriptions

**DEV-001: Project infrastructure.** Directory layout, documentation, Git
ignore rules, minimal dependencies (NumPy, pytest), pytest configuration and
smoke tests.

**DEV-001B: Multi-agent infrastructure.** Planner, Developer and Reviewer
subagents, the file-ownership hook, workflow files and templates, orchestration
rules.

**RES-002: Reference document review and MDP design validation.** Read the
project specification, the NotebookLM research and Tsiakas et al. (2015).
Update `MDP_DESIGN.md`, `RESEARCH_NOTES.md` and `DECISIONS.md`. Separate
approved requirements from proposals, and resolve or escalate the open
questions (Q-1 to Q-10).

**DEV-002: State and Action Space implementation.** Difficulty dimensions,
levels, Model A (and Model B if approved) state representations, the 7-action
space, and configuration for every value that needs validation. No learning
logic.

**DEV-003: Safety layer and transitions.** An independent safety layer with
complete tests, and state transitions between sets.

**DEV-004: Reward function.** As defined and approved in RES-002 or later.

**DEV-005: Simulated patient.** Configurable, seeded patient models (e.g.
different abilities and fatigue profiles). Parameters are engineering
assumptions.

**DEV-006: Tabular Q-Learning.** NumPy implementation from scratch, plus a
baseline policy for comparison.

**DEV-007: Dyna-Q.** Learned model and planning steps, compared with Q-Learning.

**DEV-008: Simulation experiments and evaluation.** Model A vs. Model B,
Q-Learning vs. Dyna-Q vs. baselines, multiple seeds, saved results.

**DEV-009: Motion analysis.** MediaPipe Pose integration, angle extraction and
Clock Exercise repetition detection, kept separate from `backend.rl`.

**DEV-010: Backend API / frontend integration.** API technology to be agreed
with the frontend partner.

**DEV-011: System testing and final evaluation.** End-to-end tests and the final
report material.
