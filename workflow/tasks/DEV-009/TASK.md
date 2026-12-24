# DEV-009: Experimental reward strategies (Phase 3)

> **INT-001 renumbering note (2026-12-20):** D-048 in this task is now **D-064**; D-047 references mean D-063. Main already uses D-046..D-061 for different (web-app) decisions; this record is historical and its IDs are left as written.

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 3. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Implement at least three configurable experimental reward strategies chosen from RES-003, alongside (not replacing) the existing default reward. Each: input contract, configurable coefficients, breakdown, documented formula, assumptions, determinism, config and input validation. Reward stays separate from safety, action selection, hidden simulator state and clinical decisions. Historical context must be explicit with its Markov implications. No policy-invariance claim unless the assumptions hold. Required tests per the brief (worked examples, boundaries, missing observations, invalid config, numeric stability, decomposition, determinism, no hidden-state access, baseline reward unchanged, safety and episode semantics unchanged).

## Scope
- In scope: the PHASE 3 requirements and deliverables of the brief.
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
- `workflow/tasks/RES-003/` and `docs/REWARD_RESEARCH.md`, `backend/reward/`, `backend/training/`.

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |
| 2026-12-07 | PLAN.md rev 1 gate | Orchestrator (routine, reversible; brief authorises >= 3 experimental non-default strategies) | Plan accepted. E-1..E-9 accepted as recommended and recorded Proposed under D-048 (all four strategies C1-C4, C2 descriptive-only; difficulty_index moved unchanged to backend/core with an equality test; runner carries C2 reference; no StepRecord or REWARD_NAMES change; CLI parameter overrides deferred). H-1..H-3 remain owner/clinical questions: coefficients stay [SIM], TBD - requires validation; no strategy is promoted beyond experimental; no state augmentation. Implementation starts after QA-002 closes; serialised before DEV-010 (both are separate files except runner/run_experiments; DEV-009 runs first). |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
| 2026-12-07 | PLAN APPROVED | Waiting for QA-002 to close |
