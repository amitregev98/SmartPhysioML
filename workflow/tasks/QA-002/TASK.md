# QA-002: Historical type suppressions (Phase 1)

> **INT-001 renumbering note (2026-12-20):** D-046 in this task is now **D-062** in docs/DECISIONS.md. Main already uses D-046..D-061 for different (web-app) decisions; this record is historical and its IDs are left as written.

Author: Orchestrator · Created: 2026-12-06 · Status: PLANNING

## Task statement
Milestone 3 ("Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning"), PHASE 1. Faithful summary; the verbatim brief is the appendix of `workflow/tasks/QA-002/TASK.md` and governs.

Investigate the diagnostics hidden behind historical `# type: ignore` comments (QA-001 audit: 117 diagnostics on 89 lines behind 108 comment lines; rediscover with the real config). Classify every diagnostic (genuine runtime defect, incorrect annotation, missing narrowing, intentional invalid-input test, test-double/protocol mismatch, NumPy stub limitation, other analyzer limitation), fix shared root causes, prioritise production and safety code, keep every test and expected exception, and leave only classified, justified, narrow suppressions. Produce a before/after inventory. Independent reviewer approval required.

## Scope
- In scope: the PHASE 1 requirements and deliverables of the brief.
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
- `pyrightconfig.json` (unchanged basic mode), QA-001 records (`workflow/tasks/QA-001/`, `learning/QA_001_REPORT.md` §7), `docs/DECISIONS.md` D-045.

## Approved decisions that apply
- Owner authorisation in the Milestone 3 brief (2026-12-06): the work items listed under "Explicit authorization for this milestone". Research and clinical decisions remain Proposed.
- D-001..D-045 as recorded in `docs/DECISIONS.md` (only those marked Approved are approved).

## Approvals log
| Date | Item | Decision by human | Notes |
|------|------|-------------------|-------|
| 2026-12-06 | Milestone 3 brief | Given by the human | Unattended execution; routine reversible decisions by the Orchestrator, documented |
| 2026-12-06 | PLAN.md rev 1 gate | Orchestrator (routine, reversible; brief authorises) | Plan accepted. O-1 (a) add tests/test_type_suppression_policy.py with tags invalid-input, test-double, numpy-stub, analyzer-limit. O-2 (a) remove the stale comment in tests/review/test_review_hook_fail_closed_cycle2.py only if the stale-mode audit proves it hides nothing (comment-only, AST-identical, by R1). O-3 decision ID D-046 reserved for QA-002, status Preliminary. O-4 (a) unreachable-None paths raise TypeError, recorded Preliminary pending owner review. O-5 (a) audit helpers stay in the scratchpad; method documented in the inventory; revisit at Phase 10 |

## Status history
| Date | Status | Note |
|------|--------|------|
| 2026-12-06 | PLANNING | Task record created |
| 2026-12-06 | PLAN APPROVED | Orchestrator gate; baseline B1-B6 by the Orchestrator, then D1 |
| 2026-12-07 | IMPLEMENTED | D1 (production + developer tests), R1 (review tests, comment-only), D2 (inventory, policy test, D-046, journal, CURRENT_STATE) |
| 2026-12-07 | DONE | R2 fresh verification APPROVED (Cycle 1). Orchestrator closing run: 1809 passed, pyright 0/0, HEAD 15925d3, nothing staged. Process note R-2: D2 appended the D-046 rationale with a Bash heredoc instead of Edit (developer-owned file, content verified correct by R2); recorded here, no rework. Not committed (milestone 3 is not auto-committed). |

## Verbatim brief (Milestone 3)

# Milestone 3 — Advanced Reinforcement Learning, Patient Personalization and Longitudinal Learning

## 1. Mission

You are continuing the SmartPhysioML / Adaptive Shoulder Rehabilitation final engineering degree project.

The owner is responsible for backend engineering, reinforcement learning, mathematical modeling, research, simulation and algorithm integration.

The project partner is developing the frontend, camera functionality and hand-tracking functionality independently.

