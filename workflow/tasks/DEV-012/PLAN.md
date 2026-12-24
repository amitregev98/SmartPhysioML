# DEV-012: Plan

Author: Planner · Revision: 1 · Date: 2026-12-06

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-012/TASK.md` | yes | Summary of Phase 6; the brief governs |
| `workflow/tasks/QA-002/TASK.md`, appendix "PHASE 6" (l.517-598) | yes | Verbatim brief: lifecycle, metrics, required tests |
| `workflow/tasks/DEV-010/PLAN.md`, `DEV-011/PLAN.md` | yes (API sections) | APPROVED, NOT yet implemented: the Developer must re-read the real code of `backend/persistence` and `backend/patients` first |
| `backend/rl/episode.py` | yes | `make_transition`, `TransitionResult`, terminal vs truncated table (D-023, Q-16 open) |
| `backend/training/runner.py` | yes | `run_episode` (pull-style loop to reuse), `StepRecord`, `selection_mask`, `reward_outcome_of`, epsilon-decay rule |
| `backend/reward/set_reward.py` | yes | `ObservedSetPerformance` (7 fields), `reward_for_step` validation, `InvalidObservationError` |
| `backend/safety/gate.py`, `constraints.py` | partly | `SafetyGate.review/permitted_actions`, `SafetyContext(completed_sets)` |
| `backend/core/difficulty.py` | partly | `DifficultyState` (3 level indices), `settings_for`, `validate_state` |
| `CLAUDE.md`, `docs/DECISIONS.md` | CLAUDE yes; DECISIONS only searched | Orchestrator assigns the D-051 rows |
| `references/extracted/project_specification.txt` | NOT read | Not needed: Phase 6 is an engineering lifecycle; no spec requirement is relied on. Whether the extract is current was not checked |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Lifecycle with states Created, Active, Completed, Terminated, Truncated, using project terminology | QA-002 appendix PHASE 6 "Requirements" | Approved (owner brief 2026-12-06) |
| R-2 | Start a synthetic session; load previous learning state; record a completed set; validate observations; compute the configured reward; apply safety; execute the permitted update; record selected AND executed action; session metrics; finish/truncate; save; resume in a future session | PHASE 6 | Approved |
| R-3 | Duplicate submissions and invalid transitions handled explicitly; never apply one update twice; define what is allowed after termination/truncation; no fabricated observations | PHASE 6 | Approved |
| R-4 | Reuse existing episode, transition, training, evaluation code; no parallel implementation | PHASE 6 Objective | Approved |
| R-5 | Descriptive non-clinical metrics (history average, accuracy change, quality, repetitions, completion rate, difficulty progression, session count, return per session, safety interventions); separate observed improvement from rising difficulty; no recovery claim | PHASE 6 "Progress metrics" | Approved |
| R-6 | Required tests: lifecycle, multi-set, multi-session, duplicates, invalid observations, patient isolation, checkpoint recovery, terminal/truncated, early termination, safety overrides, learning continuity, deterministic replay | PHASE 6 "Required tests" | Approved |
| R-7 | Update uses the EXECUTED action; proposed action only logged; safety has the final say | `runner.py` docstring (D-037), CLAUDE.md section 3 | Approved/Preliminary as in D-037 |
| R-8 | Terminal vs truncated semantics of `episode.py` | `episode.py` header table (D-023, Q-16 open) | Preliminary |
| R-9 | Build on DEV-010 store and DEV-011 manager (revision guard, `record_session`, `set_current_difficulty`) | DEV-010/011 PLAN | Approved plans, unimplemented |
| R-10 | Package `backend/sessions`, ledger file, journal recovery, idempotency key, abandon semantics, start-difficulty policy | This plan | Proposed (D-051) |
| R-11 | No HTTP/API, camera, frontend, database, auth, clinical rule; synthetic data only; DEV-014 documents the contract later | TASK.md, brief | Approved (prohibitions) |

## 3. Current state of the code
- `run_episode` is a PULL loop: it calls `patient.perform_set(settings)` itself. A real or externally driven session is a PUSH flow: the caller plays a set and submits the observation later, possibly after a restart. The orchestration inside `run_episode` (propose, `gate.review`, `apply_action`, `make_transition`, `reward_outcome_of`, `reward_for_step`, next-state mask, `agent.learn`, `StepRecord`, epsilon decay) is inline, so it cannot be called from a push flow without copying it. Copying it would break R-4 and risk a silent divergence from the milestone-2 results.
- Timing (episode.py, runner.py): set 1 is played at the initial difficulty with NO decision. After accepted set t (t = 1..N-1) the agent proposes, the gate executes, `s_{t+1} = f(s_t, a_x)`. The reward and the learning update of decision t need the observation of set t+1, so the update happens when set t+1 is SUBMITTED, not when the decision is made. A decision whose set t+1 is never observed has no transition and is never learned (no fabricated observation).
- `agent.select_action` consumes exploration RNG; a repeated "next set" call must therefore not draw again (the pending decision is stored).
- After DEV-010/011 (assumed implemented and approved before this task starts): `JsonFileCheckpointStore`, `write_json_atomic/read_json_checked`, `canonical_json`, `fingerprint_of`, `PatientContextManager.create/load/save/reset`, `PatientLearningContext` (`agent`, `spec`, `revision`, `current_difficulty`, `record_session`, `set_current_difficulty`), `ContextConflictError`, `SessionSummary` (closed schema, 7 observable fields).
- The `SyntheticPatient` returns result objects with an `.observation`; tests may feed `.observation` into the session. The session layer must never import `backend.simulation`.

## 4. Design and implementation steps
All items Proposed (D-051) unless they restate the brief. Order of work: Step 0 first, alone, with a green suite.

### Step 0: extract the step logic from `run_episode` (reuse, behaviour-preserving)
Before editing, the Developer records GOLDEN values on the unmodified code: for two seeds and both algorithms (Q-Learning and Dyna-Q n>0), run `run_training` and store the `snapshot()`/`q` bytes digest, every `StepRecord` and `real_steps/planning_updates` in a new test file as literals (generated once, then frozen). New module `backend/training/steps.py` (imports only what runner already imports) with three pure-ish functions, moved verbatim from `run_episode`:
- `decide_step(agent, space, state, completed_sets, gate, config) -> StepDecision` (frozen: `state, state_index, epsilon, proposed, executed, overridden, reasons, next_state`). Contains selection mask, `agent.select_action`, `gate.review`, `apply_action`.
- `complete_step(agent, space, decision, observation, *, episode, decision_number, next_set_number, gate, config, safety_stop) -> StepRecord`. Contains `make_transition`, `reward_outcome_of`, `reward_for_step`, next-state mask (None if terminal), `agent.learn`, StepRecord construction. Order inside is unchanged; ALL validation and reward computation happen BEFORE `agent.learn` (already the case), so an exception leaves the agent untouched.
- `end_of_episode(agent, config, last_outcome: RewardOutcome | None)`: the epsilon-decay rule (EVERY_EPISODE, or SESSION_COMPLETED under the default trigger). `None` means "no step" (first-set quit or abandon).
`run_episode` then calls these three; its signature, return values, RNG draw order and results do not change. `reward_outcome_of`, `selection_mask`, `StepRecord` stay importable from `backend.training.runner`. Gate for Step 0: the whole existing suite plus the golden test are green. If any golden value changes, STOP, revert Step 0 and report (fallback in D-051-A: the session layer imports the same building blocks and an equivalence test proves it matches `run_episode`).

### Step 1: package `backend/sessions/` (may import core, rl, reward, safety, training, patients, persistence; never simulation; nothing else imports it)
- `errors.py`: `SessionError(Exception)` base; `SessionNotFoundError`, `SessionAlreadyOpenError`, `InvalidTransitionError`, `SessionClosedError`, `OutOfOrderSetError`, `DuplicateSetConflictError`, `InvalidSubmissionError(ValueError)` (session-level checks only), `SessionFormatError`, `SessionInconsistentError`, `SessionConfigMismatchError`, `SessionCommitError`. Errors of lower layers (`InvalidObservationError`, `TypeError`, `Checkpoint*Error`, `ContextConflictError`, `ContextInconsistentError`) propagate UNCHANGED.
- `model.py`: `SessionStatus` enum (CREATED, ACTIVE, COMPLETED, TERMINATED, TRUNCATED); `SessionEndReason` enum (NONE, PATIENT_QUIT, SAFETY_STOP, ABANDONED); `SetObservation` frozen dataclass with exactly the 7 reward fields; `SetObservation.from_observed(obj)` reads ONLY those 7 attributes (so a simulator result object never passes hidden data on); `SetAssignment` (set_number, state levels, `ExerciseSettings`, decision info or None for set 1); `SetReceipt` (set_number, duplicate: bool, status_after, learned: bool, reward: float | None, executed_action, overridden); `SessionConfig` (frozen: `difficulty`, `reward`, `sets_per_session`, `mask_mode`, `epsilon_decay_trigger`, `start_policy`; `to_training_config(initial_state)` builds a `TrainingConfig(episodes=1, ...)` so existing helpers are reused; fingerprint through `persistence.fingerprint_of`).
- `ledger.py`: closed-schema document `sessions.json` (below), codec using `write_json_atomic/read_json_checked` and the DEV-010/011 strict rules.
- `lifecycle.py`: `SessionService` and `Session`.
- `progress.py`: metrics (pure functions over ledger history, no I/O).

### Step 2: public API (`lifecycle.py`)
```
class SessionService:
    def __init__(self, manager: PatientContextManager, gate: SafetyGate, config: SessionConfig) -> None
    def create_session(self, patient_id: PatientId) -> Session   # status CREATED
    def resume_session(self, patient_id: PatientId) -> Session   # any persisted status; recovers a pending journal
    def progress(self, patient_id: PatientId) -> ProgressReport  # read-only, from the ledger

