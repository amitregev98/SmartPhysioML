# RES-003: Reward function research (Phase 2)

> **INT-001 renumbering note (2026-12-20):** D-047 (a-f) in this task is now **D-063 (a-f)** in docs/DECISIONS.md. Main already uses D-046..D-061 for different (web-app) decisions; this record is historical and its IDs are left as written.

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 2. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Research task: explain mathematically why the current experimental reward favours easier difficulty; analyse each term; investigate reward hacking, objective misspecification, scaling, challenge vs success, improvement-based reward, safe progression, potential-based shaping and its assumptions, immediate vs long-term objectives, and Markov-property implications of historical variables. Deliver `docs/REWARD_RESEARCH.md` with equations, evidence from the simulator, at least three candidate formulations, assumptions, weaknesses, circularity risks, an experimental protocol and advisor/physiotherapist questions. Separate literature-supported findings, simulator findings, engineering hypotheses and unresolved clinical assumptions. No invented citations. The existing reward stays the unchanged baseline.

## Scope
- In scope: the PHASE 2 requirements and deliverables of the brief.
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
- `docs/MDP_DESIGN.md`, `docs/EXPERIMENTS.md`, `docs/RESEARCH_NOTES.md`, `docs/DECISIONS.md`, `docs/ADVISOR_QUESTIONS.md`, `backend/reward/`, `references/extracted/` (git-ignored text copies, if present).

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |
| 2026-12-06 | PLAN.md rev 1 gate | Orchestrator (routine, reversible; within the brief's authorisation for research and experimental, non-default reward strategies) | Plan accepted. HD-1: C1-C4 accepted as the candidate set for DEV-009 as experimental, non-default options only (status Proposed; the default reward is unchanged). HD-2: C2 is studied without changing the state representation (no 60xK state space; architecture unchanged per D-033); its non-Markov nature under Model A is documented, not resolved; the state-space change stays an owner question. HD-3 and HD-4 are owner or clinical questions: documented as RQ items, values stay `TBD - requires validation`, no clinical value is chosen. Routine: the optional analysis script is allowed (experiments/, with a test, outputs only to scratch or git-ignored results/); one DECISIONS entry D-047 (Proposed, with sub-items); RQ questions stay in docs/REWARD_RESEARCH.md (ADVISOR_QUESTIONS.md not edited in RES-003; EDU-003 may cross-reference them); C1b and the C3 variants go under Deferred unless needed for DEV-009 |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
| 2026-12-06 | PLAN APPROVED | Developer delegated |
| 2026-12-07 | REVIEW CYCLE 1 | CHANGES_REQUIRED (R-1 Medium wording of challenge-ON best cells; R-2..R-4 Low/Info) |
| 2026-12-07 | APPROVED | Cycle 2 verification by a fresh reviewer: APPROVED. Pending: insertion of D-047 and the journal entry, and CURRENT_STATE naming, in a sequential call after QA-002 D2 (shared files) |
