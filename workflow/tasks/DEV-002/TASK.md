# DEV-002: State and Action Space (Model A)

Author: Orchestrator · Created: 2026-12-04 · Status: DONE

## Task statement
Part of the overnight milestone "Research and Simulation Foundation" authorized by the human on 2026-12-04.

Framework-independent Python representation of the original Model A: state dimensions target_angle_level, target_zone_level, repetitions_level; seven actions KEEP, INCREASE_ANGLE, DECREASE_ANGLE, INCREASE_ZONE, DECREASE_ZONE, INCREASE_REPS, DECREASE_REPS. Immutable states, configurable difficulty levels, state validation, enumeration, stable indexing, action validation, type hints, determinism. Model B stays an experimental proposal. Simulation-only example configuration (NOT clinically approved): angles 30, 60, 90, 120, 150 degrees; angular tolerances 5, 10, 15 degrees; repetitions 3, 5, 7, 10. Do not assume clock-face angles and anatomical shoulder angles are interchangeable. Focused unit tests.

## Restrictions
- Milestone authorization (human, 2026-12-04, "Overnight Milestone - Research and Simulation Foundation"): routine, reversible engineering decisions within scope are pre-approved; gate A is delegated to the Orchestrator for those.
- NOT delegated: clinical thresholds, changes to the academic model, irreversible architectural decisions, new dependencies (beyond the standard library, NumPy and pytest). Unresolved academic or clinical items are documented as open questions; work continues with explicitly labelled **simulation-only** assumptions.
- At most 2 correction cycles. If significant issues remain, stop this task and record the reason.
- Excluded from the whole milestone: final reward function, Q-Learning, Dyna-Q, MediaPipe, OpenCV, FastAPI, database persistence, authentication, frontend, clinical treatment recommendations.
- No commits of milestone work (only the infrastructure commit was authorized). No push. Never touch `main`.
- Keep plans, code and reviews proportional; prefer meaningful tests to large test counts.
- Code and technical docs in English; owner learning material (`learning/`) in Hebrew with English technical terms.

## Inputs
- `workflow/tasks/RES-002/*`, `docs/MDP_DESIGN.md`, `docs/DECISIONS.md`, `backend/`, `tests/test_smoke.py`

## Approved decisions that apply
- Milestone authorization (2026-12-04), as summarised under Restrictions.
- D-016 to D-019 (development infrastructure). All design decisions D-001 to D-015 remain Preliminary/Proposed: treat them as the working baseline, not as approved.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-04 | Milestone brief incl. this task | Authorized | Routine reversible decisions pre-approved; academic/clinical decisions are not |
| 2026-12-04 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone authorization | Domain types in `backend.core` (difficulty.py, actions.py) and indexing in `backend/rl/spaces.py` accepted as Proposed, reversible placement. SIM example configuration only in the factory function. No clinical value approved. Open: Q-6, Q-16, decision step, angle/zone semantics, Model B, clinical limits. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-04 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-04 | PLANNING | `planner` (Opus) wrote PLAN.md (one call for DEV-002/003/004) |
| 2026-12-04 | IMPLEMENTING | Gate A delegated |
| 2026-12-04 | IN_REVIEW | `developer` (Sonnet) implemented DEV-002 and DEV-003 in one call; Orchestrator rerun: 615 passed. `reviewer` (Sonnet) delegated |
| 2026-12-04 | DONE | Reviewer Cycle 1: APPROVED, all ACs pass, minor findings only. R-1 (the boundary test's core row lacks CV/web/DB bans) folded into the DEV-004 handoff; R-2 accepted. Suite: 656 passed (incl. 41 review tests). |