class Session:
    patient_id, ordinal, status, end_reason, next_set_number, is_usable   # read-only properties
    def start(self) -> SessionStatus                       # CREATED -> ACTIVE (repeat on ACTIVE = no-op)
    def next_set(self) -> SetAssignment                    # idempotent, see below
    def submit_set(self, set_number: int, observation: SetObservation, *, safety_stop: bool = False) -> SetReceipt
    def abandon(self) -> SessionStatus                     # CREATED/ACTIVE -> TRUNCATED(ABANDONED); repeat = no-op
    def metrics(self) -> SessionMetrics                    # observable summary so far
```
Transition table (anything else raises `InvalidTransitionError`, or `SessionClosedError` when the session is COMPLETED/TERMINATED/TRUNCATED):
| From | Allowed | Result |
|------|---------|--------|
| CREATED | `start`, `abandon`, reads | ACTIVE / TRUNCATED |
| ACTIVE | `next_set`, `submit_set`, `abandon`, `start` (no-op), reads | stays ACTIVE until an ending step |
| COMPLETED, TERMINATED, TRUNCATED | reads (`metrics`, `status`, `progress`), a byte-identical RE-submission of an accepted set (returns the stored receipt with `duplicate=True`), repeated `abandon` (no-op) | nothing else; `next_set`, a new `submit_set`, `start` raise `SessionClosedError` |

`create_session`: loads the context with `manager.load` (never creates a patient: cold start stays the caller's explicit `manager.create`), refuses (`SessionAlreadyOpenError`) if the ledger's current session is CREATED/ACTIVE, picks the start state by `start_policy` (`INITIAL` = `spec.initial_state`, recommended default; `CARRY_OVER` = `context.current_difficulty`, experimental, D-051-B), writes status CREATED. `ordinal` = (sessions recorded + dropped) + 1.

`next_set` (ACTIVE only): for set 1 returns the start-state settings with `decision=None` and NO draw. For set t+1 (set t accepted, t < N): if a pending assignment exists return it unchanged; otherwise `decide_step(...)` once (selection mask from the gate and `SafetyContext(completed_sets=t)`), store the `StepDecision` (proposed, executed, epsilon, reasons) as the pending assignment, commit, return it. Calling it twice never draws twice. The caller plays `assignment.settings` and submits the result.

`submit_set(set_number, observation, safety_stop)`:
1. Closed session: duplicate-check only (below). Otherwise `set_number` must equal `next_set_number`, else `OutOfOrderSetError` (gaps and replays of unaccepted numbers are errors, never filled).
2. Validate WITHOUT mutating: `observation` is a `SetObservation` (else TypeError); `required_repetitions` must equal `settings_for(state).required_repetitions` of the set that was assigned (else `InvalidSubmissionError`); `reward_for_step(obs, outcome, config.reward)` is the single validator (`InvalidObservationError` propagates). `safety_stop=True` is rejected for set 1 (no decision exists; same limit as `make_transition`, which needs `next_set_number >= 2`) and must be a bool.
3. Set 1: no learning. If `observation.early_termination`: status TERMINATED/PATIENT_QUIT, `end_of_episode(agent, config, None)`. Else store the set and stay ACTIVE.
4. Set t+1 >= 2: requires the pending assignment (else `InvalidTransitionError`: no decision, no transition). `complete_step(...)` computes the transition (precedence: safety stop, patient quit, last set, continue), the reward and calls `agent.learn` ONCE on the EXECUTED action. Then: last set accepted gives COMPLETED; `is_terminal` quit gives TERMINATED; `is_truncated` gives TRUNCATED/SAFETY_STOP; otherwise the pending assignment is cleared and the session stays ACTIVE. Ending steps call `end_of_episode`, `context.record_session(SessionSummary...)`, `context.set_current_difficulty(final state)` and append the `SessionMetrics` to the ledger history, all inside the same commit.
5. The receipt reports `learned`, `reward`, `executed_action`, `overridden`, `status_after`.

Idempotency key = (patient, session ordinal, `set_number`). The ledger stores for every accepted set the SHA-256 (`canonical_json` of set_number, the 7 fields, `safety_stop`). Re-submission of an accepted number with the same digest returns the stored receipt (`duplicate=True`), changes nothing, writes nothing, draws nothing. Same number with a different digest raises `DuplicateSetConflictError` and changes nothing. The same holds after a crash and `resume_session`, because digests and receipts are persisted.

`abandon`: CREATED/ACTIVE to TRUNCATED with `SessionEndReason.ABANDONED` (an engineering stop that is NOT in the `episode.py` table, so no reward is computed and no transition exists). A pending decision is NOT learned (its next-set observation never existed); the metrics record `unlearned_decision=True`. `end_of_episode(agent, config, None)` applies the same decay rule as a first-set quit. Whether abandon should map to another reason is open (Q-16, D-051-D).

### Step 3: persistence, the journaled commit, and recovery
Layout: `<root>/<patient_id>/sessions.json` next to DEV-011's `agent.json` and `context.json`. One closed-schema document (format `adaptive-shoulder-rehab-session-ledger`, `schema_version` 1, SHA-256 checksum like DEV-010, strict JSON: no NaN, no duplicate keys, no unknown keys, no bool for int). NO timestamps, no wall clock, no free text beyond the safety-gate reason strings (printable ASCII, length-capped), so equal input gives byte-identical files. Fields:
```
patient_id, config_fingerprint (SessionConfig + reward + difficulty fingerprints),
current: null | { ordinal, status, end_reason, start_state(levels), sets:[{set_number, state(levels), digest, observation(7 fields), safety_stop, receipt}],
                  steps:[StepRecord-equivalent scalars: decision, state, epsilon, proposed, executed, overridden, reasons, next_state, reward, reward_outcome, terminal, truncated],
                  pending_assignment: null | {set_number, state, decision fields}, unlearned_decision: bool },
