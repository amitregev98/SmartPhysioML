# EDU-003: Owner education and development journal (Phase 9)

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 9. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Hebrew teaching material on the actual implementation: the 11 topics of the brief, verified practical exercises (each with purpose, files, exact command, parameters, expected behaviour, explanation, restore steps; commands executed before being called verified), a code walkthrough tracing observation → session manager → validation → safety → reward → agent update → difficulty → persistence → next session with verified excerpts, journal entries for every milestone-3 task (and journal validation covering QA entries), and selective updates of CURRENT_STATE, START_HERE, CODE_MAP, DATA_FLOW, ALGORITHM_GUIDE, HANDS_ON_GUIDE, EXPERIMENTS_GUIDE, DEFENSE_QUESTIONS, DESIGN_DECISIONS, GLOSSARY.

## Scope
- In scope: the PHASE 9 requirements and deliverables of the brief.
- Out of scope: everything listed as not authorised in the brief (frontend, camera, MediaPipe, HTTP/REST API, auth, database, cloud, clinical decisions, the partner's code, Milestone 4).

## Restrictions
- Milestone 3 brief (verbatim in `workflow/tasks/QA-002/TASK.md`, appendix) governs; this file summarises the phase that applies.
- Branch `backend-development` only. No commit, push, merge, PR, force-push, history rewrite or branch deletion. Never touch `main` or the partner's `smartphysio-app` branch. Do not modify or stage `.codex/` or `AGENTS.md`.
- File ownership per CLAUDE.md §10 and the PreToolUse hook; no Bash writes that bypass it.
- Do not change the existing default reward, Q-Learning, Dyna-Q (incl. n=0 ≡ Q-Learning), masking, safety, simulator, seeds or the recorded milestone-2 results. A behavioural change to any of them is documented and deferred to the owner.
- No invented clinical thresholds, citations or clinical recommendations; all values are `[SIM]` / experimental; decisions stay Proposed.
- No new runtime dependency, no paid or external service, no real patient data, no secrets or personal paths.
- At most two correction cycles; if still blocked, record the blocker and continue with independent tasks.
- Working-tree-coupled test: `learning/CURRENT_STATE.md` must name the basename of every path in `git status --porcelain` before a full-suite run is reported green.

## Inputs
- `learning/`, all milestone-3 task records and outputs.

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
