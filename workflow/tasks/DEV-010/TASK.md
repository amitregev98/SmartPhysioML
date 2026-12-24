# DEV-010: Learning persistence (Phase 4)

> **INT-001 renumbering note (2026-12-20):** Reserved D-049 in this task becomes **D-065**. Main already uses D-046..D-061 for different (web-app) decisions; this record is historical and its IDs are left as written.

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 4. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Save and restore Q-Learning and Dyna-Q learning state (all state needed for reproducible continuation, or documented exclusions): Q-table, mappings, config, schedules, counters, Dyna-Q model, observed pairs, RNG states, schema and algorithm version, reward and difficulty config fingerprints. Persistence abstraction separate from algorithms; local, transparent serialization (JSON / validated arrays), no pickle, no database or cloud. Save, load, validation, schema versioning, compatibility checks, corrupted-file handling, atomic replace, explicit missing-checkpoint behaviour, clear errors; never silently reset. Deterministic test: N+M continuous vs N, save, load, M must match (both algorithms). Document the format and the path to a future database.

## Scope
- In scope: the PHASE 4 requirements and deliverables of the brief.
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
- `backend/rl/q_learning.py`, `backend/rl/dyna_q.py`, `backend/training/runner.py`, `backend/core/`, `backend/reward/`.

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |
| 2026-12-06 | PLAN.md rev 1 gate | Orchestrator (routine, reversible; brief authorises persistence) | Plan accepted. P-2..P-10 accepted as recommended, recorded as Proposed under decision ID D-049 (sub-items allowed). No default checkpoint directory in code (P-8), so no .gitignore change. Implementation starts only after QA-002 closes (shared file backend/rl/q_learning.py). |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
| 2026-12-06 | PLAN APPROVED | Waiting for QA-002 to close before D1 |
