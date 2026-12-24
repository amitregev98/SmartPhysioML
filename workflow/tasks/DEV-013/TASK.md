# DEV-013: Advanced experimental evaluation (Phase 7)

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 7. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Pre-registered, frozen protocol before full runs (questions, algorithms, reward strategies, parameters, all six profiles, seeds, durations, metrics, statistics, interpretation criteria). Staged design comparing fixed and rule baselines, Q-Learning, Dyna-Q n=0 and planning budgets, baseline and candidate rewards; sensitivity to alpha, gamma, exploration and planning; adaptation to changing ability; cross-session continuity; easy-difficulty preference; safety interventions. Smoke run and runtime measurement first, bounded budget, resumable deterministic runner, outputs (CSV/JSON/SVG) outside tracked files, exact regeneration commands, uncertainty and limitations, honest negative results. Report `docs/ADVANCED_EXPERIMENTS.md`. Candidate reward is never the only success criterion.

## Scope
- In scope: the PHASE 7 requirements and deliverables of the brief.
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
- `experiments/`, `docs/EXPERIMENTS.md`, `backend/training/evaluation.py`, DEV-009..DEV-012 outputs.

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
