# RES-002: Reference document review and MDP design validation

Author: Orchestrator · Created: 2026-12-04 · Status: DONE

## Task statement
Part of the overnight milestone "Research and Simulation Foundation" authorized by the human on 2026-12-04.

Review all available reference documents and validate the MDP design. Analyse: state representation, action space, transition model, Markov property limitations, decision-step granularity, episode semantics, terminal states, original Model A, proposed fatigue-augmented Model B, patient performance observations, reward function requirements, cold-start behaviour, safety constraints, Dyna-Q model and planning requirements. Clearly separate (1) original requirements, (2) verified academic evidence, (3) engineering proposals, (4) simulation-only assumptions, (5) decisions requiring academic/clinical approval. Inspect original equations and diagrams where technically possible; report inaccessible content. Do not fabricate sources or clinical evidence. Update the design and research docs. Produce a concise list of questions for the advisor and the physiotherapist.

## Restrictions
- Milestone authorization (human, 2026-12-04, "Overnight Milestone - Research and Simulation Foundation"): routine, reversible engineering decisions within scope are pre-approved; gate A is delegated to the Orchestrator for those.
- NOT delegated: clinical thresholds, changes to the academic model, irreversible architectural decisions, new dependencies (beyond the standard library, NumPy and pytest). Unresolved academic or clinical items are documented as open questions; work continues with explicitly labelled **simulation-only** assumptions.
- At most 2 correction cycles. If significant issues remain, stop this task and record the reason.
- Excluded from the whole milestone: final reward function, Q-Learning, Dyna-Q, MediaPipe, OpenCV, FastAPI, database persistence, authentication, frontend, clinical treatment recommendations.
- No commits of milestone work (only the infrastructure commit was authorized). No push. Never touch `main`.
- Keep plans, code and reviews proportional; prefer meaningful tests to large test counts.
- Code and technical docs in English; owner learning material (`learning/`) in Hebrew with English technical terms.

## Inputs
- `references/project_specification.docx` (designated primary source in CLAUDE.md) and its extraction `references/extracted/project_specification.txt`
- `FINAL PROJECT.docx` at the repository root (official document on `origin/backend-development`; a newer revision of the specification, extracted to `references/extracted/final_project_official.txt`)
- `ראיון עם פיזיוטרפיסטית.docx` (official physiotherapist interview on the remote; extracted to `references/extracted/physiotherapist_interview.txt`)
- `references/notebooklm_mdp_research.txt` (research assistance, not verified evidence)
- `references/tsiakas_2015.pdf`
- `final project presentaion.pptx` (not extracted; report as not reviewed unless readable)
- `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`

## Approved decisions that apply
- Milestone authorization (2026-12-04), as summarised under Restrictions.
- D-016 to D-019 (development infrastructure). All design decisions D-001 to D-015 remain Preliminary/Proposed: treat them as the working baseline, not as approved.

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-04 | Milestone brief incl. this task | Authorized | Routine reversible decisions pre-approved; academic/clinical decisions are not |
| 2026-12-04 | Gate A (delegated): PLAN.md | Orchestrator, under the milestone authorization | Documentation scope approved as routine. Decision items handled as follows. |
| 2026-12-04 | DR-1 authoritative spec file | NOT decided (human) | No substantive difference was found between the two versions, so there is no impact on this milestone. CLAUDE.md stays unchanged, and the item goes into the advisor/owner questions. |
| 2026-12-04 | DR-2 task renumbering (D-021) | Given by the human's milestone brief | Recorded as Proposed in DECISIONS.md, with the milestone brief as source |
| 2026-12-04 | DR-3..DR-9 (decision step, episode semantics, repetitions per set/session, angle meaning and zone unit, Model B, independent safety layer, cold start) | NOT decided (academic/clinical) | Documented as Proposed or open questions. The milestone continues with labelled **simulation-only** assumptions (per-set step, Goal/Quit/SafetyStop outcomes, Model A only). |
| 2026-12-04 | DR-10 D-022/D-024/D-025/D-027 | Proposed working basis for simulation only | Not approved |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-04 | NOT_STARTED | Task record created by the Orchestrator |
| 2026-12-04 | PLANNING | `planner` (Opus) wrote PLAN.md |
| 2026-12-04 | IMPLEMENTING | Gate A delegated (see log). `developer` (Sonnet) delegated |
| 2026-12-04 | IN_REVIEW | Developer updated 5 docs; 441 passed. The Orchestrator extracted `references/extracted/tsiakas_2015.txt` (pdftotext) for citation checks. `reviewer` (Opus) delegated |
| 2026-12-04 | DONE | Reviewer Cycle 1: APPROVED. All 10 ACs pass; citations verified (Tsiakas 24/24, spec 25/25, interview 9/9). Minor findings: R-1 (stochastic-termination caveat) and R-2 (safety stop: terminal vs truncation) carried into DEV-003 planning; R-3 (3 Tsiakas citations without a page) deferred. |