history: [SessionMetrics ...]   (bounded by MAX_LEDGER_SESSIONS, named constant; dropped count kept),
history_dropped: int,
journal: null | {kind, from_revision, payload}
```
Commit protocol (every mutating call, uniform; `Session._commit(operation)`):
1. Compute the operation completely in memory on COPIES of the session state (validation, transition, reward, mask). For `submit_set` no agent call has happened yet. For `next_set` the single `select_action` draw happens here on the in-memory agent and its result (proposed, executed, epsilon, reasons) goes into the journal payload; nothing of it is on disk until step 4, so a crash before step 4 loses only the in-memory draw.
2. Write the ledger with `journal = {kind, from_revision = context.revision, payload = operation inputs}` and the OLD session state (atomic write).
3. Apply: `agent.learn` / `decide_step` / `record_session`, update session state in memory.
4. `manager.save(context)` (agent first, then metadata, revision + 1, guarded by DEV-011 `ContextConflictError`).
5. Write the ledger with the NEW state and `journal = null` (atomic).
Any exception after step 2 marks the object `is_usable = False` and raises `SessionCommitError` (cause chained). The caller recovers with `resume_session`.

`resume_session` recovery (deterministic, no guessing): load context (strict) and ledger; verify `patient_id`, `config_fingerprint` (else `SessionConfigMismatchError`), checksum, and the checks below. If `journal` is null: require the ledger's recorded `context_revision == context.revision`, else `SessionInconsistentError` (some other writer saved). If `journal` is present: (a) `context.revision == journal.from_revision`: the agent save did not happen; REDO the operation from `journal.payload` on the loaded agent (a `learn` is a deterministic function of snapshot plus payload; a decision is re-drawn from the restored RNG and must EQUAL the decision stored in the payload, else `SessionInconsistentError`) and run steps 4-5; (b) `context.revision == journal.from_revision + 1`: the agent save happened; only run step 5 using the state recomputed from the journal WITHOUT calling `learn` or `select_action` again (the learned values are already in the loaded agent; the transition and reward are re-derived from payload and stored decision with the pure functions only); (c) any other revision: `SessionInconsistentError`. Never silently drop a session, never learn twice. Recovery is covered by fault injection (a manager/store double that raises on the Nth write).
The ledger therefore also stores `context_revision` (the revision after its last full commit) to detect foreign writers.

### Step 4: progress metrics (`progress.py`, DESCRIPTIVE, NOT CLINICAL)
`SessionMetrics` (frozen, observable fields only): `ordinal`, `status`, `end_reason`, `sets_played`, `per-set records` (state levels, target_accuracy|None, movement_quality|None, completed_repetitions, required_repetitions, completed), `n_decisions`, `n_overrides`, `n_safety_stops`, `total_reward` (`math.fsum`), `final_state`, `unlearned_decision`. Derived in `progress.py` (None when data is missing; never a substitute value; counts of contributing sets are returned next to every mean):
- per session: mean target accuracy, mean movement quality (over sets that have a value), completed repetitions and rate (sum completed / sum required), set completion rate, mean level per dimension, return, safety interventions (overrides, safety stops, kept separate).
- history: number of sessions (including dropped), historical mean per metric, first-window vs last-window change (window size = named constant, small, `[SIM]`, documented), return per session series.
- Separation of performance from difficulty: `ProgressReport` has two blocks, `performance` (accuracy, quality, completion) and `difficulty` (mean levels, net level change first vs last session). A third block `matched_difficulty`: for every difficulty state played in at least two different sessions, the mean accuracy in the first and in the last of those sessions and their difference; reported as a list with counts, no aggregate significance claim. It is the only comparison that holds task difficulty fixed.
- `ProgressReport.disclaimer` is a constant string: descriptive, non-clinical, synthetic data; a change in accuracy, a rise in difficulty or a higher return is NOT evidence of clinical recovery; return depends on the experimental reward configuration and is not comparable across configurations.

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `backend/training/steps.py` | create (Step 0 extraction) | Developer |
| `backend/training/runner.py` | edit ONLY to call the extracted functions; behaviour identical | Developer |
| `backend/sessions/__init__.py`, `errors.py`, `model.py`, `ledger.py`, `lifecycle.py`, `progress.py` | create | Developer |
| `tests/test_runner_golden.py` (frozen pre-refactor values), `test_steps_equivalence.py`, `test_session_lifecycle.py`, `test_session_idempotency.py`, `test_session_recovery.py`, `test_session_safety.py`, `test_session_isolation.py`, `test_session_ledger.py`, `test_session_progress.py`, `test_session_leakage.py` | create | Developer |
| `tests/test_package_boundaries.py` | add rules: `backend.sessions` imports only core/rl/reward/safety/training/patients/persistence (never simulation); no other package imports it | Developer |
| `docs/SESSIONS.md` | create: lifecycle table, commit/recovery protocol, ledger layout, metrics definitions with the non-clinical disclaimer, engineering abstractions vs future clinical decisions, how to run | Developer |
| `docs/DECISIONS.md` (D-051 rows, Proposed only), `docs/ROADMAP.md` | update | Developer |
| `learning/CURRENT_STATE.md` (must name the basename of every `git status --porcelain` path, including `sessions`, `steps.py`, `SESSIONS.md`), `learning/DEVELOPMENT_JOURNAL.md` (one entry) | update | Developer |
| `workflow/tasks/DEV-012/IMPLEMENTATION.md` | create ("Cycle 1") | Developer |

Do not touch: `backend/rl/**`, `backend/persistence/**`, `backend/patients/**` (a missing hook is recorded as a blocker or Proposed change, not edited silently), `backend/simulation/**`, `backend/safety/**`, `backend/reward/**`, `backend/core/**`, `experiments/**`, `requirements.txt`, `pyproject.toml`, `.gitignore`, `.codex/`, `AGENTS.md`, `workflow/STATUS.md`, `workflow/TASKS.md`, `tests/review/**`.

### Expected mathematical behaviour
No new learning mathematics; the contract is exact reuse and exact state preservation.
- **Reuse equivalence.** For a fixed scripted observation list (one per set, from a test double with `perform_set`, not the simulator), `run_episode` and the session driven set by set produce equal `StepRecord`s (field by field, `==`) and equal final agent `snapshot()`s, for Q-Learning and Dyna-Q (n=0 equals Q-Learning, n>0), both `MaskMode`s, both decay triggers, quit at set 1, quit at set k, safety stop at set k, full N sets.
- **One update per decision.** `agent.real_steps` increases by exactly 1 for each accepted set number >= 2 and by 0 otherwise; any duplicate, rejected or failed submission leaves `snapshot()` equal to the value before the call. Invariant: `real_steps` after a closed session = number of steps in the ledger.
- **Executed action.** The `learn` call receives `action_index(executed)`; if `overridden`, a test proves the Q entry of the PROPOSED action is unchanged and that of the executed action changed (`update_counts`).
- **Terminal vs truncated** exactly as `episode.py`: COMPLETED = last set, terminal, no bootstrap, next mask None; TERMINATED = patient quit, terminal; TRUNCATED(SAFETY_STOP) = truncated, bootstraps on `next_state` with the next mask; ABANDONED = no step.
- **Resume equivalence.** For any prefix of operations, `save`/crash then `resume_session`, then the rest, equals the uninterrupted run: identical action sequence, receipts, final `snapshot()` and byte-identical ledger and context files (no timestamps). Tested at EVERY commit point (after create, start, each next_set, each submit, close), and with a crash injected at each of the five commit steps.
- **Determinism.** Same spec seed, same patient id, same observation script give byte-identical `agent.json`, `context.json`, `sessions.json`.
- **Revision.** Each mutating call advances `context.revision` by exactly 1 on success (via `manager.save`); a failed call leaves it unchanged or is recovered by the journal.
- **Metric formulas (all return None, never 0, when no contributing data; every mean carries its count).** Let sets S_k of session k. mean accuracy = (1/|A|) sum_{set in A} accuracy where A = sets with accuracy not None. completion rate of repetitions = sum completed / sum required. set completion rate = completed sets / sets played. return = `fsum` of step rewards. window change = mean(last w sessions) - mean(first w sessions) requires at least 2w sessions, else None. Matched-difficulty delta for state s = mean accuracy of s in its last session minus in its first session, defined when s occurs in at least two different sessions with accuracy data.
- **Edge cases:** quit at set 1 (no steps, metrics with zero decisions); N = 2 (one decision); `next_set` twice; submit before `start`; submit set 3 before 2; resubmit a stored set after COMPLETED; resubmit with one changed field; observation with `completed` inconsistent; wrong `required_repetitions`; NaN accuracy; `bool` for int; safety stop at set 2 and at the last set (precedence over completion); abandon with and without a pending decision; abandon twice; create while another session is open; create after a closed one (ordinal + 1); config mismatch on resume; a second `Session` object for the same patient (revision conflict); history cap exceeded (dropped counter); empty history progress report.

## 5. Risks and dependencies
Dependencies: DEV-010 and DEV-011 must be implemented and APPROVED first; this plan names their symbols from their PLAN.md and the Developer re-reads the actual code. No new dependency (stdlib, NumPy).

| # | Risk | Mitigation |
|---|------|-----------|
| 1 | Agent state and session state diverge after a crash (three files: agent.json, context.json, sessions.json; no cross-file transaction) | Journaled commit (Step 3): intent written first, `context.revision` discriminates redo vs finalize, fault injection at every commit step; a state that cannot be explained raises `SessionInconsistentError`, never a silent repair |
| 2 | Double learning update (duplicate submit, retry after timeout, crash between save and ledger write) | Idempotency digest per set number, persisted receipts, `real_steps` invariant tests, recovery case (b) never calls `learn` |
| 3 | Step 0 refactor changes milestone-2 results | Golden values frozen BEFORE the edit, existing suite, stop-and-revert rule; fallback is building-block reuse plus an equivalence test |
| 4 | Fabricated data hides missing observations | No default observation anywhere; gaps raise `OutOfOrderSetError`; abandon does not learn the pending decision; None (not 0) for missing metrics |
| 5 | Hidden simulator variables reach the session layer | `SetObservation.from_observed` reads exactly 7 fields; boundary test forbids importing `backend.simulation`; leakage test greps all three files for profile/capacity/fatigue/noise/seed-of-simulator names |
| 6 | Progress metrics read as clinical recovery | Disclaimer constant in every report, separate performance, difficulty and matched-difficulty blocks, documented limits; no thresholds, no recommendations |
| 7 | Scope creep into API/camera/frontend/clinical stopping rules | Out-of-scope list; `safety_stop` is a caller-supplied flag only, no rule implemented |
| 8 | Concurrent sessions or two objects for one patient | One open session per patient; revision guard from DEV-011; test with two `Session` objects |
| 9 | Ledger growth | Bounded history with a dropped counter; per-set records only for the current and retained sessions |
| 10 | Windows file locking on replace (OneDrive) | Errors surface as `CheckpointWriteError`/`SessionCommitError`; tests use `tmp_path` only; no default root, no runtime data committed |
| 11 | Journal redo relies on determinism of `learn`/`select_action` | Covered by DEV-010 equivalence tests; session recovery tests compare snapshots bit for bit |

## 6. Decisions required (human approval)
No clinical decision and no new dependency. All items are engineering or experimental choices, decided by the Orchestrator and recorded as Proposed under D-051. Clinical thresholds, stopping rules, difficulty values and Model B stay `TBD, requires validation`.

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| D-051-A | How to reuse `run_episode` logic in a push flow | (1) extract `backend/training/steps.py`, runner calls it, golden test; (2) session imports the building blocks and duplicates ~20 lines of orchestration, equivalence test | (1), with stop-and-revert rule | architectural (internal) |
| D-051-B | Start difficulty of a new session | `INITIAL` (`spec.initial_state`, matches the training episodes and Tsiakas 2015 "same start") / `CARRY_OVER` (`context.current_difficulty`) | `INITIAL` default; `CARRY_OVER` selectable, experimental; context.current_difficulty is updated either way | mathematical/experimental |
| D-051-C | Crash recovery | journaled redo/finalize (Step 3) / detect-only with an error | journaled; fall back to detect-only if the Developer cannot make it pass fault injection in one cycle | architectural |
| D-051-D | Semantics of `abandon` | TRUNCATED with `ABANDONED`, no learning of the pending decision, decay like a first-set quit / treat as patient quit / treat as safety stop | first option; extends Q-16 only inside the session layer, no change to `episode.py` | mathematical (open Q-16) |
| D-051-E | One open session per patient | enforce / allow several | enforce | architectural |
| D-051-F | `safety_stop` input | caller flag, default False, rejected at set 1 / none | caller flag; no stopping rule is implemented or approved | clinical boundary (nothing decided) |
| D-051-G | Ledger contents and caps (`MAX_LEDGER_SESSIONS`, window size) | values chosen by Developer as named constants | small values, labelled `[SIM]` | engineering |
| D-051-H | Default algorithm | follows DEV-011 gate (Dyna-Q); session layer is algorithm-agnostic | no action here | stated for traceability |

## 7. Acceptance criteria
- AC-1: Step 0 done: golden values recorded before the edit; `run_episode`/`run_training` give identical results afterwards; all pre-existing tests unchanged and green.
- AC-2: `run_episode` and a session driven with the same scripted observations produce equal `StepRecord`s and equal agent snapshots (both algorithms, both mask modes, both decay triggers, full, quit, safety-stop paths).
- AC-3: Lifecycle states CREATED, ACTIVE, COMPLETED, TERMINATED, TRUNCATED exist; every transition of the table works; every other call raises the documented error.
- AC-4: After COMPLETED/TERMINATED/TRUNCATED only reads, identical re-submission (stored receipt) and repeated `abandon` are allowed; everything else raises `SessionClosedError`.
- AC-5: `next_set` is idempotent (no second RNG draw); set 1 has no decision; submit without a pending decision raises `InvalidTransitionError`.
- AC-6: Identical re-submission of an accepted set is a no-op (`duplicate=True`, snapshot and files unchanged); a changed re-submission raises `DuplicateSetConflictError`; out-of-order or gapped numbers raise `OutOfOrderSetError`; also after resume.
- AC-7: `agent.real_steps` rises by exactly 1 per accepted set >= 2; never on duplicate, invalid or failed calls.
- AC-8: The update uses the executed action; with a safety override the proposed and executed actions are both recorded and only the executed Q entry changes.
- AC-9: Terminal and truncated flags and next masks follow `episode.py`; first-set quit, quit at set k, safety stop at set k and the last-set precedence behave as specified; abandon never learns the pending decision.
- AC-10: Invalid observations (wrong type, NaN, out of range, inconsistent flags, wrong `required_repetitions`) are rejected before any mutation; no default or fabricated observation exists.
- AC-11: Multiple sets and multiple sessions: ordinals increase, history and context agree, a second session continues learning from the saved agent (learning continuity: Q-table after session 2 equals the uninterrupted two-session run).
- AC-12: Resume equivalence at every commit point and with a crash injected at each commit step: identical decisions, snapshot and byte-identical files; no double update.
- AC-13: Determinism: same seed, id and script give byte-identical files; no timestamp or path in any file.
- AC-14: Patient isolation: operations on patient A leave patient B's three files byte-identical; two `Session` objects for one patient conflict via the revision guard; one open session per patient.
- AC-15: Config mismatch, corrupt or inconsistent ledger fail with typed errors and never start a fresh session or agent.
- AC-16: Progress metrics per definitions; None (not 0) without data; counts reported; performance, difficulty and matched-difficulty blocks separate; disclaimer present; no clinical claim or threshold.
- AC-17: No simulator state in `backend/sessions` (boundary test, leakage test); `SetObservation.from_observed` reads only the 7 fields.
- AC-18: Boundary tests updated; no import of `backend.sessions` from other packages.
- AC-19: No change to Q-Learning, Dyna-Q, reward, safety, simulator, seeds; no new dependency; no commit or push.
- AC-20: `docs/SESSIONS.md`, D-051 rows (Proposed), ROADMAP, CURRENT_STATE (basename of every porcelain path), journal entry and IMPLEMENTATION.md exist; full suite green with warnings as errors.

## 8. Test strategy
- Developer tests (fixed seeds, property-style, `tmp_path` only, warnings as errors): the files listed in the table. Key cases: golden freeze (Step 0); equivalence with `run_episode` through a scripted observation double; lifecycle and transition table (parametrised over all states x all calls); multi-set and multi-session continuity; duplicate and conflicting re-submission, before and after resume; invalid observations (property: snapshot and files unchanged after every rejected call); safety override using `MaskMode.VALID` and a test constraint so the gate really replaces a proposal (assert executed != proposed, Q change on the executed entry only); terminal/truncated/early/abandon; fault injection (a wrapper around the manager/file writer that raises on the Nth write) for each commit step, then `resume_session` and comparison with the uninterrupted run; byte-identical determinism; isolation by SHA-256 of B's files; leakage (no simulator import, no hidden-field names in any file, `from_observed` ignores extra attributes); ledger codec (unknown key, duplicate key, NaN, bad checksum, wrong type); progress formulas on hand-computed examples, None cases, matched-difficulty case where accuracy rises only because difficulty fell.
- Synthetic observations may come from `SyntheticPatient` inside TESTS only, passed through `SetObservation.from_observed`.
- Independent reviewer tests (`tests/review/`): own scripted driver and own re-implementation of the expected metric formulas; randomised operation sequences with duplicates and crash points compared against an uninterrupted reference; mutation-style checks (for example remove the digest check or the revision check in a scratch copy mentally/by reading and confirm a test would fail); verify Step 0 golden values were produced from the pre-refactor code (git diff of `runner.py`).
- Parallel test design allowed? Yes, after the Developer finishes: Reviewer writes only `tests/review/**` and REVIEW.md.

## 9. Deferred (out of scope)
- HTTP/REST API, serialisation for a frontend, authentication (DEV-014 documents the integration contract).
- Camera, MediaPipe, real patient data, database or cloud storage, multi-process locking.
- Any clinical stopping rule, clinical threshold or interpretation of progress; population transfer.
- Statistical significance tests on progress metrics; evaluation studies (DEV-013).
- Cross-file transactions beyond the journal; automatic migration of ledger schema versions.
- Changing `episode.py`'s terminal/truncated table or adding an abandon reason there (Q-16).

## 10. Developer handoff prompt
```
Task ID: DEV-012 (Milestone 3, Phase 6: session lifecycle). Role: developer.
Input files: workflow/tasks/DEV-012/PLAN.md (governs), TASK.md; brief appendix "PHASE 6" in workflow/tasks/QA-002/TASK.md;
  DEV-010/DEV-011 PLAN.md AND their implemented code (backend/persistence, backend/patients; read the real API first);
  backend/training/runner.py, backend/rl/episode.py, backend/safety/, backend/reward/, backend/core/; CLAUDE.md.
Approved decisions: owner Milestone 3 brief (2026-12-06). D-051-A..H are Proposed (decided by the Orchestrator); record them in docs/DECISIONS.md as Proposed, never Approved.
Expected outputs: everything in PLAN section 4 "Files to create or change"; IMPLEMENTATION.md "Cycle 1".
Scope restrictions: backend/**, tests/** (not tests/review/), docs/**, learning/CURRENT_STATE.md, learning/DEVELOPMENT_JOURNAL.md, workflow/tasks/DEV-012/IMPLEMENTATION.md only. Do not edit backend/rl, persistence, patients, simulation, safety, reward, core, experiments, requirements, pyproject, .gitignore, .codex, AGENTS.md, STATUS/TASKS. No new dependency, no commit/push, no clinical values or citations, synthetic data only. backend/sessions must not import backend.simulation.
Acceptance criteria: AC-1..AC-20 of the plan.
Instructions:
1. Confirm DEV-010/011 code exists and passes; if not, stop and report a blocker.
2. Step 0 FIRST and alone: write tests/test_runner_golden.py with values generated from the UNMODIFIED runner, then create backend/training/steps.py, make run_episode call it, run the full suite. If any golden value changes, revert and report (fallback D-051-A option 2).
3. Implement errors, model, ledger, lifecycle (create/resume/start/next_set/submit_set/abandon, uniform journaled _commit), progress. Validate before mutating; reuse reward_for_step as the only observation validator; never call learn on duplicates, rejections or journal-finalize recovery.
4. Write the tests listed in PLAN section 8, including fault injection at each of the five commit steps and resume equivalence at every commit point.
5. Metrics: None (never 0 or a substitute) for missing data; keep performance, difficulty and matched-difficulty blocks separate; include the disclaimer constant; no clinical wording.
6. Docs: docs/SESSIONS.md, D-051 rows, ROADMAP; update CURRENT_STATE (basename of EVERY path in git status --porcelain) before the final full run with .venv/Scripts/python.exe -m pytest (warnings are errors).
7. Report in IMPLEMENTATION.md: files, test results, deviations, open questions. Stop when done.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-012 (Phase 6: session lifecycle). Role: reviewer.
Input files: PLAN.md, IMPLEMENTATION.md, TASK.md of DEV-012; brief appendix "PHASE 6" in workflow/tasks/QA-002/TASK.md; git diff of backend/training/runner.py; backend/training/steps.py; backend/sessions/**; DEV-010/011 code.
Approved decisions: owner Milestone 3 brief; D-051-A..H are Proposed only.
Expected outputs: tests/review/** (independent tests) and workflow/tasks/DEV-012/REVIEW.md ("Cycle N", earlier findings kept) with a verdict APPROVED / CHANGES_REQUIRED / BLOCKED.
Scope restrictions: write only tests/review/** and REVIEW.md; do not edit production code or the Developer's tests; no commit/push.
Acceptance criteria: AC-1..AC-20 of the plan; verify each with evidence.
Instructions:
1. Run the full suite (.venv/Scripts/python.exe -m pytest) and report counts.
2. Verify Step 0 is a pure extraction: diff runner.py, confirm the golden test values were not edited after the refactor, rerun run_training for fixed seeds and compare with milestone-2 behaviour.
3. Write independent tests: scripted-observation equivalence with run_episode; randomised operation sequences with duplicates, conflicting resubmissions, invalid observations and crash points versus an uninterrupted reference (snapshots and file bytes); safety override learns the executed action only; terminal vs truncated vs abandon; no double update (real_steps invariant); patient isolation by file hashes; leakage (no simulation import, no hidden-field names in files); metric formulas against your own computation, including a case where accuracy rises only because difficulty fell.
4. Inspect for: validate-before-mutate order, any default or fabricated observation, commit-protocol ordering and recovery cases (a), (b), (c), wording that implies clinical meaning, invented thresholds or citations, new dependencies, duplicated orchestration logic.
5. Verify learning/CURRENT_STATE.md names every git status --porcelain basename, and D-051 rows are Proposed.
6. Report findings by severity with file and line; do not fix them yourself.
```
