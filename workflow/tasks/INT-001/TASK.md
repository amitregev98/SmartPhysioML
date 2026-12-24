# INT-001: Recover local milestone-3 work onto main, full audit, bug fixes, AMIT.md

Author: Orchestrator · Created: 2026-12-20 · Status: DONE (APPROVED in Review Cycle 2; not committed)

## Task statement (owner brief, 2026-12-20, summarised faithfully)
The owner's PR was merged into `main`, but `main` holds an older version of the owner's work: local
changes were never pushed. Recover the latest local work and integrate it MANUALLY, file by file, into
the current working tree on `main`, preserving the team's frontend (`docs/` web app) and every other
contribution on `main`. Then audit the whole project (frontend/backend integration, RL, reward,
difficulty, simulation, training/evaluation, safety, navigation, dependencies, tests), fix every
CONFIRMED issue at its root cause with regression tests, run and validate the system, and write
`AMIT.md` (developer guide, sections 1-12, English) in the project root.

## Facts established by the Orchestrator (read-only git)
- Current branch: `main` at `0f1b6f4` (= origin/main), clean tree at start.
- Latest local work = `backup-before-main` (`e5208ab`, parent `15925d3`): 42 tracked files changed.
  `stash@{0}` ("Backup before pulling main") has IDENTICAL tracked content to `e5208ab`; its
  untracked-files commit `c1b8d20` holds 21 files + task records QA-002, RES-003, DEV-009..014, EDU-003.
- Local milestone-3 state at backup time: QA-002 DONE (APPROVED, not committed); RES-003 APPROVED
  (D-047 entry + journal insertion pending); DEV-009 IN PROGRESS (code present, no IMPLEMENTATION.md,
  never reviewed); DEV-010..014 and EDU-003 not started.
- `main` changed since `15925d3`: the web app in `docs/` (static PWA, JS port of Model A / Model B /
  Dyna-Q, Firebase), `backend/core/performance.py`, `backend/rl/model_b.py`,
  `backend/training/model_b_runner.py`, `backend/reward/set_reward.py` (D-050), `backend/safety/constraints.py`
  (D-048/D-055 guards), `backend/rl/q_learning.py` (`load_q_table`), `scripts/*` and 5 test files.
- Textual conflicts (changed on both sides): `backend/rl/q_learning.py`, `docs/DECISIONS.md`.
- DECISION-ID COLLISION: local work uses D-046 (QA-002), D-047 (RES-003), D-048 (DEV-009 strategies);
  `main` already uses D-046..D-061 for web-app decisions. Local IDs must be renumbered (next free: D-062).
- Baseline on `main` (Orchestrator run, 2026-12-20): `pytest` 2202 passed, 1 failed
  (`tests/review/test_edu002_doc001_independent.py::test_no_git_author_names_or_emails_in_public_files`:
  the commit author "Claude" turns `CLAUDE.md` mentions in `learning/` into "author name" hits);
  `node docs/tests/logic.test.mjs` 63/63 passed.
- Orchestrator already restored (byte-exact via `git show`, not stash apply): `AGENTS.md`, `.codex/agents/*.toml`,
  `workflow/tasks/{QA-002,RES-003,DEV-009..DEV-014,EDU-003}/*`, `workflow/STATUS.md`, `workflow/TASKS.md`.
- Evidence files: scratchpad `int001/` (local_tracked.diff, main_backend.diff, main_decisions.diff,
  main_files.txt, local_files.txt, untracked/ copies).

## Scope
- In scope: recovery of QA-002, RES-003 and the DEV-009 code; ID renumbering; compatibility of the
  recovered code with main's backend additions (D-048 guard context, D-050 change cost / challenge floor,
  Model B runner, web-model export); audit + fixes of confirmed bugs in backend, scripts, tests and the
  web app (`docs/js`); AMIT.md.
- Out of scope: DEV-010..DEV-014 and EDU-003 (planned, not started — do not implement); new
  dependencies; new clinical thresholds; changing the default reward, Q-Learning/Dyna-Q update rules,
  seeds or recorded experiment results; restyling the web app.

## Restrictions (owner, binding on every agent)
- NO git commit, push, branch create/switch, merge, rebase, cherry-pick, reset --hard, clean,
  stash pop/drop/clear/apply, staging, PR or remote change. Read-only git only (`git show`, `git diff`,
  `git log`, `git status`). Backups and stash must stay intact.
- All changes stay local and unstaged.
- File ownership per CLAUDE.md §10. No invented clinical values or references.

## Approved decisions that apply
- Owner brief (2026-12-20) authorises: manual integration, renumbering of local decision IDs, bug
  fixes with regression tests, AMIT.md. Decision STATUS values stay as recorded (no promotion).
- D-001..D-061 as recorded in `docs/DECISIONS.md` on main; local D-046/D-047/(D-048 DEV-009) are
  Preliminary/Proposed under their new numbers.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-20 | Owner brief | Given by the human | Complete the work without stopping at a plan; routine reversible decisions by the Orchestrator, documented |
