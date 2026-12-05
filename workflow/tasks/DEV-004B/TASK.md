# DEV-004B: Clock Exercise geometry review

Author: Orchestrator · Created: 2026-12-05 · Status: DONE

## Task statement
Part of milestone 2, authorized by the human on 2026-12-05.

Investigate clock-face target direction vs anatomical shoulder angle vs radial reach distance vs target zone (area around a target point) vs hand-to-target distance vs range of motion vs repetition completion. Review the specification and the physiotherapist interview. Do not assume a larger clock-face angle is harder, or that radial reach equals anatomical ROM. Compare representations A (current 3-D Model A), B (explicit direction + radial distance), C (direction as context, radial distance as difficulty dimension), D (other defensible interpretations). Diagrams and numerical examples. Consequences for state space, action space, transitions, simulation, reward, future MediaPipe integration and the frontend coordinate system. Preserve Model A; do not silently replace the baseline. Record open geometric/clinical questions. Recommend how to keep the RL engine independent of exercise geometry.

## Restrictions
- Milestone 2 authorization (human, 2026-12-05, "Milestone 2 - Reinforcement Learning, Engineering Journal and Owner Education"): routine, reversible engineering decisions within scope are pre-approved; gate A is delegated to the Orchestrator for those.
- NOT delegated: new clinical or academic assumptions, irreversible architectural changes, replacing the research baseline (Model A stays the explicitly experimental simulation baseline), new dependencies without justification. Open items are documented, not approved.
- At most 2 correction cycles per task. If significant issues remain, stop the task and record why; continue with independent work.
- Excluded: frontend, MediaPipe, production API, authentication, database persistence.
- No commit of milestone 2 work without final owner approval. No push. Never touch `main`.
- Focused plans and reviews; meaningful tests; preserve all existing tests.
- Code and technical docs in English; `learning/` in Hebrew with English technical terms.

## Approved decisions that apply
- D-016 to D-019 (development infrastructure). D-001 to D-015 remain Preliminary/Proposed; D-020 to D-032 remain Proposed and are the experimental simulation baseline.
- Milestone 2 authorization, as summarised above.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-05 | Milestone 2 brief incl. this task | Authorized | Routine reversible decisions pre-approved; clinical/academic assumptions are not |
| 2026-12-05 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone 2 authorization | Documentation-only plan accepted. Model A stays the experimental baseline. D-033 Proposed. Geometric/clinical questions Q-17..Q-21, A-10..A-12, P-10..P-15 stay open. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-05 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-05 | PLANNING | `planner` (Opus) wrote PLAN.md (one call for DEV-004B and DEV-005) |
| 2026-12-05 | IMPLEMENTING | Gate A delegated; `developer` (Sonnet) delegated (DEV-004B first, then DEV-005) |
| 2026-12-05 | IN_REVIEW | Developer done; Orchestrator rerun 1012 passed, milestone-1 demo output byte-identical. `reviewer` (Opus) delegated |
| 2026-12-05 | DONE | Reviewer Cycle 1: APPROVED, all ACs pass. R-1 (diagram B shows 7 actions instead of 9) and R-2 (label the interview interpretation [PROP]) are carried into the DEV-006/007 developer handoff; R-3/R-4 are notes. Suite: 1053 passed. |
