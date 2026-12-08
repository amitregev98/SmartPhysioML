# DEV-006: Tabular Q-Learning baseline

Author: Orchestrator · Created: 2026-12-05 · Status: DONE

## Task statement
Part of milestone 2, authorized by the human on 2026-12-05.

Readable tabular Q-Learning from first principles on the existing state/action interfaces: Q-table init, configurable alpha, gamma, epsilon-greedy, reproducible seeds, valid-action masking, correct TD update, terminal handling, explicit truncation handling, proposed vs executed action separation under safety override. Reward attaches to the executed action and the resulting performance. Never use invalid actions in max_a' Q. No latent simulator information exposed to the agent. A complete hand-calculated example verified by a test. Document every major operation.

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
| 2026-12-05 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone 2 authorization | Agent in `backend/rl/q_learning.py` (numpy + stdlib only), runner in new package `backend/training/` (D-036), executed-action updates with the safety-permitted mask (D-037), seeding via SeedSequence.spawn (D-038): accepted as Proposed. The Orchestrator checked hand examples H2, H5, H7 and D1. Q-6 and Q-16 stay open. Carried-over fixes (a)-(e) included. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-05 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-05 | PLANNING | `planner` (Opus) wrote PLAN.md (one call for DEV-006 and DEV-007) |
| 2026-12-05 | IMPLEMENTING | Gate A delegated |
| 2026-12-05 | IN_REVIEW | Developer done; Orchestrator rerun 1225 passed, CLI deterministic. `reviewer` (Opus) delegated |
| 2026-12-05 | DONE | Reviewer Cycle 1: APPROVED, AC-1..AC-16 pass; an independent re-implementation matches bit-for-bit. Minor R-1 (CLI mask text), R-2 (visit-count bias note), R-3 (TrainingLog counters are running totals) carried into the DEV-007 developer handoff. Suite: 1265 passed. |