Your mission is to substantially advance the backend and research capabilities through a complete, independently reviewed development milestone.

Work autonomously through the phases below, respecting the existing multi-agent workflow, file ownership, research integrity and engineering documentation requirements.

Do not merely produce a plan. Execute the implementation, experiments, verification, documentation and independent review.

All implementations and findings in this milestone are experimental and simulation-based, not clinically validated.

---

## 2. Current project baseline

Known completed work:

- Infrastructure and multi-agent development workflow.
- Model A difficulty representation.
- State and action spaces.
- Independent safety layer.
- State transitions and episode handling.
- Synthetic patient simulator.
- Experimental reward function.
- Q-Learning.
- Dyna-Q.
- Baseline policies and experimental evaluation.
- Hebrew learning materials.
- Development journal and current-state documentation.
- Milestone 2 completed and saved in commit `672be78`.
- QA-001 independently approved.
- QA-001 reports 1760 passing tests.
- Pyright 1.1.414 reports zero visible diagnostics under basic mode.
- QA-001 may still be uncommitted. Verify the actual Git state.
- Approximately 117 diagnostics remain behind historical type-ignore comments.

Important research findings from Milestone 2:

- Dyna-Q did not demonstrate a stable advantage over Q-Learning across all conditions.
- Some apparent improvements came from choosing easier difficulty.
- The existing reward function can favor the easiest difficulty.
- RL did not consistently outperform fixed and rule-based baselines.
- The experimental results were reported without manipulating the simulator to favor the learning algorithms.
- Clinical and research decisions remain Proposed unless explicitly approved by the owner.

These findings must be preserved honestly.

---

## 3. Read the current project state

Before beginning, read:

- `CLAUDE.md`
- `README.md`
- `workflow/STATUS.md`
- `workflow/TASKS.md`
- `learning/CURRENT_STATE.md`
- `learning/MILESTONE_2_REPORT.md`
- `learning/QA_001_REPORT.md`
- Relevant sections of `learning/DEVELOPMENT_JOURNAL.md`
- `docs/DECISIONS.md`
- `docs/ADVISOR_QUESTIONS.md`
- `docs/MDP_DESIGN.md`
- `docs/EXPERIMENTS.md`
- `docs/RESEARCH_NOTES.md`
- `docs/EXERCISE_GEOMETRY.md`

Inspect the actual implementation and existing tests before planning changes.

Do not assume filenames, class names or interfaces that have not been verified in the repository.

Do not unnecessarily load all historical reports into every agent's context.

---

## 4. Multi-agent orchestration

Use the existing registered Planner, Developer and Reviewer agents.

The orchestrator must coordinate actual agent calls rather than impersonating all three roles.

For every task, maintain:

- TASK.md
- PLAN.md
- IMPLEMENTATION.md
- REVIEW.md

Use Sonnet for most implementation and routine reviews.

Reserve Opus for difficult mathematical reasoning, research design, critical architectural decisions and complex reviews when genuinely needed.

Group closely related work when it reduces context and token consumption without weakening independent verification.

Requirements:

- Planner defines scope, acceptance criteria and test strategy.
- Developer implements the accepted plan.
- Reviewer independently inspects the implementation and verifies its claims.
- Orchestrator records the verdict and updates the project state.

Allow at most two normal correction cycles per task.

If a task remains blocked after Cycle 2, record the blocker and proceed with independent tasks.

Do not repeatedly restart completed or approved tasks.

Respect the existing file-ownership rules. Do not bypass hooks through shell writes.

Maintain recoverable progress after each completed task.

---

# PHASE 0 — Baseline verification and checkpoint

Verify:

- Active branch is `backend-development`.
- Actual HEAD and remote-tracking state.
- Existing staged and unstaged changes.
- QA-001 completion and reviewer approval.
- Full pytest suite.
- Pyright basic-mode results.
- The QA-001 changes do not contain unexpected modifications.

