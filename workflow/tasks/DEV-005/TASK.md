# DEV-005: Experimental reward function

Author: Orchestrator · Created: 2026-12-05 · Status: DONE

## Task statement
Part of milestone 2, authorized by the human on 2026-12-05.

Configurable, independently testable reward module following the spec components (accuracy, movement quality, time, completion, quit penalty). Investigate optimal-challenge shaping. Distinguish measured performance, simulated observations, inferred effort, and pain/fatigue (not reliably inferable from camera). Accurate movement is not proof that the exercise is too easy; not every early termination means excessive difficulty. Explicit per-component breakdown; configurable weights, thresholds, normalization; simulation-only values. Safety stays an independent constraint. Numerical stability, invalid observations, missing data. Review and, if a focused safe fix exists, fix the simulator overflow (DEV-004 review R-1). Document formulas and justification; numerical examples and reward curves; boundary, extreme, normalization and termination tests.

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
| 2026-12-05 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone 2 authorization | New package `backend/reward/` accepted as Proposed (D-034). All weights and thresholds [SIM]. RD-1 (training reward configuration): routine experimental choice, so DEV-008 reports shaping OFF and ON side by side. RD-2 (what defines 'too easy'): NOT decided, open for advisor/physiotherapist (A-13, P-16). The planner's finding that the default reward favours the easiest settings under the simulator is to be reported, not tuned. R-1 overflow fix: fail-loudly checks, byte-identical outputs for existing profiles. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-05 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-05 | PLANNING | `planner` (Opus) wrote PLAN.md (one call for DEV-004B and DEV-005) |
| 2026-12-05 | IMPLEMENTING | Gate A delegated; `developer` (Sonnet) delegated (DEV-004B first, then DEV-005) |
| 2026-12-05 | IN_REVIEW | Developer done; Orchestrator rerun 1012 passed, milestone-1 demo output byte-identical. `reviewer` (Opus) delegated |
| 2026-12-05 | DONE | Reviewer Cycle 1: APPROVED, all ACs pass. R-1 (OverflowError on huge ints), R-2 (document the guard's behaviour change for absurd profiles) and R-3 (noise caveat for `advanced`) are carried into the DEV-006/007 developer handoff; R-4 (.codex/AGENTS.md) is left to the owner; R-5 is cosmetic. Suite: 1053 passed. |
