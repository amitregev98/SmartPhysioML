# Roadmap

Incremental stages. Each stage is a separate, explicitly assigned task run through
the multi-agent workflow (`workflow/WORKFLOW.md`). Do not start a stage without
authorization. The milestone order RES-002, DEV-002, DEV-003, DEV-004, EDU-001 was
scheduled by the human on 2026-12-04 (D-021, Proposed). Stages from DEV-005 are
**proposed** and may be reordered or changed with the project partner and advisor.
The live status is in `workflow/TASKS.md`.

| Stage | Title | Status |
|-------|-------|--------|
| DEV-001 | Project infrastructure | Done |
| DEV-001B | Multi-agent development infrastructure | Done (2026-12-04) |
| RES-002 | Reference document review and MDP design validation | In progress |
| DEV-002 | State and action space (Model A) | Implemented, awaiting review |
| DEV-003 | MDP transition model + simulation-only safety interface | Implemented, awaiting review |
| DEV-004 | Synthetic patient simulator + CLI demo | Implemented, awaiting review |
| EDU-001 | Owner learning and defence preparation (Hebrew) | Not started (milestone) |
| DEV-005 | Reward function (after approval of its definition) | Proposed |
| DEV-006 | Tabular Q-Learning | Proposed |
| DEV-007 | Dyna-Q | Proposed |
| DEV-008 | Simulation experiments and evaluation (Model B only if approved) | Proposed |
| DEV-009 | Motion analysis (MediaPipe Pose) | Proposed |
| DEV-010 | Backend API / frontend integration | Proposed |
| DEV-011 | System testing and final evaluation | Proposed |

## Stage descriptions

**DEV-001: Project infrastructure.** Directory layout, documentation, Git ignore
rules, minimal dependencies (NumPy, pytest), pytest configuration, smoke tests.

**DEV-001B: Multi-agent infrastructure.** Planner, Developer and Reviewer
subagents, the file-ownership hook, workflow files and templates.

**RES-002: Reference document review and MDP design validation.** Review the
specification (both versions), Tsiakas et al. (2015), the NotebookLM research and
the physiotherapist interview; update the design and research documents; separate
requirements, evidence, proposals, simulation assumptions and open questions;
prepare `ADVISOR_QUESTIONS.md`. Documentation only.

**DEV-002: State and action space (Model A).** Difficulty dimensions, levels, the
Model A state, the 7-action space, and a configuration object for every value
(simulation-only values labelled). No learning logic, no Model B code.

**DEV-003: MDP transition model + simulation-only safety interface.** Pure
deterministic transition (s, a) to s', valid-action handling, transition result
type with outcome kinds, and the safety-constraint interface with its tests
(D-022 to D-026).

**DEV-004: Synthetic patient simulator + CLI demo.** Seeded simulated patients with
latent parameters kept separate from observations, and a small command-line demo.
All parameters are simulation-only.

**EDU-001: Owner learning and defence preparation.** Learning material in Hebrew
with English technical terms, under `learning/`.

**DEV-005: Reward function.** Implemented only after its definition is approved
(EQ9 components are undefined in the spec).

**DEV-006: Tabular Q-Learning.** NumPy implementation from scratch, plus baseline
policies for comparison.

**DEV-007: Dyna-Q.** Learned model and planning steps, compared with Q-Learning.

**DEV-008: Simulation experiments and evaluation.** Q-Learning vs. Dyna-Q vs.
baselines, multiple seeds, saved results; Model B only if approved.

**DEV-009: Motion analysis.** MediaPipe Pose integration, angle extraction and
Clock Exercise repetition detection, kept separate from `backend.rl`.

**DEV-010: Backend API / frontend integration.** Technology to be agreed with the
frontend partner.

**DEV-011: System testing and final evaluation.** End-to-end tests and the final
report material.
