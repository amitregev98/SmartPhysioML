# Project Status

Owner: Orchestrator (main session). Updated at every task status change.

| Field | Value |
|-------|-------|
| Active milestone | none (milestone 2 complete, committed and pushed by the owner as `672be78`). Maintenance task QA-001 active |
| Active task | QA-001 (DONE, reviewer APPROVED): static type checking and QA; awaiting the owner's commit decision. No commit or push without owner approval |
| Milestone order | Checkpoint commit (done) → DEV-004B → DEV-005 → DEV-006 → DEV-007 → DEV-008 → EDU-002 + DOC-001 → MILESTONE_2_REPORT |
| Last completed task | EDU-002 and DOC-001 (milestone 2) |
| Test suite | 1751 passed at `672be78`; QA-001 working tree: 1760 passed, 0 failed (Orchestrator final run); pyright 0 errors |

## Git state
- `backend-development` at `672be78` "Complete milestone 2 ..." (committed and pushed by the owner), in sync with `origin/backend-development`. Below it: `0c7b9c8` (milestone 1), `7af6788` (infrastructure), 4 remote commits. `main` untouched.
- `master` / `backup/infrastructure-checkpoint` = `6d2587b`.
- Left untracked on purpose: `.codex/` and `AGENTS.md` (created 2026-12-05 08:08 outside this workflow; a Codex port of CLAUDE.md and the agents). Owner to decide; never staged or modified.
- QA-001 adds `pyrightconfig.json` and the development-only tool pyright 1.1.414 in `.venv` (owner-approved). Nothing committed.

## Milestone progress log
- Phase 1: reviewed diff incl. untracked files; no secrets, personal paths, reference text, venv or patient data; checkpoint `0c7b9c8` created with an explicit file list.
- CLAUDE.md: added the DEVELOPMENT_JOURNAL and CURRENT_STATE maintenance rules (DOC-001).
- Plotting: matplotlib is not installed; DEV-008 should write SVG with the standard library (no new dependency).
- DEV-004B/DEV-005 planned (Opus). Key finding: under the simulator the spec reward favours the easiest settings (to report, not tune). RD-2 'too easy' definition open.
- DEV-004B and DEV-005 DONE (APPROVED, Cycle 1). Minor fixes carried into the DEV-006/007 developer handoff.
- DEV-006 DONE (APPROVED, Cycle 1). Q-Learning agent `backend/rl/q_learning.py`, runner `backend/training/`, CLI `experiments/train_agent.py`.
- DEV-007 DONE (APPROVED in Cycle 2). Important for DEV-008: Dyna-Q Q-levels (~39) are a model fixed point (no set index in Model A), not a real-session value (~13.3); compare policies by real-environment evaluation.

- DEV-008 DONE (APPROVED in Cycle 2; Cycle 2 was wording-only). Pre-registered experiment ran once (seed 2026, 252.9 s); outputs in git-ignored `results/dev008/`; results and verdicts in `docs/EXPERIMENTS.md`. H1 not robust (only n=100 under default reward, partly easy-bias); H2 supported for n=20/100; H3 mixed/inconclusive; fixed_easiest has highest pooled return. Reviewer independently recomputed all CI/verdict rows (0 mismatches).
- EDU-002 and DOC-001 DONE (APPROVED, Cycle 1). 14 learning files plus learning/MILESTONE_2_REPORT.md (Orchestrator, Hebrew). Mermaid validated structurally only, NOT rendered (no mmdc). Developer process breach (Bash heredoc append, within ownership) checked and accepted.
- Milestone 2 complete. Stop point: owner review of milestone 2 and the commit decision; `.codex/` and `AGENTS.md` remain the owner's decision. Do not start a new milestone automatically.

- QA-001 started: baseline 104 errors (Pylance basic = pyright 1.1.414 basic, identical sets); see `workflow/tasks/QA-001/TASK.md`.
- QA-001 complete: 104 -> 0 pyright errors, 1 latent bug fixed (`-OO` in extract_docx_text.py), experiments unchanged, reviewer APPROVED; report `learning/QA_001_REPORT.md`. Stopped for owner approval; nothing committed.

## Recovery
After context compaction: read this file, `workflow/TASKS.md`, then `workflow/tasks/<ID>/` (TASK → PLAN → IMPLEMENTATION → REVIEW) for the active task, and continue from the matching step. Do not restart completed tasks.
