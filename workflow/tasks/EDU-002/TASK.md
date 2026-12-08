# EDU-002: Expand the Hebrew learning materials

Author: Orchestrator · Created: 2026-12-05 · Status: DONE

## Task statement
Part of milestone 2, authorized by the human on 2026-12-05.

Read and expand (do not replace) SYSTEM_OVERVIEW, DATA_FLOW, CODE_MAP, DESIGN_DECISIONS, ALGORITHM_GUIDE, DEFENSE_QUESTIONS, GLOSSARY. Add START_HERE, HANDS_ON_GUIDE, CODE_WALKTHROUGH, EXPERIMENTS_GUIDE. CODE_WALKTHROUGH traces the 14 steps from configuration to episode end with real code excerpts and I/O examples. HANDS_ON_GUIDE gives exercises (file, object, parameter, exact command, expected behaviour, interpretation, how to undo) for difficulty levels, profiles, seeds, reward weights, alpha, gamma, epsilon, planning steps, valid actions and safety. ALGORITHM_GUIDE: traceable maths linked to code. DATA_FLOW: updated Mermaid diagrams (implemented/planned architecture, simulation sequence, Q-Learning update, Dyna-Q direct+planning, safety override, reward). DEFENSE_QUESTIONS: expanded per the brief. Validate/render Mermaid where possible and report if not.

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
| 2026-12-05 | IMPLEMENTING | DOC-001 call 1 done. `developer` call 2 delegated (tests + CODE_WALKTHROUGH, ALGORITHM_GUIDE, DATA_FLOW) |
| 2026-12-05 | IMPLEMENTING | EDU-002 call 2 done (tests/test_learning_docs.py, tests/test_learning_examples.py, CODE_WALKTHROUGH, ALGORITHM_GUIDE, DATA_FLOW; Orchestrator rerun 1687 passed). Call 3 split per PLAN §4.5 into 3a (HANDS_ON_GUIDE, EXPERIMENTS_GUIDE, SYSTEM_OVERVIEW, CODE_MAP) and 3b (DESIGN_DECISIONS, DEFENSE_QUESTIONS, GLOSSARY, START_HERE, DOC-001 part B). `developer` call 3a delegated |
| 2026-12-05 | IMPLEMENTING | Call 3a done (HANDS_ON_GUIDE with 12 exercises and 22 commands run, EXPERIMENTS_GUIDE, SYSTEM_OVERVIEW, CODE_MAP; Orchestrator rerun 1705 passed; results/ untracked). `developer` call 3b delegated |
| 2026-12-05 | IN_REVIEW | Call 3b done (DESIGN_DECISIONS, DEFENSE_QUESTIONS, GLOSSARY, START_HERE, journal entries EDU-002/DOC-001, CURRENT_STATE, README/ROADMAP status lines). Developer disclosed appending tests via a shell heredoc (instruction-level rule; file is within its ownership): Orchestrator checked no NUL/CR, parses, suite 1722 passed. Privacy grep clean. One `reviewer` (Sonnet) call reviews both tasks, separate REVIEW.md files |
| 2026-12-05 | DONE | Reviewer (Sonnet) Cycle 1: APPROVED (EDU-002 AC-1..AC-17, DOC-001 AC-1..AC-14); suite 1745 passed incl. 23 reviewer tests; 6 hands-on snippets run from saved files and 4 CLI commands reproduced. Minor findings: EDU-002 R-1 (DEFENSE Q23 over-generalises limited AUC drop; n=100 inconclusive) and stale CURRENT_STATE sections 2/7 (DOC-001 R-3) are fixed in a post-approval closing call ordered by the Orchestrator together with the START_HERE link to learning/MILESTONE_2_REPORT.md; R-2/R-3 test-strictness notes and the heredoc process breach accepted as known limitations. Not committed. |

## Verbatim brief (Phase 7, from the milestone 2 brief)

## Phase 7 — EDU-002: Expand the existing learning materials

This is a critical requirement.

Do not discard or replace the previous Hebrew learning documents with generic summaries.

Read them and expand them based on the actual implementation.

Maintain:
- SYSTEM_OVERVIEW.md
- DATA_FLOW.md
- CODE_MAP.md
- DESIGN_DECISIONS.md
- ALGORITHM_GUIDE.md
- DEFENSE_QUESTIONS.md
- GLOSSARY.md

Add:
- START_HERE.md
- DEVELOPMENT_JOURNAL.md
- HANDS_ON_GUIDE.md
- CODE_WALKTHROUGH.md
- EXPERIMENTS_GUIDE.md
- CURRENT_STATE.md

Write owner learning materials in Hebrew while preserving English technical terminology.

The owner must understand the architecture and code flow without memorizing every line.

### CODE_WALKTHROUGH.md

Provide actual implementation walkthroughs with references to real files, classes and function names.

Trace:

1. Creating a difficulty configuration.
2. Creating a state.
3. Enumerating valid actions.
4. Selecting an action.
5. Checking safety constraints.
6. Applying a transition.
7. Running a simulated patient set.
8. Generating performance observations.
9. Calculating the individual reward components.
10. Updating the Q-table.
11. Updating the Dyna-Q model.
12. Performing planning steps.
13. Choosing the next action.
14. Completing or terminating the episode.

Use small excerpts from the actual implemented code.

Explain how data moves between modules.

Include input and output examples.

Do not invent function names or describe functionality that has not been implemented.

### HANDS_ON_GUIDE.md

Provide practical exercises the project owner can perform independently.

For each exercise specify:
- Which file to open.
- Which class, configuration or function to inspect.
- Which parameter to change.
- The exact command to run.
- The expected behavior.
- How to interpret the result.
- How to undo the experimental change.

Include exercises involving:
- Difficulty levels.
- Patient profiles.
- Random seeds.
- Reward weights.
- Learning rate.
- Discount factor.
- Exploration rate.
- Dyna-Q planning steps.
- Valid actions and safety constraints.

Prefer configuration changes over editing core algorithm code.

### ALGORITHM_GUIDE.md

Explain the mathematical foundations with manually traceable examples.

Include:
- State space and action space.
- State indexing.
- Transition semantics.
- Reward calculation.
- Q-table structure.
- Bellman update.
- Temporal-difference error.
- Epsilon-greedy exploration.
- Dyna-Q internal model.
- Real versus simulated updates.
- Terminal-state behavior.
- Limitations of the Markov assumption.

Show the relationship between equations and actual Python code.

### DATA_FLOW.md

Update the diagrams using Mermaid.

Include:
- Current implemented system architecture.
- Planned complete architecture.
- Full simulation sequence diagram.
- Q-Learning update flow.
- Dyna-Q direct learning and planning flow.
- Safety override flow.
- Reward calculation flow.

Distinguish implemented modules from planned ones.

Validate or render Mermaid diagrams where technically possible. Report if rendering was not performed.

### DEFENSE_QUESTIONS.md

Expand the existing defense questions with answers grounded in the actual implementation.

Include questions about:
- Why Dyna-Q was selected.
- Why tabular learning was sufficient.
- Why an independent simulator was necessary.
- Why a safety layer was separated from RL.
- What changes when planning steps equal zero.
- How rewards influence future actions.
- How invalid actions are prevented.
- How stochastic behavior affects the model.
- Why results do not establish clinical effectiveness.
- How the algorithm could later connect to MediaPipe and the frontend.
- Which parameters remain unapproved and why.
