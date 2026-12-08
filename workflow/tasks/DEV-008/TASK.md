# DEV-008: Experiments and evaluation

Author: Orchestrator · Created: 2026-12-05 · Status: DONE

## Task statement
Part of milestone 2, authorized by the human on 2026-12-05.

Reproducible framework comparing fixed difficulty, a simple rule-based adaptation baseline, Q-Learning and Dyna-Q (several planning settings incl. 0 and 100) over the six synthetic profiles and multiple seeds. Record reward over time, accuracy, quality, completion, difficulty adjustments, safety overrides, early termination, learning stability, real interaction counts, planning update counts and compute cost. Evaluation measures independent of the reward where possible; high reward is not proof of rehabilitation. Address matched randomness beyond the first set (DEV-004 review R-2). Readable CSV results and visualizations (prefer standard-library SVG; no new dependency without justification, isolated from the RL core). Honest reporting of negative or inconclusive results. Do not tune the simulator to favour Dyna-Q. All results labelled synthetic and non-clinical.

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
| 2026-12-05 | Gate A (delegated): PLAN.md (pre-registration) | Orchestrator, under the milestone 2 authorization | E-1..E-7 accepted as Proposed (D-040..D-044): evaluation session index n=c / n=E via profile_at_session (gradually_improving's capacity growth at large n is a simulator limitation, to be stated); rule thresholds 0.9/0.6 reuse the SIM challenge band (not clinical); gate with level bounds only; equal-weight difficulty index (descriptive); H3 judged on (completion, difficulty index); grid 10 replicates x 300 episodes; ALL model opt-in. Hypotheses H1-H3 are fixed before any run. RD-1: default and challenge rewards side by side. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-05 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-05 | PLANNING | `planner` (Opus) wrote PLAN.md (Revision 1, pre-registration) |
| 2026-12-05 | IMPLEMENTING | Gate A delegated; `developer` (Sonnet) delegated |
| 2026-12-05 | IN_REVIEW | Developer Cycle 1 done. Orchestrator rerun: 1543 passed. Two quick runs (seed 2026) byte-identical in all CSVs except timing.csv. Full default run done once (252.9 s); results/ is git-ignored. `reviewer` (Opus) delegated for Cycle 1. |
| 2026-12-05 | CHANGES_REQUIRED (wording only) | Reviewer (Opus) Cycle 1: APPROVED, all 17 AC pass; independent recomputation matched summary.csv 3888/3888 and hypotheses.csv 398/398. Minor R-1 (interpretation sentences over-generalise correct numbers) and R-2 (runtime docstring, hard-coded caveat 9, --profiles majority subset undocumented). Orchestrator rerun: 1569 passed. Because the milestone requires honest reporting, the Orchestrator chose one wording-only correction cycle (Cycle 2) for R-1/R-2; no number, hypothesis or [SIM] value may change. `developer` delegated. |
| 2026-12-05 | IN_REVIEW | Developer Cycle 2 (wording + caveat count): R-1/R-2 addressed; quick-run CSVs byte-identical before/after. Orchestrator rerun: 1570 passed. `reviewer` delegated for Cycle 2. |
| 2026-12-05 | DONE | Reviewer Cycle 2: APPROVED (R-1, R-2 resolved; quoted exception values checked against results/dev008 CSVs). Orchestrator final run: 1570 passed. Not committed. |