If QA-001 is still uncommitted and its review and regression checks are satisfactory, the owner authorizes a LOCAL checkpoint commit containing QA-001 only.

Include `pyrightconfig.json` if it correctly preserves the reviewed basic-mode configuration.

Record the exact development-tool version and installation instructions.

Use explicit staging paths. Never use `git add .`.

Do not stage `.codex/` or `AGENTS.md`.

Do not stage references, private documents, generated caches, credentials, patient information or virtual environments.

Do not push the QA-001 checkpoint automatically.

If the baseline cannot be verified, preserve the working tree and report the problem. Do not perform destructive recovery operations.

---

# PHASE 1 — QA-002: Historical type suppressions

## Objective

Investigate the approximately 117 diagnostics hidden behind historical `# type: ignore` comments.

The number must be rediscovered using the actual repository and analyzer configuration.

## Requirements

Identify the original purpose of every historical suppression.

Classify each diagnostic into:

- Genuine runtime defect.
- Incorrect type annotation.
- Missing type narrowing.
- Intentional invalid-input test.
- Test-double or protocol mismatch.
- NumPy stub limitation.
- Other analyzer limitation.

Fix shared root causes rather than mechanically modifying every line.

Prioritize production code and safety-related code.

For tests that intentionally pass invalid inputs, preserve the original behavior and expected exceptions.

Do not remove, weaken, skip or rewrite independent tests merely to eliminate diagnostics.

Do not introduce broad ignores, unnecessary casts or `Any`.

Narrowly scoped and documented suppressions are permitted only when justified.

Preserve the reviewed mathematical behavior and existing experimental results.

If resolving a diagnostic requires changing the reward, Q-Learning, Dyna-Q, safety behavior or scientific results, document the issue and defer the behavioral change for owner approval.

## Acceptance criteria

- All baseline tests remain valid.
- No unexplained visible Pyright basic-mode errors.
- Every remaining suppression is classified and justified.
- A before-and-after diagnostic inventory exists.
- Regression behavior is preserved.
- Independent reviewer approval.

Do not spend the entire milestone pursuing analyzer limitations. After two correction cycles, record justified remaining limitations and proceed.

---

# PHASE 2 — RES-003: Reward function research

## Objective

Investigate why the current experimental reward favors easier difficulty and identify scientifically defensible alternative reward formulations.

This is a research task, not authorization to replace the current reward.

## Research requirements

Analyze the existing reward mathematically.

Explain the contribution of each term:

- Accuracy.
- Movement quality.
- Completion.
- Time.
- Early termination.
- Difficulty-related terms, if present.
- Other implemented components.

Investigate:

- Reward hacking.
- Objective misspecification.
- Reward scaling and normalization.
- Trade-offs between challenge and success.
- Improvement relative to previous performance.
- Safe progression.
- Potential-based reward shaping and its assumptions.
- The distinction between immediate performance and long-term improvement.
- Whether additional historical variables would affect the Markov property.

Use the existing project research references where available.

If reliable external scholarly research access is available, use relevant primary sources and record verifiable bibliographic references.

Do not invent papers, citations, author claims or clinical recommendations.

Separate:

1. Findings supported by literature.
2. Findings supported by the existing simulator.
3. Engineering hypotheses.
4. Unresolved clinical assumptions.

Do not invent clinically valid difficulty thresholds, pain thresholds, fatigue measurements or rehabilitation prescriptions.

## Deliverables

Create a focused research document, such as:

`docs/REWARD_RESEARCH.md`

Include:

- Mathematical explanation of the current reward.
- Evidence of why the easiest difficulty is favored.
- At least three scientifically motivated candidate formulations.
- Equations and parameter meanings.
- Assumptions and potential weaknesses.
- Risks of creating circular experimental objectives.
- A proposed experimental protocol.
- Questions for the advisor and physiotherapist.

The existing reward must remain the unchanged baseline.

---

# PHASE 3 — DEV-009: Experimental reward strategies

## Objective

Implement configurable experimental reward alternatives for comparison against the existing reward.

