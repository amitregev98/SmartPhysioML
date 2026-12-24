# Project Status

Owner: Orchestrator (main session). Updated at every task status change.

| Field | Value |
|-------|-------|
| Active milestone | Milestone 3: Advanced RL, patient personalization and longitudinal learning (brief verbatim in `workflow/tasks/QA-002/TASK.md`). Unattended execution; no commit or push of milestone 3 |
| Active task | None. INT-001 (integration onto `main`) DONE; next: owner review of the uncommitted working tree, then DEV-009 (IN PROGRESS, needs its own review); DEV-010/011/012 plans approved and queued (decision IDs now D-065/D-066/D-067) |
| Milestone order | Phase 0 (baseline) → QA-002 → RES-003 → DEV-009 → DEV-010 → DEV-011 → DEV-012 → DEV-013 → DEV-014 → EDU-003 → final verification → MILESTONE_3_REPORT |
| Last completed task | INT-001 + INT-001W (APPROVED, 2026-12-20; uncommitted on `main`) |
| Test suite | INT-001 final rerun on the working tree: see the 2026-12-20 log entry; pyright 10 errors (all in `scripts/`, type-only; `main` had 18) |

## Git state
- `backend-development` at `15925d3` "Complete QA-001 ..." (committed and pushed by the owner), in sync with `origin/backend-development`. Below it: `672be78` (milestone 2), `0c7b9c8` (milestone 1), `7af6788` (infrastructure). `main` untouched.
- `master` / `backup/infrastructure-checkpoint` = `6d2587b`.
- Left untracked on purpose: `.codex/` and `AGENTS.md` (created 2026-12-05 08:08 outside this workflow; a Codex port of CLAUDE.md and the agents). Owner to decide; never staged or modified.
- Development tool: pyright 1.1.414 in `.venv` (`.venv\Scripts\python.exe -m pip install pyright==1.1.414`; run as `.venv\Scripts\python.exe -m pyright`), not a runtime dependency (D-045).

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

- Milestone 3 Phase 0 (2026-12-06): QA-001 already committed and pushed by the owner as `15925d3` (36 files, matches the reviewed set), so no checkpoint commit was needed or made. Verified: branch `backend-development`, HEAD = origin, clean except `.codex/` and `AGENTS.md`; 1760 passed; pyright 0/0.
- QA-002 (2026-12-06): PLAN rev 1 approved by the Orchestrator (O-1..O-5 in TASK.md, D-046 reserved). Baseline regenerated at `15925d3` in the scratchpad (`qa2_before`): audit 117 diagnostics on 89 lines, 19 stale comments; pyright 0/0 on 71 files; 1760 collected. D1 delegated. Planner stalls: the first planner calls for RES-003 and DEV-010/011/012 stalled (watchdog) without output; relaunched on Sonnet with section-by-section writing, DEV-010 planned alone.
- 2026-12-07: QA-002 DONE (R2 APPROVED; 117 hidden diagnostics: 42 fixed, 19 stale comments removed, 77 kept as tagged narrow pyright ignores in tests only; 0 suppressions in production; experiments byte-identical). RES-003 APPROVED after one correction cycle (docs/REWARD_RESEARCH.md). DEV-009, DEV-011, DEV-012 plans approved. Suite 1809 passed, pyright 0/0. Interruptions: the laptop entered Modern Standby (23:17-07:10 and during the day), which stalled running agents; they were resumed with no lost work.

- 2026-12-20 INT-001: the owner moved to `main` (`0f1b6f4`, contains the partner's web app in `docs/`). The milestone-3 work (branch `backup-before-main` = `e5208ab`, `stash@{0}`, untracked records) was re-applied by hand, file by file, with read-only git only; no commit, merge, stash apply/pop, staging or branch change. Decision IDs renumbered D-046/D-047/D-048 → D-062/D-063/D-064 (DEV-010/011/012 reservations → D-065/D-066/D-067). Audits AUD-001 (web) and AUD-002 (Python) found 10 confirmed bugs, all fixed (INT-001, INT-001W). Reviews: INT-001W APPROVED; INT-001 R1 CHANGES_REQUIRED → Cycle 2 APPROVED. Root `AMIT.md` documents run instructions, bugs and the agent report. Baseline on `main` before changes: 2202 passed, 1 failed; node 63/63.

## Algorithmic validation program (ALG-001..ALG-003), progress record
Owner authorisation of 2026-12-20:
- run Phases 1–3 automatically, stopping only for a genuine blocker;
- **Phase 4 needs explicit owner approval.**

Primary specification: `FINAL PROJECT.docx`, extracted to `references/extracted/final_project_official.txt` (verified identical).

Deliverables:
- `ALGORITHM_AUDIT.md` (Parts 1–3)
- `SPEC_IMPLEMENTATION_GAP.md`
- the evaluation root-cause investigation (68 % / about 1 % advanced / rule baseline 86 %)
- the profile-parameter audit
- persistence-isolation checks

| Task | What | State |
|---|---|---|
| ALG-001A | Independent MDP analysis | DONE (APPROVED, R-1..R-12) |
| ALG-001 | Phase 1 MDP validation | DONE (APPROVED Cycle 2, 2026-12-21); ALGORITHM_AUDIT.md Part 1 final |
| ALG-002 | Phase 2 Q-Learning | DONE (APPROVED C2, 2026-12-22); ALGORITHM_AUDIT.md Part 2 final |
| ALG-003 | Phase 3 Dyna-Q + persistence | DONE (APPROVED C2, 2026-12-24); ALGORITHM_AUDIT.md §3A final; H0 (n = 100 justified) rejected [SIM] |
| ALG-003E | Evaluation root causes + profile audit | DONE (APPROVED C2, 2026-12-24) |
| GAP-001 | SPEC_IMPLEMENTATION_GAP.md | DONE (APPROVED C2, 2026-12-24); root SPEC_IMPLEMENTATION_GAP.md published, R-1..R-9 applied |

Decision-ID blocks: ALG-001 D-068..076, ALG-002 D-077..081, ALG-003 D-082..089, ALG-003E D-090..097.
Developers run one at a time because they share the learning, DECISIONS and CURRENT_STATE files.

If interrupted, the next action is to resume the pending agent named in the latest status row of the
active task's TASK.md.

## Recovery
After context compaction: read this file, `workflow/TASKS.md`, then `workflow/tasks/<ID>/` (TASK → PLAN → IMPLEMENTATION → REVIEW) for the active task, and continue from the matching step. Do not restart completed tasks.
