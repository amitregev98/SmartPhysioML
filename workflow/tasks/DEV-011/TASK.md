# DEV-011: Patient personalization (Phase 5)

> **INT-001 renumbering note (2026-12-20):** Reserved D-050 in this task becomes **D-066**. Main already uses D-046..D-061 for different (web-app) decisions; this record is historical and its IDs are left as written.

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 5. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Backend abstraction for separate RL state per synthetic patient with opaque identifiers (no names, records or PII): identifier, algorithm instance, current difficulty, learning config, checkpoint reference, session history, observable performance summaries, progress metrics, model version. Create, load, resume, isolate, explicit reset, documented cold-start defaults. No diagnosis-based personalization, no population transfer, no hidden simulator variables in the real-world-facing interface. Acceptance per the brief (identical start, divergent Q-tables, A does not modify B, save/load isolation, safe failure, safety independent of learned preferences).

## Scope
- In scope: the PHASE 5 requirements and deliverables of the brief.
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
- DEV-010 outputs, `backend/simulation/`, `backend/training/`, `backend/safety/`.

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |
| 2026-12-06 | PLAN.md rev 1 gate | Orchestrator (routine, reversible; brief authorises per-patient contexts) | Plan accepted. P-1..P-10 accepted as recommended, recorded Proposed under D-050. P-5: default cold-start algorithm Dyna-Q (the specification's named method), with its parameters taken from the existing experiment configuration (labelled [SIM], not clinical); Q-Learning selectable. No default checkpoint root in code, so no .gitignore change. Implementation starts after DEV-010 is implemented and approved; the developer adapts names to the real DEV-010 code. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
| 2026-12-06 | PLAN APPROVED | Waiting for DEV-010 |