Do not replace the production-facing default.

## Design

Implement at least three distinct candidate strategies where mathematically justified.

Possible approaches include:

1. Challenge-aware reward.
2. Performance-improvement reward.
3. Balanced success-and-difficulty reward.
4. Potential-based shaping, if its assumptions can be satisfied and stated accurately.

The planner must choose the actual strategies based on RES-003.

Avoid duplicating existing reward modes. Extend or reuse current implementations where appropriate.

Each strategy must expose:

- Clearly defined input contract.
- Configurable coefficients.
- Reward breakdown.
- Documented mathematical formula.
- Explicit experimental assumptions.
- Deterministic behavior.
- Validation of configuration and input ranges.

Keep reward computation separate from:

- Safety enforcement.
- Agent action selection.
- Hidden simulator variables.
- Clinical decision-making.

Do not allow the reward to override safety restrictions.

Do not give the agent direct access to latent simulator ability or fatigue values that would not be observable in a real system.

If a reward uses historical performance, explicitly identify its additional context and implications for the Markov state representation.

Do not claim policy invariance for shaping unless the necessary assumptions are actually satisfied.

## Required tests

- Mathematical worked examples.
- Boundary cases.
- Missing observations.
- Invalid configuration.
- Numeric stability.
- Reward decomposition.
- Determinism.
- No accidental access to hidden simulator state.
- Baseline reward remains unchanged.
- Safety and episode semantics remain unchanged.

All candidate reward models remain experimental and require future advisor approval.

---

# PHASE 4 — DEV-010: Learning persistence

## Objective

Allow reinforcement-learning state to be saved and restored across sessions.

The system must eventually support learning over multiple rehabilitation sessions without restarting from an empty Q-table every time.

## Persisted information

Inspect the actual Q-Learning and Dyna-Q implementation and determine which state is necessary for valid continuation.

Consider:

- Q-table values.
- State and action mappings.
- Agent configuration.
- Learning rate.
- Discount factor.
- Exploration settings and schedule.
- Number of completed updates.
- Relevant counters.
- Dyna-Q internal transition model.
- Observed state-action pairs.
- Stochastic model statistics, if applicable.
- Random-number-generator states.
- Schema version.
- Algorithm version.
- Reward configuration fingerprint.
- Difficulty configuration fingerprint.

Persist all information necessary for reproducible continuation, or explicitly document why certain state is not persisted.

## Architecture

Create a persistence abstraction separated from the learning algorithms.

Use a simple local storage implementation suitable for synthetic experiments and backend development.

Prefer safe, transparent serialization such as JSON and validated numeric arrays.

Do not use unsafe pickle-based loading.

Do not introduce a production database or external cloud storage service.

Do not store real patient data.

Implement:

- Save.
- Load.
- Validation.
- Schema versioning.
- Compatibility checking.
- Corrupted-file handling.
- Atomic file replacement where supported.
- Explicit missing-checkpoint behavior.
- Clear errors for incompatible configurations.

Do not silently reset an incompatible or corrupted learning model.

## Acceptance criteria

A deterministic test must compare:

A. An agent that learns continuously for N + M steps.

B. An identical agent that learns for N steps, saves its state, loads it into a new instance and continues for M steps.

Where reproducible continuation is supported, the resulting agent state, actions, Q-table and internal model must match under identical observations and random streams.

Test both Q-Learning and Dyna-Q.

Test missing, malformed, incompatible and corrupted checkpoints.

Document the persistence format and how it can be extended to a database later.

---

# PHASE 5 — DEV-011: Patient personalization

## Objective

Create a backend abstraction that supports separate reinforcement-learning state for different synthetic patients.

A patient must not automatically share another patient's learned Q-values or history.

Use opaque synthetic patient identifiers.

Do not store names, medical records or personally identifying information.

## Requirements

Implement a patient-learning context that can manage:

