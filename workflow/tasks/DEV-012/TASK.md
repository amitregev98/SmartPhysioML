# DEV-012: Session management and longitudinal progress (Phase 6)

> **INT-001 renumbering note (2026-12-20):** Reserved D-051 in this task becomes **D-067**. Main already uses D-046..D-061 for different (web-app) decisions; this record is historical and its IDs are left as written.

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 6. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Backend session lifecycle reusing existing episode, transition, training and evaluation code: start a synthetic session, load learning state, record a completed set, validate observations, compute the configured reward, apply safety, run the permitted learning update, record proposed and executed actions, track session metrics, finish or truncate, save, resume. Explicit handling of duplicate submissions and invalid transitions; no double updates; defined post-termination behaviour; no fabricated observations. Descriptive non-clinical progress metrics that separate observed performance from difficulty. Required tests per the brief.

## Scope
- In scope: the PHASE 6 requirements and deliverables of the brief.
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
- DEV-010 and DEV-011 outputs, `backend/rl/episode.py`, `backend/training/`, `backend/safety/`, `backend/reward/`.

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |
| 2026-12-07 | PLAN.md rev 1 gate | Orchestrator (routine, reversible; brief requires reuse of the existing episode/runner logic) | Plan accepted. D-051-A extraction of backend/training/steps.py accepted, guarded by the golden test AND byte-identical experiment outputs vs the scratchpad m3_before baseline (demo, reward_curves, train_agent q-learning/dyna-q seed 2026, run_experiments --quick seed 2026; timing.csv and wall-clock lines excluded); any difference means revert and report. D-051-B default INITIAL (matches milestone-2 episodes), CARRY_OVER available as a configurable experimental option. D-051-C journaled recovery (detect-only fallback). D-051-D..H as recommended. All recorded Proposed under D-051; no clinical decision (safety_stop is a caller flag, no stopping rule approved). Implementation after DEV-010 and DEV-011 are implemented and approved. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
| 2026-12-07 | PLAN APPROVED | Waiting for DEV-010 and DEV-011 |
