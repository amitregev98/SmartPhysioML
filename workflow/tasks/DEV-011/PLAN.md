# DEV-011: Plan

Author: Planner · Revision: 1 · Date: 2026-12-06

## 1. Inputs reviewed
| File | Read? | Notes |
|------|-------|-------|
| `workflow/tasks/DEV-011/TASK.md` | yes | Scope, restrictions (no change to RL results, reward, safety, simulator, seeds) |
| `workflow/tasks/QA-002/TASK.md` appendix, PHASE 5 (l.461-513), PHASE 6 (l.517-574) | yes | Verbatim brief; governs |
| `workflow/tasks/DEV-010/PLAN.md` (APPROVED) | yes (sections 4, 5, 6, 9, 10, 11) | Store API, key regex, errors, P-10 (no delete/reset in DEV-010) |
| `CLAUDE.md` | yes | Package separation, no magic numbers, safety independent of agent |
| `backend/training/runner.py` | yes (l.60-165) | `LearningAgent` Protocol, `TrainingConfig`, `StepRecord`; `ObservedSetPerformance` is the only observable type crossing from patient to learner |
| `backend/simulation/` (names only) | yes | `SyntheticPatient`, `PatientProfile`, `LatentSnapshot` are hidden ground truth and must not enter contexts |
| `backend/core/` (names only) | yes | `DifficultyState`, `DifficultyConfig`, `Action` |
| `references/extracted/project_specification.txt` | not re-read | Phase 5 is governed by the brief; no new clinical content is needed |
| DEV-010 code (`backend/rl/snapshot.py`, `backend/persistence/`) | NOT YET IMPLEMENTED | This plan builds on the DEV-010 PLAN.md interface; the Developer must re-read the real code first and adapt names (deviations go in IMPLEMENTATION.md) |

## 2. Requirements
| ID | Requirement | Source | Status |
|----|-------------|--------|--------|
| R-1 | Separate RL state per synthetic patient; a patient never shares another's Q-values or history | QA-002 TASK appendix, PHASE 5 Objective | Approved (owner brief 2026-12-06) |
| R-2 | Opaque synthetic identifiers; no names, medical records or PII | PHASE 5 Objective | Approved |
| R-3 | Context manages: identifier, algorithm instance, current difficulty, learning configuration, checkpoint reference, session history, observable performance summaries, progress metrics, model version | PHASE 5 Requirements | Approved |
| R-4 | Create, load, resume, separate, explicit reset, cold-start with documented experimental defaults | PHASE 5 Requirements | Approved |
| R-5 | No diagnosis-based personalization; no population transfer; no hidden simulator variables in the learning interface | PHASE 5 Requirements | Approved (prohibitions) |
| R-6 | Acceptance: identical start config; different observations give different Q-tables; A does not modify B; save/load of A does not affect B; corrupted/incompatible data fails safely; safety independent of learned preferences | PHASE 5 Acceptance | Approved |
| R-7 | Document engineering abstractions versus future clinical decisions | PHASE 5 end | Approved |
| R-8 | Build on DEV-010 store; no duplicate persistence code | TASK.md (Inputs), DEV-010 PLAN section 9 | Approved |
| R-9 | The API must be usable by DEV-012 (session lifecycle, idempotent set submission, save/resume) | PHASE 6 requirements (l.543-562) | Approved as interface only; DEV-012 itself is not planned here |
| R-10 | Id format, directory layout, what is per patient vs global, reset mechanics, revision guard, metadata schema | This plan | Proposed (D-050) |

## 3. Current state of the code
- Agents (`QLearningAgent`, `DynaQAgent`) hold only integers, arrays and generators: they cannot contain simulator ground truth. After DEV-010 they have `snapshot()/from_snapshot()`, and `JsonFileCheckpointStore` saves one agent per opaque key (`^[A-Za-z0-9_-]{1,64}$`) with fingerprints, checksum and atomic replace; `try_load` returns `None` only for a missing file.
- There is no `delete` in the store (P-10). There is no concept of a patient, a registry, history or reset yet.
- `runner.run_episode` / `run_training` already drive any `LearningAgent`, so a context only has to hand its agent to them. `TrainingConfig.initial_state` is the shared start state ("same start every session", Tsiakas 2015, `[SIM]`).
- `SyntheticPatient` and `PatientProfile` (`backend/simulation/`) carry hidden capacity, fatigue, noise and its own RNG. They are used only by tests and experiments; nothing in `rl` or `persistence` imports them.
- DEV-011 touches no existing behaviour: it adds one package, tests and docs.