- Synthetic patient identifier.
- Associated algorithm instance.
- Current difficulty.
- Learning configuration.
- Checkpoint reference.
- Session history.
- Observable performance summaries.
- Progress metrics.
- Relevant model version.

Support:

- Creating a new patient-learning context.
- Loading an existing context.
- Resuming an existing learning model.
- Separating different patient models.
- Explicitly resetting a model when requested.
- Cold-start behavior using documented experimental defaults.

Do not implement clinical personalization rules based on diagnoses.

Do not implement unapproved population-level transfer learning.

Do not allow hidden simulator variables to leak into the real-world-facing learning interface.

## Acceptance criteria

Demonstrate with synthetic patients that:

- Two patients can begin with identical model configurations.
- Different performance observations can produce different learned Q-tables.
- Updating patient A does not modify patient B.
- Saving and loading patient A does not affect patient B.
- Corrupted or incompatible data fails safely.
- Safety restrictions remain independent of learned preferences.

Document which parts are implemented engineering abstractions and which parts require future clinical decisions.

---

# PHASE 6 — DEV-012: Session management and longitudinal progress

## Objective

Develop the backend logic needed to organize multiple exercise sets into sessions and multiple sessions into a learning history.

Do not implement the frontend exercise experience.

Reuse the existing episode, transition, training and evaluation infrastructure.

Avoid creating parallel implementations of functionality that already exists.

## Requirements

Define a clear experimental session lifecycle.

Consider states such as:

- Created.
- Active.
- Completed.
- Terminated.
- Truncated.

Use the existing project terminology wherever possible.

Implement an appropriate mechanism to:

- Start a synthetic session.
- Load previous learning state.
- Record a completed exercise set.
- Validate incoming observations.
- Calculate the configured experimental reward.
- Apply safety constraints.
- Execute the permitted learning update.
- Record the selected and actually executed actions.
- Track session-level metrics.
- Finish or truncate a session.
- Save the updated learning state.
- Resume learning in a future session.

Handle duplicate submissions and invalid state transitions explicitly.

Do not accidentally apply the same learning update twice.

Define which operations are allowed after termination or truncation.

Do not use fabricated observations to hide missing data.

## Progress metrics

Implement descriptive, non-clinical metrics where justified:

- Historical average performance.
- Changes in target accuracy.
- Movement quality.
- Completed repetitions.
- Completion rates.
- Difficulty progression.
- Number of sessions.
- Return per session.
- Safety intervention counts.

Separate observed performance improvement from increasing task difficulty.

Do not claim that an increase in difficulty necessarily represents clinical recovery.

## Required tests

- Session lifecycle.
- Multiple exercise sets.
- Multiple sessions.
- Duplicate events.
- Invalid observations.
- Patient isolation.
- Checkpoint recovery.
- Terminal and truncated behavior.
- Early termination.
- Safety overrides.
- Learning continuity.
- Deterministic replay.

---

# PHASE 7 — DEV-013: Advanced experimental evaluation

## Objective

Perform a scientifically useful investigation into when Dyna-Q helps, when it does not and how reward design influences patient adaptation.

## Experimental integrity

Before executing the full experiments, write the protocol and hypotheses.

Record:

- Research questions.
- Candidate algorithms.
- Candidate reward strategies.
- Parameter values.
- Patient profiles.
- Number of repetitions.
- Random seeds.
- Training duration.
- Evaluation duration.
- Primary metrics.
- Secondary metrics.
- Statistical methods.
- Criteria for interpreting outcomes.

Freeze the protocol before evaluating the full results.

Any subsequent exploratory analyses must be clearly labeled as exploratory.

Do not change the protocol after seeing results merely to support a preferred conclusion.

## Required comparisons

Where feasible, compare:

- Existing fixed baselines.
- Existing rule-based baseline.
- Q-Learning.
- Dyna-Q with zero planning steps.
- Dyna-Q with different planning budgets.
- Existing baseline reward.
- Candidate reward strategies.

Investigate:

