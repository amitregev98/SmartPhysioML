# DOC-001: Plan

Author: Planner · Revision: 1 · Date: 2026-12-05

Planned jointly with EDU-002. The shared conventions (status labels, `path::symbol`,
`# source:` excerpts, privacy, Mermaid style), the documentation tests and the call split are
defined in `workflow/tasks/EDU-002/PLAN.md` §4.1, §4.2 and §4.5 and apply here unchanged.

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DOC-001/TASK.md` | yes | Verbatim Phase 8 brief = binding (R-1..R-8 below) |
| `workflow/tasks/EDU-002/TASK.md` | yes | START_HERE links to CURRENT_STATE and the journal |
| `CLAUDE.md` §7, §9, §10 | yes | journal + CURRENT_STATE rules already added by the Orchestrator (brief item "update CLAUDE.md" is therefore done; the developer may not edit CLAUDE.md) |
| `workflow/STATUS.md`, `workflow/TASKS.md` | yes | statuses, git state, `.codex/` + `AGENTS.md` untracked (owner decision) |
| `workflow/tasks/*/` listing | yes | TASK/PLAN/IMPLEMENTATION/REVIEW exist for DEV-001B, RES-002, DEV-002, DEV-003, DEV-004, EDU-001, DEV-004B, DEV-005, DEV-006, DEV-007, DEV-008; EDU-002/DOC-001 have TASK only; **no DEV-001 directory** |
| headings/dates/cycles of all task files (grep) | yes | all dates are 2026-12-04 (milestone 1) or 2026-12-05 (milestone 2); DEV-007 and DEV-008 had 2 review cycles; DEV-001B review had 2 cycles; EDU-001 had 2 cycles |
| `workflow/tasks/EDU-001/IMPLEMENTATION.md` | yes, in full | example of history evidence (855 tests, scratch snippets, Mermaid not rendered) |
| `learning/MORNING_REPORT.md` (first 50 lines, read-only source) | yes | git timeline of milestone 1: 6d2587b root/restore point on `master` and `backup/infrastructure-checkpoint`; 7af6788 cherry-pick onto `backend-development`; README add/add conflict resolution; agent call counts |
| `docs/DECISIONS.md` | index + section list | DEV-001 evidence: D-001..D-012 "DEV-001 brief", D-013..D-015 "DEV-001 implementation" with rationale sections; D-016..D-019 DEV-001B |
| `docs/ROADMAP.md`, `README.md` | yes | **stale**: ROADMAP status column (RES-002 "In progress", DEV-002..DEV-004 "awaiting review", EDU-001 "Not started", DEV-007/DEV-008 "in review"); README "Current status: Infrastructure only … no algorithm, simulator" and layout without `safety/`, `reward/`, `training/` |
| `workflow/tasks/DEV-008/TASK.md` header | yes | header says `Status: IMPLEMENTING` while STATUS.md says DONE (Orchestrator-owned inconsistency) |
| `docs/EXPERIMENTS.md`, `docs/RESEARCH_NOTES.md` §8-§11 | yes | numbers for journal examples |
| Git history | **not run** (Planner has no shell) | commits given by the Orchestrator: 92d7a80, d5881b3, 7f29d76, d4fa6ea, 6d2587b, 7af6788, 0c7b9c8; the developer must verify with `git log` / `git show --stat` |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | `learning/DEVELOPMENT_JOURNAL.md`: reconstructed engineering history, not a changelog | DOC-001 TASK.md, Phase 8 | Approved (milestone 2 brief) |
| R-2 | Cover DEV-001, DEV-001B, RES-002, DEV-002, DEV-003, DEV-004, EDU-001 and every milestone 2 task (DEV-004B, DEV-005, DEV-006, DEV-007, DEV-008, EDU-002, DOC-001) | Phase 8 "Cover" | Approved |
| R-3 | 13 questions per significant step | Phase 8 list 1-13 | Approved |
| R-4 | Chronological entries; real file references; short code excerpts; numerical examples; Mermaid where useful; links to PLAN/IMPLEMENTATION/REVIEW; commit references where available | Phase 8 | Approved |
| R-5 | No fabricated dates, history or rationales; unknown rationale marked unknown | Phase 8 | Approved |
| R-6 | CLAUDE.md requires journal maintenance after every significant task | Phase 8 | **Already done by the Orchestrator**; verify only |
| R-7 | `learning/CURRENT_STATE.md` with 8 items (architecture, completed components, pending approvals, known limitations, branch + latest checkpoint, uncommitted changes, exact stop point, next recommended task) | Phase 8 | Approved |
| R-8 | Future sessions can resume from these files alone; detailed but no repetitive filler | Phase 8 | Approved |
| R-9 | Milestone 2 work is uncommitted; say so; no invented commit hashes | Orchestrator handoff | Approved |
| R-10 | Privacy (no personal paths, names, e-mail, patient data); Hebrew with English terms | Orchestrator handoff; CLAUDE.md §7-§8 | Approved |
| P-1 | Fixed entry template and a git-timeline section (RD-6) | this plan | Proposed (routine) |

## 3. Current state
Neither file exists. History evidence is spread over 44 task files, `docs/DECISIONS.md`,
`docs/ROADMAP.md`, `learning/MORNING_REPORT.md`, `workflow/STATUS.md` and git. Several sources
disagree (stale statuses listed in §1); the journal must report these, not silently pick one.
CLAUDE.md §7 already defines the journal content (13 points) and CURRENT_STATE.

## 4. Design and implementation steps

### 4.1 `learning/DEVELOPMENT_JOURNAL.md` structure (target 650-950 lines)
1. **Header:** purpose; banner (research prototype; statuses; `[SIM]`); how to read; "נכון ל-<date of writing>"; link to START_HERE legend, CURRENT_STATE.
2. **Sources and honesty rules (short):** where each kind of fact comes from (TASK = scope and dates, PLAN = design and alternatives, IMPLEMENTATION = files and test counts, REVIEW = findings and verdict, DECISIONS = rationale, git = commits); the marker `לא ידוע (unknown)` for anything undocumented; "תאריך" always means the date written in the cited file or the git commit date, labelled which.
3. **Git timeline** (table + one Mermaid flowchart): hash, date (from `git log --date=short`, no author name or e-mail), branch(es), subject, which tasks it contains (from `git show --stat`). Rows: 92d7a80, d5881b3, 7f29d76, d4fa6ea, 6d2587b, 7af6788, 0c7b9c8, then a row "milestone 2: **not committed** (working tree of `backend-development`)". `main` untouched, nothing pushed (per STATUS.md; developer re-checks with `git status -sb` and `git branch -vv`).
4. **Chronological entries**, one `## <TASK-ID>: <title>` per task in this order: DEV-001, DEV-001B, RES-002, DEV-002, DEV-003, DEV-004, EDU-001, DEV-004B, DEV-005, DEV-006, DEV-007, DEV-008, EDU-002, DOC-001. If the sources show a different real order (e.g. by TASK "Created" dates or STATUS log), follow the sources and say why.
5. **Entry header** (a small table): dates (TASK "Created", cycle dates), final verdict and number of review cycles, commit (`0c7b9c8`, `7af6788`/`6d2587b`, or "לא ב-commit"), decisions (D-xxx with status), test count after the task (from IMPLEMENTATION/REVIEW, else unknown), links to the four task files (relative links `../workflow/tasks/<ID>/TASK.md` etc.; must resolve).
6. **Entry body = exactly 13 numbered subsections with these fixed titles** (tested):
   1. `### 1. מה היה קיים לפני`
   2. `### 2. הבעיה שנפתרה`
   3. `### 3. איך תוכנן הפתרון`
   4. `### 4. קבצים ורכיבים שנוצרו או שונו`
   5. `### 5. למה נבחר המימוש`
   6. `### 6. חלופות שנשקלו`
   7. `### 7. החיבור לקוד הקיים`
   8. `### 8. זרימת הנתונים`
   9. `### 9. איך להריץ ולהתנסות`
   10. `### 10. איך נבדק`
   11. `### 11. מגבלות שנותרו`
   12. `### 12. היכן נעצר הפיתוח`
   13. `### 13. במה תלויה המשימה הבאה`
   Each subsection 1-6 lines; use "לא רלוונטי (משימת תיעוד)" where a point does not apply (e.g. code excerpt for RES-002), never filler. Points 5 and 6 cite a source (D-xxx, PLAN §, REVIEW R-n) for each rationale/alternative, or say `לא ידוע (unknown)`.
7. **Per-entry evidence requirements:**
   | Entry | Code excerpt (`# source:`) | Numerical example (copied, cited) | Mermaid (suggested) |
   |---|---|---|---|
   | DEV-001 | `tests/test_smoke.py` or `pyproject.toml` snippet if it exists in that form today (otherwise none) | — | — |
   | DEV-001B | hook excerpt from `.claude/hooks/enforce_file_ownership.py` (read-only) | — | workflow loop plan → gate → implement → review |
   | RES-002 | n/a (docs) | spec vs research labels count only if documented | — |
   | DEV-002 | `StateSpace.index_of` | (2,1,1) → 29 | — |
   | DEV-003 | `SafetyGate.review` or `apply_action` | override at (3,1,1) | — |
   | DEV-004 | `SyntheticPatient.perform_set` fragment | set 1 output 5/5, 0.80, 0.94, 16.46 s (DATA_FLOW §6) | — |
   | EDU-001 | n/a | 855 tests, 7 files, 22 questions | — |
   | DEV-004B | n/a (docs) | — | — |
   | DEV-005 | `reward_for_step` total line | E1 = 3.375 (RESEARCH_NOTES §8.2); easy-bias table row | — |
   | DEV-006 | `QLearningAgent.update` | H1-H7 or W-4 (0.3375 → 0.680625) | runner loop |
   | DEV-007 | `DynaQAgent.learn` | W-5 0.64125; fixed point ≈ 39 vs real ≈ 13.3 (RESEARCH_NOTES §10.3) | direct + planning |
   | DEV-008 | `GreedyAgentPolicy.propose` or `seed_sequence` | 252.9 s run; `fixed_easiest` 14.206 highest pooled return; H1/H2/H3 verdicts (EXPERIMENTS §8) | train → freeze → evaluate |
   | EDU-002, DOC-001 | n/a | file list, test count | — |
   At least 3 Mermaid diagrams in the journal in total (git timeline + 2 of the suggested ones), all passing the EDU-002 validator.
8. **DEV-001 (no task directory):** evidence = `docs/DECISIONS.md` (D-001..D-015 and the "Rationale for engineering decisions made in DEV-001" sections), `docs/ROADMAP.md` stage description, `README.md`, the content of the earliest infrastructure commit (`git show --stat 6d2587b`, and whatever `92d7a80` contains), `tests/test_smoke.py`, `pyproject.toml`, `requirements.txt`. Mark as `לא ידוע (unknown)`: the brief text (not in the repository), the exact work date (give the commit date and label it as such), who wrote it, and any rationale for D-001..D-012 beyond "DEV-001 brief". Do not reconstruct a PLAN/REVIEW that never existed.
9. **Inconsistencies section** at the end of the journal (also summarised in CURRENT_STATE): stale ROADMAP status column, stale README "Current status"/layout, TASKS.md "DEV-001B DONE (not committed)" versus the commits that contain it (developer verifies), DEV-008 TASK.md header `IMPLEMENTING` versus STATUS.md `DONE`, MORNING_REPORT describing milestone 1 only, `.codex/`+`AGENTS.md` untracked. Orchestrator-owned items are reported to the Orchestrator in IMPLEMENTATION.md, not edited.
10. **EDU-002 and DOC-001 entries** are written in call 3 after the full suite passes; their "verdict" field says "ממתין ל-review בזמן הכתיבה; הסטטוס הסמכותי: `workflow/STATUS.md`" (RD-5).

### 4.2 `learning/CURRENT_STATE.md` (target 100-160 lines)
Header: "נכון ל-<date/time of writing>", the authoritative-status pointer (`workflow/STATUS.md`), banner. Then exactly these sections (titles tested):
1. `## 1. ארכיטקטורה נוכחית` — 5-10 lines + link to DATA_FLOW DF-1 (no duplicate diagram) and SYSTEM_OVERVIEW D2.
2. `## 2. רכיבים שהושלמו` — table: component, files, task, status label (`[מימוש]` + `[PROP]`/`[SIM]`), tests.
3. `## 3. אישורים ממתינים` — D-001..D-015 Preliminary/Proposed, D-020..D-044 Proposed (grouped), open advisor/physiotherapist questions (IDs only, no names), owner decisions: commit of milestone 2, `.codex/` + `AGENTS.md`, RD items of EDU-002/DOC-001 if any are still open.
4. `## 4. מגבלות ידועות` — short list with links: EXPERIMENTS §9-§10, RESEARCH_NOTES §6.5, §8.5, §9.5, §10.5, open review findings.
5. `## 5. ענף ונקודת שמירה אחרונה` — `git branch --show-current`, `git log --oneline -n 8` (hashes + subjects only), latest checkpoint `0c7b9c8`, `main` untouched, nothing pushed (verified at writing time).
6. `## 6. שינויים שלא נכנסו ל-commit` — the `git status --porcelain` output at writing time, grouped (modified / untracked) with one-line meaning per group, plus "milestone 2 awaits owner approval before commit".
7. `## 7. היכן בדיוק נעצר הפיתוח` — last completed task, last step of EDU-002/DOC-001 (e.g. "developer call 3 finished, full suite N passed, awaiting review"), what was not started.
8. `## 8. המשימה הבאה המומלצת` — from STATUS.md/ROADMAP (MILESTONE_2_REPORT is the next milestone step per STATUS.md "Milestone order"); then the owner gate (review + commit approval); then options needing approval (advisor questions A-1, A-3, A-5, A-6, Q-6, Q-16; DEV-009 Proposed). State explicitly that nothing is started automatically.
9. `## 9. איך לחדש עבודה` — the recovery procedure from STATUS.md / WORKFLOW.md §7 in 4-6 steps, with links.

### 4.3 Cross-references
- START_HERE (EDU-002) → CURRENT_STATE and journal; CURRENT_STATE → START_HERE, journal, STATUS.md; journal → CURRENT_STATE and each task folder. All links relative and validated by `test_relative_links_resolve`.

### 4.4 Tests (added in EDU-002 call 2/3 in `tests/test_learning_docs.py`)
- `test_journal_entries`: the 14 entry headings exist in the order of §4.1.4 (or the order documented by the developer, then the test encodes that order); each entry contains the 13 fixed subsection titles exactly once, in order.
- `test_journal_commit_refs`: every backticked token matching `^[0-9a-f]{7,40}$` in the journal and CURRENT_STATE is a prefix of one of the 7 known commits (constant list in the test, matching the Orchestrator's list).
- `test_journal_dates_have_sources`: every `YYYY-MM-DD` in the journal occurs in some file under `workflow/tasks/`, `workflow/STATUS.md`, `docs/` or `learning/MORNING_REPORT.md`, or on a line that also contains an allowed commit hash (git-timeline rows).
- `test_current_state_sections`: the 9 section titles of §4.2 exist; the file contains `backend-development`, `0c7b9c8` and a link to `workflow/STATUS.md`.
- Shared EDU-002 tests (links, paths, symbols, excerpts, Mermaid, privacy, status honesty) cover both files.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `learning/DEVELOPMENT_JOURNAL.md` | create (call 1: history entries; call 3: EDU-002, DOC-001 entries, final pass) | developer |
| `learning/CURRENT_STATE.md` | create (call 3, last) | developer |
| `workflow/tasks/DOC-001/IMPLEMENTATION.md` | create (Cycle 1: call 1 and call 3 sections) | developer |
| `README.md` "Current status" + layout lines, `docs/ROADMAP.md` status column | factual correction **only if RD-4 = (a)** | developer |
| `tests/test_learning_docs.py` | journal/CURRENT_STATE checks (§4.4) | developer (EDU-002 calls) |
| `workflow/tasks/DOC-001/REVIEW.md`, optional `tests/review/test_doc001_independent.py` | create | reviewer |
| `CLAUDE.md`, `workflow/**` status files, `learning/MORNING_REPORT.md` | **no change** by developer | Orchestrator |

### Expected mathematical behaviour
No new mathematics. Every number in the journal is copied from a cited file (or computed by the EDU-002 worked-example tests W-1..W-9) and keeps its `[SIM]` label.

## 5. Risks and dependencies
- **Context load:** 44 task files; call 1 must read selectively (TASK statement, PLAN §design/decisions/AC, IMPLEMENTATION changes/tests/deviations, REVIEW findings/verdict).
- **Rationale fabrication risk:** paraphrasing can drift into invented reasons; every point 5/6 needs a citation or `לא ידוע`.
- **Git facts:** the Orchestrator's commit list must be verified; if `git show --stat` contradicts it (e.g. which tasks 6d2587b contains), the git output wins and the difference is reported.
- **Time-sensitive content:** CURRENT_STATE becomes stale after the review verdict (RD-5 mitigates).
- **Privacy:** `git log` shows the author name and e-mail; use `--format='%h %ad %s'` only. Agent reports may contain names (e.g. advisor in ADVISOR_QUESTIONS headings); do not copy them.
- **Depends on** EDU-002 call 2 for the tests that check the journal; on EDU-002 call 3 for START_HERE links.

## 6. Decisions required (human approval)
Routine and reversible (delegable to the Orchestrator). None is clinical or academic.
| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| RD-4 | Stale status text in developer-owned `README.md` ("Current status", layout) and `docs/ROADMAP.md` (status column) contradicts CURRENT_STATE | (a) developer corrects only those status lines/layout entries, factual, listed in IMPLEMENTATION.md; (b) record as known inconsistency only | (a) | documentation |
| RD-5 | CURRENT_STATE and the EDU-002/DOC-001 journal entries are written before the review verdict | (a) write "awaiting review at time of writing" + pointer to `workflow/STATUS.md` as authoritative; (b) an extra short developer call after the verdict | (a); (b) only if the owner wants the file final | process |
| RD-6 | Checkpoint commits (6d2587b, 7af6788, 0c7b9c8) are not tasks | (a) a git-timeline section + commit field per entry; (b) separate 13-question entries for checkpoints | (a) | documentation |
| RD-7 | Orchestrator-owned inconsistencies (TASKS.md DEV-001B "not committed", DEV-008 TASK.md status header) | Orchestrator fixes them / leaves them | Orchestrator fixes (outside developer ownership) | process |
Not approvable and not to be resolved in these files: any open clinical/academic question; the journal reports them as open.

## 7. Acceptance criteria
- **AC-1 Entries.** `learning/DEVELOPMENT_JOURNAL.md` has entries for DEV-001, DEV-001B, RES-002, DEV-002, DEV-003, DEV-004, EDU-001, DEV-004B, DEV-005, DEV-006, DEV-007, DEV-008, EDU-002, DOC-001 in chronological order (test).
- **AC-2 13 questions.** Each entry contains the 13 fixed subsection titles once, in order (test); no subsection is empty; "not applicable" is explicit.
- **AC-3 Links.** Each entry except DEV-001 links to its existing TASK, PLAN, IMPLEMENTATION and REVIEW files (EDU-002/DOC-001: those existing at writing time); all links resolve (test). DEV-001 states that no task directory exists and lists the evidence used.
- **AC-4 Commits.** Only the 7 known commits are referenced (test); each milestone 2 entry says it is not committed; the git timeline matches `git log --oneline --all` (reviewer).
- **AC-5 No fabrication.** Every date has a source (test); every point 5 and 6 cites D-xxx / PLAN / REVIEW / DECISIONS or says `לא ידוע (unknown)`; DEV-001 marks the brief text, work date and D-001..D-012 rationale as unknown or as "DEV-001 brief" only. Reviewer samples ≥ 10 claims and finds each in the cited source.
- **AC-6 Evidence.** ≥ 6 source-verified code excerpts (DEV-002, DEV-003, DEV-004, DEV-005, DEV-006, DEV-007, DEV-008: at least 6 of 7); a numerical example in each code entry, each copied from a cited doc or a W-n test; ≥ 3 Mermaid diagrams passing the validator.
- **AC-7 Not a changelog.** Each entry's points 2, 3, 5, 7, 8 explain reasoning and data flow (reviewer judgement with examples); no paragraph repeated across entries (reviewer).
- **AC-8 CURRENT_STATE.** The 9 sections exist (test) and contain: branch `backend-development`, checkpoint `0c7b9c8`, the `git status --porcelain` list taken at writing time (reviewer compares, allowing for files created since), the stop point, the next recommended step (not started), pending approvals by ID, limitations with links.
- **AC-9 Resumability.** A reader with only `learning/CURRENT_STATE.md`, `learning/DEVELOPMENT_JOURNAL.md` and `workflow/STATUS.md` can name the active task, the next step and how to resume (reviewer walk-through, stated in REVIEW.md).
- **AC-10 Cross-references.** START_HERE ↔ CURRENT_STATE ↔ journal links exist and resolve.
- **AC-11 CLAUDE.md.** Not edited by the developer; reviewer confirms CLAUDE.md §7 contains the journal and CURRENT_STATE rules (R-6 satisfied by the Orchestrator).
- **AC-12 Privacy, language, status honesty.** Same checks as EDU-002 AC-14, AC-15; no author names or e-mails from git.
- **AC-13 Inconsistencies.** The inconsistencies of §4.1.9 are listed in the journal and CURRENT_STATE and reported in IMPLEMENTATION.md; developer-owned ones fixed only per RD-4; Orchestrator-owned ones untouched.
- **AC-14 Tests.** Full suite passes with warnings as errors; count reported.

## 8. Test strategy
- **Developer tests:** journal/CURRENT_STATE checks of §4.4 plus the shared EDU-002 doc tests; full suite.
- **Independent reviewer tests (optional, `tests/review/test_doc001_independent.py`):** parse the journal and check every linked task file exists and every cited `R-n` / `D-xxx` occurs in the cited file; compare the git timeline with `git log` output captured in the test via `subprocess` only if git is available (skip otherwise).
- **Parallel test design allowed?** No (sequential calls; reviewer after call 3).

## 9. Deferred (out of scope)
- Rewriting or correcting `learning/MORNING_REPORT.md`, `workflow/TASKS.md`, TASK.md headers (Orchestrator).
- Committing anything; the milestone report (MILESTONE_2_REPORT, Orchestrator).
- Any code change; any decision status change in `docs/DECISIONS.md`.

## 10. Developer handoff prompt — Call 1 (DOC-001 part A; first of the three calls)
```
Task ID: DOC-001 (call 1 of 3; calls 2-3 are in workflow/tasks/EDU-002/PLAN.md §10)
Input files: workflow/tasks/DOC-001/{TASK,PLAN}.md; workflow/tasks/EDU-002/PLAN.md §4.1 (conventions, binding);
  CLAUDE.md; workflow/STATUS.md; workflow/TASKS.md; workflow/WORKFLOW.md; for each of DEV-001B, RES-002, DEV-002,
  DEV-003, DEV-004, EDU-001, DEV-004B, DEV-005, DEV-006, DEV-007, DEV-008: workflow/tasks/<ID>/{TASK,PLAN,
  IMPLEMENTATION,REVIEW}.md (read selectively); docs/{DECISIONS,ROADMAP,RESEARCH_NOTES,EXPERIMENTS}.md; README.md;
  learning/MORNING_REPORT.md (read-only); git: `git log --all --format="%h %ad %d %s" --date=short`,
  `git show --stat <hash>` for 92d7a80 d5881b3 7f29d76 d4fa6ea 6d2587b 7af6788 0c7b9c8, `git status -sb`.
Approved decisions: milestone 2 authorization (routine reversible decisions pre-approved, gate A delegated);
  D-016..D-019 Approved; D-001..D-015 Preliminary/Proposed; D-020..D-044 Proposed. RD-4..RD-7 as recorded by the
  Orchestrator in TASK.md.
Expected outputs: learning/DEVELOPMENT_JOURNAL.md with header, sources/honesty rules, git timeline (table + Mermaid),
  full entries DEV-001 .. DEV-008 (PLAN §4.1), placeholders for EDU-002 and DOC-001 marked "יושלם בקריאה 3",
  and the inconsistencies section; workflow/tasks/DOC-001/IMPLEMENTATION.md "Cycle 1 — call 1".
Scope restrictions: write only learning/DEVELOPMENT_JOURNAL.md and workflow/tasks/DOC-001/IMPLEMENTATION.md
  (plus README.md/docs/ROADMAP.md status lines only if RD-4 = (a)). No code, no tests in this call, no CLAUDE.md,
  no workflow status files, no MORNING_REPORT. No commit. Git commands are read-only.
Acceptance criteria: DOC-001 AC-1..AC-7, AC-12, AC-13 for the entries written in this call (tests for them arrive
  in call 2; follow the conventions now so they pass).
Instructions:
 1. Use exactly the 13 subsection titles of PLAN §4.1.6, in order, in every entry.
 2. Every rationale and alternative cites a source (D-xxx, PLAN §, REVIEW R-n) or says "לא ידוע (unknown)".
    Never invent a date, reason, reviewer finding or commit. Dates: from TASK/IMPLEMENTATION/REVIEW files or
    `git log --date=short` (labelled "תאריך commit").
 3. DEV-001 has no task directory: use only the evidence in PLAN §4.1.8 and mark unknowns.
 4. Verify the commit list against git; if git disagrees with the Orchestrator's list or with TASKS.md/STATUS.md,
    git wins; report the difference in IMPLEMENTATION.md. Milestone 2 entries say "לא נכלל ב-commit".
 5. Code excerpts start with "# source: <path>" and are copied verbatim from the CURRENT code; numbers are copied
    from the cited docs with their [SIM] label.
 6. Privacy: no author names or e-mails (use `--format` without %an/%ae), no personal names from any document,
    no absolute paths. Hebrew prose with English technical terms.
 7. Run .venv/Scripts/python.exe -m pytest (must still pass) and report files changed, counts and open issues,
    including the inconsistencies found.
```
Call 3 (journal entries EDU-002 and DOC-001, CURRENT_STATE) is part of the EDU-002 call-3 prompt.

## 11. Reviewer handoff prompt
```
Task ID: DOC-001 (reviewer: Sonnet; one review, after developer call 3; may run after or together with the
  EDU-002 review but writes only DOC-001 files)
Input files: workflow/tasks/DOC-001/{TASK,PLAN,IMPLEMENTATION}.md; learning/DEVELOPMENT_JOURNAL.md;
  learning/CURRENT_STATE.md; learning/START_HERE.md; all workflow/tasks/<ID>/ files the journal cites;
  docs/DECISIONS.md; docs/ROADMAP.md; README.md; workflow/STATUS.md; CLAUDE.md; git (read-only).
Approved decisions: milestone 2 authorization; D-016..D-019 Approved; D-001..D-015 Preliminary/Proposed;
  D-020..D-044 Proposed; RD-4..RD-7 as recorded in TASK.md.
Expected outputs: workflow/tasks/DOC-001/REVIEW.md (Cycle 1) with verdict APPROVED / CHANGES_REQUIRED / BLOCKED;
  optional tests/review/test_doc001_independent.py.
Scope restrictions: write only REVIEW.md and tests/review/**. No commit.
Acceptance criteria: DOC-001 AC-1..AC-14 (PLAN §7).
Instructions:
 1. Run the full suite and the journal/CURRENT_STATE tests; read the tests to confirm they check what AC-1..AC-4
    and AC-8 require.
 2. Sample >= 10 factual claims (dates, files, findings, verdicts, rationales) across >= 6 entries and find each in
    the cited source; any unsourced rationale is a finding.
 3. Compare the git timeline with `git log --all --oneline --date=short`; confirm no invented hash and that milestone 2
    is described as uncommitted; compare CURRENT_STATE §6 with `git status --porcelain`.
 4. Check DEV-001: unknowns marked; no invented PLAN/REVIEW.
 5. Resumability walk-through (AC-9): using only CURRENT_STATE, the journal and STATUS.md, write in REVIEW.md the
    active task, the next step and the resume procedure; report gaps.
 6. Privacy: no author names/e-mails, no personal names (check against git author and the headings of
    docs/ADVISOR_QUESTIONS.md, without writing the names into REVIEW.md), no absolute paths.
 7. Confirm CLAUDE.md §7 contains the journal and CURRENT_STATE rules and that the developer did not edit CLAUDE.md.
 8. Findings as R-n with severity; at most 2 correction cycles for the task.
```
