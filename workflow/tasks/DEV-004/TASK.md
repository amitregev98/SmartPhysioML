# DEV-004: Synthetic patient simulator and runnable demonstration

Author: Orchestrator · Created: 2026-12-04 · Status: DONE

## Task statement
Part of the overnight milestone "Research and Simulation Foundation" authorized by the human on 2026-12-04.

Independent synthetic patient environment: receives an exercise configuration, returns structured performance observations (target accuracy, movement quality proxy, completion time, completed/required repetitions, completion status, early termination, simulated fatigue). Profiles: limited, intermediate, advanced, fatigue-sensitive, gradually improving, variable. Reproducible seeds. Document the mathematical assumptions. Avoid circular validation (performance must not be defined to guarantee a future reward/policy succeeds). Independent of reward, RL agents, camera, DB and frontend. Not clinically validated. Plus a CLI demonstration in `experiments/` that enumerates states, shows valid actions, applies example transitions, instantiates synthetic patients, simulates different difficulty configurations, shows results clearly and demonstrates reproducibility with a fixed seed; give the exact command.

## Restrictions
- Milestone authorization (human, 2026-12-04, "Overnight Milestone - Research and Simulation Foundation"): routine, reversible engineering decisions within scope are pre-approved; gate A is delegated to the Orchestrator for those.
- NOT delegated: clinical thresholds, changes to the academic model, irreversible architectural decisions, new dependencies (beyond the standard library, NumPy and pytest). Unresolved academic or clinical items are documented as open questions; work continues with explicitly labelled **simulation-only** assumptions.
- At most 2 correction cycles. If significant issues remain, stop this task and record the reason.
- Excluded from the whole milestone: final reward function, Q-Learning, Dyna-Q, MediaPipe, OpenCV, FastAPI, database persistence, authentication, frontend, clinical treatment recommendations.
- No commits of milestone work (only the infrastructure commit was authorized). No push. Never touch `main`.
- Keep plans, code and reviews proportional; prefer meaningful tests to large test counts.
- Code and technical docs in English; owner learning material (`learning/`) in Hebrew with English technical terms.

## Inputs
- DEV-002 and DEV-003 outputs, `workflow/tasks/RES-002/*`, `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md`

## Approved decisions that apply
- Milestone authorization (2026-12-04), as summarised under Restrictions.
- D-016 to D-019 (development infrastructure). All design decisions D-001 to D-015 remain Preliminary/Proposed: treat them as the working baseline, not as approved.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-04 | Milestone brief incl. this task | Authorized | Routine reversible decisions pre-approved; academic/clinical decisions are not |
| 2026-12-04 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone authorization | Simulator design (latent capability versus demand, fixed draw order, six SIM profiles) and CLI demo accepted as Proposed and simulation-only. Profile values are not clinical. No clinical value approved. Open: Q-6, Q-16, decision step, angle/zone semantics, Model B, clinical limits. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-04 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-04 | PLANNING | `planner` (Opus) wrote PLAN.md (one call for DEV-002/003/004) |
| 2026-12-04 | APPROVED_FOR_IMPLEMENTATION | Gate A delegated |
| 2026-12-04 | IMPLEMENTING | `developer` (Sonnet) delegated; handoff includes DEV-002/003 review R-1 (core boundary row) |
| 2026-12-04 | IN_REVIEW | Developer: simulator, profiles, demo, docs, D-032; 815 passed; Orchestrator reran the suite and the demo (deterministic). `reviewer` (Opus) delegated |
| 2026-12-04 | DONE | Reviewer Cycle 1: APPROVED, AC-1..AC-11 pass. Independent re-implementation matches to 1e-12; no circular validation. Minor findings: R-1 (overflow at extreme parameters) and R-2 (common random numbers pair only the first set) are recorded as known limitations for the next milestone; R-3 (D-032 wording) is folded into the EDU-001 developer handoff. Suite: 855 passed. |