1. Learning curves and sample efficiency.
2. Performance stability.
3. Sensitivity to learning rate.
4. Sensitivity to discount factor.
5. Sensitivity to exploration parameters.
6. Sensitivity to planning steps.
7. Adaptation to changing synthetic patient ability.
8. Learning continuity across sessions.
9. Reward-driven preference for easy difficulty.
10. Frequency of safety interventions.

Use a staged experimental design rather than a full Cartesian product of every parameter.

Prefer informative comparisons with controlled computational cost.

Include all six existing synthetic patient profiles in the principal evaluation where applicable.

Use multiple independent random seeds.

Preserve fair random-number handling and paired comparisons where appropriate.

Do not allow evaluation data to influence training decisions unintentionally.

Distinguish training reward from independent evaluation metrics.

Do not use the candidate reward itself as the only criterion for declaring a candidate superior.

## Computational constraints

Run a small smoke experiment first.

Measure the runtime.

Choose a bounded full experimental budget based on the measured runtime and available resources.

Avoid unbounded hyperparameter searches.

Prefer a resumable experiment runner with explicit configuration and deterministic outputs.

If a full experiment becomes impractical, preserve completed outputs and clearly report what was not executed.

Do not fabricate missing experimental results.

## Outputs

Generate:

- Machine-readable CSV or JSON result files.
- Learning curves.
- Difficulty progression curves.
- Comparative plots.
- Parameter sensitivity plots.
- Session-continuity plots.
- Summary tables.

Reuse the existing SVG plotting infrastructure when appropriate.

Keep large generated outputs and temporary artifacts outside tracked Git files unless explicitly justified.

Document exact commands to regenerate the results.

Include uncertainty estimates and limitations.

Do not claim statistical significance without a justified analysis.

Do not claim that synthetic results demonstrate clinical effectiveness.

Create a report such as:

`docs/ADVANCED_EXPERIMENTS.md`

Report negative, mixed and unexpected results honestly.

---

# PHASE 8 — DEV-014: Backend integration contract

## Objective

Prepare a clearly documented backend interface for future integration with the partner's frontend application and hand-tracking implementation.

The partner already develops camera functionality and hand tracking.

Do not implement or replace those components.

## Requirements

Inspect the existing backend interfaces and define a minimal proposed data contract for receiving exercise performance observations.

Distinguish:

- Raw camera or landmark data.
- Derived movement measurements.
- Validated exercise performance observations.
- Reinforcement-learning inputs.
- Agent outputs.
- Safety decisions.
- Session summaries.

Avoid assuming that the partner already provides particular metrics.

Document:

- Required fields.
- Optional fields.
- Units.
- Coordinate conventions, if applicable.
- Missing-value semantics.
- Confidence or validity indicators, if applicable.
- Session identifiers.
- Exercise-set identifiers.
- Timestamp semantics.
- Input validation.
- Error handling.
- Output structure.
- Compatibility and versioning.

Do not treat missing movement-quality information as perfect movement quality.

Do not equate hand-landmark movement with anatomical shoulder range of motion without validation.

Where needed, provide separate candidate contracts for raw observations and already evaluated performance.

Do not lock in an interface before coordinating with the partner.

## Deliverables

Create:

`docs/INTEGRATION_CONTRACT.md`

Include:

- Proposed input and output examples in JSON.
- A data-flow diagram.
- Backend responsibilities.
- Frontend responsibilities.
- Open integration questions.
- A concise Hebrew coordination checklist for the partner.

Implement only the minimal internal adapter or validation abstraction justified by the existing backend architecture.

Do not implement HTTP endpoints, a production REST API, authentication, camera capture, MediaPipe, frontend pages or cloud deployment during this milestone.

Do not modify the partner's branch.

---

# PHASE 9 — EDU-003: Owner education and development journal

The owner is a final-year software engineering student who must understand, modify and defend the implemented system.

Documentation must teach the actual implementation rather than merely describe completed work.

Update existing learning files where appropriate.

Create additional guides only when they provide substantial new value.

## Required educational topics