## 4. Design and implementation steps
All items Proposed (D-050) unless they restate the brief. New package `backend/patients/`; it may import `backend.core`, `backend.rl`, `backend.reward`, `backend.persistence` and the stdlib/NumPy only. It must NOT import `backend.simulation`, `backend.training`, `backend.safety` (a boundary test enforces this; the hidden-variable rule becomes structural). Nothing existing may import it, except the future DEV-012 package.

### Step 1: identifiers (`ids.py`)
- `PatientId` frozen dataclass wrapping `value: str`, regex `^syn-[0-9a-f]{16}$` (constant). The prefix marks it synthetic and the hex-only body rejects names, e-mails, dates and free text; it is a subset of the store key regex, so it is directly usable as a directory name.
- `PatientId.generate(rng: np.random.Generator | None = None)`: 64 random bits as 16 hex chars. With `rng` it is deterministic (tests); with `None` it uses `secrets.token_hex(8)`. Never derived from a profile name, seed or any user text.
- `PatientId.parse(text: str)`: strict, raises `InvalidPatientIdError(ValueError)` for non-str, wrong case, wrong length, whitespace, path separators, unicode lookalikes, bool/None.
- No `from_name`, no lookup by profile.

### Step 2: per-patient specification and cold start (`spec.py`)
`LearningSpec` frozen dataclass = the configuration that is PER PATIENT, fixed at creation, stored in the metadata:
- `algorithm: AlgorithmKind` (`Q_LEARNING` or `DYNA_Q`), `q_config: QLearningConfig`, `dyna_config: DynaQConfig | None` (required iff DYNA_Q), `initial_state: DifficultyState` (cold-start difficulty), `seed: int` (exploration/planning generator seed; explicit, no hidden default).
- `cold_start_spec(seed: int, *, algorithm=DYNA_Q or Q_LEARNING)` returns the documented experimental defaults. It must REUSE the values already used in `experiments/run_experiments.py` and the DEV-008/009 configs (the Developer finds them; no new numbers are invented). Every value is labelled `[SIM] experimental, not clinically validated` in `docs/PATIENT_CONTEXTS.md`. Which algorithm is the cold-start default is Decision P-5.
- GLOBAL (not per patient, never stored in the context, supplied to the manager and checked through DEV-010 fingerprints): `RewardConfig`, `DifficultyConfig`, the state mapping, the `SafetyGate`/`SafetyContext`. Safety and the action mask are computed by the caller from the global gate and the current state, never from the patient's Q-table (no field in the context can relax a restriction).

### Step 3: errors (`errors.py`)
`PatientContextError(Exception)` base. Subclasses: `ContextNotFoundError`, `ContextExistsError`, `ContextFormatError` (bad metadata), `ContextInconsistentError` (agent checkpoint and metadata disagree), `ContextConflictError` (stale revision), `ResetNotConfirmedError`. `InvalidPatientIdError(ValueError)`. DEV-010 `Checkpoint*Error` propagate UNCHANGED (never wrapped into a fresh start).

### Step 4: metadata document (`metadata.py`)
Own small codec, reusing `persistence.files.write_json_atomic/read_json_checked` and the same strict JSON rules (no NaN, duplicate keys, extras, bool-for-int). File `context.json`, `schema_version` 1, `format` `"adaptive-shoulder-rehab-patient-context"`, SHA-256 checksum computed like DEV-010 (integrity only). Fields (nothing else is allowed):
```
patient_id, schema_version, revision (int >= 0), reset_count (int >= 0),
spec: {algorithm, q_config{...}, dyna_config{...}|null, initial_state{angle,zone,reps level indices}, seed},
model_version: {algorithm, algorithm_version, checkpoint_schema_version},
current_difficulty: {the three level indices},
agent_progress: {real_steps, planning_updates},      # copied from the agent at save, for consistency check
sessions: [ SessionSummary ... ],                     # bounded by MAX_STORED_SESSIONS (named constant)
checksum
```
`SessionSummary` (frozen, observable-only): `session_ordinal`, `decisions`, `total_reward`, `overridden_count`, `quit_early` (bool), `final_difficulty`, `mean_target_accuracy` (nullable float). Fields are numbers/enums/bools; validated finite. There is NO field for capacity, profile, latent state, noise, seed of the simulated patient or the simulator RNG, and no free-text field. The caller (DEV-012) builds summaries from observable data (`StepRecord.observation`, rewards, executed actions). Oldest sessions beyond the cap are dropped, with the dropped count kept in `sessions_dropped`.
Progress (`ProgressSummary`, computed on read, not stored): `n_sessions` (incl. dropped), mean/first/last session total reward, change last vs first window (window size a named constant), total decisions, override rate. Descriptive and non-clinical; richer longitudinal metrics belong to DEV-012.