| 2026-12-20 | PLAN.md gate (DR-2..DR-6, E-1) | Orchestrator under the owner brief (routine, reversible) | DR-2 accepted: D-046→D-062, D-047(a-f)→D-063(a-f), DEV-009 D-048→D-064; historical workflow records annotated, not rewritten. DR-3 accepted (strip file names/paths before author-token match). DR-4 accepted: DEV-010/011/012 reservations move to D-065/D-066/D-067 (annotation in their TASK.md). DR-5 accepted: DEV-009 stays IN PROGRESS. DR-6: deferred to audit triage. E-1 accepted, recorded Proposed under D-064. |
| 2026-12-20 | DR-1 (charge D-050 change cost in the Model A runner) | Superseded by AUD-002 B-01 | AUD-002 confirmed this is a defect against D-050's own definition (a configured change cost is silently dropped). Orchestrator: fix the code (pass `difficulty_changed = executed is not KEEP` in runner and evaluation); do NOT regenerate recorded results — annotate the Model A rows in WEB_AGENT_EVALUATION.md as produced without the change cost. Owner may later regenerate. |
| 2026-12-20 | AUD-002 B-02..B-07 | Orchestrator (routine bug fixes) | B-02: pass `last_target_accuracy` in Model A runner/evaluation/greedy_path; pin `pretrain("A", guard=False)` so recorded behaviour is unchanged. B-03 docs, B-04 ValueError, B-05 argparse so `--help` never runs a job or overwrites docs/, B-06 UTF-8 stdout, B-07 reviewer fixes its tests. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-20 | PLANNING | Task record created; records restored; baseline measured |
| 2026-12-20 | PLAN APPROVED | PLAN.md gate: DR-2..DR-6, E-1 (approvals log) |
| 2026-12-20 | IMPLEMENTING | Developer Cycle 1 (recovery + B-01..B-06); reviewer R0 restored review tests + DR-3 |
| 2026-12-20 | CHANGES_REQUIRED | Reviewer R1: R-2 porcelain, R-3 stale D-046/D-047 in CURRENT_STATE, R-4 `--help` UnicodeEncodeError, R-5 analysis rescoring without `difficulty_changed` |
| 2026-12-20 | IMPLEMENTING | Developer Cycle 2 (interrupted once by the API usage limit, resumed with no lost work): R-3, R-4, R-5, INT-001W R-2/R-3 |
| 2026-12-20 | DONE | Reviewer Cycle 2 APPROVED; R-6 left to DEV-009's own review. Orchestrator rerun: see STATUS.md. Nothing staged or committed |

## Audit triage (Orchestrator, 2026-12-20)
Source: `AUD-001/REVIEW.md` (web app), `AUD-002/REVIEW.md` (Python). The Planner's PLAN §12 placeholder is
filled by this table; the Planner was not re-run (the triage needed no new analysis beyond the reports).

| Finding | Decision | Owner of fix |
|---|---|---|
| AUD-002 B-01 change cost dropped in Model A runner/evaluation | FIX (see approvals log); annotate recorded Model A numbers, no regeneration | developer (INT-001) |
| AUD-002 B-02 Model A runs ignore D-048/D-055 guards | FIX; pin `pretrain("A", guard=False)` | developer (INT-001) |
| AUD-002 B-03 stale MDP_DESIGN / model_b_runner docstring | FIX | developer (INT-001) |
| AUD-002 B-04 OverflowError instead of ValueError | FIX + regression tests | developer (INT-001) |
| AUD-002 B-05 scripts without argparse (`--help` runs the job, overwrites docs/) | FIX: argparse, `--help` side-effect-free, defaults unchanged | developer (INT-001) |
| AUD-002 B-06 analyze_trial UnicodeEncodeError on Windows pipes | FIX | developer (INT-001) |
| AUD-002 B-07 review-test false positive / porcelain coupling | FIX tests in tests/review (DR-3) | reviewer |
| AUD-001 F-01 End after last rep loses the session | FIX + node regression test | developer (INT-001W) |
| AUD-001 F-02 rest timer runs while hidden → phantom miss | FIX + node test where testable | developer (INT-001W) |
| AUD-001 F-03 stored XSS in physiotherapist views | FIX (escape / numeric coercion) + node test | developer (INT-001W) |
| AUD-001 S-01 failed agent load then overwrite of personal Q-table | FIX if confirmed by code reading (do not save over an agent that failed to load) | developer (INT-001W) |
| AUD-001 S-04 CSV formula injection | FIX (prefix `'` for cells starting with = + - @) | developer (INT-001W) |
| AUD-001 S-02, S-03; AUD-002 S-1..S-4 | Document as known issues (AMIT.md §10) | Orchestrator |

Parallel split: INT-001W (web fixes) owns ONLY `docs/js/**`, `docs/sw.js`, `docs/tests/**`,
`workflow/tasks/INT-001W/IMPLEMENTATION.md`. INT-001 owns everything else in the developer's ownership.