Explain in Hebrew:

1. Why a reward function can produce unintended behavior.
2. How the alternative reward strategies work mathematically.
3. Why a higher reward does not automatically indicate better rehabilitation.
4. How Q-Learning and Dyna-Q persist their learning state.
5. Which information must be saved for reproducible continuation.
6. How two patients can learn differently using the same algorithm.
7. How the session manager connects observations, safety, reward and learning.
8. How learning continues across sessions.
9. How experimental parameters affect convergence and stability.
10. How to interpret experimental results without overstating their implications.
11. How the backend will eventually communicate with the partner's frontend.

## Practical exercises

Add practical, verified exercises for the owner.

Include examples of:

- Running a single synthetic patient session.
- Running multiple sessions.
- Saving and restoring a Q-table.
- Inspecting a saved Dyna-Q model.
- Comparing two synthetic patients.
- Changing a reward coefficient.
- Comparing Q-Learning and Dyna-Q.
- Changing planning steps.
- Running a parameter sensitivity experiment.
- Reading generated graphs and result files.

For every exercise, include:

- Purpose.
- Relevant files.
- Exact command.
- Parameters to modify.
- Expected behavior.
- Explanation of the result.
- How to restore the original configuration.

Execute the documented commands before describing them as verified.

## Code walkthrough

Use actual source files, classes and functions.

Trace at least one complete example through:

Synthetic observation → session manager → validation → safety → reward → agent update → updated difficulty → persistence → next session.

Verify all code excerpts, file paths and function names.

## Development journal

Maintain `learning/DEVELOPMENT_JOURNAL.md`.

Every completed task must record:

- The problem.
- The previous system state.
- The design choice.
- The alternatives considered.
- The implemented files.
- Relevant classes and functions.
- Input and output contracts.
- Relationships to existing components.
- Tests and verification.
- Remaining limitations.
- What the owner should understand.

Ensure QA task entries are covered by journal validation where appropriate.

Update:

- `learning/CURRENT_STATE.md`
- `learning/START_HERE.md`
- `learning/CODE_MAP.md`
- `learning/DATA_FLOW.md`
- `learning/ALGORITHM_GUIDE.md`
- `learning/HANDS_ON_GUIDE.md`
- `learning/EXPERIMENTS_GUIDE.md`
- `learning/DEFENSE_QUESTIONS.md`
- `learning/DESIGN_DECISIONS.md`
- `learning/GLOSSARY.md`

Update existing files selectively and avoid duplicating unchanged material.

The owner must be able to start a new Claude Code session using the updated project documentation.

---

# PHASE 10 — Final independent verification

After completing the development phases, perform a complete regression review.

Run:

- Full pytest suite.
- Pyright basic-mode analysis.
- Python syntax compilation.
- Relevant deterministic regression experiments.
- File-ownership tests.
- Persistence round-trip tests.
- Cross-session reproducibility tests.
- Patient-isolation tests.
- Safety and action-masking tests.
- Documentation validation.
- Git diff checks.

Verify that:

- No existing test was weakened.
- No existing test was removed or skipped without explicit justification.
- Existing default reward behavior is preserved.
- Existing Q-Learning and Dyna-Q mathematical behavior is preserved.
- Dyna-Q with zero planning steps retains its previously verified equivalence.
- Existing experimental findings were not overwritten.
- New reward models are explicitly experimental.
- Patient state does not leak between patients.
- Persistence is validated and versioned.
- Missing or invalid data is not silently accepted.
- No clinical thresholds were invented.
- No frontend or camera implementation was added.
- No real patient information was stored.
- No secrets or personal machine paths were introduced.
- No unnecessary runtime dependencies were introduced.

If a Mermaid renderer is available, verify the diagrams.

Otherwise, record that visual rendering was not performed. Structural tests alone are not evidence of correct visual rendering.

Do not maximize test count as a goal. Prioritize meaningful coverage and independent evidence.

---

# PHASE 11 — Final report

Create:

