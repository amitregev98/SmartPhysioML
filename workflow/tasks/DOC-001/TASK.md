# DOC-001: Development journal and current state

Author: Orchestrator · Created: 2026-12-05 · Status: DONE

## Task statement
Part of milestone 2, authorized by the human on 2026-12-05.

Create learning/DEVELOPMENT_JOURNAL.md: a reconstructed engineering history (DEV-001, DEV-001B, RES-002, DEV-002, DEV-003, DEV-004, EDU-001 and every milestone 2 task) answering the 13 questions per step, with real file references, short code excerpts, numerical examples, Mermaid where useful, links to PLAN/IMPLEMENTATION/REVIEW and commit references. No fabricated dates or rationales; unknown rationale is marked unknown. Create learning/CURRENT_STATE.md (architecture, completed components, pending approvals, known limitations, branch and latest checkpoint, uncommitted changes, exact stop point, next task) so future sessions can resume from files alone.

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
| 2026-12-05 | Gate A (delegated): EDU-002 and DOC-001 PLAN.md | Orchestrator, under the milestone 2 authorization | RD-1 hands-on snippets in git-ignored results/hands_on/ (no new CLI flags); RD-2 docs tests join the normal suite; RD-3 `path::symbol` and `# source:` conventions accepted; RD-4 factual status-line fixes only in README.md and docs/ROADMAP.md; RD-5 CURRENT_STATE says 'awaiting review at time of writing' and points to workflow/STATUS.md; RD-6 checkpoint commits covered by a git-timeline section; RD-7 Orchestrator fixed TASKS.md (DEV-001B commit refs) and the DEV-008 TASK.md header. Clinical/academic items stay open (not approvable). Mermaid rendering not available (no mmdc); structural validation only, to be reported. |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-05 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-05 | PLANNING | `planner` (Opus) delegated; one call writes the EDU-002 and DOC-001 plans (joint, because START_HERE/CURRENT_STATE/DEVELOPMENT_JOURNAL cross-reference) |
| 2026-12-05 | IMPLEMENTING | Gate A delegated (RD-1..RD-7 as recommended). `developer` (Sonnet) call 1 delegated per EDU-002 PLAN §4.5 |
| 2026-12-05 | IMPLEMENTING | Developer call 1 done (journal 867 lines, entries DEV-001..DEV-008; suite 1570 passed; Orchestrator privacy grep clean). `developer` call 2 delegated (EDU-002 PLAN §10) |
| 2026-12-05 | IMPLEMENTING | EDU-002 call 2 done (tests/test_learning_docs.py, tests/test_learning_examples.py, CODE_WALKTHROUGH, ALGORITHM_GUIDE, DATA_FLOW; Orchestrator rerun 1687 passed). Call 3 split per PLAN §4.5 into 3a (HANDS_ON_GUIDE, EXPERIMENTS_GUIDE, SYSTEM_OVERVIEW, CODE_MAP) and 3b (DESIGN_DECISIONS, DEFENSE_QUESTIONS, GLOSSARY, START_HERE, DOC-001 part B). `developer` call 3a delegated |
| 2026-12-05 | IMPLEMENTING | Call 3a done (HANDS_ON_GUIDE with 12 exercises and 22 commands run, EXPERIMENTS_GUIDE, SYSTEM_OVERVIEW, CODE_MAP; Orchestrator rerun 1705 passed; results/ untracked). `developer` call 3b delegated |
| 2026-12-05 | IN_REVIEW | Call 3b done (DESIGN_DECISIONS, DEFENSE_QUESTIONS, GLOSSARY, START_HERE, journal entries EDU-002/DOC-001, CURRENT_STATE, README/ROADMAP status lines). Developer disclosed appending tests via a shell heredoc (instruction-level rule; file is within its ownership): Orchestrator checked no NUL/CR, parses, suite 1722 passed. Privacy grep clean. One `reviewer` (Sonnet) call reviews both tasks, separate REVIEW.md files |
| 2026-12-05 | DONE | Reviewer (Sonnet) Cycle 1: APPROVED (EDU-002 AC-1..AC-17, DOC-001 AC-1..AC-14); suite 1745 passed incl. 23 reviewer tests; 6 hands-on snippets run from saved files and 4 CLI commands reproduced. Minor findings: EDU-002 R-1 (DEFENSE Q23 over-generalises limited AUC drop; n=100 inconclusive) and stale CURRENT_STATE sections 2/7 (DOC-001 R-3) are fixed in a post-approval closing call ordered by the Orchestrator together with the START_HERE link to learning/MILESTONE_2_REPORT.md; R-2/R-3 test-strictness notes and the heredoc process breach accepted as known limitations. Not committed. |

## Verbatim brief (Phase 8, from the milestone 2 brief)

## Phase 8 — DOC-001: Continuous engineering development journal

Create `learning/DEVELOPMENT_JOURNAL.md`.

This is not a simple task log or changelog.

Reconstruct the development history from existing project files, task reports and Git history.

Cover:
- DEV-001.
- DEV-001B.
- RES-002.
- DEV-002.
- DEV-003.
- DEV-004.
- EDU-001.
- Every task completed in this milestone.

For every significant development step explain:

1. What existed before the change.
2. What problem needed to be solved.
3. How the solution was designed.
4. Which files and code components were created or modified.
5. Why the implementation was chosen.
6. What alternatives were considered.
7. How the new code connects to the previous implementation.
8. How the data flows through the new implementation.
9. How to run and experiment with it.
10. How it was tested.
11. What limitations remain.
12. Where development stopped.
13. What the next task depends on.

Use chronological entries, real file references, short code excerpts, numerical examples and Mermaid diagrams where useful.

Link entries to corresponding task plans, implementation reports and review reports.

Include commit references where available.

Do not fabricate dates, implementation history or decision rationales that are not documented.

If a past rationale is unknown, mark it as unknown.

Update the permanent project instructions in CLAUDE.md to require maintenance of this journal after every significant future development task.

Update learning/CURRENT_STATE.md with:
- Current architecture.
- Completed components.
- Pending approvals.
- Known limitations.
- Current branch and latest checkpoint.
- Uncommitted changes.
- Exact point at which development stopped.
- Next recommended task.

Future sessions should be able to resume from these files without rereading the entire conversation.

Keep the journal detailed enough for academic understanding, but avoid repetitive filler.
