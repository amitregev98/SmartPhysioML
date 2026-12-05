# DEV-007: Dyna-Q

Author: Orchestrator · Created: 2026-12-05 · Status: DONE

## Task statement
Part of milestone 2, authorized by the human on 2026-12-05.

Extend the tabular foundation with Dyna-Q: direct learning, internal model storing observed outcomes, configurable planning steps (spec's 100 is an experimental setting), reproducible planning sampling, simulated updates, valid-action constraints, terminal/truncation semantics, handling of unobserved pairs. Analyse a deterministic last-observation model vs a stochastic model; implement a justified, spec-compatible baseline; document limitations under stochastic and non-stationary patients. Verify Dyna-Q with 0 planning steps equals Q-Learning under matched initialization, experience and random action selection (separate random streams).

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
| 2026-12-05 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone 2 authorization | DynaQAgent subclass, last-observation model baseline (Tsiakas Fig. 2) with an all-outcomes option (D-039): accepted as Proposed. Starts after DEV-006 is approved (dependency). N=100 is experimental. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-05 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-05 | PLANNING | `planner` (Opus) wrote PLAN.md (one call for DEV-006 and DEV-007) |
| 2026-12-05 | APPROVED_FOR_IMPLEMENTATION | Gate A delegated |
| 2026-12-05 | IMPLEMENTING | DEV-006 approved; `developer` (Sonnet) delegated, with DEV-006 review R-1..R-3 |
| 2026-12-05 | IN_REVIEW | Developer done; Orchestrator rerun 1345 passed; dyna-q n=0 CLI learning output identical to q-learning. `reviewer` (Opus) delegated |
| 2026-12-05 | CHANGES_REQUIRED | Reviewer Cycle 1: code correct (independent bitwise re-implementation), but R-4 (major, docs): the wrong cause was given for the Dyna-Q Q level. The real cause is the fixed point ~r/(1-gamma) ~39 from CONTINUE replay without a set index, versus a real return of ~13.3. R-5..R-7 minor |
| 2026-12-05 | IN_REVIEW | Developer Cycle 2 fixed R-4..R-7 and reproduced the numbers; 1430 passed |
| 2026-12-05 | DONE | Reviewer Cycle 2: APPROVED; R-4..R-7 resolved. 1 correction cycle used. |