`learning/MILESTONE_3_REPORT.md`

Write the final report in Hebrew.

Include:

## Executive summary

- What was achieved.
- What was not achieved.
- Whether the milestone is fully or partially approved.

## Engineering results

- Tasks completed.
- Reviewer verdict per task.
- Files and modules added.
- Important classes and functions.
- Updated architectural structure.
- Implemented data flows.
- Persistence mechanism.
- Session continuity.
- Patient isolation.

## Research results

- Original reward limitation.
- Candidate reward equations.
- Experimental methodology.
- Actual numerical findings.
- Learning and adaptation graphs.
- Comparison against existing baselines.
- Cases where Dyna-Q did not outperform alternatives.
- Remaining research questions.
- Limitations of the simulator and interpretation.

## Quality assurance

- Tests before and after.
- Static-analysis results.
- Remaining diagnostic suppressions.
- Regression results.
- Privacy findings.
- Verification limitations.
- Process violations, if any.

## Owner learning

- Recommended reading order.
- Key files to understand.
- Suggested practical exercises.
- Important concepts for the final defense.

## Integration readiness

- What is ready for future integration.
- What requires information from the partner.
- What requires advisor or physiotherapist approval.
- Proposed next milestone.

## Git status

- Current branch.
- Exact HEAD.
- Local checkpoint commit, if created.
- Changed and new files.
- Uncommitted changes.
- Whether any remote state changed.

The report must distinguish verified results, proposals, assumptions and incomplete tasks.

Do not report a task as completed solely because its files exist.

---

# Operational rules for unattended execution

The owner may be asleep during execution.

For routine, reversible engineering decisions within the authorized scope, use conservative defaults and document the decision.

Do not stop to ask the owner about minor naming, formatting or implementation choices.

Explicit authorization for this milestone includes:

- Creating and modifying authorized backend files.
- Creating experimental reward strategies.
- Implementing local synthetic learning persistence.
- Implementing synthetic patient contexts.
- Implementing backend session management.
- Running local simulations and experiments.
- Creating generated CSV, JSON and SVG experimental outputs.
- Creating meaningful tests.
- Updating project and learning documentation.
- Creating the QA-001 LOCAL checkpoint only, subject to Phase 0 verification.
- Using existing installed development tools and dependencies.

It does NOT authorize:

- Paid services or additional charges.
- Installation of unnecessary dependencies.
- Uploading data to external services.
- Clinical decisions.
- Destructive file operations.
- Changes to the partner's code.
- Changes to the main branch.
- Disabling security or ownership restrictions.

If additional dependencies or consequential approvals are necessary, record the blocker and continue with independent work rather than halting the entire milestone.

If a tool or environment fails, report the limitation honestly.

If usage limits interrupt work, the saved task records and current-state file must make resumption possible without repeating completed work.

---

# Git restrictions

Work exclusively on `backend-development`.

Never modify or merge into `main`.

Never modify the partner's `smartphysio-app` branch.

Do not open pull requests.

Do not push.

Do not force-push.

Do not rewrite history.

Do not delete existing branches.

Do not modify or stage `.codex/` or `AGENTS.md`.

Do not automatically commit Milestone 3 implementation.

Only the verified QA-001 local checkpoint described in Phase 0 is authorized for automatic commit.

Preserve the previously published checkpoint `672be78`.

At the end of the milestone, stop and present the final Hebrew report.

Do not begin another milestone.

---

# Execution priorities

Priority 1:
- Verify and preserve the current baseline.
- Maintain regression safety.
- Investigate the reward limitation.
- Implement learning persistence.

Priority 2:
- Patient personalization.
- Longitudinal session management.
- Experimental reward alternatives.

Priority 3:
- Advanced controlled experiments.
- Proposed integration contract.
- Owner education and documentation.

Execute phases in dependency order.

If QA-002 or an optional research task becomes blocked, record the issue and continue with independent tasks.

Do not sacrifice correctness or independent verification merely to complete every phase.

Begin execution now.