(`sessions_dropped: int >= 0` is also a metadata field.)

### Step 5: the context object (`context.py`)
`PatientLearningContext` (mutable, one per patient, never shared): read-only properties `patient_id`, `spec`, `agent` (a `QLearningAgent`/`DynaQAgent`; the learner object the runner and DEV-012 use), `current_difficulty`, `model_version`, `reset_count`, `revision`, `sessions` (tuple), `progress() -> ProgressSummary`, `checkpoint_reference` (the relative key `agent` inside the patient directory, no absolute path). Mutators: `set_current_difficulty(state)` (validated against the global `DifficultyConfig` supplied at construction), `record_session(summary)` (validates, appends, applies the cap). The constructor is not public API: only the manager builds contexts (so a context is always backed by a checkpoint).

### Step 6: the manager (`manager.py`), the API DEV-012 will use
```
class PatientContextManager:
    def __init__(self, root: Path, *, reward_config: RewardConfig, difficulty_config: DifficultyConfig) -> None
    def exists(self, patient_id: PatientId) -> bool
    def list_patient_ids(self) -> tuple[PatientId, ...]            # sorted; ignores entries that are not valid ids
    def create(self, spec: LearningSpec, *, patient_id: PatientId | None = None) -> PatientLearningContext
    def load(self, patient_id: PatientId) -> PatientLearningContext
    def save(self, context: PatientLearningContext) -> None
    def reset(self, patient_id: PatientId, request: ResetRequest, *, spec: LearningSpec | None = None) -> PatientLearningContext
```
- Layout: `<root>/<patient_id>/agent.json` (written through `JsonFileCheckpointStore(<root>/<patient_id>)` with key `agent`) and `<root>/<patient_id>/context.json`. One directory per patient gives physical isolation; the manager holds no per-patient cache and no mutable shared state (a fresh object per `load`).
- `create`: id generated if not given; `ContextExistsError` if the directory or either file exists (never overwrites); builds the cold-start agent from the spec (`seed` in the spec), writes agent then metadata (revision 0). A failure after the first write removes nothing silently: the half-created directory is detected by `load` as `ContextInconsistentError`/`ContextNotFoundError` and reported, and the developer documents the manual cleanup. No simulator object is accepted by any signature.
- `load`: `ContextNotFoundError` if no directory (NEVER creates a context); loads metadata (strict) and the agent via `store.load` (not `try_load`, so a missing agent file is an error), passing the `CompatibilityContext` from the manager configs and the expected `q_config`/`dyna_config` from the stored spec. Checks consistency: `agent.real_steps == agent_progress.real_steps` and `planning_updates` equal, `patient_id` in the file equals the directory name, algorithm equals the spec. Any mismatch is `ContextInconsistentError`. No fallback to a fresh agent on ANY error.
- `save(context)`: optimistic concurrency. Reads the stored `revision`; if it differs from the revision the context was loaded/created with, raises `ContextConflictError` (stale object, for example a second loaded copy or a context from before a reset). Otherwise writes the agent checkpoint first, then the metadata with `revision + 1`, and updates the context's revision. Crash between the two writes leaves agent newer than metadata: detected on `load` by the progress check (`ContextInconsistentError`), never silently accepted. (Documented limitation: no cross-file transaction; DEV-012 treats a failed `save` as "session not committed".)
- `reset(patient_id, request, spec=None)`: `ResetRequest` is a frozen dataclass `(patient_id: PatientId, acknowledge_loss_of_learning: bool)`. `ResetNotConfirmedError` unless the id equals the target and the flag is exactly `True`. There is no default and no `reset_all`. It builds a cold-start agent from `spec` (default: the stored spec), overwrites `agent.json` atomically with `store.save` (no store `delete` needed, which keeps P-10 closed), then writes metadata with empty history, `reset_count + 1`, `revision + 1`, `current_difficulty = spec.initial_state`. The old Q-table is not kept. A reset of one patient touches only that patient's directory. A context object held from before the reset fails its next `save` with `ContextConflictError`.
- `list_patient_ids`: only directory names that parse as `PatientId`; used by tests and DEV-012 to enumerate.
- What DEV-012 calls: `load` at session start (cold start is only ever `create`, an explicit caller act), `context.agent` with the existing runner, `record_session` + `set_current_difficulty` at session end, `save` once per committed session (the `revision` is the optimistic guard; idempotent set submission and duplicate-update protection are DEV-012's job and are built on `revision` and `agent_progress`, not implemented here).

### Files to create or change
| Path | Change | Owner |
|------|--------|-------|
| `backend/patients/__init__.py`, `ids.py`, `errors.py`, `spec.py`, `metadata.py`, `context.py`, `manager.py` | create | Developer |
| `tests/test_patient_ids.py`, `test_patient_spec.py`, `test_patient_metadata.py`, `test_patient_manager.py`, `test_patient_isolation.py`, `test_patient_leakage.py`, `test_patient_reset.py` | create | Developer |
| `tests/test_package_boundaries.py` | add rules: `backend.patients` imports only core/rl/reward/persistence; `core`, `rl`, `reward`, `persistence`, `simulation`, `safety`, `training` must not import `backend.patients` | Developer |
| `docs/PATIENT_CONTEXTS.md` | create: layout, per-patient vs global table, id rules, reset, revision guard, privacy notes, cold-start defaults labelled `[SIM]`, implemented abstractions vs future clinical decisions, extension to a database | Developer |
| `docs/DECISIONS.md` | add D-050 rows as Proposed (never Approved); `docs/ROADMAP.md` status | Developer |
| `learning/CURRENT_STATE.md` (must name the basename of every `git status --porcelain` path, including `patients`, `PATIENT_CONTEXTS.md`), `learning/DEVELOPMENT_JOURNAL.md` (one entry) | update | Developer |
| `workflow/tasks/DEV-011/IMPLEMENTATION.md` | create ("Cycle 1") | Developer |

Do not touch: `backend/rl/**`, `backend/persistence/**` (if the Developer finds a missing hook, record it as a blocker or a Proposed change; do not edit DEV-010 code silently), `backend/training/**`, `backend/simulation/**`, `backend/safety/**`, `backend/reward/**`, `backend/core/**`, `experiments/**`, `.gitignore`, `.codex/`, `AGENTS.md`, `requirements.txt`, `pyproject.toml`, `workflow/STATUS.md`, `workflow/TASKS.md`.

### Expected mathematical behaviour
No new learning mathematics. Contracts:
- **Isolation invariant.** For patients A and B with managers on the same root: any sequence of `learn`/`select_action`/`save`/`reset` on A leaves `B`'s `agent.json` and `context.json` byte-identical (compare SHA-256 of both files) and a freshly loaded B equal (`snapshot()` field by field) to B before. No module-level mutable state in `backend.patients`; two agents never share arrays or generators (`np.shares_memory` false, different generator objects).
- **Identical start.** Same `LearningSpec` (same seed) for A and B gives equal initial `snapshot()`s. Different observations then give `not np.array_equal(qA, qB)`. Same observations and same seed give identical Q-tables (determinism).
- **Resume = continue.** `create`, train N steps, `save`, `load`, train M steps equals training N+M steps continuously (relies on the DEV-010 equivalence; test it through the context layer, comparing actions and final snapshot).
- **Revision.** `revision` is 0 after `create`, increases by exactly 1 on each successful `save` and `reset`, never changes on failure. `save` with a stale revision always fails and writes nothing (files byte-identical afterwards).
- **Reset.** After `reset`: agent snapshot equals a freshly built cold-start agent from the same spec/seed; sessions empty; `reset_count` + 1; Q all initial values. Reset without a matching confirmation changes nothing.
- **Metadata checks on load:** `sum`-style checks are limited to `real_steps` and `planning_updates` equality with the agent; ints reject bool/float; unknown keys rejected; session list length <= `MAX_STORED_SESSIONS`; `final_difficulty` indices validated against the global `DifficultyConfig`.
- **Edge cases:** id with uppercase, 15 or 17 hex chars, trailing newline, `../x`, empty, `None`; creating an existing id; loading a missing id; directory exists but empty; `agent.json` missing; `context.json` missing; `agent.json` from another patient copied in (the checkpoint has no id, so this is detected only via progress/fingerprint mismatch, otherwise accepted: documented limitation, see risk 6); two `load` copies saved in sequence; zero sessions progress summary (None fields, no division by zero); Dyna-Q n=0 context.

## 5. Risks and dependencies
Dependencies: DEV-010 must be implemented and APPROVED first (store, snapshot hooks, errors). This plan names DEV-010 symbols from its PLAN.md; the Developer re-reads the actual code. No new dependency (stdlib `secrets`, `json`, `pathlib`; NumPy exists).

| # | Risk | Mitigation |
|---|------|-----------|
| 1 | Hidden simulator variables leak into a context (through a summary field, a log, or by importing the simulator) | Structural: `backend.patients` may not import `simulation`/`training` (boundary test); closed metadata schema (unknown keys rejected, no free text); `SessionSummary` takes only observable scalars; leakage tests (section 8) |
| 2 | Identifiers become personal data (names, dates) | Strict `syn-<16 hex>` format, generated randomly, no lookup by name; docs state that real patient data is never allowed |
| 3 | Silent reset or silent cold start hides lost learning | No code path creates or resets on load; `reset` needs a matching, explicit `ResetRequest`; `reset_count` is recorded; tests |
| 4 | Two files (agent, metadata) diverge after a crash | Fixed write order, progress check on load, `ContextInconsistentError`; limitation documented; no silent repair |
| 5 | Stale context overwrites newer state (DEV-012 double submission) | Revision guard raises `ContextConflictError`; DEV-012 builds idempotency on it |
| 6 | Checkpoint from patient X copied into patient Y's directory is accepted (the DEV-010 file holds no id by design) | Accepted limitation (no identity in checkpoints is a DEV-010 privacy decision); metadata `agent_progress` check catches most copies; documented; Deferred option: store a random per-patient `nonce` in both files (needs DEV-010 schema change, Proposed only) |
| 7 | Per-patient config drift (spec changes after learning) | Spec is immutable after create; changing it requires `reset`; DEV-010 expected-config check enforces it on load |
| 8 | Scope creep into DEV-012 (sessions, idempotent submission) or into clinical personalization | Out-of-scope list; `SessionSummary` is a passive record, no lifecycle |
| 9 | Runtime data committed (OneDrive/project directory) | Tests use `tmp_path` only; no default root in code; Orchestrator adds a `.gitignore` entry if a default root is later chosen |
| 10 | Windows file locking / OneDrive on replace | Errors surface as `CheckpointWriteError`; same policy as DEV-010 |
| 11 | Cold-start defaults mistaken for clinical settings | Labelled `[SIM]` in code docstrings and docs; reused from existing experiment configs, no new numbers |

## 6. Decisions required (human approval)
No clinical or new-dependency decision. All items are engineering choices decided by the Orchestrator and recorded as Proposed under D-050. Clinical/difficulty/Model B approvals stay `TBD, requires validation`.

| ID | Question | Options | Planner recommendation | Type |
|----|----------|---------|------------------------|------|
| P-1 | Package placement | `backend/patients/` (new) vs extend `persistence` | New package, imports core/rl/reward/persistence only | architectural (engineering) |
| P-2 | Id format | free opaque token vs strict `syn-<16 hex>` | Strict, generated, never derived | architectural (privacy) |
| P-3 | Layout | one directory per patient (agent.json + context.json) vs shared flat files | One directory per patient; no delete API; reset overwrites | architectural |
| P-4 | Per-patient vs global config | as table in section 4 step 2 | Per patient: algorithm, agent configs, initial difficulty, seed. Global: reward, difficulty config, mapping, safety | architectural |
| P-5 | Cold-start default algorithm and values | Q-Learning vs Dyna-Q; reuse existing experiment values | Reuse existing `[SIM]` configs, choose the algorithm the experiments treat as baseline default; label experimental | mathematical (values only reused, not new) |
| P-6 | Reset semantics | confirmed request vs plain method; keep or discard old Q | Confirmed `ResetRequest`, old Q discarded, `reset_count` kept | architectural |
| P-7 | Concurrency/idempotency base | `revision` optimistic guard vs none | Revision guard (needed by DEV-012) | architectural |
| P-8 | Metadata contents and cap | stored summaries cap `MAX_STORED_SESSIONS` (value TBD by Developer, documented, `[SIM]`) | As in step 4; richer history is DEV-012 | engineering |
| P-9 | Cross-patient copy detection | accept limitation vs per-patient nonce (DEV-010 schema change) | Accept now, document, defer nonce | architectural |
| P-10 | Delete API | none vs `delete_context` | None now (reset covers the brief); Deferred | engineering |

## 7. Acceptance criteria
- AC-1 `PatientId.generate()` produces ids matching `^syn-[0-9a-f]{16}$`; `parse` rejects every malformed form in section 4c with `InvalidPatientIdError`; no API accepts a name or profile.
- AC-2 `create` with the same spec for two patients gives equal initial agent snapshots, writes `<root>/<id>/agent.json` and `context.json`, revision 0; creating an existing id raises `ContextExistsError` and changes nothing.
- AC-3 Training A and B with different observation sequences gives different Q-tables; identical sequences and seeds give identical Q-tables.
- AC-4 Learning, saving, resetting or loading A leaves B's files byte-identical and a loaded B equal to its earlier snapshot; no shared arrays or generators.
- AC-5 `load` of an unknown id raises `ContextNotFoundError` and creates nothing; `load` after `save` restores the agent exactly (Q, counts, counters, RNG state), difficulty, history, revision; resume equals continuous training through the context layer.
- AC-6 `reset` requires a matching `ResetRequest` with `acknowledge_loss_of_learning is True`, otherwise `ResetNotConfirmedError` and no file changes; a valid reset yields a cold-start agent, empty history, `reset_count + 1`, revision + 1; other patients unchanged; an old context object then fails `save` with `ContextConflictError`.
- AC-7 Stale-revision `save` raises `ContextConflictError` and writes nothing; successful saves increase `revision` by 1.
- AC-8 Corrupted, truncated, wrong-version, wrong-fingerprint agent files and malformed or inconsistent metadata (missing file, extra key, bool/float for int, progress mismatch, id mismatch, oversize history) each raise the specific error class (`Checkpoint*Error` or `Context*Error`); no code path returns a fresh agent.
- AC-9 No hidden-variable leakage: `backend.patients` imports no `simulation`/`training`/`safety`; the metadata key set equals the documented closed set; after training with each of the six profiles, no profile parameter name, profile name, latent value, or simulator seed appears in either file (string and key search); `SessionSummary` has no free-text field.
- AC-10 Safety independence: the action mask built by the global safety gate for a given state is identical for patients with different Q-tables, and a context offers no API that changes it; a masked-out action is never selected by `select_action` for any patient (property test, fixed seeds).
- AC-11 Cold-start defaults come from `cold_start_spec` with documented values taken from existing configs; spec is immutable and required fields are validated (Dyna config iff DYNA_Q).
- AC-12 Progress summary is correct for 0, 1 and many sessions (no division by zero) and is descriptive only.
- AC-13 Import-direction rules added to `tests/test_package_boundaries.py` hold; no pickle/marshal/shelve/sqlite3; no new dependency; tests write only under `tmp_path`.
- AC-14 Existing 1760 tests unchanged and passing; pyright 0 errors, 0 warnings; no change to `backend/rl`, `persistence`, `training`, `simulation`, `safety`, `reward`, `core`, or recorded results.
- AC-15 `docs/PATIENT_CONTEXTS.md` documents layout, per-patient vs global table, id and privacy rules, reset, revision guard, DEV-012 usage, which parts are engineering abstractions and which need future clinical decisions; D-050 rows are Proposed only; `learning/CURRENT_STATE.md` names the basename of every `git status --porcelain` path.

## 8. Test strategy
- Developer tests (all under `tmp_path`, fixed seeds, property style per CLAUDE.md section 6):
  - ids: valid/invalid forms, determinism with rng, uniqueness over many draws.
  - spec/cold start: validation, immutability, Dyna iff DYNA_Q, defaults equal the existing experiment values.
  - manager: create/exists/load/save/list round trip for both algorithms (incl. Dyna n=0); ContextExists/NotFound; revision arithmetic.
  - isolation: A and B on one root; hash files before/after every operation on A; shared-memory checks; interleaved training; save/load of A.
  - determinism and resume equivalence through the context layer; identical start, divergent Q-tables.
  - reset: confirmation matrix (wrong id, False, truthy non-bool, missing), effect, other patients untouched, stale object conflict.
  - failure: corrupt/truncated/foreign-version/changed-config agent file; metadata faults listed in AC-8; half-created directory; crash simulation by monkeypatching the second write.
  - leakage: key/value scan of both files after training against all six profiles through `run_episode` with `SyntheticPatient` (patient objects used only in the test), boundary import test, closed-schema test.
  - safety: mask identical across patients, forbidden action never selected.
- Independent reviewer tests (`tests/review/test_dev011_independent.py`): see section 11.
- Parallel test design allowed? No: the tests depend on the single `backend/patients` implementation; Developer owns `tests/**` (not `tests/review/`), Reviewer owns `tests/review/**`.

## 9. Deferred (out of scope)
- DEV-012: session lifecycle, idempotent set submission, duplicate-update protection, progress metrics beyond the descriptive summary (this plan only supplies `revision`, `agent_progress`, `SessionSummary`, `save`/`load`).
- Delete API, archive of old models on reset, per-patient nonce inside checkpoints (needs DEV-010 schema change), cross-process file locking, readable config copies, migrations, CLI, default root directory.
- Diagnosis-based personalization, population-level transfer or warm start from other patients (prohibited without approval), Model B, any clinical thresholds or clinically validated defaults, HTTP/API, authentication, database, frontend, camera/MediaPipe.
- Real patient data of any kind.

## 10. Developer handoff prompt
```
Task ID: DEV-011 (Milestone 3, Phase 5: per-patient learning contexts). Role: developer. Start only after the Orchestrator confirms DEV-010 is implemented and APPROVED.

Input files: workflow/tasks/DEV-011/TASK.md, this PLAN.md (sections 2-8), PHASE 5 (and PHASE 6 for the interface only) in workflow/tasks/QA-002/TASK.md appendix, workflow/tasks/DEV-010/PLAN.md and the REAL code of DEV-010 (backend/rl/snapshot.py, backend/rl/q_learning.py, backend/rl/dyna_q.py, backend/persistence/*, docs/PERSISTENCE.md), CLAUDE.md, backend/training/runner.py, experiments/run_experiments.py (for the existing [SIM] agent configs), tests/test_package_boundaries.py.

Approved decisions: the Milestone 3 brief PHASE 5 (requirements and acceptance). Everything else here is Proposed (D-050): record P-1..P-10 as Proposed rows in docs/DECISIONS.md with the IDs the Orchestrator gives you; never set Approved.

Expected outputs: the files in section 4 "Files to create or change"; full suite green; pyright 0 errors 0 warnings; IMPLEMENTATION.md "Cycle 1".

Scope restrictions: new package backend/patients/ only (imports core, rl, reward, persistence, stdlib, NumPy; NOT simulation, training, safety). Do not edit backend/rl, persistence, training, simulation, safety, reward, core, experiments, .gitignore, .codex/, AGENTS.md, requirements.txt, pyproject.toml, STATUS.md, TASKS.md. If DEV-010 lacks something you need, stop and report it; do not patch it. No change to Q-Learning/Dyna-Q results, reward, safety, simulator or seeds. No new dependency, no pickle/marshal/shelve/sqlite3, no real patient data, no clinical thresholds or invented numbers (cold-start values reuse existing experiment configs, labelled [SIM]), no diagnosis-based or population-transfer logic, no sessions/lifecycle (DEV-012). No commit or push. Tests write only under tmp_path.

Acceptance criteria: AC-1 to AC-15 of this plan.

Instructions: implement in order: (1) ids + errors + spec with tests; (2) metadata codec with tests (closed schema, strict types, checksum); (3) context + manager (create, load, save with revision guard, reset with ResetRequest, list) with tests; (4) isolation, determinism, resume-equivalence, leakage, safety-independence, failure tests; (5) boundary-test rules; (6) docs/PATIENT_CONTEXTS.md, DECISIONS rows, ROADMAP, journal entry, CURRENT_STATE (basename of every git status --porcelain path), IMPLEMENTATION.md. Run the full suite after each step: .venv/Scripts/python.exe -m pytest, and pyright as in QA-001. Type hints and docstrings on public names, named constants for regex, caps, versions, English only, warnings are errors. Never return a fresh agent from load; never create or reset implicitly. Report: files changed, tests added, suite count and result, pyright, git status, deviations from the plan, open questions, which parts are engineering abstractions and which need future clinical decisions.
```

## 11. Reviewer handoff prompt
```
Task ID: DEV-011. Role: reviewer. Independent verification; write only tests/review/** and workflow/tasks/DEV-011/REVIEW.md ("Cycle N" sections, keep earlier findings). Do not edit production code or the developer's tests.

Input files: TASK.md, PLAN.md (sections 2, 4, 7), IMPLEMENTATION.md, git status / git diff, PHASE 5 text in workflow/tasks/QA-002/TASK.md appendix, backend/patients/**, docs/PATIENT_CONTEXTS.md, backend/persistence/** (read-only).

Approved decisions: Milestone 3 brief PHASE 5; D-050 items must be Proposed only.

Expected outputs: tests/review/test_dev011_independent.py, REVIEW.md with verdict APPROVED / CHANGES_REQUIRED / BLOCKED.

Scope restrictions: independent tests only; use tmp_path; do not copy developer tests.

Acceptance criteria: AC-1 to AC-15 of PLAN.md.

Instructions: verify with your own tests:
1. Brief acceptance with your own driver: two patients, identical spec, different scripted observations give different Q; same observations give identical Q; update, save and load of A never change B (hash both files of B before/after, compare snapshots); both algorithms, including Dyna n=0.
2. Isolation by structure: no module-level mutable state in backend.patients; no shared arrays or generators between two loaded contexts; two managers on one root behave consistently; revision guard (stale save, post-reset save, double load then save).
3. Reset: every unconfirmed form (wrong id, False, 1, "yes", None, missing) changes no file byte; confirmed reset gives a cold-start agent equal to a freshly created one; other patients untouched; reset_count and revision as specified; no code path resets or creates inside load.
4. Failure injection: delete agent.json, delete context.json, truncate, flip a byte, extra key, bool for int, wrong patient_id inside metadata, progress mismatch (agent saved without metadata), foreign fingerprint, changed reward/difficulty config, changed spec; expect the specific exception class and that nothing is created or modified by the failed load.
5. Leakage: static import check (AST) that backend.patients imports neither simulation, training nor safety; scan both files after training against all profiles for profile names, profile field names, latent field names (read them from backend/simulation yourself), simulator seeds; confirm SessionSummary and metadata have no free-text field and the key set is closed.
6. Id rules: fuzz parse with malformed strings (unicode digits, uppercase, newline, separators, long strings, non-str); generated ids never contain profile names or the seed; path traversal impossible.
7. Safety independence: build masks from the global gate for patients with divergent Q and check equality; run select_action many times with fixed seeds and confirm no masked action; confirm the context API has no setter that touches safety.
8. Hygiene: no pickle/marshal/shelve/sqlite3, no new dependency, no runtime files left in the repo (git status), boundary rules present and passing, backend/rl|persistence|training|simulation|safety|reward|core unchanged vs HEAD plus DEV-010 changes only, docs match code (field names, layout, constants), D-050 rows Proposed, CURRENT_STATE coupling.
9. Run the full suite (.venv/Scripts/python.exe -m pytest) and pyright as in QA-001; report counts (baseline 1760 tests plus DEV-010 plus DEV-011 additions; pyright 0/0).

Verdict: APPROVED, CHANGES_REQUIRED (each finding with file, evidence and the AC it breaks) or BLOCKED. At most two correction cycles.
```
