# DEV-003: MDP transition model (deterministic difficulty transitions)

Author: Orchestrator · Created: 2026-12-04 · Status: DONE

## Task statement
Part of the overnight milestone "Research and Simulation Foundation" authorized by the human on 2026-12-04.

Deterministic difficulty transitions: each valid adjustment changes exactly one dimension by one level; KEEP changes nothing; invalid actions handled explicitly; no boundary violations; valid actions per state; difficulty transitions separate from stochastic patient performance; distinguish normal transition, session completion and early termination; clinical constraints separate from RL logic; a configurable, simulation-only safety constraint interface. Do not invent medically approved boundaries. Test boundary conditions and invariants.

## Restrictions
- Milestone authorization (human, 2026-12-04, "Overnight Milestone - Research and Simulation Foundation"): routine, reversible engineering decisions within scope are pre-approved; gate A is delegated to the Orchestrator for those.
- NOT delegated: clinical thresholds, changes to the academic model, irreversible architectural decisions, new dependencies (beyond the standard library, NumPy and pytest). Unresolved academic or clinical items are documented as open questions; work continues with explicitly labelled **simulation-only** assumptions.
- At most 2 correction cycles. If significant issues remain, stop this task and record the reason.
- Excluded from the whole milestone: final reward function, Q-Learning, Dyna-Q, MediaPipe, OpenCV, FastAPI, database persistence, authentication, frontend, clinical treatment recommendations.
- No commits of milestone work (only the infrastructure commit was authorized). No push. Never touch `main`.
- Keep plans, code and reviews proportional; prefer meaningful tests to large test counts.
- Code and technical docs in English; owner learning material (`learning/`) in Hebrew with English technical terms.

## Inputs
- DEV-002 outputs, `workflow/tasks/RES-002/*`, `docs/MDP_DESIGN.md`

## Approved decisions that apply
- Milestone authorization (2026-12-04), as summarised under Restrictions.
- D-016 to D-019 (development infrastructure). All design decisions D-001 to D-015 remain Preliminary/Proposed: treat them as the working baseline, not as approved.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-04 | Milestone brief incl. this task | Authorized | Routine reversible decisions pre-approved; academic/clinical decisions are not |
| 2026-12-04 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone authorization | Transitions in `backend/core/transitions.py`, episode outcomes in `backend/rl/episode.py`, new package `backend/safety/` (depends only on `backend.core`, consistent with CLAUDE.md section 4) accepted as Proposed. R-2 proposal (patient quit = terminal, safety stop = truncation) is an engineering proposal; Q-16 stays open for the advisor. No clinical value approved. Open: Q-6, Q-16, decision step, angle/zone semantics, Model B, clinical limits. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-04 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-04 | PLANNING | `planner` (Opus) wrote PLAN.md (one call for DEV-002/003/004) |
| 2026-12-04 | IMPLEMENTING | Gate A delegated |
| 2026-12-04 | IN_REVIEW | `developer` (Sonnet) implemented DEV-002 and DEV-003 in one call; Orchestrator rerun: 615 passed. `reviewer` (Sonnet) delegated |
| 2026-12-04 | DONE | Reviewer Cycle 1: APPROVED, all ACs pass, minor findings only. R-1 shared with DEV-002 (folded into DEV-004); R-2 and R-3 accepted. Suite: 656 passed (incl. 41 review tests). |
